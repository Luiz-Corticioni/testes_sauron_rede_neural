from pathlib import Path
import os
import runpy
from unittest.mock import patch

from django.contrib.auth import get_user_model
from .base import BancoTeste


class SegurancaCargaCompose(BancoTeste):
    def test_fixture_recusa_execucao_sem_habilitacao_e_banco_com_dados(self):
        caminho = Path(__file__).resolve().parents[1] / "scripts" / "carga_compose" / "preparar.py"
        antes = get_user_model().objects.count()
        with patch.dict(os.environ, {"SAURON_CARGA_DESCARTAVEL": "0"}):
            with self.assertRaisesRegex(RuntimeError, "exige"):
                runpy.run_path(str(caminho))
        with patch.dict(os.environ, {"SAURON_CARGA_DESCARTAVEL": "1"}):
            with self.assertRaisesRegex(RuntimeError, "não está vazio"):
                runpy.run_path(str(caminho))
        self.assertEqual(get_user_model().objects.count(), antes)

    def test_resumo_de_etapas_preserva_amostras_parciais_sem_dados_de_conta(self):
        caminho = Path(__file__).resolve().parents[1] / 'scripts' / 'carga_compose' / 'cliente_100.py'
        resumir = runpy.run_path(str(caminho))['resumir_etapas']
        saidas = [('sucesso_comum', 4.0, {'senha': 1.0, 'mfa': 3.0}),
                  ('senha HTTP 429', 2.0, {'senha': 2.0}),
                  ('sucesso_admin', 6.0, {'senha': 3.0, 'mfa': 4.0})]
        resultado = resumir(saidas)
        self.assertEqual(resultado['senha'], {'amostras': 3, 'p50_s': 2.0, 'p95_s': 3.0, 'max_s': 3.0})
        self.assertEqual(resultado['mfa'], {'amostras': 2, 'p50_s': 3.5, 'p95_s': 4.0, 'max_s': 4.0})
        self.assertNotIn('sucesso_comum', str(resultado))

    def test_correlacao_descarta_duplicatas_e_inconsistencias_sem_expor_ids(self):
        caminho = Path(__file__).resolve().parents[1] / 'scripts' / 'carga_compose' / 'cliente_100.py'
        correlacionar = runpy.run_path(str(caminho))['resumir_correlacao']
        requisicoes = [
            ('a' * 16, 'GET', '/guia/', 200, 3.0),
            ('b' * 16, 'POST', '/mfa/', 302, 5.0),
            ('c' * 16, 'GET', '/guia/', 200, 1.0),
            ('d' * 16, 'GET', '/guia/', 200, 1.0),
            ('', 'GET', '/guia/', 200, 1.0),
        ]
        log = ('GET /guia/ 200 1000000 ' + 'a' * 16 + '\n'
               'POST /mfa/ 302 2000000 ' + 'b' * 16 + '\n'
               'GET /guia/ 200 100000 ' + 'c' * 16 + '\n'
               'GET /guia/ 200 200000 ' + 'c' * 16 + '\n'
               'GET /guia/ 200 2000000 ' + 'd' * 16 + '\n'
               'conteúdo inválido e privado\n')
        resultado = correlacionar(requisicoes, log)
        self.assertEqual(resultado['pareadas'], 2)
        self.assertEqual(resultado['sem_id'], 1)
        self.assertEqual(resultado['inconsistentes'], 2)
        self.assertEqual(resultado['linhas_invalidas'], 1)
        self.assertEqual(resultado['grupos']['GET /guia/ 200']['p95_fora_worker_s'], 2.0)
        self.assertEqual(resultado['grupos']['POST /mfa/ 302']['p95_fora_worker_s'], 3.0)
        self.assertNotIn('a' * 16, str(resultado))
        self.assertNotIn('privado', str(resultado))

    def test_correlacao_nao_casa_ids_repetidos_ausentes_ou_rotas_divergentes(self):
        caminho = Path(__file__).resolve().parents[1] / 'scripts' / 'carga_compose' / 'cliente_100.py'
        correlacionar = runpy.run_path(str(caminho))['resumir_correlacao']
        requisicoes = [('a' * 16, 'GET', '/guia/', 200, 2.0), ('a' * 16, 'GET', '/guia/', 200, 2.0),
                       ('b' * 16, 'GET', '/guia/', 200, 2.0), ('c' * 16, 'GET', '/guia/', 200, 2.0)]
        log = ('GET /guia/ 200 1000000 ' + 'a' * 16 + '\n'
               'POST /mfa/ 302 1000000 ' + 'b' * 16 + '\n')
        resultado = correlacionar(requisicoes, log)
        self.assertEqual(resultado['pareadas'], 0)
        self.assertEqual(resultado['inconsistentes'], 3)
        self.assertEqual(resultado['sem_log'], 1)
        self.assertEqual(resultado['grupos'], {})
