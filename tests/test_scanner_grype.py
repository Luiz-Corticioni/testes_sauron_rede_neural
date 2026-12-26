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

    def test_ghsa_preservado_por_arquivo_sem_inferir_cve(self):
        from inventario.models import Incidencia

        alerta = {'vulnerability': {'id': 'GHSA-2fqr-mr3j-6wp8'},
                  'artifact': {'name': 'lib', 'version': '1'},
                  'relatedVulnerabilities': [{'id': 'CVE-2024-12345'}]}
        self.doc['matches'].append(alerta)
        dados = {'ativo': self.a.pk, 'escopo': 'escopo', 'origem': 'laboratório', 'formato': 'grype', 'observado_em': self.data}
        def arquivo():
            return SimpleUploadedFile('grype.json', self.bruto())
        antes = list(Incidencia.objects.values_list('pk', 'status'))
        previa = self.client.post('/scanner/', dados | {'arquivo': arquivo()})
        self.assertContains(previa, 'GHSA-2FQR-MR3J-6WP8')
        self.assertEqual(previa.context['previa']['total_avisos_ghsa'], 1)
        token = previa.context['form'].initial['confirmacao']
        self.assertEqual(self.client.post('/scanner/', dados | {'arquivo': arquivo(), 'confirmacao': token}).status_code, 302)
        relatorio = RelatorioScanner.objects.get()
        self.assertEqual(len(relatorio.achados), 1)
        self.assertEqual(relatorio.ignorados, 1)
        primeiro = relatorio.arquivos_origem.get()
        url = reverse('scanner_avisos_arquivo', args=[relatorio.pk, primeiro.pk])
        resposta = self.client.get(url)
        self.assertContains(resposta, 'GHSA-2FQR-MR3J-6WP8')
        self.assertContains(resposta, 'não são convertidos em CVEs ou incidências')
        self.assertEqual(resposta['Cache-Control'], 'no-store')
        self.assertContains(self.client.get(reverse('scanner_arquivos', args=[relatorio.pk])), url)
        self.assertEqual(self.client.post(url).status_code, 405)
        alerta['vulnerability']['id'] = 'GHSA-54jq-c3m8-4m76'
        mesmo, novo = self.gravar()
        self.assertFalse(novo)
        self.assertEqual(mesmo.pk, relatorio.pk)
        segundo = relatorio.arquivos_origem.exclude(pk=primeiro.pk).get()
        self.assertContains(self.client.get(url), 'GHSA-2FQR-MR3J-6WP8')
        self.assertNotContains(self.client.get(url), 'GHSA-54JQ-C3M8-4M76')
        self.assertContains(self.client.get(reverse('scanner_avisos_arquivo', args=[relatorio.pk, segundo.pk])), 'GHSA-54JQ-C3M8-4M76')
        self.assertEqual(list(Incidencia.objects.values_list('pk', 'status')), antes)
        self.autenticar(get_user_model().objects.create_user('sem-acesso-avisos'))
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_metadados_antigos_preservam_purl_e_reimportacao_coleta_avisos(self):
        from inventario.aplicacao.scanner_grype import VERSAO_PURL_GRYPE, VERSAO_PURL_GRYPE_ANTERIOR
        self.doc['matches'].append({'vulnerability': {'id': 'GHSA-2fqr-mr3j-6wp8'},
                                    'artifact': {'name': 'lib', 'version': '1'}})
        relatorio, _ = self.gravar()
        arquivo = relatorio.arquivos_origem.get()
        metadados = arquivo.identificadores
        metadados.versao = VERSAO_PURL_GRYPE_ANTERIOR
        metadados.dados.pop('avisos_ghsa')
        metadados.save(update_fields=['versao', 'dados'])
        url = reverse('scanner_avisos_arquivo', args=[relatorio.pk, arquivo.pk])
        self.assertContains(self.client.get(url), 'Avisos não coletados')
        self.assertEqual(consultar(self.usuario, relatorio, 0, arquivo.sha256_arquivo)['estado'], 'sem_cadastro')
        self.assertFalse(self.gravar()[1])
        metadados.refresh_from_db()
        self.assertEqual(metadados.versao, VERSAO_PURL_GRYPE)
        self.assertContains(self.client.get(url), 'GHSA-2FQR-MR3J-6WP8')

    def test_pares_relacionados_indexados_e_revisaveis_sem_inferir_entre_irmaos(self):
        from inventario.models import AliasScanner, Incidencia, RevisaoAliasScanner
        self.doc['matches'] = [
            {'vulnerability': {'id': 'GHSA-2fqr-mr3j-6wp8'}, 'artifact': {'name': 'lib', 'version': '1'},
             'relatedVulnerabilities': [{'id': 'CVE-2024-12345'}, {'id': 'CVE-2024-12345'}]},
            {'vulnerability': {'id': 'CVE-2024-56789'}, 'artifact': {'name': 'lib', 'version': '1'},
             'relatedVulnerabilities': [{'id': 'GHSA-54jq-c3m8-4m76'}]},
            {'vulnerability': {'id': 'OUTRO-123'}, 'artifact': {'name': 'lib', 'version': '1'},
             'relatedVulnerabilities': [{'id': 'CVE-2024-11111'}, {'id': 'GHSA-6v8p-52mx-9cp9'}]},
        ]
        antes = list(Incidencia.objects.values_list('pk', 'status'))
        relatorio, _ = self.gravar()
        arquivo = relatorio.arquivos_origem.get()
        pares = set(AliasScanner.objects.values_list('ghsa', 'cve'))
        self.assertEqual(pares, {('GHSA-2FQR-MR3J-6WP8', 'CVE-2024-12345'),
                                 ('GHSA-54JQ-C3M8-4M76', 'CVE-2024-56789')})
        alias = AliasScanner.objects.get(cve='CVE-2024-12345')
        url = reverse('revisao_alias_scanner', args=[alias.pk])
        pagina = self.client.get(url)
        self.assertContains(pagina, arquivo.sha256_arquivo)
        self.assertContains(pagina, 'vulnerabilidades relacionadas')
        form = {'classificacao': 'INCONCLUSIVO', 'justificativa': 'Fonte a conferir',
                'confirmacao': pagina.context['form'].initial['confirmacao']}
        self.assertEqual(self.client.post(url, form).status_code, 302)
        self.assertEqual(RevisaoAliasScanner.objects.get().alias_id, alias.pk)
        self.assertEqual(list(Incidencia.objects.values_list('pk', 'status')), antes)

    def test_formato_relacionado_invalido_nao_grava_e_formato_antigo_aceita_reenvio(self):
        from inventario.aplicacao.scanner_grype import VERSAO_PURL_GRYPE
        self.item['relatedVulnerabilities'] = 'inválido'
        with self.assertRaises(ValidationError):
            self.gravar()
        self.assertFalse(RelatorioScanner.objects.exists())
        self.item['relatedVulnerabilities'] = [{'id': 'GHSA-2fqr-mr3j-6wp8'}]
        relatorio, _ = self.gravar()
        arquivo = relatorio.arquivos_origem.get()
        meta = arquivo.identificadores
        meta.versao = 'sauron.grype-purl/2'
        meta.dados.pop('pares_ghsa_cve')
        meta.save(update_fields=['versao', 'dados'])
        self.assertContains(self.client.get(reverse('scanner_avisos_arquivo', args=[relatorio.pk, arquivo.pk])),
                            'Nenhum GHSA reconhecido')
        self.assertFalse(self.gravar()[1])
        meta.refresh_from_db()
        self.assertEqual(meta.versao, VERSAO_PURL_GRYPE)
        self.assertEqual(meta.dados['pares_ghsa_cve'][0]['ghsa'], 'GHSA-2FQR-MR3J-6WP8')

    def test_exemplo_adaptado_relato_publico_grype_nao_afirma_aplicabilidade(self):
        """Recorte adaptado do relato público #1924, não um relatório completo do scanner."""
        from inventario.models import AliasScanner, Incidencia
        self.doc['matches'] = [{
            'vulnerability': {'id': 'GHSA-qwmp-2cf2-g9g6'},
            'relatedVulnerabilities': [{'id': 'CVE-2022-40898'}],
            'artifact': {'name': 'wheel', 'version': '0.32.3'},
        }]
        antes = list(Incidencia.objects.values_list('pk', 'status'))
        relatorio, _ = self.gravar()
        alias = AliasScanner.objects.get(arquivo__relatorio=relatorio)
        self.assertEqual((alias.ghsa, alias.cve, alias.pacote, alias.versao),
                         ('GHSA-QWMP-2CF2-G9G6', 'CVE-2022-40898', 'wheel', '0.32.3'))
        pagina = self.client.get(reverse('revisao_alias_scanner', args=[alias.pk]))
        self.assertContains(pagina, 'não cria equivalência global')
        self.assertEqual(list(Incidencia.objects.values_list('pk', 'status')), antes)

    def test_avisos_invalidos_nao_sao_reconhecidos_e_a_lista_e_paginada(self):
        aviso = {'vulnerability': {'id': 'GHSA-2fqr-mr3j-6wp8'}, 'artifact': {'name': 'lib', 'version': '1'}}
        self.doc['matches'] = [aviso | {'artifact': {'name': f'lib-{i:02d}', 'version': '1'}} for i in range(30)]
        self.doc['matches'].append({'vulnerability': {'id': 'GHSA-0000-mr3j-6wp8'}, 'artifact': {'name': 'x', 'version': '1'}})
        relatorio, _ = self.gravar()
        arquivo = relatorio.arquivos_origem.get()
        url = reverse('scanner_avisos_arquivo', args=[relatorio.pk, arquivo.pk])
        pagina = self.client.get(url)
        self.assertEqual(pagina.context['pagina'].paginator.count, 30)
        self.assertEqual(len(pagina.context['pagina']), 25)
        self.assertEqual(len(self.client.get(url, {'page': 2}).context['pagina']), 5)
        self.assertNotContains(pagina, 'GHSA-0000')
        self.assertEqual(self.client.get(reverse('scanner_avisos_arquivo', args=[relatorio.pk, arquivo.pk + 999])).status_code, 404)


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


class GrypeAvisosBackupTeste(BancoTesteComBackup):
    def test_backup_restaura_avisos_por_arquivo(self):
        from cryptography.fernet import Fernet
        from django.conf import settings
        from django.test import override_settings
        import sqlite3
        from inventario.infraestrutura.backup import backup_sqlite, restaurar_backup

        bruto = json.dumps({'matches': [{'vulnerability': {'id': 'GHSA-2fqr-mr3j-6wp8'},
            'artifact': {'name': 'lib', 'version': '1'}}]}).encode()
        relatorio, _ = gravar(self.a.pk, 'escopo', 'lab', bruto, self.usuario,
                              formato='grype', observado_em='2026-11-01T12:00:00Z')
        arquivo = relatorio.arquivos_origem.get()
        with override_settings(SAURON_BACKUP_KEY=Fernet.generate_key().decode()):
            destino = settings.DATA_DIR / 'avisos-grype-restaurados.sqlite3'
            restaurar_backup(backup_sqlite(), destino)
        from contextlib import closing
        with closing(sqlite3.connect(destino)) as db:
            (valor,) = db.execute('select dados from inventario_identificadoresarquivoscanner where arquivo_id = ?', (arquivo.pk,)).fetchone()
        self.assertEqual(json.loads(valor)['avisos_ghsa'], [{'id': 'GHSA-2FQR-MR3J-6WP8', 'pacote': 'lib', 'versao': '1'}])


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
