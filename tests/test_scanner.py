import hashlib
import json
from pathlib import Path
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from unittest.mock import patch
from inventario.aplicacao.scanner import extrair
from inventario.models import Incidencia, RelatorioScanner, RevisaoAchadoScanner
from .base import BancoTeste


class ScannerTeste(BancoTeste):
    def setUp(self):
        super().setUp()
        self.doc = {"SchemaVersion": 2, "CreatedAt": "2026-11-13T12:00:00Z", "Results": [{"Vulnerabilities": [
            {"VulnerabilityID": "CVE-2026-12345", "PkgName": "libteste", "InstalledVersion": "1.0", "Description": "não arquivar"},
            {"VulnerabilityID": "GHSA-exemplo", "PkgName": "libteste", "InstalledVersion": "1.0"}]}]}

    def upload(self):
        return SimpleUploadedFile("trivy.json", json.dumps(self.doc).encode())

    def test_ghsa_trivy_preserva_alvo_por_arquivo_sem_inferir_cve(self):
        from django.urls import reverse
        from inventario.aplicacao.scanner import gravar

        aviso = {'VulnerabilityID': 'GHSA-2fqr-mr3j-6wp8', 'PkgName': 'lib', 'InstalledVersion': '1'}
        self.doc['Results'].extend([{'Target': 'alvo-a', 'Vulnerabilities': [aviso]},
                                    {'Target': 'alvo-b', 'Vulnerabilities': [aviso]}])
        bruto = json.dumps(self.doc).encode()
        dados = {'ativo': self.a.pk, 'escopo': 'imagem', 'origem': 'Trivy local'}
        antes = list(Incidencia.objects.values_list('pk', 'status'))
        previa = self.client.post('/scanner/', dados | {'arquivo': self.upload()})
        self.assertEqual(previa.context['previa']['total_avisos_ghsa'], 2)
        self.assertContains(previa, 'GHSA-2FQR-MR3J-6WP8')
        token = previa.context['form'].initial['confirmacao']
        self.assertEqual(self.client.post('/scanner/', dados | {'arquivo': self.upload(), 'confirmacao': token}).status_code, 302)
        relatorio = RelatorioScanner.objects.get()
        self.assertEqual(len(relatorio.achados), 1)
        arquivo = relatorio.arquivos_origem.get()
        avisos = arquivo.identificadores.dados['avisos_ghsa']
        self.assertEqual(len(avisos), 2)
        self.assertEqual({a['alvo_sha256'] for a in avisos},
                         {hashlib.sha256(b'alvo-a').hexdigest(), hashlib.sha256(b'alvo-b').hexdigest()})
        url = reverse('scanner_avisos_arquivo', args=[relatorio.pk, arquivo.pk])
        self.assertContains(self.client.get(url), 'GHSA-2FQR-MR3J-6WP8')
        self.assertNotContains(self.client.get(url), 'alvo-a')
        self.assertEqual(list(Incidencia.objects.values_list('pk', 'status')), antes)
        meta = arquivo.identificadores
        meta.dados.pop('avisos_ghsa')
        meta.dados.pop('versao_avisos')
        meta.save(update_fields=['dados'])
        self.assertContains(self.client.get(url), 'Avisos não coletados')
        self.assertFalse(gravar(self.a.pk, 'imagem', 'Trivy local', bruto, self.usuario)[1])
        self.assertContains(self.client.get(url), 'GHSA-2FQR-MR3J-6WP8')

    def test_cve_exige_digitos_ascii_e_limite_de_tamanho(self):
        itens = self.doc['Results'][0]['Vulnerabilities']
        for cve in ('CVE-２０２６-1234', 'CVE-2026-١٢٣٤', 'CVE-2026-' + '1' * 22,
                    'CVE-2026-' + '1' * 21):
            itens.append({'VulnerabilityID': cve, 'PkgName': 'lib', 'InstalledVersion': '1'})
        _, achados, ignorados, _ = extrair(json.dumps(self.doc).encode())
        self.assertEqual(ignorados, 4)
        self.assertEqual({x['cve'] for x in achados}, {'CVE-2026-12345', 'CVE-2026-' + '1' * 21})

    def test_pares_vendorids_sao_separados_por_alvo_e_revisaveis(self):
        from django.urls import reverse
        from inventario.aplicacao.scanner import gravar
        from inventario.models import AliasScanner, RevisaoAliasScanner
        aviso = {'VulnerabilityID': 'CVE-2024-12345', 'PkgName': 'lib', 'InstalledVersion': '1',
                 'VendorIDs': ['GHSA-2fqr-mr3j-6wp8', 'GHSA-2fqr-mr3j-6wp8']}
        sem_inferencia = {'VulnerabilityID': 'OUTRO-123', 'PkgName': 'lib', 'InstalledVersion': '1',
                          'VendorIDs': ['GHSA-54jq-c3m8-4m76', 'CVE-2024-56789']}
        inverso = {'VulnerabilityID': 'GHSA-54jq-c3m8-4m76', 'PkgName': 'lib', 'InstalledVersion': '1',
                   'VendorIDs': ['CVE-2024-67890']}
        self.doc['Results'] = [{'Target': 'alvo-a', 'Vulnerabilities': [aviso, sem_inferencia, inverso]},
                               {'Target': 'alvo-b', 'Vulnerabilities': [aviso]}]
        antes = list(Incidencia.objects.values_list('pk', 'status'))
        relatorio, _ = gravar(self.a.pk, 'escopo', 'origem', json.dumps(self.doc).encode(), self.usuario)
        pares = AliasScanner.objects.filter(arquivo__relatorio=relatorio)
        self.assertEqual(pares.count(), 3)
        self.assertTrue(pares.filter(ghsa='GHSA-54JQ-C3M8-4M76', cve='CVE-2024-67890').exists())
        self.assertFalse(pares.filter(cve='CVE-2024-56789').exists())
        self.assertEqual(set(pares.values_list('alvo_sha256', flat=True)),
                         {hashlib.sha256(b'alvo-a').hexdigest(), hashlib.sha256(b'alvo-b').hexdigest()})
        alias = pares.first()
        url = reverse('revisao_alias_scanner', args=[alias.pk])
        pagina = self.client.get(url)
        self.assertContains(pagina, alias.alvo_sha256)
        self.assertContains(pagina, 'VendorIDs do mesmo achado')
        form = {'classificacao': 'INCONCLUSIVO', 'justificativa': 'Conferir a fonte',
                'confirmacao': pagina.context['form'].initial['confirmacao']}
        self.assertEqual(self.client.post(url, form).status_code, 302)
        self.assertEqual(RevisaoAliasScanner.objects.get().alias_id, alias.pk)
        self.assertEqual(list(Incidencia.objects.values_list('pk', 'status')), antes)

    def test_vendorids_invalidos_e_reenvio_de_metadados_antigos(self):
        from django.core.exceptions import ValidationError
        from inventario.aplicacao.aliases_scanner import indexar_arquivo
        from inventario.aplicacao.scanner import gravar
        from inventario.models import AliasScanner
        item = self.doc['Results'][0]['Vulnerabilities'][0]
        item['VendorIDs'] = 'não é lista'
        with self.assertRaises(ValidationError):
            gravar(self.a.pk, 'escopo', 'origem', json.dumps(self.doc).encode(), self.usuario)
        self.assertFalse(RelatorioScanner.objects.exists())
        item['VendorIDs'] = ['GHSA-2fqr-mr3j-6wp8']
        bruto = json.dumps(self.doc).encode()
        relatorio, _ = gravar(self.a.pk, 'escopo', 'origem', bruto, self.usuario)
        arquivo = relatorio.arquivos_origem.get()
        AliasScanner.objects.all().delete()
        meta = arquivo.identificadores
        meta.dados.pop('versao_pares')
        meta.dados.pop('pares_ghsa_cve')
        meta.save(update_fields=['dados'])
        with self.assertRaisesMessage(ValidationError, 'Pares Trivy não coletados'):
            indexar_arquivo(arquivo.pk, self.usuario)
        self.assertFalse(gravar(self.a.pk, 'escopo', 'origem', bruto, self.usuario)[1])
        self.assertEqual(AliasScanner.objects.get().alvo_sha256, '')

    def test_importacao_exige_previa_e_nao_cria_incidencias(self):
        dados = {"ativo": self.a.pk, "escopo": "imagem", "origem": "Trivy local"}
        antes = Incidencia.objects.count()
        resposta = self.client.post("/scanner/", dados | {"arquivo": self.upload()})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.context["previa"]["ignorados"], 1)
        self.assertFalse(RelatorioScanner.objects.exists())
        token = resposta.context["form"].initial["confirmacao"]
        resposta = self.client.post("/scanner/", dados | {"arquivo": self.upload(), "confirmacao": token})
        self.assertEqual(resposta.status_code, 302)
        self.assertEqual(Incidencia.objects.count(), antes)
        self.assertNotIn("não arquivar", str(RelatorioScanner.objects.get().achados))
        self.client.post("/scanner/", dados | {"arquivo": self.upload(), "confirmacao": token})
        self.assertEqual(RelatorioScanner.objects.count(), 1)

    def test_ativo_alterado_depois_da_previa_exige_nova_previa(self):
        dados = {'ativo': self.a.pk, 'escopo': 'imagem', 'origem': 'Trivy local'}
        resposta = self.client.post('/scanner/?ativo=' + self.a.pk, dados | {'arquivo': self.upload()})
        token = resposta.context['form'].initial['confirmacao']
        resposta = self.client.post('/scanner/?ativo=' + self.a.pk,
                                   dados | {'ativo': self.b.pk, 'arquivo': self.upload(), 'confirmacao': token})
        self.assertContains(resposta, 'O relatório ou seu contexto mudou; gere outra prévia.')
        self.assertFalse(RelatorioScanner.objects.exists())

    def test_alteracao_apos_previa_e_formato_invalido(self):
        dados = {"ativo": self.a.pk, "escopo": "imagem", "origem": "Trivy local"}
        resposta = self.client.post("/scanner/", dados | {"arquivo": self.upload()})
        token = resposta.context["form"].initial["confirmacao"]
        self.doc["Results"][0]["Vulnerabilities"][0]["InstalledVersion"] = "2.0"
        resposta = self.client.post("/scanner/", dados | {"arquivo": self.upload(), "confirmacao": token})
        self.assertEqual(resposta.status_code, 200)
        self.assertFalse(RelatorioScanner.objects.exists())
        with self.assertRaises(ValidationError):
            extrair(b"{}")

    def test_recusa_json_ambiguo_antes_da_previa_e_gravacao(self):
        exemplos = [
            b'{"SchemaVersion":2,"CreatedAt":"2026-11-13T12:00:00Z","Results":[],"Results":[]}',
            b'{"SchemaVersion":2,"CreatedAt":"2026-11-13T12:00:00Z","Results":[],"extra":NaN}',
            b'{"SchemaVersion":2,"CreatedAt":"2026-11-13T12:00:00Z","Results":[],"extra":1e400}',
            b'{"SchemaVersion":2,"CreatedAt":"2026-11-13T12:00:00Z","Results":[{"extra":{"x":1,"x":2}}]}',
        ]
        dados = {'ativo': self.a.pk, 'escopo': 'imagem', 'origem': 'Teste'}
        for conteudo in exemplos:
            with self.subTest(conteudo=conteudo), self.assertRaises(ValidationError):
                extrair(conteudo)
            resposta = self.client.post('/scanner/', dados | {'arquivo': SimpleUploadedFile('teste.json', conteudo)})
            self.assertEqual(resposta.status_code, 200)
            self.assertFalse(RelatorioScanner.objects.exists())

    def test_revisao_registra_historico_sem_alterar_incidencias(self):
        dados = {"ativo": self.a.pk, "escopo": "imagem", "origem": "Trivy local"}
        resposta = self.client.post("/scanner/", dados | {"arquivo": self.upload()})
        token = resposta.context["form"].initial["confirmacao"]
        self.client.post("/scanner/", dados | {"arquivo": self.upload(), "confirmacao": token})
        relatorio = RelatorioScanner.objects.get()
        url = f"/scanner/{relatorio.pk}/achados/0/revisar/"
        antes = Incidencia.objects.count()
        resposta = self.client.post(url, {"classificacao": "INCONCLUSIVO", "justificativa": "Verificar versão em produção"})
        self.assertEqual(resposta.status_code, 302)
        self.assertEqual(RevisaoAchadoScanner.objects.count(), 1)
        self.assertEqual(Incidencia.objects.count(), antes)
        self.assertEqual(self.client.get(f"/scanner/{relatorio.pk}/achados/99/revisar/").status_code, 404)

    def test_arquivo_de_demonstracao(self):
        exemplo = Path(__file__).resolve().parent.parent / "docs/exemplos/trivy-demo.json"
        _, achados, ignorados, _ = extrair(exemplo.read_bytes())
        self.assertEqual((len(achados), ignorados), (1, 0))

    def test_fixture_oficial_trivy_previa_importacao_e_reimportacao(self):
        from inventario.aplicacao.scanner import gravar

        bruto = (Path(__file__).parent / 'fixtures' / 'trivy_publico_e1fd17a.json').read_bytes()
        self.assertEqual(hashlib.sha256(bruto).hexdigest(), 'df62b2a1173b75dfa593da157e0cd5e2fffa5cf476cf7d422a416120b66019c5')
        dados = {'ativo': self.a.pk, 'escopo': 'imagem fictícia', 'origem': 'fixture oficial Trivy'}
        def arquivo():
            return SimpleUploadedFile('trivy.json', bruto, content_type='application/json')
        antes = Incidencia.objects.count()
        previa = self.client.post('/scanner/', dados | {'arquivo': arquivo()})
        self.assertEqual(previa.status_code, 200)
        self.assertEqual(previa.context['previa']['achados'], [
            {'cve': 'CVE-2019-18224', 'pacote': 'libidn2-0', 'versao': '2.0.5-1'}])
        self.assertEqual(previa.context['previa']['ignorados'], 0)
        self.assertFalse(RelatorioScanner.objects.exists())
        token = previa.context['form'].initial['confirmacao']
        self.assertEqual(self.client.post('/scanner/', dados | {'arquivo': arquivo(), 'confirmacao': token}).status_code, 302)
        relatorio = RelatorioScanner.objects.get()
        mesmo, novo = gravar(self.a.pk, dados['escopo'], dados['origem'], bruto, self.usuario)
        self.assertFalse(novo)
        self.assertEqual(mesmo.pk, relatorio.pk)
        self.assertEqual(relatorio.arquivos_origem.count(), 1)
        self.assertEqual(Incidencia.objects.count(), antes)

    def test_resultado_vazio_ou_ausente_nao_afirma_seguranca(self):
        dados = {'ativo': self.a.pk, 'escopo': 'imagem', 'origem': 'Trivy fictício'}
        for resultados in ([], None):
            with self.subTest(resultados=resultados):
                if resultados is None:
                    self.doc.pop('Results', None)
                else:
                    self.doc['Results'] = resultados
                resposta = self.client.post('/scanner/', dados | {'arquivo': self.upload()})
                self.assertEqual(resposta.context['previa']['achados'], [])
                self.assertContains(resposta, 'não comprova ausência de vulnerabilidades')
                token = resposta.context['form'].initial['confirmacao']
                self.assertEqual(self.client.post('/scanner/', dados | {'arquivo': self.upload(), 'confirmacao': token}).status_code, 302)
        self.assertEqual(RelatorioScanner.objects.count(), 1)

    def test_filtro_usa_revisao_mais_recente_e_indice_original(self):
        self.doc['Results'][0]['Vulnerabilities'].append(
            {'VulnerabilityID': 'CVE-2026-99999', 'PkgName': 'outro', 'InstalledVersion': '2.0'})
        dados = {'ativo': self.a.pk, 'escopo': 'imagem', 'origem': 'Trivy local'}
        previa = self.client.post('/scanner/', dados | {'arquivo': self.upload()})
        token = previa.context['form'].initial['confirmacao']
        self.client.post('/scanner/', dados | {'arquivo': self.upload(), 'confirmacao': token})
        relatorio = RelatorioScanner.objects.get()
        url = f'/scanner/{relatorio.pk}/achados/1/revisar/'
        self.client.post(url, {'classificacao': 'APLICAVEL', 'justificativa': 'Primeira avaliação'})
        self.client.post(url, {'classificacao': 'INCONCLUSIVO', 'justificativa': 'Evidência insuficiente'})
        resposta = self.client.get(f'/scanner/{relatorio.pk}/', {'estado': 'INCONCLUSIVO'})
        self.assertEqual(resposta.context['resumo']['PENDENTE'], 1)
        self.assertEqual(resposta.context['resumo']['INCONCLUSIVO'], 1)
        self.assertEqual(resposta.context['resumo']['APLICAVEL'], 0)
        self.assertEqual(resposta.context['pagina'][0]['indice'], 1)
        self.assertContains(resposta, url)

    def test_perda_de_permissao_apos_trava_impede_gravacao_e_revisao(self):
        from inventario.aplicacao.scanner import gravar, revisar
        from inventario.infraestrutura.auditoria import travar_escrita

        conteudo = json.dumps(self.doc).encode()
        relatorio, _ = gravar(self.a.pk, "imagem", "teste", conteudo, self.usuario)
        def revogar_apos_trava():
            travar_escrita()
            get_user_model().objects.filter(pk=self.usuario.pk).update(is_active=False)

        with patch("inventario.aplicacao.scanner.travar_escrita", side_effect=revogar_apos_trava):
            with self.assertRaises(PermissionDenied):
                gravar(self.b.pk, "imagem", "teste", conteudo, self.usuario)
            with self.assertRaises(PermissionDenied):
                revisar(relatorio.pk, 0, "INCONCLUSIVO", "Revisão fictícia", self.usuario)
        self.assertEqual(RelatorioScanner.objects.count(), 1)
        self.assertFalse(RevisaoAchadoScanner.objects.exists())
