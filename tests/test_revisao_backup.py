from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.conf import settings
from django.test import override_settings
from cryptography.fernet import Fernet
from inventario.infraestrutura.backup import aplicar_retencao, backup_sqlite, publicar_token, restaurar_backup
from .base import BancoTesteComBackup


class PublicacaoBackup(BancoTesteComBackup):
    def test_backups_reais_mantem_ultima_copia_de_cada_formato(self):
        with TemporaryDirectory() as pasta, override_settings(
                DATA_DIR=Path(pasta), SAURON_BACKUP_KEY=Fernet.generate_key().decode(),
                SAURON_BACKUP_DESTINO_ADICIONAL=''):
            antigo = backup_sqlite(retencao=1)
            v2_antigo = backup_sqlite(retencao=1, versionado=True)
            v2_atual = backup_sqlite(retencao=1, versionado=True)
            self.assertTrue(antigo.exists())
            self.assertFalse(v2_antigo.exists())
            atual = backup_sqlite(retencao=1)
            self.assertFalse(antigo.exists())
            self.assertTrue(atual.exists())
            self.assertTrue(v2_atual.exists())

    def test_retencao_separa_formatos_e_preserva_chaves_diferentes(self):
        import json
        chave = Fernet.generate_key()
        cifra = Fernet(chave)
        fixture = [{'model': 'contenttypes.contenttype', 'pk': 1, 'fields': {}},
                   {'model': 'auth.permission', 'pk': 1, 'fields': {}}]
        v2 = {'formato': 'sauron.backup', 'versao': 2, 'migracoes': [['app', '0001']], 'objetos': fixture}
        with TemporaryDirectory() as pasta:
            raiz = Path(pasta)
            dados = {'sauron-20260101.json.fernet': fixture,
                     'sauron-20260102.json.fernet': fixture,
                     'sauron-20260103.json.fernet': v2,
                     'sauron-v2-20260104.json.fernet': v2}
            for nome, conteudo in dados.items():
                (raiz / nome).write_bytes(cifra.encrypt(json.dumps(conteudo).encode()))
            desconhecido = raiz / 'sauron-20260100.json.fernet'
            desconhecido.write_bytes(Fernet(Fernet.generate_key()).encrypt(b'[]'))
            corrompido = raiz / 'sauron-20260099.json.fernet'
            corrompido.write_bytes(b'invalido')
            incompleto = raiz / 'sauron-20260098.json.fernet'
            incompleto.write_bytes(cifra.encrypt(b'[]'))
            aplicar_retencao(raiz, cifra, 1, versionado=True)
            aplicar_retencao(raiz, cifra, 1, versionado=False)
            self.assertEqual({p.name for p in raiz.iterdir()}, {
                'sauron-20260102.json.fernet', 'sauron-v2-20260104.json.fernet',
                desconhecido.name, corrompido.name, incompleto.name})

    def test_inspecao_versionada_confere_migracoes_no_banco_real(self):
        import json
        from io import StringIO
        from django.core.management import call_command
        chave = Fernet.generate_key().decode()
        with override_settings(SAURON_BACKUP_KEY=chave, SAURON_BACKUP_DESTINO_ADICIONAL=''):
            arquivo = backup_sqlite(versionado=True)
            saida = StringIO()
            call_command('inspecionar_backup', arquivo=arquivo, comparar_banco=True, stdout=saida)
            self.assertEqual(json.loads(saida.getvalue())['comparacao_migracoes'], 'iguais')
            self.assertNotIn(self.usuario.username, saida.getvalue())

    def test_comando_backup_versionado_e_opt_in(self):
        import json
        from io import StringIO
        from django.core.management import call_command
        chave = Fernet.generate_key()
        with override_settings(SAURON_BACKUP_KEY=chave.decode(), SAURON_BACKUP_DESTINO_ADICIONAL=''):
            anteriores = set((settings.DATA_DIR / 'backups').glob('sauron-*.json.fernet'))
            call_command('backup', '--versionado', stdout=StringIO())
            arquivos = list(set((settings.DATA_DIR / 'backups').glob('sauron-*.json.fernet')) - anteriores)
            self.assertEqual(len(arquivos), 1)
            self.assertEqual(json.loads(Fernet(chave).decrypt(arquivos[0].read_bytes()))['versao'], 2)

    def test_backup_versionado_restaura_sqlite_e_recusa_migracoes_diferentes(self):
        import json
        chave = Fernet.generate_key()
        with override_settings(SAURON_BACKUP_KEY=chave.decode(), SAURON_BACKUP_DESTINO_ADICIONAL=''):
            arquivo = backup_sqlite(versionado=True)
            conteudo = json.loads(Fernet(chave).decrypt(arquivo.read_bytes()))
            self.assertEqual(conteudo['versao'], 2)
            self.assertIn(['inventario', '0059_identificadoresarquivoscanner'], conteudo['migracoes'])
            destino = settings.DATA_DIR / 'versionado.sqlite3'
            restaurar_backup(arquivo, destino)
            self.assertTrue(destino.exists())
            conteudo['migracoes'].append(['inventario', '9999_teste_inexistente'])
            incompat = settings.DATA_DIR / 'incompativel.fernet'
            incompat.write_bytes(Fernet(chave).encrypt(json.dumps(conteudo).encode()))
            rejeitado = settings.DATA_DIR / 'rejeitado.sqlite3'
            with self.assertRaisesMessage(ValueError, 'Migrações do backup diferem'):
                restaurar_backup(incompat, rejeitado)
            self.assertFalse(rejeitado.exists())

    def test_publicacao_interrompida_nao_deixa_backup_parcial_ou_sobrescreve(self):
        destino = settings.DATA_DIR / 'backup.fernet'
        with patch('inventario.infraestrutura.backup.os.fsync', side_effect=OSError('falha')):
            with self.assertRaises(OSError):
                publicar_token(destino, b'conteudo cifrado')
        self.assertFalse(destino.exists())
        self.assertFalse(list(settings.DATA_DIR.glob('.backup-*.tmp')))
        destino.write_bytes(b'copia anterior')
        with self.assertRaises(FileExistsError):
            publicar_token(destino, b'nova copia')
        self.assertEqual(destino.read_bytes(), b'copia anterior')
        self.assertFalse(list(settings.DATA_DIR.glob('.backup-*.tmp')))

    def test_copia_adicional_incompleta_preserva_backup_principal_e_retencao(self):
        pasta_teste = TemporaryDirectory(prefix='sauron-teste-retencao-')
        self.addCleanup(pasta_teste.cleanup)
        pasta_dados = Path(pasta_teste.name)
        pasta_extra = pasta_dados / 'copia-adicional'
        chave = Fernet.generate_key().decode()
        with override_settings(DATA_DIR=pasta_dados, SAURON_BACKUP_KEY=chave, SAURON_BACKUP_DESTINO_ADICIONAL=''):
            anterior = backup_sqlite(retencao=1)
        original = publicar_token

        def falhar_copia(destino, token):
            if destino.parent == pasta_extra:
                raise OSError('detalhe privado')
            return original(destino, token)

        with override_settings(DATA_DIR=pasta_dados, SAURON_BACKUP_KEY=chave, SAURON_BACKUP_DESTINO_ADICIONAL=pasta_extra):
            with patch('inventario.infraestrutura.backup.publicar_token', side_effect=falhar_copia):
                with self.assertRaisesMessage(OSError, 'backup principal foi preservado'):
                    backup_sqlite(retencao=1)
        self.assertTrue(anterior.exists())
        backups = list((pasta_dados / 'backups').glob('sauron-*.json.fernet'))
        self.assertEqual(len(backups), 2)
        for arquivo in backups:
            self.assertTrue(Fernet(chave.encode()).decrypt(arquivo.read_bytes()))

    def test_backup_inclui_analise_de_sensibilidade_guardada(self):
        import json
        from decimal import Decimal
        from django.utils import timezone
        from inventario.aplicacao.cenario_financeiro import analisar_sensibilidade, guardar_sensibilidade
        from inventario.models import CenarioFinanceiro

        cenario = CenarioFinanceiro.objects.create(nome='Cenário de teste', ativo=self.a, descricao='Teste',
            probabilidade=Decimal('0.5'), horas_min=1, horas_moda=2, horas_max=3, custo_hora=10,
            custo_adicional=0, origem='Hipótese fictícia', qualidade='SIMULADO',
            data_referencia=timezone.localdate(), criado_por=self.usuario)
        resultado = analisar_sensibilidade(cenario, self.usuario, {'probabilidade': (0, 1)}, n=100, seed=42)
        registro = guardar_sensibilidade(cenario, resultado, 'Faixa fictícia', self.usuario)
        chave = Fernet.generate_key()
        with override_settings(SAURON_BACKUP_KEY=chave.decode(), SAURON_BACKUP_DESTINO_ADICIONAL=''):
            itens = json.loads(Fernet(chave).decrypt(backup_sqlite().read_bytes()))
        salvo = next(i for i in itens if i['model'] == 'inventario.execucaosensibilidade' and i['pk'] == registro.pk)
        self.assertEqual(salvo['fields']['documento']['origem_faixas_declarada'], 'Faixa fictícia')

    def test_carga_interna_recusa_banco_normal(self):
        from django.core.management import call_command, CommandError
        with self.assertRaisesMessage(CommandError, 'banco temporário isolado'):
            call_command('carregar_fixture_restauracao', 'nao-usado.json')

    def test_tabelas_recentes_ausentes_somente_antes_da_respectiva_migracao(self):
        from django.db import connection
        from django.db.migrations.recorder import MigrationRecorder

        tabelas = connection.introspection.table_names()
        aplicadas = MigrationRecorder(connection).applied_migrations()
        casos = {
            'inventario_revisaoeventohoneypot': '0030_revisaoeventohoneypot',
            'inventario_cenariofinanceiro': '0031_cenariofinanceiro',
            'inventario_politicaretencaohoneypot': '0032_alter_eventohoneypot_origem_ip_and_more',
            'inventario_relatorioscanner': '0033_relatorioscanner',
            'inventario_revisaoachadoscanner': '0034_revisaoachadoscanner',
            'inventario_cenariofair': '0035_cenariofair',
            'inventario_execucaofair': '0036_execucaofair',
            'inventario_serviconegocio': '0039_serviconegocio',
            'inventario_execucaosensibilidade': '0052_execucaosensibilidade',
            'inventario_reconciliacaoobservacao': '0053_reconciliacaoobservacao',
            'inventario_politicafila': '0054_politicafila',
            'inventario_investigacao': '0055_investigacao_registroinvestigacao',
            'inventario_registroinvestigacao': '0055_investigacao_registroinvestigacao',
            'inventario_arquivorelatorioscanner': '0056_arquivorelatorioscanner',
            'inventario_verificacaoticket': '0057_verificacaoticket',
            'inventario_decisaoachadoscanner': '0058_decisaoachadoscanner',
            'inventario_identificadoresarquivoscanner': '0059_identificadoresarquivoscanner',
            'inventario_avisosbom': '0064_avisosbom',
            'inventario_revisaoaliassbom': '0065_revisaoaliassbom',
            'inventario_aliasscanner': '0066_aliasscanner_revisaoaliasscanner',
            'inventario_revisaoaliasscanner': '0066_aliasscanner_revisaoaliasscanner',
        }
        with override_settings(SAURON_BACKUP_KEY=Fernet.generate_key().decode(), SAURON_BACKUP_DESTINO_ADICIONAL=''):
            for tabela, migracao in casos.items():
                with self.subTest(tabela=tabela):
                    sem_tabela = [t for t in tabelas if t != tabela]
                    anteriores = {k: v for k, v in aplicadas.items() if k != ('inventario', migracao)}
                    with patch.object(connection.introspection, 'table_names', return_value=sem_tabela):
                        with patch.object(MigrationRecorder, 'applied_migrations', return_value=anteriores):
                            self.assertTrue(backup_sqlite().exists())
                        with self.assertRaisesMessage(ValueError, 'Tabela ausente'):
                            backup_sqlite()

    def test_interrupcao_nao_deixa_banco_parcial(self):
        destino = settings.DATA_DIR / "interrompido.sqlite3"
        with override_settings(SAURON_BACKUP_KEY=Fernet.generate_key().decode()):
            arquivo = backup_sqlite()
            with patch(
                "inventario.infraestrutura.backup.subprocess.run",
                side_effect=subprocess.CalledProcessError(1, "migrate"),
            ):
                with self.assertRaisesMessage(ValueError, "interrompida"):
                    restaurar_backup(arquivo, destino)
        self.assertFalse(destino.exists())
        self.assertFalse(list(destino.parent.glob("restauracao-*")))

    def test_destino_criado_durante_carga_nao_e_sobrescrito(self):
        destino = settings.DATA_DIR / "concorrente.sqlite3"

        def comando(*args, **kwargs):
            Path(kwargs["env"]["SAURON_DB_PATH"]).touch()
            destino.write_bytes(b"banco de outro processo")

        with override_settings(SAURON_BACKUP_KEY=Fernet.generate_key().decode()):
            arquivo = backup_sqlite()
            with patch("inventario.infraestrutura.backup.subprocess.run", side_effect=comando):
                with self.assertRaisesMessage(ValueError, "passou a existir"):
                    restaurar_backup(arquivo, destino)
        self.assertEqual(destino.read_bytes(), b"banco de outro processo")

    def test_backup_pre_migracao_ignora_somente_tabela_nova_esperada(self):
        import json
        from django.db import connection
        from django.db.migrations.recorder import MigrationRecorder

        tabelas = connection.introspection.table_names()
        aplicadas = MigrationRecorder(connection).applied_migrations()
        antigas = {
            k: v for k, v in aplicadas.items() if k != ("inventario", "0020_dispositivo_email")
        }
        chave = Fernet.generate_key()
        with override_settings(SAURON_BACKUP_KEY=chave.decode()):
            with (
                patch.object(
                    connection.introspection,
                    "table_names",
                    return_value=[t for t in tabelas if t != "inventario_dispositivoemail"],
                ),
                patch.object(MigrationRecorder, "applied_migrations", return_value=antigas),
            ):
                arquivo = backup_sqlite()
            itens = json.loads(Fernet(chave).decrypt(arquivo.read_bytes()))
            self.assertFalse(any(i["model"] == "inventario.dispositivoemail" for i in itens))
            self.assertTrue(any(i["model"] == "auth.user" for i in itens))
            with patch.object(
                connection.introspection,
                "table_names",
                return_value=[t for t in tabelas if t != "inventario_dispositivoemail"],
            ):
                with self.assertRaisesMessage(ValueError, "Tabela ausente"):
                    backup_sqlite()

    def test_backup_descarta_codigos_temporarios_e_sessoes(self):
        import json
        from django.contrib.sessions.models import Session
        from django.utils import timezone
        from datetime import timedelta
        from inventario.models import DispositivoEmail

        Session.objects.create(
            session_key="ativa", session_data="", expire_date=timezone.now() + timedelta(days=1)
        )
        dispositivo, _ = DispositivoEmail.objects.get_or_create(
            user=self.usuario, defaults={"name": "E-mail"}
        )
        dispositivo.codigo_hash = "a" * 64
        dispositivo.nonce = "b" * 64
        dispositivo.pode_adotar = True
        dispositivo.expira_em = timezone.now() + timedelta(minutes=5)
        dispositivo.save()
        chave = Fernet.generate_key()
        with override_settings(SAURON_BACKUP_KEY=chave.decode()):
            itens = json.loads(Fernet(chave).decrypt(backup_sqlite().read_bytes()))
        self.assertFalse(any(i["model"] == "sessions.session" for i in itens))
        salvo = next(
            i
            for i in itens
            if i["model"] == "inventario.dispositivoemail" and i["pk"] == dispositivo.pk
        )
        self.assertEqual(salvo["fields"]["codigo_hash"], "")
        self.assertEqual(salvo["fields"]["nonce"], "")
        self.assertFalse(salvo["fields"]["pode_adotar"])
        self.assertIsNone(salvo["fields"]["expira_em"])
        dispositivo.refresh_from_db()
        self.assertTrue(dispositivo.codigo_hash)  # O banco em uso não é alterado pelo backup.
