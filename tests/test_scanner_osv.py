import json
import hashlib
import os
from pathlib import Path
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from inventario.aplicacao.scanner_osv import extrair_osv
from inventario.models import Incidencia, RelatorioScanner
from .base import BancoTeste


class ScannerOSV(BancoTeste):
    def setUp(self):
        super().setUp()
        self.documento = {'results': [{'source': {'path': '/privado/repo/lock', 'type': 'lockfile'},
            'packages': [{'package': {'name': 'pacote', 'version': '1.2', 'ecosystem': 'PyPI'},
                'vulnerabilities': [
                    {'id': 'GHSA-exemplo', 'aliases': ['CVE-2024-12345'], 'details': 'dados ignorados'},
                    {'id': 'CVE-2024-12345', 'aliases': []},
                    {'id': 'GHSA-sem-cve', 'aliases': []}]}]}]}
        self.data = '2026-11-18T10:30:00-03:00'
        self.dados = {'ativo': self.a.pk, 'escopo': 'teste', 'origem': 'auditoria local',
                      'formato': 'osv', 'observado_em': self.data}

    def arquivo(self):
        return SimpleUploadedFile('osv.json', json.dumps(self.documento).encode())

    def test_ghsa_de_id_e_alias_sao_preservados_por_arquivo(self):
        from inventario.aplicacao.scanner import gravar
        from inventario.aplicacao.scanner_osv import VERSAO_PURL_OSV

        vulns = self.documento['results'][0]['packages'][0]['vulnerabilities']
        vulns[:] = [{'id': 'GHSA-2fqr-mr3j-6wp8', 'aliases': []},
                    {'id': 'CVE-2024-12345', 'aliases': ['GHSA-54jq-c3m8-4m76']}]
        bruto = json.dumps(self.documento).encode()
        antes = list(Incidencia.objects.values_list('pk', 'status'))
        previa = self.client.post('/scanner/', self.dados | {'arquivo': self.arquivo()})
        self.assertEqual(previa.context['previa']['total_avisos_ghsa'], 2)
        self.assertContains(previa, 'GHSA-2FQR-MR3J-6WP8')
        token = previa.context['form'].initial['confirmacao']
        self.assertEqual(self.client.post('/scanner/', self.dados | {'arquivo': self.arquivo(), 'confirmacao': token}).status_code, 302)
        relatorio = RelatorioScanner.objects.get()
        self.assertEqual([item['cve'] for item in relatorio.achados], ['CVE-2024-12345'])
        self.assertEqual(relatorio.ignorados, 1)
        arquivo = relatorio.arquivos_origem.get()
        self.assertEqual(arquivo.identificadores.versao, VERSAO_PURL_OSV)
        self.assertEqual({item['id']: item['origens'] for item in arquivo.identificadores.dados['avisos_ghsa']},
                         {'GHSA-2FQR-MR3J-6WP8': ['id'], 'GHSA-54JQ-C3M8-4M76': ['alias']})
        from django.urls import reverse
        url = reverse('scanner_avisos_arquivo', args=[relatorio.pk, arquivo.pk])
        pagina = self.client.get(url)
        self.assertContains(pagina, 'GHSA-2FQR-MR3J-6WP8')
        self.assertContains(pagina, 'GHSA-54JQ-C3M8-4M76')
        self.assertContains(pagina, 'PyPI:pacote')
        self.assertContains(self.client.get(reverse('scanner_arquivos', args=[relatorio.pk])), url)
        self.assertEqual(list(Incidencia.objects.values_list('pk', 'status')), antes)
        arquivo.identificadores.versao = 'sauron.osv-purl/3'
        arquivo.identificadores.dados.pop('avisos_ghsa')
        arquivo.identificadores.save(update_fields=['versao', 'dados'])
        self.assertContains(self.client.get(url), 'Avisos não coletados')
        self.assertFalse(gravar(self.a.pk, 'teste', 'auditoria local', bruto, self.usuario,
                                formato='osv', observado_em=self.data)[1])
        self.assertContains(self.client.get(url), 'GHSA-2FQR-MR3J-6WP8')

    def test_ghsa_nao_une_arquivos_com_mesmo_resumo_de_cve(self):
        from inventario.aplicacao.scanner import gravar
        from django.urls import reverse

        vulns = self.documento['results'][0]['packages'][0]['vulnerabilities']
        vulns[:] = [{'id': 'GHSA-2fqr-mr3j-6wp8', 'aliases': []}]
        primeiro, _ = gravar(self.a.pk, 'teste', 'auditoria local', json.dumps(self.documento).encode(), self.usuario,
                            formato='osv', observado_em=self.data)
        arquivo1 = primeiro.arquivos_origem.get()
        vulns[0]['id'] = 'GHSA-54jq-c3m8-4m76'
        segundo, novo = gravar(self.a.pk, 'teste', 'auditoria local', json.dumps(self.documento).encode(), self.usuario,
                               formato='osv', observado_em=self.data)
        self.assertFalse(novo)
        self.assertEqual(segundo.pk, primeiro.pk)
        arquivo2 = primeiro.arquivos_origem.exclude(pk=arquivo1.pk).get()
        pagina1 = self.client.get(reverse('scanner_avisos_arquivo', args=[primeiro.pk, arquivo1.pk]))
        pagina2 = self.client.get(reverse('scanner_avisos_arquivo', args=[primeiro.pk, arquivo2.pk]))
        self.assertContains(pagina1, 'GHSA-2FQR-MR3J-6WP8')
        self.assertNotContains(pagina1, 'GHSA-54JQ-C3M8-4M76')
        self.assertContains(pagina2, 'GHSA-54JQ-C3M8-4M76')

    def test_pares_osv_apenas_no_mesmo_registro_e_reimportacao(self):
        from inventario.aplicacao.scanner import gravar
        from inventario.aplicacao.scanner_osv import VERSAO_PURL_OSV
        vulns = self.documento['results'][0]['packages'][0]['vulnerabilities']
        vulns[:] = [
            {'id': 'GHSA-2fqr-mr3j-6wp8', 'aliases': ['CVE-2024-12345', 'CVE-2024-12345']},
            {'id': 'CVE-2024-56789', 'aliases': ['GHSA-54jq-c3m8-4m76']},
            {'id': 'GHSA-6v8p-52mx-9cp9', 'aliases': []},
            {'id': 'CVE-2024-11111', 'aliases': []},
        ]
        bruto = json.dumps(self.documento).encode()
        antes = list(Incidencia.objects.values_list('pk', 'status'))
        relatorio, _ = gravar(self.a.pk, 'teste', 'origem', bruto, self.usuario,
                              formato='osv', observado_em=self.data)
        meta = relatorio.arquivos_origem.get().identificadores
        esperado = [
            {'ghsa': 'GHSA-2FQR-MR3J-6WP8', 'cve': 'CVE-2024-12345', 'pacote': 'PyPI:pacote', 'versao': '1.2'},
            {'ghsa': 'GHSA-54JQ-C3M8-4M76', 'cve': 'CVE-2024-56789', 'pacote': 'PyPI:pacote', 'versao': '1.2'},
        ]
        self.assertEqual(meta.dados['pares_ghsa_cve'], esperado)
        self.assertEqual(list(Incidencia.objects.values_list('pk', 'status')), antes)
        meta.versao = 'sauron.osv-purl/4'
        meta.dados.pop('pares_ghsa_cve')
        meta.save(update_fields=['versao', 'dados'])
        from django.urls import reverse
        pagina = self.client.get(reverse('scanner_avisos_arquivo', args=[relatorio.pk, meta.arquivo_id]))
        self.assertContains(pagina, 'GHSA-2FQR-MR3J-6WP8')
        gravar(self.a.pk, 'teste', 'origem', bruto, self.usuario, formato='osv', observado_em=self.data)
        meta.refresh_from_db()
        self.assertEqual(meta.versao, VERSAO_PURL_OSV)
        self.assertEqual(meta.dados['pares_ghsa_cve'], esperado)

    def test_limite_de_pares_e_recusado_sem_gravacao(self):
        from itertools import product
        from inventario.aplicacao.scanner import gravar
        vulns = self.documento['results'][0]['packages'][0]['vulnerabilities']
        ghsas = ['GHSA-2fqr-mr3j-' + ''.join(c) for c in product('234', repeat=4)][:70]
        cves = [f'CVE-2024-{n:04d}' for n in range(1000, 1100)]
        vulns[:] = [{'id': ghsas[0], 'aliases': ghsas[1:] + cves}]
        with self.assertRaises(ValidationError):
            gravar(self.a.pk, 'teste', 'origem', json.dumps(self.documento).encode(), self.usuario,
                   formato='osv', observado_em=self.data)
        self.assertFalse(RelatorioScanner.objects.exists())

    def test_alias_cve_exige_digitos_ascii_e_limite_de_tamanho(self):
        vulns = self.documento['results'][0]['packages'][0]['vulnerabilities']
        vulns.append({'id': 'GHSA-invalido', 'aliases': ['CVE-２０２４-1234', 'CVE-2024-' + '1' * 22]})
        vulns.append({'id': 'GHSA-limite', 'aliases': ['CVE-2024-' + '1' * 21]})
        _, achados, ignorados, _ = extrair_osv(json.dumps(self.documento).encode(), self.data)
        self.assertEqual(ignorados, 2)
        self.assertEqual({x['cve'] for x in achados}, {'CVE-2024-12345', 'CVE-2024-' + '1' * 21})

    def test_previa_confirmacao_revisao_e_deduplicacao(self):
        antes = Incidencia.objects.count()
        resposta = self.client.post('/scanner/', self.dados | {'arquivo': self.arquivo()})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.context['previa']['ignorados'], 1)
        self.assertEqual(resposta.context['previa']['achados'], [{'cve': 'CVE-2024-12345', 'pacote': 'PyPI:pacote', 'versao': '1.2'}])
        self.assertContains(resposta, 'data declarada')
        self.assertFalse(RelatorioScanner.objects.exists())
        token = resposta.context['form'].initial['confirmacao']
        alterada = self.client.post('/scanner/', self.dados | {'arquivo': self.arquivo(), 'confirmacao': token,
                                  'observado_em': '2026-11-17T10:30:00-03:00'})
        self.assertContains(alterada, 'contexto mudou')
        self.assertFalse(RelatorioScanner.objects.exists())
        confirmada = self.client.post('/scanner/', self.dados | {'arquivo': self.arquivo(), 'confirmacao': token})
        self.assertEqual(confirmada.status_code, 302)
        relatorio = RelatorioScanner.objects.get()
        self.assertEqual(relatorio.origem, 'OSV-Scanner: auditoria local')
        self.assertNotIn('/privado/', str(relatorio.achados))
        self.assertEqual(Incidencia.objects.count(), antes)
        revisao = self.client.post(f'/scanner/{relatorio.pk}/achados/0/revisar/',
            {'classificacao': 'INCONCLUSIVO', 'justificativa': 'Analisar versão implantada'})
        self.assertEqual(revisao.status_code, 302)
        self.assertEqual(Incidencia.objects.count(), antes)

    def test_data_e_formatos_invalidos(self):
        conteudo = json.dumps(self.documento).encode()
        for data in ('', '2026-11-18T10:30:00', '2026-99-99T10:30:00Z'):
            with self.subTest(data=data), self.assertRaises(ValidationError):
                extrair_osv(conteudo, data)
        with self.assertRaises(ValidationError):
            extrair_osv(b'{}', self.data)
        self.documento['results'][0]['packages'][0]['vulnerabilities'][0]['aliases'] = 'CVE-2024-12345'
        with self.assertRaises(ValidationError):
            extrair_osv(json.dumps(self.documento).encode(), self.data)

    def test_json_com_campos_duplicados_ou_numero_nao_finito_e_recusado(self):
        for bruto in (b'{"results":[],"results":[]}', b'{"results":[],"extra":Infinity}', b'{"results":[],"extra":-1e400}',
                      b'{"results":[],"extra":{"id":1,"id":2}}'):
            with self.subTest(bruto=bruto), self.assertRaises(ValidationError):
                extrair_osv(bruto, self.data)
            resposta = self.client.post('/scanner/', self.dados | {'arquivo': SimpleUploadedFile('osv.json', bruto)})
            self.assertEqual(resposta.status_code, 200)
            self.assertFalse(RelatorioScanner.objects.exists())

    def test_alerta_data_futura_e_limites(self):
        from datetime import timedelta
        from django.utils import timezone
        dados = self.dados | {'observado_em': (timezone.now() + timedelta(days=1)).isoformat()}
        resposta = self.client.post('/scanner/', dados | {'arquivo': self.arquivo()})
        self.assertContains(resposta, 'data informada está no futuro')
        self.assertFalse(RelatorioScanner.objects.exists())
        self.documento['results'][0]['packages'][0]['vulnerabilities'][0]['aliases'] = ['CVE-2024-12345'] * 1001
        with self.assertRaises(ValidationError):
            extrair_osv(json.dumps(self.documento).encode(), self.data)

    def test_usuario_sem_permissao_de_escrita_nao_importa(self):
        from django.contrib.auth import get_user_model
        from django.contrib.auth.models import Permission
        from inventario.aplicacao.documentos import LEITURA
        leitor = get_user_model().objects.create_user('leitor-osv', password='senha-teste-123')
        nomes = [permissao.split('.')[1] for permissao in LEITURA]
        leitor.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=nomes))
        self.autenticar(leitor)
        self.assertEqual(self.client.post('/scanner/', self.dados | {'arquivo': self.arquivo()}).status_code, 403)
        self.assertFalse(RelatorioScanner.objects.exists())

    def test_pares_de_ecossistema_e_pacote_nao_colidem(self):
        pacotes = self.documento['results'][0]['packages']
        original = pacotes[0]
        vulnerabilidade = {'id': 'CVE-2024-12345', 'aliases': []}
        original['package'] = {'name': 'b:c', 'version': '1.2', 'ecosystem': 'a'}
        original['vulnerabilities'] = [vulnerabilidade]
        pacotes.append({'package': {'name': 'c', 'version': '1.2', 'ecosystem': 'a:b'},
                        'vulnerabilities': [vulnerabilidade]})
        _, achados, ignorados, _ = extrair_osv(json.dumps(self.documento).encode(), self.data)
        self.assertEqual(ignorados, 0)
        self.assertEqual({item['pacote'] for item in achados}, {'a:b%3Ac', 'a%3Ab:c'})


class ScannerOSVFixturePublica(BancoTeste):
    def test_previa_confirmacao_e_reimportacao_da_fixture_publica(self):
        from inventario.aplicacao.identidade_scanner import consultar
        from inventario.aplicacao.scanner import gravar
        caminho = os.environ.get('SAURON_OSV_FIXTURE') or Path(__file__).parent / 'fixtures' / 'osv_scanner_publico_39c075a.json'
        bruto = Path(caminho).read_bytes()
        sha = hashlib.sha256(bruto).hexdigest()
        self.assertEqual(sha, '9c10ec5f7e7b73ee23015c43764a805c73bb232893626f22977bc95bc888b0e9')
        dados = {'ativo': self.a.pk, 'escopo': 'laboratório', 'origem': 'fixture pública',
                 'formato': 'osv', 'observado_em': '2026-01-01T12:00:00Z'}
        def arquivo():
            return SimpleUploadedFile('osv.json', bruto, content_type='application/json')
        previa = self.client.post('/scanner/', dados | {'arquivo': arquivo()})
        self.assertEqual(len(previa.context['previa']['achados']), 2)
        self.assertFalse(RelatorioScanner.objects.exists())
        token = previa.context['form'].initial['confirmacao']
        self.assertEqual(self.client.post('/scanner/', dados | {'arquivo': arquivo(), 'confirmacao': token}).status_code, 302)
        relatorio = RelatorioScanner.objects.get()
        self.assertEqual({a['cve'] for a in relatorio.achados}, {'CVE-2021-3121', 'CVE-2022-24713'})
        self.assertEqual(consultar(self.usuario, relatorio, 0, sha)['estado'], 'indisponivel')
        mesmo, novo = gravar(self.a.pk, dados['escopo'], dados['origem'], bruto, self.usuario,
                              formato='osv', observado_em=dados['observado_em'])
        self.assertFalse(novo)
        self.assertEqual(mesmo.pk, relatorio.pk)
        self.assertEqual(relatorio.arquivos_origem.count(), 1)
