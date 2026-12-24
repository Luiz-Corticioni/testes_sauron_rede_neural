import json
import hashlib
import os
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from inventario.aplicacao.scanner import extrair, extrair_relatorio
from inventario.aplicacao.scanner_osv import extrair_osv
from inventario.dominio.contrato_scanner import ResultadoExtracaoScanner


class ContratoScannerTeste(SimpleTestCase):
    def test_fixture_publica_osv_normaliza_aliases_sem_duplicar_achados(self):
        caminho = os.environ.get('SAURON_OSV_FIXTURE') or Path(__file__).parent / 'fixtures' / 'osv_scanner_publico_39c075a.json'
        bruto = Path(caminho).read_bytes()
        self.assertEqual(hashlib.sha256(bruto).hexdigest(),
                         '9c10ec5f7e7b73ee23015c43764a805c73bb232893626f22977bc95bc888b0e9')
        resultado = extrair_relatorio(bruto, 'osv', '2026-01-01T12:00:00Z')
        self.assertEqual(resultado.ignorados, 0)
        self.assertEqual(resultado.achados, [
            {'cve': 'CVE-2021-3121', 'pacote': 'Go:github.com/gogo/protobuf', 'versao': '1.3.1'},
            {'cve': 'CVE-2022-24713', 'pacote': 'crates.io:regex', 'versao': '1.5.1'},
        ])

    def test_perfis_catalogados_possuem_extrator_funcional(self):
        from inventario.dominio.contrato_scanner import PERFIS_SCANNER
        exemplos = {
            'trivy': {'SchemaVersion': 2, 'CreatedAt': '2026-01-01T12:00:00Z', 'Results': [
                {'Vulnerabilities': [{'VulnerabilityID': 'CVE-2024-12345', 'PkgName': 'lib', 'InstalledVersion': '1'}]}]},
            'osv': {'results': [{'packages': [{'package': {'name': 'lib', 'version': '1', 'ecosystem': 'PyPI'},
                'vulnerabilities': [{'id': 'CVE-2024-12345'}]}]}]},
            'grype': {'matches': [{'vulnerability': {'id': 'CVE-2024-12345'},
                                   'artifact': {'name': 'lib', 'version': '1'}}]},
        }
        codigos = [perfil.codigo for perfil in PERFIS_SCANNER]
        self.assertEqual(len(codigos), len(set(codigos)))
        self.assertEqual(set(codigos), set(exemplos))
        for codigo, exemplo in exemplos.items():
            with self.subTest(formato=codigo):
                resultado = extrair_relatorio(json.dumps(exemplo).encode(), codigo, '2026-01-01T12:00:00Z')
                self.assertEqual(resultado.achados[0]['cve'], 'CVE-2024-12345')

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
