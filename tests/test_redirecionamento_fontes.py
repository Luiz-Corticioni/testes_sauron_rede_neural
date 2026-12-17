"""Teste offline do transporte para CISA, NVD e FIRST."""
from email.message import Message
from io import BytesIO
from unittest.mock import patch
from urllib.request import BaseHandler, build_opener
from urllib.response import addinfourl

from django.test import SimpleTestCase
from inventario.infraestrutura.cve_client import IntegracaoCVEError, RedirecionamentoRestrito, _baixar_json


class TransporteSimulado(BaseHandler):
    handler_order = 100

    def __init__(self, destino):
        self.destino = destino
        self.requisicoes = []

    def https_open(self, req):
        self.requisicoes.append(req)
        cabecalhos = Message()
        if len(self.requisicoes) == 1:
            cabecalhos['Location'] = self.destino
            resposta = addinfourl(BytesIO(b''), cabecalhos, req.full_url, 302)
            resposta.msg = 'Found'
            return resposta
        cabecalhos['Content-Length'] = '2'
        resposta = addinfourl(BytesIO(b'{}'), cabecalhos, req.full_url, 200)
        resposta.msg = 'OK'
        return resposta

    def http_open(self, req):
        raise AssertionError('A requisição não deve alcançar HTTP ou a rede.')


class RedirecionamentoFontes(SimpleTestCase):
    origem = 'https://services.nvd.nist.gov/rest/json/cves/2.0'

    def cliente(self, destino):
        transporte = TransporteSimulado(destino)
        return transporte, build_opener(transporte, RedirecionamentoRestrito())

    def test_recusa_outra_origem_sem_enviar_a_chave(self):
        for destino in ('https://api.first.org/data/v1/epss', 'https://atacante.example/coleta',
                        'http://127.0.0.1/segredo', 'https://services.nvd.nist.gov:444/teste',
                        'https://usuario@services.nvd.nist.gov/teste', 'https://@services.nvd.nist.gov/teste'):
            with self.subTest(destino=destino):
                transporte, cliente = self.cliente(destino)
                with patch('inventario.infraestrutura.cve_client.build_opener', return_value=cliente):
                    with self.assertRaises(IntegracaoCVEError):
                        _baixar_json(self.origem, api_key='chave-ficticia')
                self.assertEqual(len(transporte.requisicoes), 1)

    def test_permite_redirecionamento_https_na_mesma_origem(self):
        destino = 'https://services.nvd.nist.gov/rest/json/cves/2.0?resultsPerPage=1'
        transporte, cliente = self.cliente(destino)
        with patch('inventario.infraestrutura.cve_client.build_opener', return_value=cliente):
            self.assertEqual(_baixar_json(self.origem, api_key='chave-ficticia'), {})
        self.assertEqual([r.full_url for r in transporte.requisicoes], [self.origem, destino])
        self.assertEqual(transporte.requisicoes[1].get_header('Apikey'), 'chave-ficticia')

    def test_rejeita_endereco_inicial_antes_de_abrir_transporte(self):
        with patch('inventario.infraestrutura.cve_client.build_opener') as abrir:
            for url in ('https://atacante.example/', 'https://services.nvd.nist.gov:bad/', 'http://api.first.org/'):
                with self.subTest(url=url), self.assertRaises(IntegracaoCVEError):
                    _baixar_json(url, api_key='chave-ficticia')
        abrir.assert_not_called()

    def test_resposta_excessivamente_aninhada_e_erro_de_integracao(self):
        resposta = addinfourl(BytesIO(b'[' * 1200 + b']' * 1200), Message(), self.origem, 200)
        with patch('inventario.infraestrutura.cve_client.build_opener') as criar:
            criar.return_value.open.return_value = resposta
            with self.assertRaises(IntegracaoCVEError):
                _baixar_json(self.origem)
        resposta = addinfourl(BytesIO(b'{}'), Message(), self.origem, 200)
        with patch('inventario.infraestrutura.cve_client.build_opener') as criar, \
                patch('inventario.infraestrutura.cve_client.json.loads', side_effect=RecursionError):
            criar.return_value.open.return_value = resposta
            with self.assertRaises(IntegracaoCVEError):
                _baixar_json(self.origem)

    def test_resposta_ambigua_ou_constante_nao_finita_e_recusada(self):
        for corpo in (b'{"data":{"valor":1,"valor":2}}', b'{"data":NaN}', b'{"data":1e400}'):
            with self.subTest(corpo=corpo):
                resposta = addinfourl(BytesIO(corpo), Message(), self.origem, 200)
                with patch('inventario.infraestrutura.cve_client.build_opener') as criar:
                    criar.return_value.open.return_value = resposta
                    with self.assertRaises(IntegracaoCVEError):
                        _baixar_json(self.origem)
