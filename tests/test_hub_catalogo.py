from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import override_settings
from django.urls import reverse

from .base import BancoTeste


class CatalogoHubTeste(BancoTeste):
    def test_catalogo_exibe_ultima_tentativa_por_provedor_sem_contato_externo(self):
        from unittest.mock import patch
        from inventario.models import Incidencia, TicketRemediacao
        TicketRemediacao.objects.create(incidencia=self.i, provedor='jira', estado='CRIADO', solicitado_por=self.usuario)
        TicketRemediacao.objects.create(incidencia=self.i, provedor='glpi', estado='INCERTO', solicitado_por=self.usuario)
        outra = Incidencia.objects.get(ativo=self.b)
        ultima = TicketRemediacao.objects.create(incidencia=outra, provedor='jira', estado='ENVIANDO', solicitado_por=self.usuario)
        anterior = TicketRemediacao.objects.count()
        with patch('inventario.aplicacao.tickets.adaptador', side_effect=AssertionError('Sem conexão')):
            pagina = self.client.get(reverse('hub_catalogo'))
        itens = {item['titulo']: item for item in pagina.context['integracoes']}
        self.assertEqual(itens['Jira']['tentativa'].pk, ultima.pk)
        self.assertEqual(itens['Jira']['tentativa'].estado, 'ENVIANDO')
        self.assertEqual(itens['GLPI']['tentativa'].estado, 'INCERTO')
        self.assertContains(pagina, 'resultado incerto exige verificação humana')
        self.assertContains(pagina, reverse('ticket_remediacao', args=[self.i.pk]))
        self.assertEqual(TicketRemediacao.objects.count(), anterior)

    def test_catalogo_nao_exibe_tentativas_sem_permissao_de_chamados(self):
        from inventario.models import TicketRemediacao
        TicketRemediacao.objects.create(incidencia=self.i, provedor='jira', estado='INCERTO', solicitado_por=self.usuario)
        usuario = get_user_model().objects.create_user('sem-acesso-a-chamados')
        usuario.user_permissions.add(Permission.objects.get(content_type__app_label='inventario', codename='view_ativo'))
        self.autenticar(usuario)
        pagina = self.client.get(reverse('hub_catalogo'))
        self.assertNotContains(pagina, 'Última tentativa local registrada')
        self.assertNotContains(pagina, reverse('ticket_remediacao', args=[self.i.pk]))

    def test_ultimos_eventos_sao_limitados_ao_fluxo_e_nao_indicam_saude(self):
        from inventario.infraestrutura.auditoria import registrar_evento, usar_usuario
        with usar_usuario(self.usuario):
            registrar_evento('IMPORTAR_SCANNER', 'RelatorioScanner', '1', {})
            registrar_evento('FALHA_SCANNER', 'ImportacaoScanner', 'lote', {})
            registrar_evento('IMPORTAR_OBSERVACOES', 'ObservacaoImportada', 'lote', {})
            registrar_evento('IMPORTAR_SCANNER', 'OutraEntidade', '1', {})
        from inventario.models import RegistroAuditoria
        quantidade_antes = RegistroAuditoria.objects.count()
        pagina = self.client.get(reverse('hub_catalogo'))
        self.assertEqual(RegistroAuditoria.objects.count(), quantidade_antes)
        itens = {item['nome']: item for item in pagina.context['historico_fontes']}
        self.assertEqual(itens['Scanner']['resultado'], 'Falha registrada')
        self.assertEqual(itens['Observações']['resultado'], 'Importação confirmada')
        self.assertContains(pagina, 'Resumo por fluxo, não por fornecedor')
        self.assertContains(pagina, 'não comprovam a situação atual')

    def test_resumo_exige_auditoria_e_permissao_de_cada_fonte(self):
        from inventario.aplicacao.documentos import LEITURA as DOCUMENTOS
        usuario = get_user_model().objects.create_user('auditor-resumo')
        codigos = [p.split('.')[1] for p in DOCUMENTOS] + ['view_registroauditoria']
        usuario.user_permissions.add(*Permission.objects.filter(content_type__app_label='inventario', codename__in=codigos))
        self.autenticar(usuario)
        pagina = self.client.get(reverse('hub_catalogo'))
        self.assertEqual([item['nome'] for item in pagina.context['historico_fontes']], ['Scanner'])
        self.assertContains(pagina, 'nenhum evento disponível')
        usuario.user_permissions.remove(Permission.objects.get(content_type__app_label='inventario', codename='view_registroauditoria'))
        pagina = self.client.get(reverse('hub_catalogo'))
        self.assertEqual(pagina.context['historico_fontes'], [])
        self.assertNotContains(pagina, 'Últimos eventos de importação registrados')

    def test_auditor_sem_acesso_a_fontes_mantem_link_de_historico_vazio(self):
        usuario = get_user_model().objects.create_user('auditor-sem-fontes')
        usuario.user_permissions.add(Permission.objects.get(content_type__app_label='inventario', codename='view_registroauditoria'))
        self.autenticar(usuario)
        pagina = self.client.get(reverse('hub_catalogo'))
        self.assertEqual(pagina.context['historico_fontes'], [])
        self.assertContains(pagina, reverse('hub_historico_importacoes'))

    def test_percursos_ligam_areas_existentes_sem_prometer_automatizacao(self):
        pagina = self.client.get(reverse('hub_catalogo'))
        percursos = pagina.context['percursos']
        self.assertEqual([p['titulo'] for p in percursos], ['Evidência até decisão', 'Contexto até análise'])
        self.assertContains(pagina, 'não é transferida automaticamente')
        for nome in ('Trivy', 'OSV-Scanner', 'Grype'):
            self.assertContains(pagina, nome)
        for percurso in percursos:
            for etapa in percurso['etapas']:
                with self.subTest(etapa=etapa['titulo']):
                    self.assertIsNotNone(etapa['rota'])
                    self.assertContains(pagina, reverse(etapa['rota']))
                    self.assertEqual(self.client.get(reverse(etapa['rota'])).status_code, 200)

    def test_catalogo_identifica_cada_perfil_e_abre_formulario_correspondente(self):
        from inventario.dominio.contrato_scanner import PERFIS_SCANNER
        from inventario.web.views_scanner import ScannerForm
        pagina = self.client.get(reverse('hub_catalogo'))
        self.assertEqual(list(ScannerForm.base_fields['formato'].choices),
                         [(perfil.codigo, f'{perfil.nome} JSON') for perfil in PERFIS_SCANNER])
        for perfil in PERFIS_SCANNER:
            with self.subTest(perfil=perfil.codigo):
                url = reverse('scanner_importar') + '?formato=' + perfil.codigo
                self.assertContains(pagina, url)
                resposta = self.client.get(url)
                self.assertEqual(resposta.context['form']['formato'].value(), perfil.codigo)
        self.assertContains(pagina, 'Comparação entre relatórios ainda não está disponível')

    def test_cada_etapa_visivel_abre_com_as_permissoes_declaradas(self):
        from inventario.hub.modulos import PERCURSOS, percursos_visiveis
        for numero, (titulo, _, etapas) in enumerate(PERCURSOS):
            for indice, (nome, _, rota, permissoes) in enumerate(etapas):
                with self.subTest(percurso=titulo, etapa=nome):
                    usuario = get_user_model().objects.create_user(f'percurso-{numero}-{indice}')
                    codigos = [p.split('.', 1)[1] for p in permissoes]
                    usuario.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario',
                                                                           codename__in=codigos))
                    self.autenticar(usuario)
                    exibidos = [etapa['rota'] for percurso in percursos_visiveis(usuario)
                                for etapa in percurso['etapas'] if etapa['rota']]
                    self.assertIn(rota, exibidos)
                    self.assertEqual(self.client.get(reverse(rota)).status_code, 200)

    def test_percurso_parcial_informa_etapas_indisponiveis_sem_link(self):
        usuario = get_user_model().objects.create_user('leitor-percurso')
        usuario.user_permissions.add(Permission.objects.get(content_type__app_label='inventario', codename='view_ativo'))
        self.autenticar(usuario)
        pagina = self.client.get(reverse('hub_catalogo'))
        self.assertEqual([p['titulo'] for p in pagina.context['percursos']], ['Evidência até decisão'])
        etapas = pagina.context['percursos'][0]['etapas']
        self.assertEqual([e['rota'] for e in etapas], ['ativos', None, None, None])
        self.assertContains(pagina, 'acesso indisponível para esta conta')
        self.assertNotContains(pagina, reverse('scanner_importar'))
        self.assertNotContains(pagina, reverse('fila_decisoes'))

    def test_tela_de_entrada_apresenta_identidade_escolhida(self):
        self.client.logout()
        pagina = self.client.get(reverse('entrar'))
        self.assertContains(pagina, 'Acesso ao Alethion')
        self.assertContains(pagina, 'alethion-selo-claro.svg')

    def test_areas_nomeadas_apontam_para_telas_acessiveis(self):
        pagina = self.client.get(reverse('hub_catalogo'))
        modulos = pagina.context['modulos']
        self.assertEqual([m['nome'] for m in modulos],
            ['Skopos', 'Atlas', 'Lumen', 'Krisis', 'Mneme', 'Nexus', 'Tyche', 'Praxis', 'Logos', 'Lab', 'Core'])
        self.assertContains(pagina, 'Alethion')
        self.assertContains(pagina, 'alethion-selo-claro.svg')
        for modulo in modulos:
            with self.subTest(area=modulo['slug']):
                destino = reverse('hub_modulo', args=[modulo['slug']])
                self.assertContains(pagina, destino)
                resposta = self.client.get(destino)
                self.assertContains(resposta, modulo['funcao'])
                self.assertEqual(resposta['Cache-Control'], 'no-store')
                self.assertEqual(self.client.post(destino).status_code, 405)
        self.assertEqual(self.client.get(reverse('hub_modulo', args=['inexistente'])).status_code, 404)
        rotas = {a['rota'] for modulo in modulos for a in modulo['acessos']}
        for rota in rotas:
            with self.subTest(rota=rota):
                resposta = self.client.get(reverse(rota))
                self.assertEqual(resposta.status_code, 200, rota)

    @override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=False,
        SAURON_TICKETS_JIRA_ENABLED=False, SAURON_TICKETS_GLPI_ENABLED=True)
    def test_estados_sao_configuracao_e_links_apontam_para_areas_reais(self):
        pagina = self.client.get(reverse('hub_catalogo'))
        self.assertEqual(pagina.status_code, 200)
        self.assertEqual(pagina['Cache-Control'], 'no-store')
        self.assertContains(pagina, 'Importação offline desativada')
        self.assertContains(pagina, 'Habilitado na configuração')
        self.assertContains(pagina, 'não comprova credenciais válidas')
        self.assertContains(pagina, 'Última tentativa local registrada: nenhuma disponível')
        self.assertContains(pagina, reverse('scanner_importar'))
        self.assertContains(pagina, reverse('grafo_relacoes'))
        self.assertEqual(self.client.post(reverse('hub_catalogo')).status_code, 405)

    def test_permissoes_escondem_areas_e_estados_de_integracao(self):
        usuario = get_user_model().objects.create_user('leitor-hub')
        usuario.user_permissions.add(Permission.objects.get(content_type__app_label='inventario', codename='view_ativo'))
        self.autenticar(usuario)
        pagina = self.client.get(reverse('hub_catalogo'))
        self.assertContains(pagina, reverse('ativos'))
        self.assertNotContains(pagina, 'Jira')
        self.assertNotContains(pagina, 'Wazuh')
        self.assertNotContains(pagina, reverse('scanner_importar'))
        self.assertNotContains(pagina, reverse('grafo_relacoes'))
        self.assertEqual([m['nome'] for m in pagina.context['modulos']], ['Atlas', 'Core'])
        self.assertEqual(self.client.get(reverse('hub_modulo', args=['tyche'])).status_code, 404)
        for modulo in pagina.context['modulos']:
            for acesso in modulo['acessos']:
                with self.subTest(rota=acesso['rota']):
                    self.assertEqual(self.client.get(reverse(acesso['rota'])).status_code, 200)

    def test_investigacao_e_acessivel_pela_incidencia_so_com_permissao(self):
        destino = reverse('investigacoes_lista', args=[self.i.pk])
        self.assertContains(self.client.get(reverse('incidencias')), destino)
        usuario = get_user_model().objects.create_user('leitor-incidencias')
        usuario.user_permissions.add(Permission.objects.get(content_type__app_label='inventario', codename='view_incidencia'))
        self.autenticar(usuario)
        self.assertNotContains(self.client.get(reverse('incidencias')), destino)
        self.assertEqual(self.client.get(destino).status_code, 403)

    @override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=True)
    def test_mostra_habilitacao_sem_inferir_conectividade(self):
        pagina = self.client.get(reverse('hub_catalogo'))
        self.assertContains(pagina, 'Importação offline habilitada')
        self.assertContains(pagina, 'não comprova conexão nem homologação externa')
