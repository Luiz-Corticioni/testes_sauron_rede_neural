import hashlib
import json
from unittest.mock import patch
from unittest import skipUnless

from django.core.exceptions import PermissionDenied, ValidationError
from django.contrib.auth import get_user_model
from django.db import connection
from django.urls import reverse

from inventario.aplicacao.identidade_scanner import consultar
from inventario.aplicacao.scanner import gravar
from inventario.dominio.identificadores_scanner import VERSAO, comparar, extrair_trivy, purl_suportada
from inventario.models import IdentificadoresArquivoScanner, Incidencia, RelatorioScanner, Software, Vulnerabilidade
from .base import BancoTeste, BancoTesteComBackup


class IdentificadoresScannerTeste(BancoTeste):
    def setUp(self):
        super().setUp()
        self.item = {'VulnerabilityID': 'CVE-2021-44228', 'PkgName': 'lib', 'InstalledVersion': '1'}
        self.doc = {'SchemaVersion': 2, 'CreatedAt': '2026-11-01T12:00:00Z', 'Results': [
            {'Target': 'imagem', 'Vulnerabilities': [self.item]}]}

    def gravar_doc(self, doc):
        conteudo = json.dumps(doc, sort_keys=True).encode()
        relatorio, _ = gravar(self.a.pk, 'escopo', 'origem', conteudo, self.usuario)
        return relatorio, hashlib.sha256(conteudo).hexdigest()

    def test_revisao_exibe_componentes_da_mesma_incidencia_e_invalida_contexto_alterado(self):
        from inventario.aplicacao.identidade_scanner import assinar_contexto, verificar_contexto
        from inventario.models import AchadoComponente
        primeiro = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe', purl='pkg:pypi/lib@1')
        segundo = Software.objects.create(ativo=self.a, nome='outra', versao='1', fornecedor='Equipe', purl='pkg:pypi/outra@1')
        externo = Software.objects.create(ativo=self.b, nome='externo', versao='1', fornecedor='Equipe')
        self.i.software = primeiro
        self.i.save()
        AchadoComponente.objects.create(incidencia=self.i, software=primeiro, cve_id=self.v.cve_id)
        outro_achado = AchadoComponente.objects.create(incidencia=self.i, software=segundo, cve_id=self.v.cve_id)
        AchadoComponente.objects.create(incidencia=self.i, software=externo, cve_id=self.v.cve_id)
        self.item['PkgIdentifier'] = {'PURL': 'pkg:pypi/lib@1'}
        relatorio, arquivo = self.gravar_doc(self.doc)
        identidade = consultar(self.usuario, relatorio, 0, arquivo, self.i)
        itens = {item['nome']: item for item in identidade['componentes']['itens']}
        self.assertEqual(set(itens), {'lib', 'outra'})
        self.assertEqual(itens['lib']['comparacao'], 'igual')
        self.assertEqual(itens['outra']['comparacao'], 'diferente')
        resposta = self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0]))
        self.assertContains(resposta, 'outros componentes ligados à incidência')
        self.assertContains(resposta, 'pkg:pypi/outra@1')
        self.assertNotContains(resposta, 'externo')
        token = assinar_contexto(self.usuario, relatorio, 0, 1, arquivo, self.i, identidade)
        outro_achado.incidencia = None
        outro_achado.save()
        with self.assertRaises(ValidationError):
            verificar_contexto(token, self.usuario, relatorio, 0, 1, arquivo, self.i)

    def test_componentes_vinculados_sao_limitados_e_comparacao_exige_arquivo(self):
        from inventario.aplicacao.identidade_scanner import _componentes_vinculados
        from inventario.models import AchadoComponente
        for numero in range(21):
            software = Software.objects.create(ativo=self.a, nome=f'lib-{numero}', versao='1', fornecedor='Equipe')
            AchadoComponente.objects.create(incidencia=self.i, software=software, cve_id=self.v.cve_id)
        relatorio, _ = self.gravar_doc(self.doc)
        with self.assertNumQueries(2):
            _componentes_vinculados(relatorio, 0, self.i)
        resultado = consultar(self.usuario, relatorio, 0, '', self.i)['componentes']
        self.assertEqual(len(resultado['itens']), 20)
        self.assertTrue(resultado['limitado'])
        self.assertTrue(all(item['comparacao'] == 'indisponivel' for item in resultado['itens']))
        resposta = self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0]))
        self.assertContains(resposta, 'Exibidos até 20 componentes; a lista é parcial')

    def test_troca_de_fonte_antiga_invalida_contexto_mesmo_com_contagem_e_ultima_iguais(self):
        from inventario.aplicacao.identidade_scanner import assinar_contexto, verificar_contexto
        from inventario.models import AchadoComponente, DocumentoInventario
        software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe')
        achado = AchadoComponente.objects.create(incidencia=self.i, software=software, cve_id=self.v.cve_id)
        fontes = [DocumentoInventario.objects.create(ativo=self.a, tipo='SBOM', versao=1, escopo='escopo',
            origem=f'fonte-{numero}', sha256=f'{numero:064x}', conteudo='{}', importado_por=self.usuario)
            for numero in range(3)]
        achado.fontes.add(fontes[0], fontes[2])
        relatorio, arquivo = self.gravar_doc(self.doc)
        anterior = consultar(self.usuario, relatorio, 0, arquivo, self.i)
        token = assinar_contexto(self.usuario, relatorio, 0, 1, arquivo, self.i, anterior)
        achado.fontes.remove(fontes[0])
        achado.fontes.add(fontes[1])
        atual = consultar(self.usuario, relatorio, 0, arquivo, self.i)
        self.assertEqual(anterior['componentes']['itens'][0]['fontes'], atual['componentes']['itens'][0]['fontes'])
        with self.assertRaises(ValidationError):
            verificar_contexto(token, self.usuario, relatorio, 0, 1, arquivo, self.i)
        novo_token = assinar_contexto(self.usuario, relatorio, 0, 1, arquivo, self.i, atual)
        DocumentoInventario.objects.filter(pk=fontes[1].pk).update(origem='origem alterada')
        with self.assertRaises(ValidationError):
            verificar_contexto(novo_token, self.usuario, relatorio, 0, 1, arquivo, self.i)

    def test_limite_de_fontes_do_contexto_e_explicito(self):
        from inventario.aplicacao.identidade_scanner import MAX_FONTES_CONTEXTO
        from inventario.models import AchadoComponente, DocumentoInventario
        software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe')
        achado = AchadoComponente.objects.create(incidencia=self.i, software=software, cve_id=self.v.cve_id)
        with patch.object(type(connection.features), 'can_return_rows_from_bulk_insert', False):
            DocumentoInventario.objects.bulk_create([DocumentoInventario(ativo=self.a, tipo='SBOM', versao=1,
                escopo='escopo', origem='origem', sha256=f'{numero:064x}', conteudo='{}', importado_por=self.usuario)
                for numero in range(MAX_FONTES_CONTEXTO + 1)])
        fontes = list(DocumentoInventario.objects.filter(ativo=self.a, escopo='escopo', origem='origem').values_list('pk', flat=True))
        self.assertEqual(len(fontes), MAX_FONTES_CONTEXTO + 1)
        achado.fontes.add(*fontes)
        relatorio, arquivo = self.gravar_doc(self.doc)
        componentes = consultar(self.usuario, relatorio, 0, arquivo, self.i)['componentes']
        self.assertTrue(componentes['fontes_limitadas'])
        self.assertEqual(len(componentes['fontes_sha256']), 64)
        resposta = self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0]))
        self.assertContains(resposta, 'mais de 200 vínculos de fontes; contexto parcial')

    def test_fontes_de_outro_ativo_nao_sao_exibidas(self):
        from inventario.models import AchadoComponente, DocumentoInventario
        software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe')
        achado = AchadoComponente.objects.create(incidencia=self.i, software=software, cve_id=self.v.cve_id)
        documento = DocumentoInventario.objects.create(ativo=self.b, tipo='SBOM', versao=1, escopo='privado',
            origem='fonte de outro ativo', sha256='a' * 64, conteudo='{}', importado_por=self.usuario)
        achado.fontes.add(documento)
        relatorio, arquivo = self.gravar_doc(self.doc)
        fonte = consultar(self.usuario, relatorio, 0, arquivo, self.i)['componentes']['itens'][0]['fontes']
        self.assertEqual(fonte, {'total': 0, 'recente': None})
        self.assertNotContains(self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0])), 'fonte de outro ativo')

    def test_fontes_do_componente_sao_paginadas_e_restritas_ao_ativo_e_cve(self):
        from django.contrib.auth.models import Permission
        from inventario.models import AchadoComponente, DocumentoInventario
        software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe')
        achado = AchadoComponente.objects.create(incidencia=self.i, software=software, cve_id=self.v.cve_id)
        for numero in range(27):
            documento = DocumentoInventario.objects.create(ativo=self.a, tipo='SBOM', versao=1,
                escopo=f'escopo-{numero}', origem='fonte sintética', sha256=f'{numero:064x}',
                conteudo='segredo-cru', importado_por=self.usuario)
            achado.fontes.add(documento)
        DocumentoInventario.objects.filter(pk=documento.pk).update(origem='<script>alert(1)</script>')
        externa = DocumentoInventario.objects.create(ativo=self.b, tipo='SBOM', versao=1, escopo='privado',
            origem='fonte de outro ativo', sha256='a' * 64, conteudo='{}', importado_por=self.usuario)
        achado.fontes.add(externa)
        relatorio, arquivo = self.gravar_doc(self.doc)
        url = reverse('scanner_fontes_componente', args=[relatorio.pk, 0, achado.pk])
        primeira = self.client.get(url, {'arquivo': arquivo})
        self.assertEqual(primeira.status_code, 200)
        self.assertEqual(primeira['Cache-Control'], 'no-store')
        self.assertEqual(primeira.context['pagina'].paginator.count, 27)
        self.assertEqual(len(primeira.context['pagina'].object_list), 25)
        self.assertNotContains(primeira, 'fonte de outro ativo')
        self.assertNotContains(primeira, 'segredo-cru')
        self.assertNotContains(primeira, '<script>alert(1)</script>')
        self.assertContains(primeira, '&lt;script&gt;alert(1)&lt;/script&gt;')
        self.assertContains(primeira, f'incidencia={self.i.pk}')
        self.assertContains(primeira, arquivo)
        self.assertContains(primeira, f'arquivo={arquivo}&amp;page=2')
        segunda = self.client.get(url, {'page': 2})
        self.assertEqual(len(segunda.context['pagina'].object_list), 2)
        self.assertEqual(self.client.post(url).status_code, 405)
        self.assertContains(self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0])), url)
        leitor = get_user_model().objects.create_user('leitor-fontes-componente')
        leitor.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario',
            codename__in=['view_ativo', 'view_software', 'view_vulnerabilidade', 'view_incidencia']))
        self.autenticar(leitor)
        resposta = self.client.get(url)
        self.assertEqual(resposta.status_code, 200)
        self.assertNotContains(resposta, 'Voltar à revisão')
        sem = get_user_model().objects.create_user('sem-fontes-componente')
        self.autenticar(sem)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_fontes_recusam_componente_de_outra_incidencia_ou_cve(self):
        from inventario.models import AchadoComponente
        software = Software.objects.create(ativo=self.b, nome='outro', versao='1', fornecedor='Equipe')
        externo = AchadoComponente.objects.create(incidencia=self.i, software=software, cve_id=self.v.cve_id)
        relatorio, _ = self.gravar_doc(self.doc)
        self.assertEqual(self.client.get(reverse('scanner_fontes_componente', args=[relatorio.pk, 0, externo.pk])).status_code, 404)
        outro = Software.objects.create(ativo=self.a, nome='outra-cve', versao='1', fornecedor='Equipe')
        incorreto = AchadoComponente.objects.create(incidencia=self.i, software=outro, cve_id='CVE-2020-12345')
        self.assertEqual(self.client.get(reverse('scanner_fontes_componente', args=[relatorio.pk, 0, incorreto.pk])).status_code, 404)
        vulnerabilidade = Vulnerabilidade.objects.create(id='VUL-OUTRA-FONTE', descricao='Outra', categoria='OUTRA',
                                                          cve_id='CVE-2022-12345', cvss=5)
        incidencia = Incidencia.objects.create(id='INC-OUTRA-FONTE', ativo=self.a, vulnerabilidade=vulnerabilidade)
        trocado = AchadoComponente.objects.create(incidencia=incidencia, software=outro, cve_id=self.v.cve_id)
        self.assertEqual(self.client.get(reverse('scanner_fontes_componente', args=[relatorio.pk, 0, trocado.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('scanner_fontes_componente', args=[relatorio.pk, 100, incorreto.pk])).status_code, 404)

    def test_fontes_do_componente_funcionam_nos_tres_perfis_de_scanner(self):
        from inventario.models import AchadoComponente
        software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe')
        achado = AchadoComponente.objects.create(incidencia=self.i, software=software, cve_id=self.v.cve_id)
        trivy, _ = self.gravar_doc(self.doc)
        osv = {'results': [{'packages': [{'package': {'name': 'lib', 'version': '1', 'ecosystem': 'PyPI'},
                                           'vulnerabilities': [{'id': self.v.cve_id}]}]}]}
        grype = {'matches': [{'vulnerability': {'id': self.v.cve_id}, 'artifact': {'name': 'lib', 'version': '1'}}]}
        for formato, documento in (('osv', osv), ('grype', grype)):
            relatorio, _ = gravar(self.a.pk, 'escopo', 'origem', json.dumps(documento).encode(), self.usuario,
                                  formato=formato, observado_em='2026-11-01T12:00:00Z')
            with self.subTest(formato=formato):
                resposta = self.client.get(reverse('scanner_fontes_componente', args=[relatorio.pk, 0, achado.pk]))
                self.assertContains(resposta, 'Nenhuma fonte documental vinculada neste ativo')
        self.assertEqual(self.client.get(reverse('scanner_fontes_componente', args=[trivy.pk, 0, achado.pk])).status_code, 200)

    def test_componentes_vinculados_sao_resultado_da_importacao_real_de_sbom(self):
        from inventario.aplicacao.documentos import importar
        from inventario.aplicacao.identidade_scanner import assinar_contexto, verificar_contexto
        from tests.test_documentos_componentes import sbom
        documento = sbom()
        documento['components'][0].update(name='lib', version='1', purl='pkg:pypi/lib@1')
        importar(self.a.pk, json.dumps(documento).encode(), self.usuario, 'escopo', 'origem', aplicar=True)
        documento['version'] = 2
        documento['components'][0].update(version='2', purl='pkg:pypi/lib@2')
        importar(self.a.pk, json.dumps(documento).encode(), self.usuario, 'escopo', 'origem', aplicar=True)
        self.item['PkgIdentifier'] = {'PURL': 'pkg:pypi/lib@1'}
        relatorio, arquivo = self.gravar_doc(self.doc)
        identidade = consultar(self.usuario, relatorio, 0, arquivo, self.i)
        itens = identidade['componentes']['itens']
        self.assertEqual({(i['versao'], i['comparacao']) for i in itens}, {('1', 'igual'), ('2', 'diferente')})
        self.assertTrue(all(i['fontes']['total'] == 1 for i in itens))
        self.assertTrue(all(i['fontes']['recente']['origem'] == 'origem' for i in itens))
        self.assertTrue(all(i['fontes']['recente']['escopo'] == 'escopo' for i in itens))
        resposta = self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0]))
        self.assertContains(resposta, 'última fonte vinculada')
        self.assertContains(resposta, 'Divergência textual entre PURLs')
        token = assinar_contexto(self.usuario, relatorio, 0, 1, arquivo, self.i, identidade)
        importar(self.a.pk, json.dumps(documento).encode(), self.usuario, 'escopo', 'outra origem', aplicar=True)
        novos = consultar(self.usuario, relatorio, 0, arquivo, self.i)['componentes']['itens']
        segundo = next(i for i in novos if i['versao'] == '2')
        self.assertEqual(segundo['fontes']['total'], 2)
        self.assertEqual(segundo['fontes']['recente']['origem'], 'outra origem')
        with self.assertRaises(ValidationError):
            verificar_contexto(token, self.usuario, relatorio, 0, 1, arquivo, self.i)
        self.i.refresh_from_db()
        self.assertIsNone(self.i.software_id)

    def test_purl_ambigua_nao_produz_igualdade_por_componente(self):
        from inventario.models import AchadoComponente
        software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe', purl='pkg:pypi/lib@1')
        AchadoComponente.objects.create(incidencia=self.i, software=software, cve_id=self.v.cve_id)
        self.item['PkgIdentifier'] = {'PURL': 'pkg:pypi/lib@1'}
        self.doc['Results'][0]['Vulnerabilities'].append(self.item | {'PkgIdentifier': {'PURL': 'pkg:generic/lib@1'}})
        relatorio, arquivo = self.gravar_doc(self.doc)
        componente = consultar(self.usuario, relatorio, 0, arquivo, self.i)['componentes']['itens'][0]
        self.assertEqual(componente['comparacao'], 'ambiguo')

    def test_perfil_suporta_purl_exata_e_rejeita_qualificadores_de_url(self):
        self.assertEqual(IdentificadoresArquivoScanner._meta.get_field('versao').get_default(), VERSAO)
        self.assertEqual(purl_suportada('pkg:pypi/lib@1', '1'), 'pkg:pypi/lib@1')
        self.assertEqual(purl_suportada('pkg:apk/alpine/lib@1?arch=x86_64&distro=alpine-3.20', '1'),
                         'pkg:apk/alpine/lib@1?arch=x86_64&distro=alpine-3.20')
        for purl in ('pkg:pypi/lib@2', 'pkg:pypi/lib', 'pkg:pypi/lib@1#privado',
                     'pkg:pypi/lib@1?repository_url=https%3A%2F%2Fexample.org%2Fsegredo',
                     'pkg:pypi/lib@1?arch=x86&arch=arm', 'pkg:pypi/lib@1?arch=x86&%61rch=arm'):
            with self.subTest(purl=purl), self.assertRaises(ValueError):
                purl_suportada(purl, '1')

    def test_identidade_separada_por_arquivo_e_sem_alterar_assinatura(self):
        software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe', purl='pkg:pypi/lib@1')
        self.i.software = software
        self.i.save()
        self.item['PkgIdentifier'] = {'PURL': 'pkg:pypi/lib@1'}
        relatorio, primeiro = self.gravar_doc(self.doc)
        self.item['PkgIdentifier']['PURL'] = 'pkg:generic/lib@1'
        mesmo, segundo = self.gravar_doc(self.doc)
        self.assertEqual(mesmo.pk, relatorio.pk)
        self.assertNotEqual(primeiro, segundo)
        self.assertEqual(consultar(self.usuario, relatorio, 0, primeiro, self.i)['estado'], 'igual')
        self.assertEqual(consultar(self.usuario, relatorio, 0, segundo, self.i)['estado'], 'diferente')
        url = reverse('scanner_revisao', args=[relatorio.pk, 0])
        self.assertContains(self.client.get(url, {'arquivo': primeiro}), 'PURL declarada coincide exatamente')
        self.assertContains(self.client.get(url, {'arquivo': segundo}), 'PURL declarada difere da cadastrada')
        self.assertEqual(relatorio.arquivos_origem.count(), 2)

    def test_multiplas_incidencias_exigem_escolha_e_post_usa_incidencia_enviada(self):
        primeiro = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe', purl='pkg:pypi/lib@1')
        segundo = Software.objects.create(ativo=self.a, nome='outra', versao='1', fornecedor='Equipe', purl='pkg:generic/lib@1')
        self.i.software = primeiro
        self.i.save()
        vulnerabilidade = Vulnerabilidade.objects.create(id='VUL-LEGADA', descricao='Legado', categoria='RCE', cvss=5)
        # Simula legado com caixa diferente, possível sob unicidade sensível a caixa.
        Vulnerabilidade.objects.filter(pk=vulnerabilidade.pk).update(cve_id='cve-2021-44228')
        outra = Incidencia.objects.create(id='INC-LEGADA', ativo=self.a, vulnerabilidade=vulnerabilidade, software=segundo)
        self.item['PkgIdentifier'] = {'PURL': 'pkg:pypi/lib@1'}
        relatorio, arquivo = self.gravar_doc(self.doc)
        url = reverse('scanner_revisao', args=[relatorio.pk, 0])
        sem = self.client.get(url, {'arquivo': arquivo})
        self.assertContains(sem, 'Nenhuma incidência selecionada para a comparação')
        self.assertNotContains(sem, 'PURL declarada coincide exatamente')
        self.assertContains(self.client.get(url, {'arquivo': arquivo, 'incidencia': self.i.pk}), 'PURL declarada coincide exatamente')
        escolhida = self.client.get(url, {'arquivo': arquivo, 'incidencia': outra.pk})
        self.assertContains(escolhida, 'PURL declarada difere da cadastrada')
        self.assertContains(escolhida, outra.pk)
        invalida = self.client.get(url, {'arquivo': arquivo, 'incidencia': 'INC-0002'})
        self.assertNotContains(invalida, 'PURL declarada coincide exatamente')
        post = self.client.post(url, {'acao': 'decidir', 'arquivo_sha256': arquivo, 'incidencia_id': outra.pk})
        self.assertContains(post, 'PURL declarada difere da cadastrada')
        self.assertNotContains(post, 'PURL declarada coincide exatamente')

    def test_revisao_apresenta_sbom_vinculada_sem_presumir_instalacao(self):
        from inventario.aplicacao.documentos import importar
        from tests.test_documentos_componentes import sbom
        documento = sbom()
        documento['components'][0].update(name='lib', version='1', purl='pkg:pypi/lib@1')
        resumo = importar(self.a.pk, json.dumps(documento).encode(), self.usuario, 'escopo SBOM', 'Origem SBOM', aplicar=True)
        self.i.software = Software.objects.get(ativo=self.a, purl='pkg:pypi/lib@1')
        self.i.save()
        self.item['PkgIdentifier'] = {'PURL': 'pkg:pypi/lib@1'}
        relatorio, arquivo = self.gravar_doc(self.doc)
        identidade = consultar(self.usuario, relatorio, 0, arquivo, self.i)
        self.assertEqual(identidade['estado'], 'igual')
        self.assertEqual(len(identidade['sboms']['itens']), 1)
        self.assertTrue(identidade['sboms']['itens'][0]['declara_cve'])
        resposta = self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0]), {'arquivo': arquivo})
        self.assertContains(resposta, reverse('documento', args=[resumo['documento']]))
        self.assertContains(resposta, 'declaração desta CVE vinculada ao componente')
        self.assertContains(resposta, 'Vínculos declarados não comprovam instalação')

    def test_sbom_de_outro_ativo_nao_e_exibida_como_evidencia(self):
        from inventario.aplicacao.documentos import importar
        from tests.test_documentos_componentes import sbom
        documento = sbom()
        documento['components'][0].update(name='lib', version='1', purl='pkg:pypi/lib@1')
        importar(self.b.pk, json.dumps(documento).encode(), self.usuario, 'outro escopo', 'origem', aplicar=True)
        self.i.software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe', purl='pkg:pypi/lib@1')
        self.i.save()
        relatorio, arquivo = self.gravar_doc(self.doc)
        self.assertEqual(consultar(self.usuario, relatorio, 0, arquivo, self.i)['sboms']['itens'], [])

    def test_sbom_sem_achado_nao_e_apresentada_como_declaracao_de_cve(self):
        from inventario.aplicacao.documentos import importar
        from tests.test_documentos_componentes import sbom
        documento = sbom()
        documento['components'][0].update(name='lib', version='1', purl='pkg:pypi/lib@1')
        documento['vulnerabilities'] = []
        importar(self.a.pk, json.dumps(documento).encode(), self.usuario, 'escopo', 'origem', aplicar=True)
        self.i.software = Software.objects.get(ativo=self.a, purl='pkg:pypi/lib@1')
        self.i.save()
        relatorio, arquivo = self.gravar_doc(self.doc)
        item = consultar(self.usuario, relatorio, 0, arquivo, self.i)['sboms']['itens'][0]
        self.assertFalse(item['declara_cve'])

    def test_declaracao_cve_respeita_referencia_exata_e_integridade_da_sbom(self):
        from inventario.aplicacao.documentos import importar
        from inventario.aplicacao.identidade_scanner import assinar_contexto, verificar_contexto
        from inventario.models import DocumentoInventario
        from tests.test_documentos_componentes import sbom
        documento = sbom()
        componente = documento['components'][0]
        componente.update(name='lib', version='1', purl='pkg:pypi/lib@1')
        documento['components'].append(componente | {'bom-ref': 'outra-referencia'})
        resumo = importar(self.a.pk, json.dumps(documento).encode(), self.usuario, 'escopo', 'origem', aplicar=True)
        self.i.software = Software.objects.get(ativo=self.a, purl='pkg:pypi/lib@1')
        self.i.save()
        relatorio, arquivo = self.gravar_doc(self.doc)
        identidade = consultar(self.usuario, relatorio, 0, arquivo, self.i)
        token = assinar_contexto(self.usuario, relatorio, 0, 1, arquivo, self.i, identidade)
        verificar_contexto(token, self.usuario, relatorio, 0, 1, arquivo, self.i)
        itens = {i['referencia']: i for i in identidade['sboms']['itens']}
        self.assertIs(itens['log4j']['declara_cve'], True)
        self.assertIs(itens['outra-referencia']['declara_cve'], False)
        DocumentoInventario.objects.filter(pk=resumo['documento']).update(conteudo='{}')
        with self.assertRaises(ValidationError):
            verificar_contexto(token, self.usuario, relatorio, 0, 1, arquivo, self.i)
        itens = consultar(self.usuario, relatorio, 0, arquivo, self.i)['sboms']['itens']
        self.assertTrue(all(i['declara_cve'] is None for i in itens))
        resposta = self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0]))
        self.assertContains(resposta, 'declaração de CVE indisponível')

    def test_cpe_da_sbom_e_comparado_como_texto_sem_inferir_equivalencia(self):
        from inventario.aplicacao.documentos import importar
        from inventario.models import DocumentoInventario
        from tests.test_documentos_componentes import sbom
        documento = sbom()
        cpe = 'cpe:2.3:a:example:lib:1:*:*:*:*:*:*:*'
        documento['components'][0].update(name='lib', version='1', purl='pkg:pypi/lib@1', cpe=cpe)
        resumo = importar(self.a.pk, json.dumps(documento).encode(), self.usuario, 'escopo', 'origem', aplicar=True)
        self.i.software = Software.objects.get(ativo=self.a, purl='pkg:pypi/lib@1')
        self.i.save()
        relatorio, arquivo = self.gravar_doc(self.doc)
        self.assertEqual(consultar(self.usuario, relatorio, 0, arquivo, self.i)['sboms']['itens'][0]['cpe'], 'texto_igual')
        resposta = self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0]))
        self.assertContains(resposta, 'texto idêntico ao cadastro')
        self.assertContains(resposta, 'não implementa as regras semânticas')
        Software.objects.filter(pk=self.i.software_id).update(cpe23='cpe:2.3:a:example:lib:2:*:*:*:*:*:*:*')
        self.i.refresh_from_db()
        self.assertEqual(consultar(self.usuario, relatorio, 0, arquivo, self.i)['sboms']['itens'][0]['cpe'], 'texto_diferente')
        documento['components'][0]['cpe'] = 'cpe:2.3:a:example:lib:2:*:*:*:*:*:*:*'
        DocumentoInventario.objects.filter(pk=resumo['documento']).update(conteudo=json.dumps(documento))
        self.assertEqual(consultar(self.usuario, relatorio, 0, arquivo, self.i)['sboms']['itens'][0]['cpe'], 'indisponivel')

    def test_cpe_da_sbom_rejeita_json_ambiguo_ou_referencias_repetidas(self):
        from inventario.aplicacao.identidade_scanner import _cpes_sbom
        exemplos = ['{"components":[],"components":[]}',
                    '{"components":[{"bom-ref":"x","cpe":"a"},{"bom-ref":"x","cpe":"b"}]}',
                    '{"components":[],"extra":1e400}']
        for texto in exemplos:
            with self.subTest(texto=texto):
                self.assertEqual(_cpes_sbom(texto, hashlib.sha256(texto.encode()).hexdigest()), {})

    def test_osv_mostra_sbom_sem_inventar_correspondencia_purl(self):
        from inventario.aplicacao.documentos import importar
        from tests.test_documentos_componentes import sbom
        documento = sbom()
        documento['components'][0].update(name='lib', version='1', purl='pkg:pypi/lib@1')
        importar(self.a.pk, json.dumps(documento).encode(), self.usuario, 'escopo', 'origem', aplicar=True)
        self.i.software = Software.objects.get(ativo=self.a, purl='pkg:pypi/lib@1')
        self.i.save()
        bruto = json.dumps({'results': [{'packages': [{'package': {'name': 'lib', 'version': '1', 'ecosystem': 'PyPI'},
            'vulnerabilities': [{'id': 'CVE-2021-44228', 'aliases': []}]}]}]}).encode()
        relatorio, _ = gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario,
                              formato='osv', observado_em='2026-11-01T12:00:00Z')
        arquivo = relatorio.arquivos_origem.get().sha256_arquivo
        identidade = consultar(self.usuario, relatorio, 0, arquivo, self.i)
        self.assertEqual(identidade['estado'], 'indisponivel')
        self.assertEqual(identidade['purls'], [])
        self.assertTrue(identidade['sboms']['itens'][0]['declara_cve'])
        resposta = self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0]))
        self.assertContains(resposta, 'Nenhuma PURL utilizável')
        self.assertContains(resposta, 'declaração desta CVE vinculada ao componente')
        self.assertNotContains(resposta, 'PURL declarada coincide exatamente')

    def test_sboms_vinculadas_sao_limitadas_e_indicam_lista_parcial(self):
        from inventario.models import DocumentoInventario, ItemSBOM
        from inventario.aplicacao.identidade_scanner import _cpes_sbom
        self.i.software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe', purl='pkg:pypi/lib@1')
        self.i.save()
        for numero in range(21):
            documento = DocumentoInventario.objects.create(ativo=self.a, tipo='SBOM', versao=1,
                escopo='escopo', origem='laboratório', sha256=f'{numero:064x}', conteudo='{}', importado_por=self.usuario)
            ItemSBOM.objects.create(documento=documento, referencia='lib', software=self.i.software)
        relatorio, arquivo = self.gravar_doc(self.doc)
        with patch('inventario.aplicacao.identidade_scanner._cpes_sbom', wraps=_cpes_sbom) as comparar:
            resultado = consultar(self.usuario, relatorio, 0, arquivo, self.i)['sboms']
        self.assertEqual(comparar.call_count, 5)
        self.assertEqual(len(resultado['itens']), 20)
        self.assertTrue(resultado['limitado'])
        self.assertTrue(resultado['cpe_limitado'])
        self.assertTrue(all(item['declara_cve'] is None for item in resultado['itens']))
        self.assertContains(self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0])), 'a lista é parcial')
        self.assertContains(self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0])), 'CPE consultado em até cinco documentos')

    def test_ocorrencias_ausentes_multiplas_e_nao_suportadas_sao_ambiguas(self):
        with_purl = self.item | {'PkgIdentifier': {'PURL': 'pkg:pypi/lib@1'}}
        outros = [self.item, self.item | {'PkgIdentifier': {'PURL': 'pkg:generic/lib@1'}},
                  self.item | {'PkgIdentifier': {'PURL': 'pkg:pypi/lib@1?vcs_url=segredo'}}]
        for outro in outros:
            doc = self.doc | {'Results': [{'Target': 'imagem', 'Vulnerabilities': [with_purl, outro]}]}
            relatorio, arquivo = self.gravar_doc(doc)
            resultado = consultar(self.usuario, relatorio, 0, arquivo, self.i)
            self.assertEqual(resultado['estado'], 'ambiguo')
            self.assertEqual(len(resultado['motivos_ambiguidade']), 1)
            self.assertNotIn('segredo', str(resultado['purls']))
        self.assertEqual(comparar({'purls': 'invalido'}, ''), 'indisponivel')

    def test_metadados_invalidos_nao_afirmam_igualdade_nem_sao_exibidos(self):
        base = {'purls': [], 'ausentes': 0, 'nao_suportadas': 0, 'excedidas': False}
        for purls in (['texto-invalido'], ['pkg:pypi/lib'], ['pkg:pypi/lib@1', 'pkg:pypi/lib@1'],
                      ['pkg:pypi/lib@1?vcs_url=segredo'], ['pkg:pypi/lib@1', 'texto-invalido']):
            with self.subTest(purls=purls):
                self.assertEqual(comparar(base | {'purls': purls}, purls[0]), 'indisponivel')
        self.assertEqual(comparar(base | {'purls': ['pkg:pypi/lib@1']}, 'texto-invalido'), 'indisponivel')
        self.assertEqual(comparar(base | {'purls': ['pkg:pypi/lib@1']}, 0), 'indisponivel')

        software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe', purl='pkg:pypi/lib@1')
        self.i.software = software
        self.i.save()
        self.item['PkgIdentifier'] = {'PURL': 'pkg:pypi/lib@1'}
        relatorio, arquivo = self.gravar_doc(self.doc)
        metadados = IdentificadoresArquivoScanner.objects.get(arquivo__sha256_arquivo=arquivo)
        metadados.dados['achados']['0']['purls'] = ['texto-invalido']
        metadados.save(update_fields=['dados'])
        resultado = consultar(self.usuario, relatorio, 0, arquivo, self.i)
        self.assertEqual(resultado['estado'], 'indisponivel')
        self.assertEqual(resultado['purls'], [])
        pagina = self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0]),
                                 {'arquivo': arquivo, 'incidencia': self.i.pk})
        self.assertNotContains(pagina, 'PURL declarada coincide exatamente')
        self.assertNotContains(pagina, 'texto-invalido')

        from inventario.aplicacao.identidade_scanner import assinar_contexto, verificar_contexto
        from inventario.models import RegistroAuditoria
        token = assinar_contexto(self.usuario, relatorio, 0, 1, arquivo, self.i, resultado)
        repetido, novo = gravar(self.a.pk, 'escopo', 'origem', json.dumps(self.doc, sort_keys=True).encode(), self.usuario)
        self.assertFalse(novo)
        self.assertEqual(repetido.pk, relatorio.pk)
        self.assertEqual(consultar(self.usuario, relatorio, 0, arquivo, self.i)['estado'], 'igual')
        with self.assertRaises(ValidationError):
            verificar_contexto(token, self.usuario, relatorio, 0, 1, arquivo, self.i)
        self.assertTrue(RegistroAuditoria.objects.filter(acao='IMPORTAR_SCANNER', detalhes__identificadores_reconciliados=True).exists())
        self.gravar_doc(self.doc)
        self.assertEqual(RegistroAuditoria.objects.filter(acao='IMPORTAR_SCANNER', detalhes__identificadores_reconciliados=True).count(), 1)

    def test_reimportacao_reconcilia_por_arquivo_e_reverte_com_falha_de_auditoria(self):
        from inventario.models import RegistroAuditoria
        variantes = {
            'trivy': self.doc | {'Results': [{'Target': 'imagem', 'Vulnerabilities': [
                self.item | {'PkgIdentifier': {'PURL': 'pkg:pypi/lib@1'}}]}]},
            'osv': {'results': [{'packages': [{'package': {'name': 'lib', 'version': '1',
                'ecosystem': 'PyPI', 'purl': 'pkg:pypi/lib@1'},
                'vulnerabilities': [{'id': 'GHSA-exemplo', 'aliases': ['CVE-2021-44228']}]}]}]},
            'grype': {'matches': [{'vulnerability': {'id': 'CVE-2021-44228'},
                'artifact': {'name': 'lib', 'version': '1', 'purl': 'pkg:pypi/lib@1'}}]},
        }
        for formato, documento in variantes.items():
            with self.subTest(formato=formato):
                bruto = json.dumps(documento, sort_keys=True).encode()
                argumentos = (self.a.pk, 'escopo', 'laboratório', bruto, self.usuario)
                opcoes = {'formato': formato, 'observado_em': '2026-11-01T12:00:00Z'}
                relatorio, novo = gravar(*argumentos, **opcoes)
                self.assertTrue(novo)
                meta = IdentificadoresArquivoScanner.objects.get(arquivo__relatorio=relatorio)
                esperado = meta.dados
                segundo_bruto = json.dumps(documento, indent=1).encode()
                segundos = (self.a.pk, 'escopo', 'laboratório', segundo_bruto, self.usuario)
                self.assertEqual(gravar(*segundos, **opcoes)[0].pk, relatorio.pk)
                meta.dados = {'estado': 'danificado'}
                meta.save(update_fields=['dados'])
                gravar(*segundos, **opcoes)
                meta.refresh_from_db()
                self.assertEqual(meta.dados, {'estado': 'danificado'})
                with patch('inventario.aplicacao.scanner.registrar_evento', side_effect=RuntimeError('falha')):
                    with self.assertRaises(RuntimeError):
                        gravar(*argumentos, **opcoes)
                meta.refresh_from_db()
                self.assertEqual(meta.dados, {'estado': 'danificado'})
                mesmo, novo = gravar(*argumentos, **opcoes)
                self.assertFalse(novo)
                self.assertEqual(mesmo.pk, relatorio.pk)
                meta.refresh_from_db()
                self.assertEqual(meta.dados, esperado)
                evento = RegistroAuditoria.objects.filter(acao='IMPORTAR_SCANNER', entidade_id=str(relatorio.pk)).latest('pk')
                self.assertTrue(evento.detalhes['identificadores_reconciliados'])
                meta.versao = 'perfil.desconhecido/99'
                meta.dados = {'estado': 'externo'}
                meta.save(update_fields=['versao', 'dados'])
                gravar(*argumentos, **opcoes)
                meta.refresh_from_db()
                self.assertEqual((meta.versao, meta.dados), ('perfil.desconhecido/99', {'estado': 'externo'}))
                evento = RegistroAuditoria.objects.filter(acao='IMPORTAR_SCANNER', entidade_id=str(relatorio.pk)).latest('pk')
                self.assertFalse(evento.detalhes['identificadores_reconciliados'])

    def test_purl_cadastrada_com_versao_divergente_nao_afirma_igualdade(self):
        from inventario.aplicacao.identidade_scanner import assinar_contexto, verificar_contexto
        from inventario.models import AchadoComponente
        software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe', purl='pkg:pypi/lib@1')
        self.i.software = software
        self.i.save()
        AchadoComponente.objects.create(incidencia=self.i, software=software, cve_id=self.v.cve_id)
        self.item['PkgIdentifier'] = {'PURL': 'pkg:pypi/lib@1'}
        relatorio, arquivo = self.gravar_doc(self.doc)
        antes = consultar(self.usuario, relatorio, 0, arquivo, self.i)
        self.assertEqual(antes['estado'], 'igual')
        self.assertEqual(antes['componentes']['itens'][0]['comparacao'], 'igual')
        token = assinar_contexto(self.usuario, relatorio, 0, 1, arquivo, self.i, antes)
        Software.objects.filter(pk=software.pk).update(versao='2')
        self.i.refresh_from_db()
        resultado = consultar(self.usuario, relatorio, 0, arquivo, self.i)
        self.assertEqual(resultado['estado'], 'indisponivel')
        self.assertEqual(resultado['componentes']['itens'][0]['comparacao'], 'indisponivel')
        with self.assertRaises(ValidationError):
            verificar_contexto(token, self.usuario, relatorio, 0, 1, arquivo, self.i)

    def test_metadados_antigos_exigem_reenvio_identico_e_sao_auditados(self):
        self.item['PkgIdentifier'] = {'PURL': 'pkg:pypi/lib@1'}
        relatorio, arquivo_hash = self.gravar_doc(self.doc)
        IdentificadoresArquivoScanner.objects.all().delete()
        self.assertEqual(consultar(self.usuario, relatorio, 0, arquivo_hash)['estado'], 'nao_coletado')
        self.gravar_doc(self.doc)
        self.assertEqual(consultar(self.usuario, relatorio, 0, arquivo_hash)['estado'], 'sem_cadastro')
        from inventario.models import RegistroAuditoria
        self.assertTrue(RegistroAuditoria.objects.filter(acao='IMPORTAR_SCANNER', detalhes__identificadores_novos=True).exists())

    def test_falha_de_auditoria_reverte_metadados_e_permissao_e_exigida(self):
        self.item['PkgIdentifier'] = {'PURL': 'pkg:pypi/lib@1'}
        with patch('inventario.aplicacao.scanner.registrar_evento', side_effect=RuntimeError('falha')):
            with self.assertRaises(RuntimeError):
                self.gravar_doc(self.doc)
        self.assertFalse(IdentificadoresArquivoScanner.objects.exists())
        relatorio, arquivo_hash = self.gravar_doc(self.doc)
        sem = get_user_model().objects.create_user('sem-identidade')
        with self.assertRaises(PermissionDenied):
            consultar(sem, relatorio, 0, arquivo_hash)

    def test_json_ambiguo_desabilita_a_extracao(self):
        bruto = b'{"SchemaVersion":2,"Results":[],"Results":[]}'
        self.assertEqual(extrair_trivy(bruto, [])['estado'], 'incompativel')

    def test_importacao_json_com_chave_duplicada_e_recusada(self):
        bruto = (b'{"SchemaVersion":2,"CreatedAt":"2026-11-01T12:00:00Z","Results":[],"Results":'
                 b'[{"Target":"imagem","Vulnerabilities":[{"VulnerabilityID":"CVE-2021-44228",'
                 b'"PkgName":"lib","InstalledVersion":"1","PkgIdentifier":{"PURL":"pkg:pypi/lib@1"}}]}]}')
        with self.assertRaises(ValidationError):
            gravar(self.a.pk, 'escopo', 'origem', bruto, self.usuario)
        self.assertFalse(RelatorioScanner.objects.exists())

    def test_limita_quantidade_de_purls_e_nao_chama_comparacao_exata(self):
        itens = [self.item | {'PkgIdentifier': {'PURL': f'pkg:generic/grupo{i}/lib@1'}} for i in range(10)]
        doc = self.doc | {'Results': [{'Target': 'imagem', 'Vulnerabilities': itens}]}
        relatorio, arquivo_hash = self.gravar_doc(doc)
        meta = IdentificadoresArquivoScanner.objects.get().dados['achados']['0']
        self.assertEqual(len(meta['purls']), 8)
        self.assertTrue(meta['excedidas'])
        self.assertEqual(consultar(self.usuario, relatorio, 0, arquivo_hash, self.i)['estado'], 'ambiguo')
        self.assertIn('Limite de PURLs distintas excedido',
                      consultar(self.usuario, relatorio, 0, arquivo_hash, self.i)['motivos_ambiguidade'])

    def test_achado_em_dois_alvos_com_purl_ausente_nao_e_identidade_exata(self):
        doc = self.doc | {'Results': [
            {'Target': 'alvo-a', 'Vulnerabilities': [self.item | {'PkgIdentifier': {'PURL': 'pkg:pypi/lib@1'}}]},
            {'Target': 'alvo-b', 'Vulnerabilities': [self.item]},
        ]}
        relatorio, arquivo_hash = self.gravar_doc(doc)
        resultado = consultar(self.usuario, relatorio, 0, arquivo_hash, self.i)
        self.assertEqual(resultado['estado'], 'ambiguo')
        self.assertEqual(resultado['motivos_ambiguidade'], ['Ocorrências sem PURL'])
        resposta = self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0]), {'arquivo': arquivo_hash})
        self.assertContains(resposta, 'Ocorrências sem PURL')
        self.assertNotContains(resposta, 'PURLs distintas no mesmo achado')
        self.assertEqual(IdentificadoresArquivoScanner.objects.get().dados['achados']['0']['ausentes'], 1)

    def test_identificadores_nao_se_misturam_entre_achados(self):
        outro = {'VulnerabilityID': 'CVE-2022-9999', 'PkgName': 'outro', 'InstalledVersion': '2',
                 'PkgIdentifier': {'PURL': 'pkg:pypi/outro@2'}}
        doc = self.doc | {'Results': [{'Target': 'imagem', 'Vulnerabilities': [outro,
            self.item | {'PkgIdentifier': {'PURL': 'pkg:pypi/lib@1'}}]}]}
        relatorio, _ = self.gravar_doc(doc)
        meta = IdentificadoresArquivoScanner.objects.get().dados['achados']
        for indice, achado in enumerate(relatorio.achados):
            esperado = 'pkg:pypi/lib@1' if achado['cve'] == 'CVE-2021-44228' else 'pkg:pypi/outro@2'
            self.assertEqual(meta[str(indice)]['purls'], [esperado])

    def test_osv_nao_fabrica_identificador_e_reimporta_metadados_legados(self):
        bruto = json.dumps({'results': [{'packages': [{'package': {'name': 'lib', 'version': '1', 'ecosystem': 'PyPI'},
            'vulnerabilities': [{'id': 'CVE-2021-44228', 'aliases': []}]}]}]}).encode()
        relatorio, _ = gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario,
                              formato='osv', observado_em='2026-11-01T12:00:00Z')
        arquivo = relatorio.arquivos_origem.get()
        IdentificadoresArquivoScanner.objects.filter(arquivo=arquivo).delete()
        self.assertContains(self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0])),
                            'podem ser reimportados com os mesmos bytes')
        gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario,
               formato='osv', observado_em='2026-11-01T12:00:00Z')
        self.assertEqual(consultar(self.usuario, relatorio, 0, arquivo.sha256_arquivo, self.i)['estado'], 'indisponivel')

    def test_osv_purl_explicita_por_arquivo_com_alias_e_nome_coerente(self):
        self.i.software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe', purl='pkg:pypi/lib@1')
        self.i.save()
        pacote = {'name': 'lib', 'version': '1', 'ecosystem': 'PyPI', 'purl': 'pkg:pypi/lib@1'}
        doc = {'results': [{'packages': [{'package': pacote,
            'vulnerabilities': [{'id': 'GHSA-exemplo', 'aliases': ['CVE-2021-44228']}]}]}]}
        bruto = json.dumps(doc).encode()
        relatorio, _ = gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario,
                              formato='osv', observado_em='2026-11-01T12:00:00Z')
        arquivo = hashlib.sha256(bruto).hexdigest()
        resultado = consultar(self.usuario, relatorio, 0, arquivo, self.i)
        self.assertEqual(resultado['estado'], 'igual')
        self.assertEqual(resultado['purls'], ['pkg:pypi/lib@1'])
        self.assertContains(self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0])), 'PURL declarada coincide exatamente')
        pacote['purl'] = 'pkg:pypi/lib@1?arch=x86_64'
        outro = json.dumps(doc).encode()
        mesmo, novo = gravar(self.a.pk, 'osv', 'origem', outro, self.usuario,
                              formato='osv', observado_em='2026-11-01T12:00:00Z')
        self.assertFalse(novo)
        self.assertEqual(mesmo.pk, relatorio.pk)
        self.assertEqual(consultar(self.usuario, relatorio, 0, hashlib.sha256(outro).hexdigest(), self.i)['estado'], 'diferente')
        self.assertEqual(consultar(self.usuario, relatorio, 0, arquivo, self.i)['estado'], 'igual')

    def test_osv_purl_divergente_ou_nao_suportada_nao_e_igualdade(self):
        from inventario.aplicacao.scanner_osv import extrair_osv, extrair_purls_osv
        base = {'name': 'lib', 'version': '1', 'ecosystem': 'PyPI'}
        for purl in ('pkg:pypi/outro@1', 'pkg:pypi/lib@2', 'pkg:npm/lib@1',
                     'pkg:pypi/lib@1?vcs_url=segredo', 'pkg:pypi/lib@1#privado'):
            with self.subTest(purl=purl):
                doc = {'results': [{'packages': [{'package': base | {'purl': purl},
                    'vulnerabilities': [{'id': 'CVE-2021-44228', 'aliases': []}]}]}]}
                bruto = json.dumps(doc).encode()
                _, achados, _, _ = extrair_osv(bruto, '2026-11-01T12:00:00Z')
                registro = extrair_purls_osv(bruto, achados)['achados']['0']
                self.assertEqual(registro['nao_suportadas'], 1)
                self.assertEqual(registro['purls'], [])
                self.assertNotIn('segredo', str(registro))

    def test_osv_purl_mista_com_ausencia_fica_ambigua(self):
        pacote = {'name': 'lib', 'version': '1', 'ecosystem': 'PyPI'}
        vuln = [{'id': 'CVE-2021-44228', 'aliases': []}]
        doc = {'results': [{'packages': [{'package': pacote | {'purl': 'pkg:pypi/lib@1'}, 'vulnerabilities': vuln},
                                         {'package': pacote, 'vulnerabilities': vuln}]}]}
        bruto = json.dumps(doc).encode()
        relatorio, _ = gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario,
                              formato='osv', observado_em='2026-11-01T12:00:00Z')
        resultado = consultar(self.usuario, relatorio, 0, hashlib.sha256(bruto).hexdigest(), self.i)
        self.assertEqual(resultado['estado'], 'ambiguo')
        self.assertIn('Ocorrências sem PURL', resultado['motivos_ambiguidade'])

    def test_osv_normaliza_nome_pypi_e_outros_ecossistemas_nao_sao_inferidos(self):
        from inventario.aplicacao.scanner_osv import extrair_osv, extrair_purls_osv
        def registro(nome, ecossistema, purl):
            return {'package': {'name': nome, 'version': '1', 'ecosystem': ecossistema, 'purl': purl},
                    'vulnerabilities': [{'id': 'CVE-2021-44228', 'aliases': []}]}
        doc = {'results': [{'packages': [registro('Meu_Pacote', 'PyPI', 'pkg:pypi/meu-pacote@1'),
                                         registro('vendor/lib', 'Packagist', 'pkg:composer/vendor/lib@1')]}]}
        bruto = json.dumps(doc).encode()
        _, achados, _, _ = extrair_osv(bruto, '2026-11-01T12:00:00Z')
        registros = extrair_purls_osv(bruto, achados)['achados']
        por_pacote = {item['pacote']: registros[str(indice)] for indice, item in enumerate(achados)}
        self.assertEqual(por_pacote['PyPI:Meu_Pacote']['purls'], ['pkg:pypi/meu-pacote@1'])
        self.assertEqual(por_pacote['Packagist:vendor/lib']['nao_suportadas'], 1)
        self.assertEqual(por_pacote['Packagist:vendor/lib']['purls'], [])

    def test_osv_go_cargo_nuget_e_gem_exigem_identidade_coerente(self):
        from inventario.aplicacao.scanner_osv import extrair_osv, extrair_purls_osv
        casos = [('Go', 'example.org/a/lib', 'pkg:golang/example.org/a/lib@1', True),
                 ('Go', 'example.org/A/lib', 'pkg:golang/example.org/a/lib@1', False),
                 ('Go', 'example.org/a/lib', 'pkg:golang/example.org/b/lib@1', False),
                 ('crates.io', 'serde_json', 'pkg:cargo/serde_json@1', True),
                 ('crates.io', 'serde_json', 'pkg:cargo/serde-json@1', False),
                 ('NuGet', 'Newtonsoft.Json', 'pkg:nuget/Newtonsoft.Json@1', True),
                 ('NuGet', 'Newtonsoft.Json', 'pkg:nuget/newtonsoft.json@1', False),
                 ('RubyGems', 'rails', 'pkg:gem/rails@1', True),
                 ('RubyGems', 'rails', 'pkg:gem/outro@1', False)]
        for ecossistema, nome, purl, aceito in casos:
            with self.subTest(ecossistema=ecossistema, nome=nome, purl=purl):
                doc = {'results': [{'packages': [{'package': {'name': nome, 'version': '1', 'ecosystem': ecossistema, 'purl': purl},
                    'vulnerabilities': [{'id': 'CVE-2021-44228', 'aliases': []}]}]}]}
                bruto = json.dumps(doc).encode()
                _, achados, _, _ = extrair_osv(bruto, '2026-11-01T12:00:00Z')
                registro = extrair_purls_osv(bruto, achados)['achados']['0']
                self.assertEqual(bool(registro['purls']), aceito)
                self.assertEqual(bool(registro['nao_suportadas']), not aceito)

    def test_reimportacao_osv_atualiza_perfil_v2(self):
        from inventario.aplicacao.scanner_osv import VERSAO_PURL_OSV
        doc = {'results': [{'packages': [{'package': {'name': 'serde_json', 'version': '1', 'ecosystem': 'crates.io',
                                                      'purl': 'pkg:cargo/serde_json@1'},
            'vulnerabilities': [{'id': 'CVE-2021-44228', 'aliases': []}]}]}]}
        bruto = json.dumps(doc).encode()
        relatorio, _ = gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario, formato='osv', observado_em='2026-11-01T12:00:00Z')
        meta = IdentificadoresArquivoScanner.objects.get()
        antigos = {'estado': 'analisado', 'achados': {'0': {'purls': [], 'ausentes': 0, 'nao_suportadas': 1, 'excedidas': False}}}
        IdentificadoresArquivoScanner.objects.filter(pk=meta.pk).update(versao='sauron.osv-purl/2', dados=antigos)
        self.assertEqual(consultar(self.usuario, relatorio, 0, meta.arquivo.sha256_arquivo, self.i)['estado'], 'indisponivel')
        gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario, formato='osv', observado_em='2026-11-01T12:00:00Z')
        meta.refresh_from_db()
        self.assertEqual(meta.versao, VERSAO_PURL_OSV)
        self.assertEqual(meta.dados['achados']['0']['purls'], ['pkg:cargo/serde_json@1'])

    def test_osv_maven_exige_group_e_artifact_id_coerentes(self):
        from inventario.aplicacao.scanner_osv import extrair_osv, extrair_purls_osv
        def analisar(nome, purl, ecossistema='Maven'):
            doc = {'results': [{'packages': [{'package': {'name': nome, 'version': '1', 'ecosystem': ecossistema, 'purl': purl},
                'vulnerabilities': [{'id': 'CVE-2021-44228', 'aliases': []}]}]}]}
            bruto = json.dumps(doc).encode()
            _, achados, _, _ = extrair_osv(bruto, '2026-11-01T12:00:00Z')
            return extrair_purls_osv(bruto, achados)['achados']['0']
        self.assertEqual(analisar('org.example:lib', 'pkg:maven/org.example/lib@1')['purls'], ['pkg:maven/org.example/lib@1'])
        for nome, purl, ecossistema in [('org.example:lib', 'pkg:maven/org.outro/lib@1', 'Maven'),
                                        ('org.example:lib', 'pkg:maven/org.example/other@1', 'Maven'),
                                        ('Org.example:lib', 'pkg:maven/org.example/lib@1', 'Maven'),
                                        ('org.example:lib', 'pkg:maven/org.example/lib@1', 'Maven:https://outro.example')]:
            with self.subTest(nome=nome, purl=purl, ecossistema=ecossistema):
                self.assertEqual(analisar(nome, purl, ecossistema)['nao_suportadas'], 1)

    def test_osv_npm_com_e_sem_escopo_exige_identidade_coerente(self):
        from inventario.aplicacao.scanner_osv import extrair_osv, extrair_purls_osv
        def analisar(nome, purl):
            doc = {'results': [{'packages': [{'package': {'name': nome, 'version': '1', 'ecosystem': 'npm', 'purl': purl},
                'vulnerabilities': [{'id': 'CVE-2021-44228', 'aliases': []}]}]}]}
            bruto = json.dumps(doc).encode()
            _, achados, _, _ = extrair_osv(bruto, '2026-11-01T12:00:00Z')
            return extrair_purls_osv(bruto, achados)['achados']['0']
        for nome, purl in [('lib', 'pkg:npm/lib@1'), ('@scope/lib', 'pkg:npm/%40scope/lib@1')]:
            with self.subTest(nome=nome):
                self.assertEqual(analisar(nome, purl)['purls'], [purl])
        for nome, purl in [('@scope/lib', 'pkg:npm/%40outro/lib@1'), ('@scope/lib', 'pkg:npm/lib@1'),
                           ('lib', 'pkg:npm/%40scope/lib@1'), ('Lib', 'pkg:npm/lib@1')]:
            with self.subTest(nome=nome, purl=purl):
                self.assertEqual(analisar(nome, purl)['nao_suportadas'], 1)

    def test_osv_npm_explicito_se_concilia_com_sbom_vinculada(self):
        from inventario.aplicacao.documentos import importar
        from tests.test_documentos_componentes import sbom
        documento = sbom()
        documento['components'][0].update(name='@scope/lib', version='1', purl='pkg:npm/%40scope/lib@1')
        importar(self.a.pk, json.dumps(documento).encode(), self.usuario, 'escopo', 'origem', aplicar=True)
        self.i.software = Software.objects.get(ativo=self.a, purl='pkg:npm/%40scope/lib@1')
        self.i.save()
        doc = {'results': [{'packages': [{'package': {'name': '@scope/lib', 'version': '1', 'ecosystem': 'npm',
                                                      'purl': 'pkg:npm/%40scope/lib@1'},
            'vulnerabilities': [{'id': 'GHSA-id', 'aliases': ['CVE-2021-44228']}]}]}]}
        bruto = json.dumps(doc).encode()
        relatorio, _ = gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario, formato='osv', observado_em='2026-11-01T12:00:00Z')
        resultado = consultar(self.usuario, relatorio, 0, hashlib.sha256(bruto).hexdigest(), self.i)
        self.assertEqual(resultado['estado'], 'igual')
        self.assertTrue(resultado['sboms']['itens'][0]['declara_cve'])

    def test_reimportacao_atualiza_perfil_osv_v1_com_auditoria(self):
        from inventario.aplicacao.scanner_osv import VERSAO_PURL_OSV, VERSAO_PURL_OSV_ANTERIOR
        from inventario.models import RegistroAuditoria
        doc = {'results': [{'packages': [{'package': {'name': '@scope/lib', 'version': '1', 'ecosystem': 'npm',
                                                      'purl': 'pkg:npm/%40scope/lib@1'},
            'vulnerabilities': [{'id': 'CVE-2021-44228', 'aliases': []}]}]}]}
        bruto = json.dumps(doc).encode()
        relatorio, _ = gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario, formato='osv', observado_em='2026-11-01T12:00:00Z')
        meta = IdentificadoresArquivoScanner.objects.get()
        dados_antigos = {'estado': 'analisado', 'achados': {'0': {'purls': [], 'ausentes': 0, 'nao_suportadas': 1, 'excedidas': False}}}
        IdentificadoresArquivoScanner.objects.filter(pk=meta.pk).update(versao=VERSAO_PURL_OSV_ANTERIOR, dados=dados_antigos)
        self.assertEqual(consultar(self.usuario, relatorio, 0, meta.arquivo.sha256_arquivo, self.i)['estado'], 'indisponivel')
        with patch('inventario.aplicacao.scanner.registrar_evento', side_effect=RuntimeError('falha')):
            with self.assertRaises(RuntimeError):
                gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario, formato='osv', observado_em='2026-11-01T12:00:00Z')
        meta.refresh_from_db()
        self.assertEqual(meta.versao, VERSAO_PURL_OSV_ANTERIOR)
        gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario, formato='osv', observado_em='2026-11-01T12:00:00Z')
        meta.refresh_from_db()
        self.assertEqual(meta.versao, VERSAO_PURL_OSV)
        self.assertEqual(meta.dados['achados']['0']['purls'], ['pkg:npm/%40scope/lib@1'])
        self.assertTrue(RegistroAuditoria.objects.filter(acao='IMPORTAR_SCANNER', detalhes__identificadores_atualizados=True).exists())
        gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario, formato='osv', observado_em='2026-11-01T12:00:00Z')
        self.assertEqual(IdentificadoresArquivoScanner.objects.count(), 1)
        self.assertEqual(RegistroAuditoria.objects.filter(acao='IMPORTAR_SCANNER', detalhes__identificadores_atualizados=True).count(), 1)

    def test_reimportacao_nao_sobrescreve_perfil_osv_desconhecido(self):
        doc = {'results': [{'packages': [{'package': {'name': 'lib', 'version': '1', 'ecosystem': 'PyPI', 'purl': 'pkg:pypi/lib@1'},
            'vulnerabilities': [{'id': 'CVE-2021-44228', 'aliases': []}]}]}]}
        bruto = json.dumps(doc).encode()
        relatorio, _ = gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario, formato='osv', observado_em='2026-11-01T12:00:00Z')
        meta = IdentificadoresArquivoScanner.objects.get()
        IdentificadoresArquivoScanner.objects.filter(pk=meta.pk).update(versao='osv.futuro/9', dados={'outro': 'formato'})
        gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario, formato='osv', observado_em='2026-11-01T12:00:00Z')
        meta.refresh_from_db()
        self.assertEqual((meta.versao, meta.dados), ('osv.futuro/9', {'outro': 'formato'}))
        self.assertEqual(consultar(self.usuario, relatorio, 0, meta.arquivo.sha256_arquivo, self.i)['estado'], 'nao_coletado')

    def test_osv_reimportado_invalida_contexto_historico_da_decisao(self):
        from inventario.aplicacao.scanner import revisar
        self.i.software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe', purl='pkg:pypi/lib@1')
        self.i.save()
        doc = {'results': [{'packages': [{'package': {'name': 'lib', 'version': '1', 'ecosystem': 'PyPI', 'purl': 'pkg:pypi/lib@1'},
            'vulnerabilities': [{'id': 'CVE-2021-44228', 'aliases': []}]}]}]}
        bruto = json.dumps(doc).encode()
        relatorio, _ = gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario,
                              formato='osv', observado_em='2026-11-01T12:00:00Z')
        arquivo = relatorio.arquivos_origem.get()
        IdentificadoresArquivoScanner.objects.filter(arquivo=arquivo).delete()
        revisar(relatorio.pk, 0, 'APLICAVEL', 'Analisar componente', self.usuario)
        url = reverse('scanner_revisao', args=[relatorio.pk, 0])
        pagina = self.client.get(url)
        token = pagina.context['decisao_form'].initial['contexto_identidade']
        gravar(self.a.pk, 'osv', 'origem', bruto, self.usuario,
               formato='osv', observado_em='2026-11-01T12:00:00Z')
        resposta = self.client.post(url, {'acao': 'decidir', 'revisao_id': relatorio.revisoes.first().pk,
            'incidencia_id': self.i.pk, 'decisao': 'TRATAR', 'justificativa': 'Analisar',
            'arquivo_sha256': arquivo.sha256_arquivo, 'confirmar': 'on', 'contexto_identidade': token})
        self.assertContains(resposta, 'A identidade ou a seleção mudou')
        self.assertContains(resposta, 'PURL declarada coincide exatamente')


@skipUnless(connection.vendor == 'postgresql', 'Exige PostgreSQL descartável para concorrência real.')
class ConcorrenciaIdentificadores(BancoTesteComBackup):
    def test_importacoes_osv_concorrentes_preservam_um_perfil_por_arquivo(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import close_old_connections, connections
        from inventario.aplicacao.scanner_osv import VERSAO_PURL_OSV
        doc = {'results': [{'packages': [{'package': {'name': 'lib', 'version': '1', 'ecosystem': 'PyPI', 'purl': 'pkg:pypi/lib@1'},
            'vulnerabilities': [{'id': 'CVE-2021-44228', 'aliases': []}]}]}]}
        bruto, espera = json.dumps(doc).encode(), Barrier(2)

        def tentativa(_):
            close_old_connections()
            try:
                usuario = get_user_model().objects.get(pk=self.usuario.pk)
                espera.wait(timeout=10)
                relatorio, novo = gravar(self.a.pk, 'escopo', 'origem', bruto, usuario,
                                          formato='osv', observado_em='2026-11-01T12:00:00Z')
                return relatorio.pk, novo
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(tentativa, range(2)))
        self.assertEqual(resultados[0][0], resultados[1][0])
        self.assertEqual(sorted(novo for _, novo in resultados), [False, True])
        metadados = IdentificadoresArquivoScanner.objects.get()
        self.assertEqual(metadados.versao, VERSAO_PURL_OSV)
        self.assertEqual(metadados.dados['achados']['0']['purls'], ['pkg:pypi/lib@1'])

    def test_importacoes_concorrentes_preservam_uma_identidade_por_arquivo(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import close_old_connections, connections
        doc = {'SchemaVersion': 2, 'CreatedAt': '2026-11-01T12:00:00Z', 'Results': [
            {'Target': 'imagem', 'Vulnerabilities': [{'VulnerabilityID': 'CVE-2021-44228', 'PkgName': 'lib',
                'InstalledVersion': '1', 'PkgIdentifier': {'PURL': 'pkg:pypi/lib@1'}}]}]}
        bruto = json.dumps(doc).encode()
        espera = Barrier(2)

        def tentativa(_):
            close_old_connections()
            try:
                usuario = get_user_model().objects.get(pk=self.usuario.pk)
                espera.wait(timeout=10)
                relatorio, novo = gravar(self.a.pk, 'escopo', 'origem', bruto, usuario)
                return relatorio.pk, novo
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(tentativa, range(2)))
        self.assertEqual(resultados[0][0], resultados[1][0])
        self.assertEqual(sorted(novo for _, novo in resultados), [False, True])
        self.assertEqual(IdentificadoresArquivoScanner.objects.count(), 1)
