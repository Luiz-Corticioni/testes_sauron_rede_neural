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
from django.test import SimpleTestCase

from inventario.models import Ativo, CredencialAPI, RegistroAuditoria
from .base_transacional import BancoTransacionalTeste


class GuardaMigracao(SimpleTestCase):
    def test_recusa_destino_inadequado(self):
        with self.assertRaises(CommandError):
            call_command("ensaiar_migracao_sqlite_postgres", origem="nao-existe", destino_descartavel=False)


@skipUnless(connection.vendor == "postgresql", "Exige banco PostgreSQL de teste descartável.")
class EnsaioMigracao(BancoTransacionalTeste):
    def test_preserva_dados_auditoria_relacoes_e_recusa_repeticao(self):
        with TemporaryDirectory(prefix="sauron-origem-teste-") as pasta:
            raiz = Path(pasta)
            origem = raiz / "origem.sqlite3"
            ambiente = dict(os.environ, SAURON_DEBUG="1", DATABASE_URL="", SAURON_DB_PATH=str(origem),
                            SAURON_DATA_DIR=str(raiz / "dados"), SAURON_AUDIT_HMAC_KEY=settings.SAURON_AUDIT_HMAC_KEY,
                            SAURON_ROTINAS_SEM_REDE="1")
            manage = Path(settings.BASE_DIR) / "manage.py"

            def executar(*argumentos):
                resultado = subprocess.run([sys.executable, str(manage), *argumentos], env=ambiente,
                                           capture_output=True, text=True)
                self.assertEqual(resultado.returncode, 0, resultado.stderr[-3000:])

            executar("migrate", "--noinput", "--verbosity", "0")
            executar("seed_demo", "--empresa")
            executar("shell", "-c", "\n".join([
                "from django.contrib.auth import get_user_model",
                "from django.contrib.auth.models import Group",
                "from inventario.aplicacao.credenciais_api import criar",
                "u = get_user_model().objects.create_superuser('origem-teste', 'teste@example.org', 'senha-ficticia')",
                "u.groups.add(Group.objects.first())",
                "criar(u, ['ativos'], 1)",
                "from django.contrib.sessions.models import Session",
                "from django.utils import timezone",
                "from datetime import timedelta",
                "Session.objects.create(session_key='sessao-teste', session_data='teste', expire_date=timezone.now()+timedelta(days=1))",
            ]))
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
                novo = get_user_model().objects.create_user("depois-da-migracao")
                self.assertGreater(novo.pk, 1)
                self.assertTrue(verificar_cadeia(verificar_ancora=False)["integra"])
