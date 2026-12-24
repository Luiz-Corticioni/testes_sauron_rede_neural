import json
from unittest.mock import patch
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test import Client
from django.urls import reverse

from inventario.aplicacao.decisao_achado_scanner import decidir
from inventario.aplicacao.scanner import gravar, revisar
from inventario.infraestrutura.auditoria import verificar_cadeia
from inventario.models import ArquivoRelatorioScanner, DecisaoAchadoScanner, Incidencia, RegistroAuditoria, Vulnerabilidade
from .base import BancoTeste, BancoTesteComBackup


class DecisaoAchadoScannerTeste(BancoTeste):
    def setUp(self):
        super().setUp()
        doc = {'SchemaVersion': 2, 'CreatedAt': '2026-11-01T12:00:00Z', 'Results': [
            {'Target': 'lab', 'Vulnerabilities': [{'VulnerabilityID': 'CVE-2021-44228',
                                                   'PkgName': 'lib', 'InstalledVersion': '1'}]}]}
        self.relatorio, _ = gravar(self.a.pk, 'escopo', 'fonte', json.dumps(doc).encode(), self.usuario)
        revisar(self.relatorio.pk, 0, 'APLICAVEL', 'Evidência revisada', self.usuario)
        self.revisao = self.relatorio.revisoes.get()
        self.hash_arquivo = self.relatorio.arquivos_origem.get().sha256_arquivo

    def decidir(self, *args, **kwargs):
        kwargs.setdefault('arquivo_sha256', self.hash_arquivo)
        return decidir(*args, **kwargs)

    def contexto_web(self, arquivo=None, incidencia=None):
        url = reverse('scanner_revisao', args=[self.relatorio.pk, 0])
        resposta = self.client.get(url, {'arquivo': self.hash_arquivo if arquivo is None else arquivo,
                                         'incidencia': self.i.pk if incidencia is None else incidencia})
        return resposta.context['decisao_form'].initial['contexto_identidade']

    def test_decisao_liga_revisao_e_incidencia_sem_alterar_estado(self):
        antes = Incidencia.objects.get(pk=self.i.pk).status
        registro = self.decidir(self.usuario, self.revisao.pk, self.i.pk, False, 'TRATAR', 'Encaminhar à equipe')
        repetido = self.decidir(self.usuario, self.revisao.pk, self.i.pk, False, 'TRATAR', 'Encaminhar à equipe')
        self.assertEqual(repetido.pk, registro.pk)
        self.assertEqual(DecisaoAchadoScanner.objects.count(), 1)
        self.assertEqual(Incidencia.objects.get(pk=self.i.pk).status, antes)
        self.assertEqual(RegistroAuditoria.objects.filter(acao='DECIDIR_ACHADO_SCANNER').count(), 1)
        self.assertTrue(verificar_cadeia(False)['integra'])
        with self.assertRaises(ValidationError):
            self.decidir(self.usuario, self.revisao.pk, self.i.pk, False, 'INVESTIGAR', 'Outra decisão')

    def test_sugerida_so_com_cve_cadastrada_e_ativa(self):
        self.i.delete()
        registro = self.decidir(self.usuario, self.revisao.pk, '', True, 'TRATAR', 'Verificar componente')
        self.assertEqual(registro.incidencia.status, 'SUGERIDA')
        self.assertIsNone(registro.incidencia.software_id)
        self.assertEqual(registro.incidencia.ativo_id, self.a.pk)
        self.assertEqual(registro.incidencia.vulnerabilidade.cve_id, 'CVE-2021-44228')

    def test_inconsistencias_permissao_e_revisao_antiga_sao_recusadas(self):
        with self.assertRaises(ValidationError):
            self.decidir(self.usuario, self.revisao.pk, self.i.pk, False, 'NAO_APLICAVEL', 'Motivo')
        outra = Incidencia.objects.exclude(pk=self.i.pk).get()
        with self.assertRaises(ValidationError):
            self.decidir(self.usuario, self.revisao.pk, outra.pk, False, 'TRATAR', 'Motivo')
        mesmo_cve_outro_ativo = Incidencia.objects.create(id='INC-OUTRO-ATIVO', ativo=self.b, vulnerabilidade=self.v)
        with self.assertRaises(ValidationError):
            self.decidir(self.usuario, self.revisao.pk, mesmo_cve_outro_ativo.pk, False, 'TRATAR', 'Motivo')
        outra_cve_mesmo_ativo = Incidencia.objects.create(id='INC-OUTRA-CVE', ativo=self.a, vulnerabilidade=self.w)
        with self.assertRaises(ValidationError):
            self.decidir(self.usuario, self.revisao.pk, outra_cve_mesmo_ativo.pk, False, 'TRATAR', 'Motivo')
        sem = get_user_model().objects.create_user('sem-decidir-scanner')
        with self.assertRaises(PermissionDenied):
            self.decidir(sem, self.revisao.pk, self.i.pk, False, 'TRATAR', 'Motivo')
        revisar(self.relatorio.pk, 0, 'INCONCLUSIVO', 'Precisa de mais evidência', self.usuario)
        with self.assertRaises(ValidationError):
            self.decidir(self.usuario, self.revisao.pk, self.i.pk, False, 'TRATAR', 'Motivo')
        self.assertFalse(DecisaoAchadoScanner.objects.exists())

    def test_criar_sugestao_exige_cve_no_catalogo_e_ativo_operacional(self):
        self.i.delete()
        Vulnerabilidade.objects.filter(pk=self.v.pk).update(cve_id=None)
        with self.assertRaisesMessage(ValidationError, 'Cadastre primeiro a CVE'):
            self.decidir(self.usuario, self.revisao.pk, '', True, 'TRATAR', 'Verificar')
        Vulnerabilidade.objects.filter(pk=self.v.pk).update(cve_id='CVE-2021-44228')
        self.a.status = 'INATIVO'
        self.a.save()
        with self.assertRaisesMessage(ValidationError, 'ativo ou em manutenção'):
            self.decidir(self.usuario, self.revisao.pk, '', True, 'TRATAR', 'Verificar')
        self.assertFalse(DecisaoAchadoScanner.objects.exists())
        self.assertFalse(Incidencia.objects.filter(ativo=self.a, vulnerabilidade=self.v).exists())

    def test_criar_sugestao_recusa_cve_ambigua_em_cadastros_legados(self):
        self.i.delete()
        legado = Vulnerabilidade.objects.create(id='VUL-LEGADA', descricao='Legado', categoria='RCE', cvss=5)
        Vulnerabilidade.objects.filter(pk=legado.pk).update(cve_id='cve-2021-44228')
        with self.assertRaisesMessage(ValidationError, 'mais de um cadastro para esta CVE'):
            self.decidir(self.usuario, self.revisao.pk, '', True, 'TRATAR', 'Revisar cadastro')
        self.assertFalse(Incidencia.objects.filter(ativo=self.a, vulnerabilidade__cve_id__iexact='CVE-2021-44228').exists())
        self.assertFalse(DecisaoAchadoScanner.objects.exists())

    def test_hash_deve_pertencer_ao_relatorio_ou_ser_legado_sem_hash(self):
        for valor in ('', 'a' * 64, 'z' * 64, 'a' * 65):
            with self.subTest(hash=valor), self.assertRaises(ValidationError):
                decidir(self.usuario, self.revisao.pk, self.i.pk, False, 'TRATAR', 'Motivo', valor)
        self.relatorio.arquivos_origem.all().delete()
        registro = decidir(self.usuario, self.revisao.pk, self.i.pk, False, 'TRATAR', 'Legado sem arquivo', '')
        self.assertIsNone(registro.arquivo)

    def test_achados_corrompidos_nao_geram_decisao(self):
        type(self.relatorio).objects.filter(pk=self.relatorio.pk).update(achados={})
        with self.assertRaisesMessage(ValidationError, 'achado não está disponível'):
            self.decidir(self.usuario, self.revisao.pk, self.i.pk, False, 'TRATAR', 'Motivo')
        self.assertFalse(DecisaoAchadoScanner.objects.exists())

    def test_web_exige_hash_escolhido_quando_ha_mais_de_um_arquivo(self):
        bruto = {'SchemaVersion': 2, 'CreatedAt': '2026-11-01T12:00:00Z', 'Results': [
            {'Target': 'lab', 'Vulnerabilities': [{'VulnerabilityID': 'CVE-2021-44228',
                                                   'PkgName': 'lib', 'InstalledVersion': '1'}]}]}
        mesmo, novo = gravar(self.a.pk, 'escopo', 'fonte', json.dumps(bruto, indent=2).encode(), self.usuario)
        self.assertFalse(novo)
        self.assertEqual(mesmo.pk, self.relatorio.pk)
        url = reverse('scanner_revisao', args=[self.relatorio.pk, 0])
        self.assertEqual(self.client.get(url).context['decisao_form'].initial['arquivo_sha256'], '')
        dados = {'acao': 'decidir', 'revisao_id': self.revisao.pk, 'incidencia_id': self.i.pk,
                 'decisao': 'TRATAR', 'justificativa': 'Revisar arquivo', 'confirmar': 'on',
                 'contexto_identidade': self.contexto_web(arquivo='')}
        pagina = self.client.post(url, dados)
        self.assertContains(pagina, 'Selecione o hash de um arquivo registrado')
        self.assertFalse(DecisaoAchadoScanner.objects.exists())
        self.assertEqual(self.client.post(url, dados | {'arquivo_sha256': self.hash_arquivo,
            'contexto_identidade': self.contexto_web()}).status_code, 302)
        self.assertEqual(DecisaoAchadoScanner.objects.get().arquivo.sha256_arquivo, self.hash_arquivo)

    def test_selecao_paginada_de_arquivo_retorna_a_revisao_sem_gravar(self):
        for numero in range(26):
            ArquivoRelatorioScanner.objects.create(relatorio=self.relatorio, sha256_arquivo=f'{numero:064x}',
                                                   recebido_por=self.usuario)
        url = reverse('scanner_revisao', args=[self.relatorio.pk, 0])
        arquivos = reverse('scanner_arquivos', args=[self.relatorio.pk])
        pagina = self.client.get(url)
        self.assertContains(pagina, f'{arquivos}?achado=0')
        segunda = self.client.get(arquivos, {'achado': '0', 'page': '2'})
        self.assertContains(segunda, f'{url}?arquivo={self.hash_arquivo}')
        selecionada = self.client.get(url, {'arquivo': self.hash_arquivo})
        self.assertEqual(selecionada.context['decisao_form'].initial['arquivo_sha256'], self.hash_arquivo)
        self.assertFalse(DecisaoAchadoScanner.objects.exists())
        self.assertContains(self.client.get(arquivos, {'achado': '0'}), 'achado=0')
        self.assertNotContains(self.client.get(arquivos, {'achado': '999'}), 'Escolher este arquivo')
        self.assertNotContains(self.client.get(arquivos, {'achado': '9' * 5000}), 'Escolher este arquivo')
        self.assertEqual(self.client.post(url, {'acao': 'decidir', 'revisao_id': self.revisao.pk,
            'incidencia_id': self.i.pk, 'decisao': 'TRATAR', 'justificativa': 'Arquivo revisado',
            'arquivo_sha256': self.hash_arquivo, 'confirmar': 'on', 'contexto_identidade': self.contexto_web()}).status_code, 302)
        self.assertEqual(DecisaoAchadoScanner.objects.get().arquivo.sha256_arquivo, self.hash_arquivo)

    def test_selecao_de_arquivo_nao_concede_permissao_de_revisao(self):
        usuario = get_user_model().objects.create_user('leitor-arquivos')
        from inventario.aplicacao.documentos import LEITURA
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario',
            codename__in=[nome.split('.')[1] for nome in LEITURA]))
        self.autenticar(usuario)
        pagina = self.client.get(reverse('scanner_arquivos', args=[self.relatorio.pk]), {'achado': '0'})
        self.assertEqual(pagina.status_code, 200)
        self.assertNotContains(pagina, 'Escolher este arquivo')
        self.assertEqual(self.client.get(reverse('scanner_revisao', args=[self.relatorio.pk, 0])).status_code, 403)

    def test_falha_auditoria_reverte_decisao_e_nova_incidencia(self):
        self.i.delete()
        with patch('inventario.aplicacao.decisao_achado_scanner.registrar_evento', side_effect=RuntimeError('falha')):
            with self.assertRaises(RuntimeError):
                self.decidir(self.usuario, self.revisao.pk, '', True, 'TRATAR', 'Verificar')
        self.assertFalse(DecisaoAchadoScanner.objects.exists())
        self.assertFalse(Incidencia.objects.filter(ativo=self.a, vulnerabilidade=self.v).exists())

    def test_fluxo_web_vincula_exibe_na_investigacao_e_indica_revisao_posterior(self):
        url = reverse('scanner_revisao', args=[self.relatorio.pk, 0])
        dados = {'acao': 'decidir', 'revisao_id': self.revisao.pk, 'incidencia_id': self.i.pk,
                 'decisao': 'TRATAR', 'justificativa': 'Componente exige análise', 'arquivo_sha256': self.hash_arquivo, 'confirmar': 'on',
                 'contexto_identidade': self.contexto_web()}
        self.assertContains(self.client.get(url), 'Decisão de triagem vinculada à evidência')
        self.assertEqual(self.client.post(url, dados).status_code, 302)
        registro = DecisaoAchadoScanner.objects.get()
        pagina = self.client.get(reverse('investigacoes_lista', args=[self.i.pk]))
        self.assertContains(pagina, 'Componente exige análise')
        self.assertContains(pagina, self.hash_arquivo)
        self.assertContains(pagina, reverse('scanner_detalhe', args=[self.relatorio.pk]))
        historico_url = reverse('scanner_historico', args=[self.relatorio.pk, self.revisao.indice])
        self.assertContains(pagina, historico_url)
        self.assertEqual(self.client.get(historico_url).status_code, 200)
        self.assertContains(pagina, 'Não comprovam exploração')
        self.assertEqual(registro.autor_id, self.usuario.pk)
        revisar(self.relatorio.pk, 0, 'INCONCLUSIVO', 'Necessária nova análise', self.usuario)
        pagina = self.client.get(reverse('investigacoes_lista', args=[self.i.pk]))
        self.assertContains(pagina, 'revisão posterior disponível; reavalie')
        self.assertEqual(self.client.post(url, dados).status_code, 200)
        self.assertEqual(DecisaoAchadoScanner.objects.count(), 1)

    def test_web_recusa_contexto_alterado_e_permite_revisar_novamente(self):
        from inventario.models import Software
        software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe', purl='pkg:pypi/lib@1')
        self.i.software = software
        self.i.save()
        url = reverse('scanner_revisao', args=[self.relatorio.pk, 0])
        dados = {'acao': 'decidir', 'revisao_id': self.revisao.pk, 'incidencia_id': self.i.pk,
                 'decisao': 'TRATAR', 'justificativa': 'Revisar componente', 'arquivo_sha256': self.hash_arquivo,
                 'confirmar': 'on', 'contexto_identidade': self.contexto_web()}
        Software.objects.filter(pk=software.pk).update(purl='pkg:generic/lib@1')
        resposta = self.client.post(url, dados)
        self.assertContains(resposta, 'A identidade ou a seleção mudou')
        self.assertFalse(DecisaoAchadoScanner.objects.exists())
        novo_token = resposta.context['decisao_form'].data['contexto_identidade']
        self.assertEqual(self.client.post(url, dados | {'contexto_identidade': novo_token}).status_code, 302)

    def test_web_recusa_decisao_quando_sbom_vinculada_muda(self):
        from inventario.aplicacao.documentos import importar
        from inventario.models import Software
        from tests.test_documentos_componentes import sbom
        software = Software.objects.create(ativo=self.a, nome='lib', versao='1', fornecedor='Equipe', purl='pkg:pypi/lib@1')
        self.i.software = software
        self.i.save()
        url = reverse('scanner_revisao', args=[self.relatorio.pk, 0])
        dados = {'acao': 'decidir', 'revisao_id': self.revisao.pk, 'incidencia_id': self.i.pk,
                 'decisao': 'TRATAR', 'justificativa': 'Revisar SBOM', 'arquivo_sha256': self.hash_arquivo,
                 'confirmar': 'on', 'contexto_identidade': self.contexto_web()}
        documento = sbom()
        documento['components'][0].update(name='lib', version='1', purl='pkg:pypi/lib@1')
        importar(self.a.pk, json.dumps(documento).encode(), self.usuario, 'escopo SBOM', 'origem', aplicar=True)
        resposta = self.client.post(url, dados)
        self.assertContains(resposta, 'A identidade ou a seleção mudou')
        self.assertContains(resposta, 'declaração desta CVE vinculada ao componente')
        self.assertFalse(DecisaoAchadoScanner.objects.exists())

    def test_web_recusa_token_modificado_e_arquivo_diferente(self):
        url = reverse('scanner_revisao', args=[self.relatorio.pk, 0])
        outro = ArquivoRelatorioScanner.objects.create(relatorio=self.relatorio, sha256_arquivo='a' * 64,
                                                       recebido_por=self.usuario)
        dados = {'acao': 'decidir', 'revisao_id': self.revisao.pk, 'incidencia_id': self.i.pk,
                 'decisao': 'TRATAR', 'justificativa': 'Verificar arquivo', 'arquivo_sha256': self.hash_arquivo,
                 'confirmar': 'on', 'contexto_identidade': self.contexto_web()}
        self.assertContains(self.client.post(url, dados | {'contexto_identidade': 'invalido'}), 'Confira novamente a identidade')
        self.assertContains(self.client.post(url, dados | {'arquivo_sha256': outro.sha256_arquivo}), 'A identidade ou a seleção mudou')
        self.assertFalse(DecisaoAchadoScanner.objects.exists())

    def test_web_recusa_troca_de_incidencia_e_contexto_expirado(self):
        vulnerabilidade = Vulnerabilidade.objects.create(id='VUL-LEGADA', descricao='Legado', categoria='RCE', cvss=5)
        Vulnerabilidade.objects.filter(pk=vulnerabilidade.pk).update(cve_id='cve-2021-44228')
        outra = Incidencia.objects.create(id='INC-LEGADA', ativo=self.a, vulnerabilidade=vulnerabilidade)
        url = reverse('scanner_revisao', args=[self.relatorio.pk, 0])
        dados = {'acao': 'decidir', 'revisao_id': self.revisao.pk, 'incidencia_id': self.i.pk,
                 'decisao': 'TRATAR', 'justificativa': 'Revisar incidência', 'arquivo_sha256': self.hash_arquivo,
                 'confirmar': 'on', 'contexto_identidade': self.contexto_web()}
        self.assertContains(self.client.post(url, dados | {'incidencia_id': outra.pk}), 'A identidade ou a seleção mudou')
        from django.core import signing
        with patch('django.core.signing.time.time', return_value=signing.time.time() + 1801):
            self.assertContains(self.client.post(url, dados), 'Confira novamente a identidade')
        self.assertFalse(DecisaoAchadoScanner.objects.exists())

    def test_web_nao_aceita_contexto_assinado_para_outro_usuario(self):
        url = reverse('scanner_revisao', args=[self.relatorio.pk, 0])
        dados = {'acao': 'decidir', 'revisao_id': self.revisao.pk, 'incidencia_id': self.i.pk,
                 'decisao': 'TRATAR', 'justificativa': 'Revisar', 'arquivo_sha256': self.hash_arquivo,
                 'confirmar': 'on', 'contexto_identidade': self.contexto_web()}
        outro = get_user_model().objects.create_superuser('outra-revisora', 'outra@example.org', 'senha-teste-123')
        self.autenticar(outro)
        self.assertContains(self.client.post(url, dados), 'A identidade ou a seleção mudou')
        self.assertFalse(DecisaoAchadoScanner.objects.exists())

    def test_web_cria_sugestao_e_exige_confirmacao(self):
        self.i.delete()
        url = reverse('scanner_revisao', args=[self.relatorio.pk, 0])
        dados = {'acao': 'decidir', 'revisao_id': self.revisao.pk, 'incidencia_id': '',
                 'criar_sugestao': 'on', 'decisao': 'TRATAR', 'justificativa': 'Validar', 'arquivo_sha256': self.hash_arquivo,
                 'contexto_identidade': self.contexto_web(incidencia='')}
        self.assertEqual(self.client.post(url, dados).status_code, 200)
        self.assertFalse(DecisaoAchadoScanner.objects.exists())
        self.assertEqual(self.client.post(url, dados | {'confirmar': 'on'}).status_code, 302)
        self.assertEqual(DecisaoAchadoScanner.objects.get().incidencia.status, 'SUGERIDA')

    def test_web_exige_csrf_para_decisao(self):
        cliente = Client(enforce_csrf_checks=True)
        self.autenticar(self.usuario, cliente)
        dados = {'acao': 'decidir', 'revisao_id': self.revisao.pk, 'arquivo_sha256': self.hash_arquivo,
                 'incidencia_id': self.i.pk, 'decisao': 'TRATAR', 'justificativa': 'Teste', 'confirmar': 'on'}
        self.assertEqual(cliente.post(reverse('scanner_revisao', args=[self.relatorio.pk, 0]), dados).status_code, 403)
        self.assertFalse(DecisaoAchadoScanner.objects.exists())

    def test_investigacao_nao_exibe_evidencia_sem_permissao_de_software(self):
        self.decidir(self.usuario, self.revisao.pk, self.i.pk, False, 'TRATAR', 'Justificativa privada')
        usuario = get_user_model().objects.create_user('investigador-sem-scanner')
        nomes = ['view_incidencia', 'view_ativo', 'view_vulnerabilidade', 'view_investigacao', 'view_registroinvestigacao']
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=nomes))
        self.autenticar(usuario)
        pagina = self.client.get(reverse('investigacoes_lista', args=[self.i.pk]))
        self.assertEqual(pagina.status_code, 200)
        self.assertNotContains(pagina, 'Justificativa privada')

    def test_leitor_de_evidencia_abre_historico_sem_permissao_de_revisar(self):
        from inventario.aplicacao.documentos import LEITURA as LEITURA_DOCUMENTOS
        from inventario.aplicacao.investigacoes import LEITURA as LEITURA_INVESTIGACOES
        self.decidir(self.usuario, self.revisao.pk, self.i.pk, False, 'TRATAR', 'Decisão de teste')
        usuario = get_user_model().objects.create_user('leitor-jornada')
        nomes = {p.split('.')[1] for p in (*LEITURA_DOCUMENTOS, *LEITURA_INVESTIGACOES)}
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=nomes))
        self.autenticar(usuario)
        pagina = self.client.get(reverse('investigacoes_lista', args=[self.i.pk]))
        historico = reverse('scanner_historico', args=[self.relatorio.pk, self.revisao.indice])
        self.assertContains(pagina, historico)
        resposta = self.client.get(historico)
        self.assertContains(resposta, 'Detalhes das revisões exigem permissões adicionais')
        self.assertEqual(self.client.get(reverse('scanner_revisao', args=[self.relatorio.pk, self.revisao.indice])).status_code, 403)

    def test_fila_exibe_decisao_historica_e_respeita_permissao(self):
        self.decidir(self.usuario, self.revisao.pk, self.i.pk, False, 'TRATAR', 'Contexto restrito')
        url = reverse('fila_decisoes')
        pagina = self.client.get(url, {'q': self.i.pk})
        self.assertContains(pagina, 'Última decisão histórica de scanner: Encaminhar para tratamento')
        self.assertContains(pagina, reverse('scanner_detalhe', args=[self.relatorio.pk]))
        self.assertNotContains(pagina, 'Contexto restrito')
        revisar(self.relatorio.pk, 0, 'INCONCLUSIVO', 'Novo exame', self.usuario)
        self.assertContains(self.client.get(url, {'q': self.i.pk}), 'revisão posterior; reavalie')
        leitor = get_user_model().objects.create_user('fila-sem-documentos')
        nomes = ['view_incidencia', 'view_ativo', 'view_vulnerabilidade']
        leitor.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=nomes))
        self.autenticar(leitor)
        pagina = self.client.get(url, {'q': self.i.pk})
        self.assertNotContains(pagina, 'Última decisão histórica de scanner')
        self.assertNotContains(pagina, reverse('scanner_detalhe', args=[self.relatorio.pk]))

    def test_investigacao_adverte_quando_contexto_posterior_diverge(self):
        self.decidir(self.usuario, self.revisao.pk, self.i.pk, False, 'TRATAR', 'Conferido')
        Vulnerabilidade.objects.filter(pk=self.v.pk).update(cve_id='CVE-2021-99999')
        pagina = self.client.get(reverse('investigacoes_lista', args=[self.i.pk]))
        self.assertContains(pagina, 'contexto atual diverge do vínculo; reavalie')
        fila = self.client.get(reverse('fila_decisoes'), {'q': self.i.pk})
        self.assertContains(fila, 'contexto atual diverge do vínculo; reavalie')
        with patch('inventario.web.views_fila_decisoes.LIMITE_RELATORIOS_CONTEXTO', 0):
            fila = self.client.get(reverse('fila_decisoes'), {'q': self.i.pk})
        self.assertContains(fila, 'contexto não verificado nesta página')
        self.assertNotContains(fila, 'contexto atual diverge do vínculo')


@skipUnless(connection.vendor == 'postgresql', 'Exige PostgreSQL descartável para concorrência real.')
class ConcorrenciaDecisaoAchado(BancoTesteComBackup):
    def test_duplo_envio_e_idempotente_sob_concorrencia(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import close_old_connections, connections
        doc = {'SchemaVersion': 2, 'CreatedAt': '2026-11-01T12:00:00Z', 'Results': [
            {'Target': 'lab', 'Vulnerabilities': [{'VulnerabilityID': 'CVE-2021-44228',
                                                   'PkgName': 'lib', 'InstalledVersion': '1'}]}]}
        relatorio, _ = gravar(self.a.pk, 'escopo', 'fonte', json.dumps(doc).encode(), self.usuario)
        revisar(relatorio.pk, 0, 'APLICAVEL', 'Revisado', self.usuario)
        revisao_id = relatorio.revisoes.get().pk
        arquivo_hash = relatorio.arquivos_origem.get().sha256_arquivo
        espera = Barrier(2)

        def tentativa(_):
            close_old_connections()
            try:
                usuario = get_user_model().objects.get(pk=self.usuario.pk)
                espera.wait(timeout=10)
                return decidir(usuario, revisao_id, self.i.pk, False, 'TRATAR', 'Mesmo pedido', arquivo_hash).pk
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            ids = list(executor.map(tentativa, range(2)))
        self.assertEqual(ids[0], ids[1])
        self.assertEqual(DecisaoAchadoScanner.objects.count(), 1)
        self.assertEqual(RegistroAuditoria.objects.filter(acao='DECIDIR_ACHADO_SCANNER').count(), 1)
