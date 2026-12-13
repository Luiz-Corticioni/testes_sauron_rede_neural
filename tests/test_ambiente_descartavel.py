import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from inventario.infraestrutura.ambiente_descartavel import configurar


class AmbienteDescartavel(TestCase):
    def test_isola_banco_ancora_integracoes_e_preserva_outras_variaveis(self):
        herdado = {'DATABASE_URL': 'postgresql://nao-usar.invalid/producao', 'NVD_API_KEY': 'nao-usar',
                   'SAURON_AUDIT_ANCHOR_PATH': '/nao-usar/ancora', 'SAURON_AUDIT_SYSLOG': 'nao-usar',
                   'SAURON_EXIGIR_POSTGRES': '1', 'SAURON_RISCO_KAPPA': 'invalido', 'VARIAVEL_INDEPENDENTE': 'ok'}
        with TemporaryDirectory() as pasta, patch.dict(os.environ, herdado, clear=True):
            configurar(pasta)
            self.assertEqual(os.environ['SAURON_DB_PATH'], str(Path(pasta) / 'descartavel.sqlite3'))
            self.assertEqual(os.environ['SAURON_AUDIT_ANCHOR_PATH'], str(Path(pasta) / 'ancora.jsonl'))
            self.assertEqual(os.environ['DATABASE_URL'], '')
            self.assertEqual(os.environ['SAURON_EXIGIR_POSTGRES'], '0')
            self.assertEqual(os.environ['SAURON_ROTINAS_SEM_REDE'], '1')
            self.assertEqual(os.environ['VARIAVEL_INDEPENDENTE'], 'ok')
            self.assertNotIn('NVD_API_KEY', os.environ)
            self.assertNotIn('SAURON_AUDIT_SYSLOG', os.environ)
            self.assertNotIn('SAURON_RISCO_KAPPA', os.environ)
