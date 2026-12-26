import os
import json
import shutil
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import skipUnless
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import Client, SimpleTestCase, override_settings
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice

from inventario.models import Ativo, CredencialAPI, RegistroAuditoria
from .base_transacional import BancoTransacionalTeste


class GuardaRestauracao(SimpleTestCase):
    def test_envelope_recusa_versao_e_manifesto_invalidos(self):
        from inventario.infraestrutura.backup import decodificar_fixture
        valido = {'formato': 'sauron.backup', 'versao': 2,
                  'migracoes': [['inventario', '0001_initial']], 'objetos': []}
        for alteracao in ({'versao': 3}, {'versao': True}, {'migracoes': []},
                          {'migracoes': [['app', ''], ['app', 'x']]},
                          {'migracoes': [['app', 'x'], ['app', 'x']]}):
            with self.subTest(alteracao=alteracao), self.assertRaises(ValueError):
                decodificar_fixture(json.dumps({**valido, **alteracao}).encode())

    def test_recusa_destino_antes_de_abrir_backup(self):
        with patch("inventario.management.commands.ensaiar_restauracao_postgres.restaurar_direto") as restaurar:
            with self.assertRaises(CommandError):
                call_command("ensaiar_restauracao_postgres", arquivo=Path("inexistente"), destino_descartavel=False)
            restaurar.assert_not_called()

    def test_rejeita_fixture_incompleta_proibida_e_duplicada(self):
        from inventario.infraestrutura.restauracao_postgres import _ler_fixture
        chave = Fernet.generate_key()
        obrigatorios = [{'model': 'contenttypes.contenttype', 'pk': 1, 'fields': {}},
                        {'model': 'auth.permission', 'pk': 1, 'fields': {}}]
        with TemporaryDirectory() as pasta, override_settings(SAURON_BACKUP_KEY=chave.decode()):
            arquivo = Path(pasta) / 'teste.fernet'
            for itens in ([], obrigatorios[:1], obrigatorios + [obrigatorios[0]],
                          obrigatorios + [{'model': 'sessions.session', 'pk': 'x', 'fields': {}}]):
                with self.subTest(itens=itens):
                    arquivo.write_bytes(Fernet(chave).encrypt(json.dumps(itens).encode()))
                    with self.assertRaises(CommandError):
                        _ler_fixture(arquivo)


@skipUnless(connection.vendor == "postgresql", "Exige banco PostgreSQL de teste descartável.")
class RestauracaoPostgres(BancoTransacionalTeste):
    def test_backup_postgres_restaura_diretamente_e_reverte_cadeia_adulterada(self):
        from inventario.infraestrutura.backup import backup_sqlite
        from inventario.infraestrutura.auditoria import registrar_evento, verificar_cadeia
        from inventario.infraestrutura.ancoras import ancorar
        from inventario.models import ComparacaoMonteCarlo, Sala

        with TemporaryDirectory(prefix='sauron-backup-postgres-') as pasta:
            chave = Fernet.generate_key()
            origem_ancora = Path(pasta) / 'origem' / 'ancoras.jsonl'
            copia_ancora = Path(pasta) / 'copia' / 'ancoras.jsonl'
            copia_ancora.parent.mkdir()
            with override_settings(DATA_DIR=Path(pasta), SAURON_BACKUP_KEY=chave.decode(),
                                   SAURON_AUDIT_ANCHOR_PATH=origem_ancora, SAURON_EXIGIR_ANCORA=True,
                                   SAURON_BACKUP_DESTINO_ADICIONAL=''):
                usuario = get_user_model().objects.create_user('postgres-origem', password='senha-de-ensaio')
                sala = Sala.objects.create(id='SALA-PG', nome='Sala de ensaio')
                ativo = Ativo.objects.create(tipo='1', nome='Origem PostgreSQL', fabricante='Teste', sala=sala)
                ComparacaoMonteCarlo.objects.create(criado_por=usuario,
                    documento={'formato': 'sauron.comparacao-montecarlo/1', 'alternativas': {'A': {'seed': 42}}})
                identificador = ativo.pk
                ancorar()
                shutil.copyfile(origem_ancora, copia_ancora)
                ancora_anterior = copia_ancora.read_bytes()
                backup = backup_sqlite()
                backup_versionado = backup_sqlite(versionado=True)
                registrar_evento('ENSAIO_POSTERIOR', 'Ensaio', '1')
                ancorar()
                ancora_posterior = origem_ancora.read_bytes()
                envelope = json.loads(Fernet(chave).decrypt(backup_versionado.read_bytes()))
                envelope['migracoes'].append(['inventario', '9999_inexistente'])
                versao_incompativel = Path(pasta) / 'migracoes-incompativeis.fernet'
                versao_incompativel.write_bytes(Fernet(chave).encrypt(json.dumps(envelope).encode()))
                itens = json.loads(Fernet(chave).decrypt(backup.read_bytes()))
                registro = next(item for item in itens if item['model'] == 'inventario.registroauditoria')
                registro['fields']['hash'] = '0' * 64
                adulterado = Path(pasta) / 'adulterado.fernet'
                adulterado.write_bytes(Fernet(chave).encrypt(json.dumps(itens).encode()))
                self._fixture_teardown()
                with patch.dict(connection.settings_dict, {'NAME': 'sauron_migracao_teste_isolado'}):
                    with self.assertRaisesMessage(CommandError, 'Migrações do backup diferem'):
                        call_command('ensaiar_restauracao_postgres', arquivo=versao_incompativel, destino_descartavel=True)
                    self.assertFalse(Ativo.objects.exists())
                    with self.assertRaisesMessage(CommandError, 'Cadeia de auditoria inválida'):
                        call_command('ensaiar_restauracao_postgres', arquivo=adulterado, destino_descartavel=True)
                    self.assertFalse(Ativo.objects.exists())
                    with patch('inventario.infraestrutura.restauracao_postgres._comparar',
                               side_effect=CommandError('divergência simulada')):
                        with self.assertRaisesMessage(CommandError, 'divergência simulada'):
                            call_command('ensaiar_restauracao_postgres', arquivo=backup, destino_descartavel=True)
                    self.assertFalse(Ativo.objects.exists())
                    with patch('sqlite3.connect', side_effect=AssertionError('SQLite não deve ser utilizado')):
                        call_command('ensaiar_restauracao_postgres', arquivo=backup_versionado, destino_descartavel=True)
                    self.assertEqual(Ativo.objects.get(pk=identificador).nome, 'Origem PostgreSQL')
                    with override_settings(SAURON_AUDIT_ANCHOR_PATH=copia_ancora):
                        self.assertTrue(verificar_cadeia()['integra'])
                        envelope_ancora = json.loads(copia_ancora.read_text(encoding='utf-8'))
                        envelope_ancora['hash'] = '0' * 64
                        copia_ancora.write_text(json.dumps(envelope_ancora) + '\n', encoding='utf-8')
                        self.assertEqual(verificar_cadeia()['ancora'], 'assinatura de âncora inválida')
                        copia_ancora.unlink()
                        self.assertEqual(verificar_cadeia()['ancora'], 'ausente')
                        copia_ancora.write_bytes(ancora_posterior)
                        self.assertEqual(verificar_cadeia()['ancora'], 'truncamento ou divergência de âncora')
                        self.assertFalse(verificar_cadeia()['integra'])
                        copia_ancora.write_bytes(ancora_anterior)
                        self.assertTrue(verificar_cadeia()['integra'])
                    comparacao = ComparacaoMonteCarlo.objects.get()
                    self.assertEqual(comparacao.documento['alternativas']['A']['seed'], 42)
                    self.assertEqual(comparacao.criado_por.username, 'postgres-origem')
                    self.assertTrue(get_user_model().objects.filter(username='postgres-origem').exists())
                    get_user_model().objects.create_user('criado-apos-restauracao', password='senha-de-ensaio')
                    self.assertTrue(get_user_model().objects.filter(username='criado-apos-restauracao').exists())
                    self.assertTrue(verificar_cadeia(verificar_ancora=False)['integra'])

    def test_restaura_backup_cifrado_e_recusa_erros_sem_sobrescrever(self):
        with TemporaryDirectory(prefix="sauron-backup-origem-") as pasta:
            raiz = Path(pasta)
            chave = Fernet.generate_key().decode()
            ambiente = dict(os.environ, SAURON_DEBUG="1", DATABASE_URL="", SAURON_EXIGIR_POSTGRES="0", SAURON_DB_PATH=str(raiz / "origem.sqlite3"),
                            SAURON_DATA_DIR=str(raiz / "dados"), SAURON_BACKUP_KEY=chave,
                            SAURON_AUDIT_HMAC_KEY=settings.SAURON_AUDIT_HMAC_KEY, SAURON_ROTINAS_SEM_REDE="1")
            ambiente.pop("SAURON_BACKUP_DESTINO_ADICIONAL", None)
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
                "from django_otp.plugins.otp_totp.models import TOTPDevice",
                "from inventario.aplicacao.credenciais_api import criar",
                "from django.contrib.sessions.models import Session",
                "from django.utils import timezone",
                "from datetime import timedelta",
                "u = get_user_model().objects.create_superuser('backup-teste', 'teste@example.org', 'senha-ficticia')",
                "u.groups.add(Group.objects.first())",
                "TOTPDevice.objects.create(user=u, name='totp-teste', confirmed=True)",
                "criar(u, ['ativos'], 1)",
                "Session.objects.create(session_key='sessao-teste', session_data='teste', expire_date=timezone.now()+timedelta(days=1))",
                "from inventario.models import Ativo, CenarioFinanceiro",
                "from inventario.aplicacao.cenario_financeiro import analisar_sensibilidade, analisar_sensibilidade_global, guardar_sensibilidade",
                "c = CenarioFinanceiro.objects.create(nome='Backup sensibilidade', ativo=Ativo.objects.first(), descricao='Ensaio', probabilidade=0.5, horas_min=1, horas_moda=2, horas_max=3, custo_hora=10, custo_adicional=0, origem='Teste', qualidade='SIMULADO', data_referencia=timezone.localdate(), criado_por=u)",
                "r = analisar_sensibilidade(c, u, {'probabilidade': (0, 1)}, n=100, seed=42)",
                "guardar_sensibilidade(c, r, 'Origem de ensaio', u)",
                "r_global = analisar_sensibilidade_global(c, u, {'probabilidade': (0, 1)})",
                "guardar_sensibilidade(c, r_global, 'Origem conjunta de ensaio', u)",
                "from inventario.models import ObservacaoImportada",
                "from inventario.aplicacao.reconciliacao_ativo import registrar",
                "o = ObservacaoImportada.objects.create(formato='wazuh', tipo='ALERTA', identidade_fonte='fonte-teste', versao_fonte='1', identificador='a'*64, conteudo_sha256='b'*64, observado_em=timezone.now(), dados={'agente_id': '001'}, recebido_por=u)",
                "registrar(o.pk, Ativo.objects.filter(status='ATIVO').first().pk, 'CONFIRMADA', 'Associação de ensaio', u)",
                "from inventario.aplicacao.politica_fila import publicar",
                "publicar(u, 0.6, 8, 'Política de ensaio', 'ambiente')",
                "from inventario.models import Incidencia",
                "from inventario.aplicacao.investigacoes import abrir, registrar as registrar_investigacao",
                "inv = abrir(u, Incidencia.objects.first().pk, 'Investigação de ensaio')",
                "registrar_investigacao(u, inv.pk, 'HIPOTESE', 'Hipótese de ensaio')",
                "import json, hashlib",
                "from inventario.aplicacao.scanner import gravar, revisar",
                "from inventario.aplicacao.decisao_achado_scanner import decidir",
                "inc = Incidencia.objects.filter(ativo__status__in=['ATIVO','MANUTENCAO']).exclude(vulnerabilidade__cve_id__isnull=True).exclude(vulnerabilidade__cve_id='').first()",
                "conteudo = json.dumps({'SchemaVersion': 2, 'CreatedAt': '2026-11-01T12:00:00Z', 'Results': [{'Target':'backup', 'Vulnerabilities':[{'VulnerabilityID':inc.vulnerabilidade.cve_id, 'PkgName':'teste', 'InstalledVersion':'1', 'PkgIdentifier':{'PURL':'pkg:generic/teste@1'}}]}]}).encode()",
                "rel, _ = gravar(inc.ativo_id, 'Escopo de ensaio', 'Ensaio de backup', conteudo, u)",
                "revisar(rel.pk, 0, 'APLICAVEL', 'Revisão de ensaio', u)",
                "decidir(u, rel.revisoes.get().pk, inc.pk, False, 'TRATAR', 'Decisão de ensaio', hashlib.sha256(conteudo).hexdigest())",
                "from inventario.models import TicketRemediacao",
                "from inventario.aplicacao.tickets import registrar_verificacao",
                "ticket = TicketRemediacao.objects.create(incidencia=Incidencia.objects.first(), provedor='jira', estado='INCERTO', solicitado_por=u)",
                "registrar_verificacao(ticket.pk, 'ENCONTRADO', 'SAU-123', 'Verificação de ensaio', u)",
            ]))
            executar("backup")
            backups = list((raiz / "dados" / "backups").glob("*.fernet"))
            self.assertEqual(len(backups), 1)
            invalido = raiz / "invalido.fernet"
            invalido.write_bytes(b"backup corrompido")
            from inventario.infraestrutura.auditoria import verificar_cadeia

            connection.ensure_connection()
            with patch.dict(connection.settings_dict, {"NAME": "sauron_migracao_teste_isolado"}), \
                    patch.object(type(self), "databases", self.databases | {"ensaio_origem_sqlite"}):
                with override_settings(SAURON_BACKUP_KEY=Fernet.generate_key().decode()):
                    with self.assertRaises(CommandError):
                        call_command("ensaiar_restauracao_postgres", arquivo=backups[0], destino_descartavel=True)
                with override_settings(SAURON_BACKUP_KEY=chave, SAURON_AUDIT_HMAC_KEY="chave-de-auditoria-incorreta"):
                    with self.assertRaises(CommandError):
                        call_command("ensaiar_restauracao_postgres", arquivo=backups[0], destino_descartavel=True)
                with override_settings(SAURON_BACKUP_KEY=chave):
                    with self.assertRaises(CommandError):
                        call_command("ensaiar_restauracao_postgres", arquivo=invalido, destino_descartavel=True)
                    self.assertEqual(Ativo.objects.count(), 0)
                    call_command("ensaiar_restauracao_postgres", arquivo=backups[0], destino_descartavel=True)
                    self.assertEqual(Ativo.objects.count(), 30)
                    self.assertTrue(get_user_model().objects.get(username="backup-teste").groups.exists())
                    self.assertEqual(TOTPDevice.objects.filter(name="totp-teste").count(), 1)
                    self.assertEqual(CredencialAPI.objects.count(), 0)
                    from inventario.models import ExecucaoSensibilidade
                    individual = ExecucaoSensibilidade.objects.get(documento__tipo_analise='individual')
                    conjunto = ExecucaoSensibilidade.objects.get(documento__tipo_analise='global')
                    self.assertEqual(individual.documento['origem_faixas_declarada'], 'Origem de ensaio')
                    self.assertEqual(conjunto.documento['origem_faixas_declarada'], 'Origem conjunta de ensaio')
                    self.assertEqual(conjunto.documento['resultado']['versao_modelo'], 'sauron.sobol-media-interrupcao/1')
                    from inventario.models import ReconciliacaoObservacao
                    self.assertEqual(ReconciliacaoObservacao.objects.get().justificativa, 'Associação de ensaio')
                    from inventario.models import PoliticaFila
                    self.assertEqual(PoliticaFila.objects.get().justificativa, 'Política de ensaio')
                    from inventario.models import RegistroInvestigacao
                    self.assertEqual(RegistroInvestigacao.objects.get().descricao, 'Hipótese de ensaio')
                    from inventario.models import ArquivoRelatorioScanner
                    self.assertEqual(ArquivoRelatorioScanner.objects.count(), 1)
                    from inventario.models import VerificacaoTicket
                    self.assertEqual(VerificacaoTicket.objects.get().referencia, 'SAU-123')
                    from inventario.models import DecisaoAchadoScanner
                    decisao_scanner = DecisaoAchadoScanner.objects.select_related('arquivo', 'revisao').get()
                    self.assertEqual(decisao_scanner.justificativa, 'Decisão de ensaio')
                    self.assertEqual(decisao_scanner.arquivo.relatorio_id, decisao_scanner.revisao.relatorio_id)
                    from inventario.models import IdentificadoresArquivoScanner
                    self.assertEqual(IdentificadoresArquivoScanner.objects.get().dados['achados']['0']['purls'], ['pkg:generic/teste@1'])
                    self.assertEqual(Session.objects.count(), 0)
                    self.assertTrue(verificar_cadeia(verificar_ancora=False)["integra"])
                    dados_app = raiz / "dados-restaurado"
                    dados_app.mkdir()
                    with override_settings(ALLOWED_HOSTS=["testserver"], DATA_DIR=dados_app, SAURON_EXIGIR_ANCORA=False,
                                           CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
                                           STORAGES={"default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
                                                     "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}):
                        cliente = Client(enforce_csrf_checks=True)
                        self.assertEqual(cliente.get("/entrar/").status_code, 200)
                        resposta = cliente.post("/entrar/", {
                            "username": "backup-teste", "password": "senha-ficticia",
                            "csrfmiddlewaretoken": cliente.cookies["csrftoken"].value,
                        })
                        self.assertEqual(resposta.status_code, 302)
                        self.assertEqual(cliente.get("/ativos/").url, "/mfa/")
                        dispositivo = TOTPDevice.objects.get(user__username="backup-teste", name="totp-teste")
                        token = str(totp(dispositivo.bin_key, step=dispositivo.step, t0=dispositivo.t0,
                                         digits=dispositivo.digits, drift=dispositivo.drift)).zfill(dispositivo.digits)
                        resposta = cliente.post("/mfa/", {
                            "acao": "totp", "dispositivo": dispositivo.pk, "password": "senha-ficticia",
                            "token": token, "csrfmiddlewaretoken": cliente.cookies["csrftoken"].value,
                        })
                        self.assertEqual(resposta.status_code, 302)
                        self.assertEqual(cliente.get("/ativos/").status_code, 200)
                        self.assertEqual(cliente.get("/montecarlo/").status_code, 200)
                    self.assertTrue(verificar_cadeia(verificar_ancora=False)["integra"])
                    anterior = RegistroAuditoria.objects.count()
                    with self.assertRaises(CommandError):
                        call_command("ensaiar_restauracao_postgres", arquivo=backups[0], destino_descartavel=True)
                    self.assertEqual(RegistroAuditoria.objects.count(), anterior)
