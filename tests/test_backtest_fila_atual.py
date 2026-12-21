import copy
import json
import os
import runpy
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from unittest import TestCase

from inventario.dominio.snapshot_fila import validar

RAIZ = Path(__file__).resolve().parents[1]
FIXTURE = RAIZ / 'tests/fixtures/fila_atual_sintetica.json'
SCRIPT = RAIZ / 'scripts/backtest_fila_atual.py'


class BacktestFilaAtual(TestCase):
    def setUp(self):
        self.dados = json.loads(FIXTURE.read_text(encoding='utf-8'))

    def test_ambiente_nao_inventa_versoes_ausentes_ou_indisponiveis(self):
        from importlib.metadata import PackageNotFoundError
        identificar = runpy.run_path(str(SCRIPT))['identificar_ambiente']
        with patch('importlib.metadata.version', side_effect=PackageNotFoundError):
            ambiente = identificar()
        self.assertTrue(all(item == {'estado': 'nao_instalado', 'versao': None}
                            for item in ambiente['pacotes'].values()))
        with patch('importlib.metadata.version', side_effect=OSError('indisponível')):
            ambiente = identificar()
        self.assertTrue(all(item == {'estado': 'indisponivel', 'versao': None}
                            for item in ambiente['pacotes'].values()))

    def executar(self, dados):
        with TemporaryDirectory() as pasta:
            entrada = Path(pasta) / 'dados.json'
            entrada.write_text(json.dumps(dados), encoding='utf-8')
            ambiente = os.environ.copy()
            ancora_externa = Path(pasta) / 'ancora-externa.jsonl'
            ambiente.update(DATABASE_URL='postgresql://nao-usar.invalid/produção', SAURON_EXIGIR_POSTGRES='1',
                            SAURON_AUDIT_ANCHOR_PATH=str(ancora_externa), SAURON_RISCO_KAPPA='invalido')
            processo = subprocess.run([sys.executable, str(SCRIPT), str(entrada), '--orcamento', '3'],
                cwd=RAIZ, env=ambiente, text=True, capture_output=True, timeout=120)
            self.assertEqual(processo.returncode, 0, processo.stderr)
            self.assertFalse(ancora_externa.exists())
            return json.loads(processo.stdout)

    def test_usa_fila_real_e_isola_banco_configurado(self):
        resultado = self.executar(self.dados)
        self.assertEqual([x['regra'] for x in resultado['ordem_fila']], list(range(8)) + [7, 7])
        self.assertEqual(resultado['elegiveis'], 10)
        self.assertEqual(resultado['excluidas_corrigidas'], 1)
        self.assertEqual(resultado['estrategias']['fila_atual']['selecionadas'], ['I1', 'I2', 'I3'])
        self.assertEqual(resultado['estrategias']['epss']['selecionadas'][0], 'I6')
        self.assertEqual(resultado['eventos_elegiveis'], 1)
        self.assertEqual(resultado['snapshot_observado_em'], self.dados['snapshot_observado_em'])
        self.assertEqual(resultado['snapshot_disponivel_em'], self.dados['snapshot_disponivel_em'])
        self.assertEqual(resultado['cobertura_eventos_ate'], self.dados['cobertura_eventos_ate'])
        self.assertEqual(resultado['eventos_extraidos_em'], self.dados['eventos_extraidos_em'])
        self.assertEqual(resultado['qualidade_epss'], {'ausentes': 8, 'incoerentes': 1, 'coerentes_antigos': 0})
        self.assertEqual(resultado['estrategias']['epss']['selecionadas_sem_epss_comparavel'], 2)
        self.assertEqual(resultado['estado_codigo_em_disco'], 'sem_alteracao_detectada')
        self.assertEqual(len(resultado['codigo_em_disco_antes']['inventario/dominio/observacoes.py']), 64)
        self.assertEqual(resultado['codigo_em_disco_antes']['inventario/dominio/observacoes.py'],
                         resultado['codigo_em_disco_depois']['inventario/dominio/observacoes.py'])
        for caminho in ('requirements.txt', 'sauron_web/settings.py', 'inventario/models/incidencias.py',
                        'inventario/models/ativos.py', 'inventario/models/vulnerabilidades.py'):
            self.assertEqual(len(resultado['codigo_em_disco_antes'][caminho]), 64)
            self.assertEqual(resultado['codigo_em_disco_antes'][caminho], resultado['codigo_em_disco_depois'][caminho])
        self.assertEqual(len(resultado['entrada_sha256']), 64)
        ambiente = resultado['ambiente_execucao']
        self.assertTrue(ambiente['sqlite_versao'])
        self.assertTrue(ambiente['python_implementacao'])
        self.assertEqual(set(ambiente['pacotes']), {'Django', 'asgiref', 'sqlparse', 'tzdata'})
        self.assertEqual(ambiente['pacotes']['Django']['estado'], 'observado')
        self.assertEqual(ambiente['pacotes']['Django']['versao'], resultado['django'])

    def test_sem_eventos_e_fronteira_local_do_prazo(self):
        dados = copy.deepcopy(self.dados)
        dados['eventos'] = []
        dados['corte'] = '2025-01-10T02:00:00Z'
        dados['snapshot_disponivel_em'] = '2025-01-10T01:00:00Z'
        dados['fuso_local'] = 'America/Sao_Paulo'
        dados['incidencias'][5]['epss'].update(data='2025-01-07', observado_em='2025-01-07T00:00:00Z',
                                                disponivel_em='2025-01-07T01:00:00Z')
        resultado = self.executar(dados)
        ordem = {x['incidencia']: x['regra'] for x in resultado['ordem_fila']}
        self.assertEqual(ordem['I3'], 7)
        self.assertEqual(ordem['I6'], 7)
        self.assertEqual(resultado['qualidade_epss']['coerentes_antigos'], 1)
        self.assertIsNone(resultado['estrategias']['fila_atual']['cobertura'])

    def test_rejeita_dados_posteriores_conflitos_e_identidades_ambiguas(self):
        for alterar in (
            lambda d: d['incidencias'][0].update(cve='CVE-２０２５-0001'),
            lambda d: d.update(cobertura_adicional='informação não processada'),
            lambda d: d.pop('eventos'),
            lambda d: d.update(snapshot_disponivel_em='2025-01-11T00:00:00Z'),
            lambda d: d['incidencias'][5]['epss'].update(disponivel_em='2025-01-11T00:00:00Z'),
            lambda d: d['incidencias'][5]['epss'].update(observado_em='2025-01-01T00:00:00Z'),
            lambda d: d['incidencias'][8].update(cvss=9),
            lambda d: d['incidencias'][10].update(aceite_justificativa=''),
            lambda d: d['incidencias'][1].update(id='I1'),
            lambda d: d['eventos'][0].update(ocorrido_em='2025-01-01T00:00:00Z'),
            lambda d: d.update(cobertura_eventos_ate='2025-01-11T00:00:00Z'),
        ):
            dados = copy.deepcopy(self.dados)
            alterar(dados)
            with self.subTest(dados=dados), self.assertRaises(ValueError):
                validar(dados, 3, 42)
