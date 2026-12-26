from pathlib import Path
import os
import runpy
from unittest.mock import patch

from django.contrib.auth import get_user_model
from .base import BancoTeste


class SegurancaCargaCompose(BancoTeste):
    def test_porta_de_carga_e_validada_e_restrita_ao_loopback(self):
        caminho = Path(__file__).resolve().parents[1] / 'scripts' / 'carga_compose' / 'cliente_100.py'
        endereco = runpy.run_path(str(caminho))['endereco_local']
        self.assertEqual(endereco(2230), 'http://127.0.0.1:2230')
        self.assertEqual(endereco(65535), 'http://127.0.0.1:65535')
        for invalida in (0, -1, 65536, True, '2230', None):
            with self.subTest(porta=invalida), self.assertRaises(ValueError):
                endereco(invalida)

    def test_verificacao_de_sessao_exige_api_autorizada_e_json_de_inventario(self):
        caminho = Path(__file__).resolve().parents[1] / 'scripts' / 'carga_compose' / 'cliente_100.py'
        validar = runpy.run_path(str(caminho))['resposta_inventario_valida']
        resposta = self.client.get('/api/v1/ativos/')
        self.assertTrue(validar(resposta.status_code, resposta.content))
        sessao = self.client.session
        sessao.pop('otp_device_id', None)
        sessao.save()
        resposta = self.client.get('/api/v1/ativos/')
        self.assertEqual(resposta.status_code, 403)
        self.assertFalse(validar(resposta.status_code, resposta.content))
        self.client.logout()
        resposta = self.client.get('/api/v1/ativos/')
        self.assertEqual(resposta.status_code, 401)
        self.assertFalse(validar(resposta.status_code, resposta.content))
        for corpo in ('<html>login</html>', '{}', '{"total": true, "resultados": []}'):
            self.assertFalse(validar(200, corpo))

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

    def test_selecao_de_carga_e_deterministica_e_recusa_grupo_incompleto(self):
        caminho = Path(__file__).resolve().parents[1] / 'scripts' / 'carga_compose' / 'cliente_100.py'
        selecionar = runpy.run_path(str(caminho))['selecionar_usuarios']
        dados = {'users': [{'username': f'bench-{n:03}'} for n in reversed(range(100))]}
        selecionados = selecionar(dados, 10, 5)
        self.assertEqual([u['username'] for u in selecionados], [f'bench-{n:03}' for n in range(10)])
        for total, concorrencia in ((10, 20), (10, 3), (20, 100), (0, 1)):
            with self.subTest(total=total, concorrencia=concorrencia), self.assertRaises(ValueError):
                selecionar(dados, total, concorrencia)
        dados['users'][1]['username'] = dados['users'][0]['username']
        with self.assertRaises(ValueError):
            selecionar(dados, 10, 5)

    def test_percentil_de_cargas_menores_usa_numero_real_de_amostras(self):
        caminho = Path(__file__).resolve().parents[1] / 'scripts' / 'carga_compose' / 'cliente_100.py'
        percentil = runpy.run_path(str(caminho))['percentil95']
        self.assertEqual(percentil(list(range(10))), 9)
        self.assertEqual(percentil(list(range(20))), 18)
        with self.assertRaises(ValueError):
            percentil([])

    def test_janelas_totp_sao_agregadas_por_resultado_sem_codigos(self):
        caminho = Path(__file__).resolve().parents[1] / 'scripts' / 'carga_compose' / 'cliente_100.py'
        resumir = runpy.run_path(str(caminho))['resumir_janelas_mfa']
        saidas = [('sucesso_admin', 1, {}, [], {'resposta_302': True, 'passos': 1}),
                  ('mfa HTTP 200', 1, {}, [], {'resposta_302': False, 'passos': 2}),
                  ('mfa HTTP 200', 1, {}, [], {'resposta_302': False, 'passos': None}),
                  ('senha HTTP 429', 1, {}, [], None)]
        resultado = resumir(saidas)
        self.assertEqual(resultado['resposta_302'], {'0': 0, '1': 1, '2_ou_mais': 0, 'indefinido': 0})
        self.assertEqual(resultado['outra_resposta'], {'0': 0, '1': 0, '2_ou_mais': 1, 'indefinido': 1})
        self.assertNotIn('sucesso_admin', str(resultado))
