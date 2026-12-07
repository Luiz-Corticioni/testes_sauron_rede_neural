import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import skipUnless
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.contrib.contenttypes.models import ContentType
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import Client, SimpleTestCase
from django.utils import timezone
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice

from inventario.models import Ativo, CredencialAPI, ObservacaoEPSS, RegistroAuditoria, Vulnerabilidade
from .base_transacional import BancoTransacionalTeste


class GuardaMigracao(SimpleTestCase):
    def test_recusa_destino_inadequado(self):
        with self.assertRaises(CommandError):
            call_command("ensaiar_migracao_sqlite_postgres", origem="nao-existe", destino_descartavel=False)


@skipUnless(connection.vendor == "postgresql", "Exige banco PostgreSQL de teste descartável.")
class ParidadeAuroraMigrada(BancoTransacionalTeste):
    def comparar_cenario(self, cenario):
        from inventario.aplicacao.montecarlo import calcular_montecarlo
        from inventario.infraestrutura.auditoria import verificar_cadeia

        campos = ("antes", "depois", "quantidade_incidencias", "quantidade_ativos", "n")
        with TemporaryDirectory(prefix="sauron-paridade-aurora-") as pasta:
            raiz = Path(pasta)
            origem = raiz / "origem.sqlite3"
            ambiente = dict(os.environ, SAURON_DEBUG="1", DATABASE_URL="", SAURON_EXIGIR_POSTGRES="0", SAURON_DB_PATH=str(origem),
                            SAURON_DATA_DIR=str(raiz / "dados"), SAURON_AUDIT_HMAC_KEY=settings.SAURON_AUDIT_HMAC_KEY,
                            SAURON_ROTINAS_SEM_REDE="1")
            manage = Path(settings.BASE_DIR) / "manage.py"

            def executar(*args):
                resultado = subprocess.run([sys.executable, str(manage), *args], env=ambiente,
                                           capture_output=True, text=True, timeout=180)
                self.assertEqual(resultado.returncode, 0, resultado.stderr[-3000:])
                return resultado.stdout

            executar("migrate", "--noinput", "--verbosity", "0")
            executar("seed_demo", "--cenario-aurora", cenario)
            saida = executar("shell", "--no-imports", "-c", "\n".join([
                "import json",
                "from inventario.aplicacao.montecarlo import calcular_montecarlo",
                "r = calcular_montecarlo({'n': 100, 'seed': 42, 'modo_demonstracao': True})",
                f"print(json.dumps({{k: r[k] for k in {campos!r}}}))",
            ]))
            esperado = json.loads(saida.strip().splitlines()[-1])
            connection.ensure_connection()
            with patch.dict(connection.settings_dict, {"NAME": "sauron_migracao_teste_isolado"}), \
                    patch.object(type(self), "databases", self.databases | {"ensaio_origem_sqlite"}):
                call_command("ensaiar_migracao_sqlite_postgres", origem=origem, destino_descartavel=True)
                self.assertEqual(Ativo.objects.count(), 50)
                self.assertGreaterEqual(Vulnerabilidade.objects.count(), 30)
                self.assertTrue(verificar_cadeia(verificar_ancora=False)["integra"])
                resultado = calcular_montecarlo({"n": 100, "seed": 42, "modo_demonstracao": True})
                self.assertEqual({campo: resultado[campo] for campo in campos}, esperado)

    def test_aurora_conturbada(self):
        self.comparar_cenario("conturbado")

    def test_aurora_controlada(self):
        self.comparar_cenario("controlado")


@skipUnless(connection.vendor == "postgresql", "Exige banco PostgreSQL de teste descartável.")
class EnsaioMigracao(BancoTransacionalTeste):
    def test_preserva_dados_auditoria_relacoes_e_recusa_repeticao(self):
        with TemporaryDirectory(prefix="sauron-origem-teste-") as pasta:
            raiz = Path(pasta)
            origem = raiz / "origem.sqlite3"
            ambiente = dict(os.environ, SAURON_DEBUG="1", DATABASE_URL="", SAURON_EXIGIR_POSTGRES="0", SAURON_DB_PATH=str(origem),
                            SAURON_DATA_DIR=str(raiz / "dados"), SAURON_AUDIT_HMAC_KEY=settings.SAURON_AUDIT_HMAC_KEY,
                            SAURON_ROTINAS_SEM_REDE="1")
            manage = Path(settings.BASE_DIR) / "manage.py"

            def executar(*argumentos):
                resultado = subprocess.run([sys.executable, str(manage), *argumentos], env=ambiente,
                                           capture_output=True, text=True)
                self.assertEqual(resultado.returncode, 0, resultado.stderr[-3000:])
                return resultado.stdout

            executar("migrate", "--noinput", "--verbosity", "0")
            executar("seed_demo", "--empresa")
            executar("shell", "-c", "\n".join([
                "from django.contrib.auth import get_user_model",
                "from django.contrib.auth.models import Group",
                "from django_otp.plugins.otp_totp.models import TOTPDevice",
                "from inventario.aplicacao.credenciais_api import criar",
                "u = get_user_model().objects.create_superuser('origem-teste', 'teste@example.org', 'senha-ficticia')",
                "u.groups.add(Group.objects.first())",
                "TOTPDevice.objects.create(user=u, name='mfa-migrado', confirmed=True)",
                "criar(u, ['ativos'], 1)",
                "from django.contrib.sessions.models import Session",
                "from django.utils import timezone",
                "from datetime import timedelta",
                "Session.objects.create(session_key='sessao-teste', session_data='teste', expire_date=timezone.now()+timedelta(days=1))",
            ]))
            saida = executar("shell", "--no-imports", "-c", "\n".join([
                "import json",
                "from inventario.aplicacao.montecarlo import calcular_montecarlo",
                "r = calcular_montecarlo({'n': 100, 'seed': 42, 'modo_demonstracao': True})",
                "print(json.dumps({k: r[k] for k in ('antes', 'depois', 'quantidade_incidencias', 'quantidade_ativos', 'n')}))",
            ]))
            resultado_origem = json.loads(saida.strip().splitlines()[-1])
            from inventario.infraestrutura.auditoria import verificar_cadeia
            from inventario.management.commands.ensaiar_migracao_sqlite_postgres import registros
            from django.test import override_settings

            # A conexão já aberta é a do banco isolado que o runner criou.
            connection.ensure_connection()
            with patch.dict(connection.settings_dict, {"NAME": "sauron_migracao_teste_isolado"}), \
                    patch.object(type(self), "databases", self.databases | {"ensaio_origem_sqlite"}):
                with override_settings(SAURON_AUDIT_HMAC_KEY="chave-errada"):
                    with self.assertRaises(CommandError):
                        call_command("ensaiar_migracao_sqlite_postgres", origem=origem, destino_descartavel=True)
                self.assertEqual(Ativo.objects.count(), 0)
                permissoes_antes, tipos_antes = Permission.objects.count(), ContentType.objects.count()

                def falhar_no_meio(modelo, banco):
                    if modelo._meta.label_lower == "inventario.ativo" and banco == "ensaio_origem_sqlite":
                        raise ValueError("falha sintética durante a carga")
                    return registros(modelo, banco)

                with patch("inventario.management.commands.ensaiar_migracao_sqlite_postgres.registros", side_effect=falhar_no_meio):
                    with self.assertRaises(CommandError):
                        call_command("ensaiar_migracao_sqlite_postgres", origem=origem, destino_descartavel=True)
                self.assertEqual(Ativo.objects.count(), 0)
                self.assertEqual(Permission.objects.count(), permissoes_antes)
                self.assertEqual(ContentType.objects.count(), tipos_antes)
                call_command("ensaiar_migracao_sqlite_postgres", origem=origem, destino_descartavel=True)
                self.assertEqual(Ativo.objects.count(), 30)
                self.assertEqual(CredencialAPI.objects.count(), 1)
                self.assertEqual(Session.objects.count(), 0)
                self.assertTrue(get_user_model().objects.get(username="origem-teste").groups.exists())
                self.assertTrue(verificar_cadeia(verificar_ancora=False)["integra"])
                anterior = RegistroAuditoria.objects.count()
                with self.assertRaises(CommandError):
                    call_command("ensaiar_migracao_sqlite_postgres", origem=origem, destino_descartavel=True)
                self.assertEqual(RegistroAuditoria.objects.count(), anterior)
                dados_app = raiz / "dados-destino"
                dados_app.mkdir()
                with override_settings(ALLOWED_HOSTS=["testserver"], DATA_DIR=dados_app, SAURON_EXIGIR_ANCORA=False,
                                       CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
                                       STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
                                                 "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}):
                    cliente = Client(enforce_csrf_checks=True)
                    self.assertEqual(cliente.get("/entrar/").status_code, 200)
                    resposta = cliente.post("/entrar/", {
                        "username": "origem-teste", "password": "senha-ficticia",
                        "csrfmiddlewaretoken": cliente.cookies["csrftoken"].value,
                    })
                    self.assertEqual(resposta.status_code, 302)
                    self.assertEqual(cliente.get("/ativos/").url, "/mfa/")
                    dispositivo = TOTPDevice.objects.get(user__username="origem-teste", name="mfa-migrado")
                    token = str(totp(dispositivo.bin_key, step=dispositivo.step, t0=dispositivo.t0,
                                     digits=dispositivo.digits, drift=dispositivo.drift)).zfill(dispositivo.digits)
                    resposta = cliente.post("/mfa/", {
                        "acao": "totp", "dispositivo": dispositivo.pk, "password": "senha-ficticia",
                        "token": token, "csrfmiddlewaretoken": cliente.cookies["csrftoken"].value,
                    })
                    self.assertEqual(resposta.status_code, 302)
                    for url in ("/", "/ativos/", "/vulnerabilidades/", "/montecarlo/", "/montecarlo/caso-mgm/"):
                        with self.subTest(url=url):
                            self.assertEqual(cliente.get(url).status_code, 200)
                    self.assertEqual(ObservacaoEPSS.objects.count(), 8)
                    vuln = Vulnerabilidade.objects.exclude(epss_observacao=None).first()
                    self.assertIsNotNone(vuln)
                    self.assertEqual(cliente.get(f"/vulnerabilidades/{vuln.pk}/epss/").status_code, 200)
                    dados = {"n": 100, "seed": 42, "modo_demonstracao": True}
                    resposta = cliente.post("/api/montecarlo/", json.dumps(dados), content_type="application/json",
                                            HTTP_X_CSRFTOKEN=cliente.cookies["csrftoken"].value)
                    self.assertEqual(resposta.status_code, 200)
                    self.assertEqual(resposta.json()["quantidade_incidencias"], 32)
                    self.assertTrue(resposta.json()["modo_demonstracao"])
                    self.assertEqual({k: resposta.json()[k] for k in resultado_origem}, resultado_origem)
                    hoje = timezone.now().date().isoformat()
                    epss_ficticio = {
                        cve: {"data": hoje, "epss": .2, "percentil": .5, "modelo": "fixture"}
                        for cve in Vulnerabilidade.objects.exclude(cve_id__isnull=True).values_list("cve_id", flat=True)
                    }
                    with patch("inventario.aplicacao.epss.EpssClient.buscar", return_value=epss_ficticio):
                        atualizacao = cliente.post("/epss/atualizar/", {
                            "csrfmiddlewaretoken": cliente.cookies["csrftoken"].value,
                        })
                    self.assertEqual(atualizacao.status_code, 302)
                    normal = cliente.post("/api/montecarlo/", json.dumps({"n": 100, "seed": 42}),
                                          content_type="application/json", HTTP_X_CSRFTOKEN=cliente.cookies["csrftoken"].value)
                    self.assertEqual(normal.status_code, 200)
                    self.assertIsNotNone(normal.json()["antes"])
                    self.assertTrue(all(i["origem_epss"] == "informado" for i in normal.json()["entradas"]))
                    mgm = {"minimo": 60, "moda": 100, "maximo": 140, "duracao": 10,
                           "percentual_fixo": 20, "chance": 100, "reducao": 25, "custo": 1,
                           "limiar": 100, "seed": 42, "csrfmiddlewaretoken": cliente.cookies["csrftoken"].value}
                    resposta_mgm = cliente.post("/montecarlo/caso-mgm/", mgm)
                    self.assertContains(resposta_mgm, "caso-3d")
                    self.assertIsNotNone(resposta_mgm.context["resultado"])
                    comum = get_user_model().objects.create_user("sem-permissao-migracao", password="senha-ficticia")
                    dispositivo_comum = TOTPDevice.objects.create(user=comum, name="mfa-comum", confirmed=True)
                    leitor = Client(enforce_csrf_checks=True)
                    leitor.get("/entrar/")
                    resposta = leitor.post("/entrar/", {
                        "username": comum.username, "password": "senha-ficticia",
                        "csrfmiddlewaretoken": leitor.cookies["csrftoken"].value,
                    })
                    self.assertEqual(resposta.status_code, 302)
                    codigo = str(totp(dispositivo_comum.bin_key, step=dispositivo_comum.step,
                                      t0=dispositivo_comum.t0, digits=dispositivo_comum.digits,
                                      drift=dispositivo_comum.drift)).zfill(dispositivo_comum.digits)
                    resposta = leitor.post("/mfa/", {
                        "acao": "totp", "dispositivo": dispositivo_comum.pk, "password": "senha-ficticia",
                        "token": codigo, "csrfmiddlewaretoken": leitor.cookies["csrftoken"].value,
                    })
                    self.assertEqual(resposta.status_code, 302)
                    self.assertEqual(leitor.get("/ativos/").status_code, 403)
                novo = get_user_model().objects.create_user("depois-da-migracao")
                self.assertGreater(novo.pk, 1)
                self.assertTrue(verificar_cadeia(verificar_ancora=False)["integra"])
