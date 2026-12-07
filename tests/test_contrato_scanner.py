import json

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from inventario.aplicacao.scanner import extrair, extrair_relatorio
from inventario.aplicacao.scanner_osv import extrair_osv
from inventario.dominio.contrato_scanner import ResultadoExtracaoScanner


class ContratoScannerTeste(SimpleTestCase):
    def test_trivy_preserva_tupla_e_assinatura(self):
        conteudo = json.dumps({'SchemaVersion': 2, 'CreatedAt': '2026-01-01T12:00:00Z', 'Results': [
            {'Vulnerabilities': [{'VulnerabilityID': 'CVE-2024-12345', 'PkgName': 'lib', 'InstalledVersion': '1'}]}]}).encode()
        original = extrair(conteudo)
        resultado = extrair_relatorio(conteudo, 'trivy')
        self.assertIsInstance(resultado, ResultadoExtracaoScanner)
        self.assertEqual(tuple(resultado), original)
        data, achados, ignorados, assinatura = resultado
        self.assertEqual((data, achados, ignorados, assinatura), original)
        self.assertEqual(resultado.achados[0]['cve'], 'CVE-2024-12345')

    def test_osv_preserva_conteudo_datas_e_rejeicao(self):
        conteudo = json.dumps({'results': [{'packages': [{'package': {'name': 'lib', 'version': '1', 'ecosystem': 'PyPI'},
            'vulnerabilities': [{'id': 'GHSA-exemplo', 'aliases': ['CVE-2024-12345']}]}]}]}).encode()
        data = '2026-01-01T12:00:00Z'
        resultado = extrair_relatorio(conteudo, 'osv', data)
        self.assertEqual(tuple(resultado), extrair_osv(conteudo, data))
        self.assertEqual(resultado.achados[0]['pacote'], 'PyPI:lib')
        for formato, arquivo, observado in [('desconhecido', conteudo, data), ('osv', b'{}', data), ('trivy', b'{}', '')]:
            with self.subTest(formato=formato), self.assertRaises(ValidationError):
                extrair_relatorio(arquivo, formato, observado)
