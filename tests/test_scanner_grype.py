import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch
from unittest import skipUnless

from django.core.exceptions import PermissionDenied, ValidationError
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.urls import reverse

from inventario.aplicacao.identidade_scanner import consultar
from inventario.aplicacao.scanner import extrair_relatorio, gravar
from inventario.models import IdentificadoresArquivoScanner, RelatorioScanner, Software
from .base import BancoTeste, BancoTesteComBackup


class GrypeScannerTeste(BancoTeste):
    data = '2026-11-01T12:00:00Z'

    def setUp(self):
        super().setUp()
        self.item = {'vulnerability': {'id': 'CVE-2021-44228'},
                     'artifact': {'name': 'lib', 'version': '1', 'purl': 'pkg:pypi/lib@1'}}
        self.doc = {'matches': [self.item]}

    def bruto(self):
        return json.dumps(self.doc).encode()

    def gravar(self):
        return gravar(self.a.pk, 'escopo', 'laboratório', self.bruto(), self.usuario,
                      formato='grype', observado_em=self.data)

    def test_importa_identidade_explicita_sem_alterar_incidencia(self):
        self.i.software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe', purl='pkg:pypi/lib@1')
        self.i.save()
        antes = self.i.status
        relatorio, novo = self.gravar()
        self.assertTrue(novo)
        self.assertEqual(relatorio.formato, 'grype')
        self.assertEqual(relatorio.origem, 'Grype: laboratório')
        resultado = consultar(self.usuario, relatorio, 0, hashlib.sha256(self.bruto()).hexdigest(), self.i)
        self.assertEqual(resultado['estado'], 'igual')
        self.assertContains(self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0])), 'PURL declarada coincide exatamente')
        self.i.refresh_from_db()
        self.assertEqual(self.i.status, antes)
        self.assertFalse(self.gravar()[1])
        self.assertEqual(IdentificadoresArquivoScanner.objects.count(), 1)

    def test_purls_divergentes_ou_ausentes_nao_produzem_identidade_inequivoca(self):
        for outro in ({'name': 'lib', 'version': '1'},
                      {'name': 'lib', 'version': '1', 'purl': 'pkg:generic/lib@1'},
                      {'name': 'lib', 'version': '1', 'purl': 'pkg:pypi/lib@2'}):
            with self.subTest(outro=outro):
                self.doc['matches'] = [self.item, {'vulnerability': {'id': 'CVE-2021-44228'}, 'artifact': outro}]
                relatorio, _ = self.gravar()
                resultado = consultar(self.usuario, relatorio, 0, hashlib.sha256(self.bruto()).hexdigest(), self.i)
                self.assertEqual(resultado['estado'], 'ambiguo')

    def test_arquivos_equivalentes_mantem_purls_separadas(self):
        self.i.software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe', purl='pkg:pypi/lib@1')
        self.i.save()
        primeiro = hashlib.sha256(self.bruto()).hexdigest()
        relatorio, _ = self.gravar()
        self.item['artifact']['purl'] = 'pkg:generic/lib@1'
        segundo = hashlib.sha256(self.bruto()).hexdigest()
        mesmo, novo = self.gravar()
        self.assertFalse(novo)
        self.assertEqual(mesmo.pk, relatorio.pk)
        self.assertNotEqual(primeiro, segundo)
        self.assertEqual(consultar(self.usuario, relatorio, 0, primeiro, self.i)['estado'], 'igual')
        self.assertEqual(consultar(self.usuario, relatorio, 0, segundo, self.i)['estado'], 'diferente')

    def test_relatorios_grype_nao_sao_comparados_como_trivy(self):
        from inventario.aplicacao.comparacao_scanner import comparar_relatorios
        anterior, _ = self.gravar()
        atual, _ = gravar(self.a.pk, 'escopo', 'laboratório', self.bruto(), self.usuario,
                          formato='grype', observado_em='2026-11-02T12:00:00Z')
        with self.assertRaisesMessage(ValidationError, 'comparação exige relatórios Trivy'):
            comparar_relatorios(anterior, atual)

    def test_previa_recusa_arquivo_alterado_entre_previa_e_confirmacao(self):
        dados = {'ativo': self.a.pk, 'escopo': 'escopo', 'origem': 'lab', 'formato': 'grype', 'observado_em': self.data}
        pagina = self.client.post('/scanner/', dados | {'arquivo': SimpleUploadedFile('grype.json', self.bruto())})
        token = pagina.context['form'].initial['confirmacao']
        self.item['artifact']['purl'] = 'pkg:generic/lib@1'
        resposta = self.client.post('/scanner/', dados | {'arquivo': SimpleUploadedFile('grype.json', self.bruto()), 'confirmacao': token})
        self.assertContains(resposta, 'O relatório ou seu contexto mudou')
        self.assertFalse(RelatorioScanner.objects.exists())

    def test_nao_inventa_alias_cve_e_recusa_formatos_invalidos(self):
        self.doc['matches'].append({'vulnerability': {'id': 'GHSA-id'}, 'artifact': {'name': 'outro', 'version': '1'},
                                    'relatedVulnerabilities': [{'id': 'CVE-2024-12345'}]})
        resultado = extrair_relatorio(self.bruto(), 'grype', self.data)
        self.assertEqual((len(resultado.achados), resultado.ignorados), (1, 1))
        for bruto, data in [(b'{"matches":[],"matches":[]}', self.data),
                            (b'{"matches":[],"x":1e400}', self.data),
                            (b'{"artifacts":[],"vulnerabilities":[]}', self.data),
                            (b'{"matches":[{}]}', self.data), (self.bruto(), '')]:
            with self.subTest(bruto=bruto, data=data), self.assertRaises(ValidationError):
                extrair_relatorio(bruto, 'grype', data)
        with self.assertRaises(ValidationError):
            extrair_relatorio(json.dumps({'matches': [self.item] * 5001}).encode(), 'grype', self.data)

    def test_previa_web_exige_reenvio_e_permissoes(self):
        dados = {'ativo': self.a.pk, 'escopo': 'escopo', 'origem': 'lab', 'formato': 'grype', 'observado_em': self.data}
        def arquivo():
            return SimpleUploadedFile('grype.json', self.bruto())
        pagina = self.client.post('/scanner/', dados | {'arquivo': arquivo()})
        self.assertEqual(pagina.status_code, 200)
        token = pagina.context['form'].initial['confirmacao']
        self.assertFalse(RelatorioScanner.objects.exists())
        self.assertEqual(self.client.post('/scanner/', dados | {'arquivo': arquivo(), 'confirmacao': token}).status_code, 302)
        usuario = get_user_model().objects.create_user('sem-grype')
        with self.assertRaises(PermissionDenied):
            gravar(self.a.pk, 'escopo', 'lab', self.bruto(), usuario, formato='grype', observado_em=self.data)

    def test_auditoria_falha_reverte_relatorio_e_identificadores(self):
        with patch('inventario.aplicacao.scanner.registrar_evento', side_effect=RuntimeError('falha')):
            with self.assertRaises(RuntimeError):
                self.gravar()
        self.assertFalse(RelatorioScanner.objects.exists())
        self.assertFalse(IdentificadoresArquivoScanner.objects.exists())

    def test_falha_do_perfil_aparece_no_diagnostico_sem_conteudo(self):
        from inventario.infraestrutura.falhas_importacao import ler
        dados = {'ativo': self.a.pk, 'escopo': 'escopo', 'origem': 'lab', 'formato': 'grype', 'observado_em': self.data}
        self.client.post('/scanner/', dados | {'arquivo': SimpleUploadedFile('grype.json', b'{"matches":"segredo"}')})
        diagnostico = ler('scanner')
        self.assertEqual(diagnostico['formato'], 'grype')
        self.assertEqual(diagnostico['etapa'], 'previa')
        self.assertNotIn('segredo', str(diagnostico))


class GrypeFixtureOficialTeste(BancoTeste):
    def test_fixture_oficial_e_importada_sem_inferir_cobertura(self):
        caminho = os.environ.get('SAURON_GRYPE_FIXTURE') or Path(__file__).parent / 'fixtures' / 'grype_publico_6b0f2cd.json'
        bruto = Path(caminho).read_bytes()
        self.assertEqual(hashlib.sha256(bruto).hexdigest(), 'd58dcfae420582f83169fd930021692f9dc1553b74dff99a82028334f0eb5b24')
        relatorio, _ = gravar(self.a.pk, 'laboratório', 'fixture oficial', bruto, self.usuario,
                              formato='grype', observado_em='2026-11-01T12:00:00Z')
        self.assertEqual({a['cve'] for a in relatorio.achados}, {'CVE-1999-0001', 'CVE-1999-0002'})
        indices = {a['cve']: i for i, a in enumerate(relatorio.achados)}
        sha = hashlib.sha256(bruto).hexdigest()
        self.assertEqual(consultar(self.usuario, relatorio, indices['CVE-1999-0001'], sha)['estado'], 'indisponivel')
        resultado = consultar(self.usuario, relatorio, indices['CVE-1999-0002'], sha)
        self.assertEqual(resultado['estado'], 'sem_cadastro')
        self.assertEqual(resultado['purls'], ['pkg:deb/package-2@2.2.2'])


@skipUnless(connection.vendor == 'postgresql', 'Exige PostgreSQL descartável para concorrência real.')
class GrypeConcorrenciaTeste(BancoTesteComBackup):
    def test_duas_importacoes_do_mesmo_arquivo_produzem_um_registro(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import close_old_connections, connections
        bruto = json.dumps({'matches': [{'vulnerability': {'id': 'CVE-2021-44228'},
            'artifact': {'name': 'lib', 'version': '1', 'purl': 'pkg:pypi/lib@1'}}]}).encode()
        barreira = Barrier(2)

        def tentativa(_):
            close_old_connections()
            try:
                usuario = get_user_model().objects.get(pk=self.usuario.pk)
                barreira.wait(timeout=10)
                relatorio, novo = gravar(self.a.pk, 'escopo', 'origem', bruto, usuario,
                                          formato='grype', observado_em='2026-11-01T12:00:00Z')
                return relatorio.pk, novo
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(tentativa, range(2)))
        self.assertEqual(resultados[0][0], resultados[1][0])
        self.assertEqual(sorted(novo for _, novo in resultados), [False, True])
        self.assertEqual(IdentificadoresArquivoScanner.objects.count(), 1)
