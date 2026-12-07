import hashlib
import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse

from inventario.aplicacao.scanner import gravar
from inventario.models import ArquivoRelatorioScanner, RelatorioScanner
from .base import BancoTeste


class ProcedenciaArquivoScannerTeste(BancoTeste):
    def setUp(self):
        super().setUp()
        self.dados = {'SchemaVersion': 2, 'CreatedAt': '2026-11-01T12:00:00Z', 'Results': [
            {'Target': 'imagem-lab', 'Class': 'os-pkgs', 'Type': 'alpine', 'Vulnerabilities': [
                {'VulnerabilityID': 'CVE-2024-12345', 'PkgName': 'lib', 'InstalledVersion': '1'}]}]}
        self.primeiro = json.dumps(self.dados, separators=(',', ':')).encode()
        self.segundo = json.dumps(self.dados, indent=2).encode()

    def importar(self, conteudo):
        return gravar(self.a.pk, 'escopo', 'origem', conteudo, self.usuario)

    def test_mesmo_resultado_bytes_distintos_e_reimportacao_identica(self):
        relatorio, novo = self.importar(self.primeiro)
        self.assertTrue(novo)
        _, novo = self.importar(self.primeiro)
        self.assertFalse(novo)
        mesmo, novo = self.importar(self.segundo)
        self.assertFalse(novo)
        self.assertEqual(mesmo.pk, relatorio.pk)
        self.assertEqual(RelatorioScanner.objects.count(), 1)
        self.assertEqual(set(relatorio.arquivos_origem.values_list('sha256_arquivo', flat=True)),
            {hashlib.sha256(self.primeiro).hexdigest(), hashlib.sha256(self.segundo).hexdigest()})
        pagina = self.client.get(reverse('scanner_detalhe', args=[relatorio.pk]))
        self.assertEqual(pagina['Cache-Control'], 'no-store')
        self.assertContains(pagina, hashlib.sha256(self.primeiro).hexdigest())
        self.assertContains(pagina, 'não comprova origem ou autenticidade')

    def test_antigo_sem_hash_nao_e_preenchido_automaticamente(self):
        relatorio, _ = self.importar(self.primeiro)
        ArquivoRelatorioScanner.objects.all().delete()
        pagina = self.client.get(reverse('scanner_detalhe', args=[relatorio.pk]))
        self.assertContains(pagina, 'Hash do arquivo não registrado')
        self.importar(self.segundo)
        self.assertEqual(list(relatorio.arquivos_origem.values_list('sha256_arquivo', flat=True)),
            [hashlib.sha256(self.segundo).hexdigest()])

    def test_conflito_e_falha_auditoria_desfazem_nova_procedencia(self):
        relatorio, _ = self.importar(self.primeiro)
        alterado = self.dados | {'Results': [self.dados['Results'][0] | {'Target': 'outro-alvo'}]}
        with self.assertRaises(ValidationError):
            self.importar(json.dumps(alterado).encode())
        with patch('inventario.aplicacao.scanner.registrar_evento', side_effect=RuntimeError('falha')):
            with self.assertRaises(RuntimeError):
                self.importar(self.segundo)
        self.assertEqual(relatorio.arquivos_origem.count(), 1)

    def test_detalhe_restrito_e_mostra_limite(self):
        relatorio, _ = self.importar(self.primeiro)
        ArquivoRelatorioScanner.objects.bulk_create([ArquivoRelatorioScanner(relatorio=relatorio,
            sha256_arquivo=f'{i:064x}', recebido_por=self.usuario) for i in range(21)])
        pagina = self.client.get(reverse('scanner_detalhe', args=[relatorio.pk]))
        self.assertContains(pagina, 'esta lista mostra os 20 mais recentes')
        self.assertEqual(len(pagina.context['arquivos']), 20)
        leitor = get_user_model().objects.create_user('sem-scanner')
        self.autenticar(leitor)
        self.assertEqual(self.client.get(reverse('scanner_detalhe', args=[relatorio.pk])).status_code, 403)

    def test_procedencia_tambem_registra_bytes_do_osv(self):
        conteudo = json.dumps({'results': []}).encode()
        relatorio, novo = gravar(self.a.pk, 'dependências', 'origem', conteudo, self.usuario,
                               formato='osv', observado_em='2026-11-01T12:00:00Z')
        self.assertTrue(novo)
        self.assertEqual(relatorio.arquivos_origem.get().sha256_arquivo, hashlib.sha256(conteudo).hexdigest())

    def test_consulta_completa_paginada_e_restrita(self):
        relatorio, _ = self.importar(self.primeiro)
        ArquivoRelatorioScanner.objects.bulk_create([ArquivoRelatorioScanner(relatorio=relatorio,
            sha256_arquivo=f'{i:064x}', recebido_por=self.usuario) for i in range(26)])
        url = reverse('scanner_arquivos', args=[relatorio.pk])
        self.assertContains(self.client.get(reverse('scanner_detalhe', args=[relatorio.pk])), url)
        primeira = self.client.get(url)
        segunda = self.client.get(url, {'page': 2})
        self.assertEqual(primeira['Cache-Control'], 'no-store')
        self.assertEqual(primeira.context['pagina'].paginator.count, 27)
        self.assertEqual(len(primeira.context['pagina']), 25)
        self.assertEqual(len(segunda.context['pagina']), 2)
        self.assertContains(segunda, hashlib.sha256(self.primeiro).hexdigest())
        self.assertContains(segunda, 'não comprova origem ou autenticidade')
        self.assertEqual(relatorio.arquivos_origem.count(), 27)
        self.assertEqual(self.client.post(url).status_code, 405)
        self.assertEqual(self.client.get(reverse('scanner_arquivos', args=[999999])).status_code, 404)
        self.autenticar(get_user_model().objects.create_user('sem-acesso-procedencia'))
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_consulta_vazia_e_isolada_por_relatorio(self):
        relatorio, _ = self.importar(self.primeiro)
        outro, _ = gravar(self.a.pk, 'outro escopo', 'origem', self.segundo, self.usuario)
        hash_outro = hashlib.sha256(self.segundo).hexdigest()
        pagina = self.client.get(reverse('scanner_arquivos', args=[relatorio.pk]))
        self.assertNotContains(pagina, hash_outro)
        outro.arquivos_origem.all().delete()
        pagina = self.client.get(reverse('scanner_arquivos', args=[outro.pk]))
        self.assertContains(pagina, 'Nenhum hash de arquivo registrado')
