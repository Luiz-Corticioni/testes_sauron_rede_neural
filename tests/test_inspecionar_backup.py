import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.core.management import call_command, CommandError
from django.test import SimpleTestCase, override_settings


class InspecaoBackup(SimpleTestCase):
    def test_resumo_nao_expoe_registros_e_compara_manifesto(self):
        chave = Fernet.generate_key()
        item = {'model': 'teste', 'pk': 1, 'fields': {'senha': 'segredo-ficticio'}}
        with TemporaryDirectory() as pasta, override_settings(SAURON_BACKUP_KEY=chave.decode()):
            arquivo = Path(pasta) / 'backup.fernet'
            envelope = {'formato': 'sauron.backup', 'versao': 2,
                        'migracoes': [['inventario', '0001_initial']], 'objetos': [item]}
            arquivo.write_bytes(Fernet(chave).encrypt(json.dumps(envelope).encode()))
            saida = StringIO()
            with patch('inventario.management.commands.inspecionar_backup.MigrationRecorder.applied_migrations',
                       return_value={('inventario', '0001_initial'): None}):
                call_command('inspecionar_backup', arquivo=arquivo, comparar_banco=True, stdout=saida)
            resultado = json.loads(saida.getvalue())
            self.assertEqual(resultado['formato'], 'v2')
            self.assertEqual(resultado['comparacao_migracoes'], 'iguais')
            self.assertEqual(resultado['quantidade_objetos'], 1)
            self.assertNotIn('segredo-ficticio', saida.getvalue())
            with patch('inventario.management.commands.inspecionar_backup.MigrationRecorder.applied_migrations',
                       return_value={}):
                saida = StringIO()
                with self.assertRaisesMessage(CommandError, 'Não foi possível confirmar migrações iguais'):
                    call_command('inspecionar_backup', arquivo=arquivo, comparar_banco=True, stdout=saida)
                self.assertEqual(json.loads(saida.getvalue())['comparacao_migracoes'], 'diferentes')

    def test_backup_antigo_e_chave_incorreta(self):
        chave = Fernet.generate_key()
        with TemporaryDirectory() as pasta, override_settings(SAURON_BACKUP_KEY=chave.decode()):
            arquivo = Path(pasta) / 'backup.fernet'
            arquivo.write_bytes(Fernet(chave).encrypt(b'[]'))
            saida = StringIO()
            call_command('inspecionar_backup', arquivo=arquivo, stdout=saida)
            self.assertEqual(json.loads(saida.getvalue())['comparacao_migracoes'], 'não solicitada')
            saida = StringIO()
            with self.assertRaisesMessage(CommandError, 'Não foi possível confirmar migrações iguais'):
                call_command('inspecionar_backup', arquivo=arquivo, comparar_banco=True, stdout=saida)
            resumo = json.loads(saida.getvalue())
            self.assertEqual(resumo['formato'], 'histórico')
            self.assertEqual(resumo['comparacao_migracoes'], 'desconhecida: backup sem manifesto')
            with override_settings(SAURON_BACKUP_KEY=Fernet.generate_key().decode()):
                with self.assertRaises(CommandError):
                    call_command('inspecionar_backup', arquivo=arquivo, stdout=StringIO())
