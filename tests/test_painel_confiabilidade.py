from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import override_settings
from django.utils import timezone

from inventario.models import Incidencia, MembroPerimetro, ObservacaoEPSS, ObservacaoImportada, PerimetroRelacoes, RelatorioScanner, ServicoNegocio
from .base import BancoTeste


class PainelConfiabilidade(BancoTeste):
    def setUp(self):
        super().setUp()
        data = timezone.now().date()
        observacao = ObservacaoEPSS.objects.create(cve_id=self.v.cve_id, data=data, epss=0.2,
            percentil=0.5, assinatura='a' * 64)
        self.v.epss, self.v.epss_data, self.v.epss_observacao = 0.2, data, observacao
        self.v.save()
        self.w.cve_id = 'CVE-2024-0002'
        self.w.save()
        self.relatorio = RelatorioScanner.objects.create(ativo=self.a, escopo='interno', origem='Fonte privada',
            observado_em=timezone.now()-timedelta(days=20), sha256='b' * 64, achados=[], importado_por=self.usuario)

    def servico(self):
        perimetro = PerimetroRelacoes.objects.create(nome='Perímetro de teste', descricao='Teste',
            criada_por=self.usuario, atualizada_por=self.usuario)
        MembroPerimetro.objects.create(perimetro=perimetro, ativo=self.a)
        return ServicoNegocio.objects.create(nome='Serviço de teste', descricao='Teste', responsavel='Equipe',
            impacto_interrupcao='Teste', criticidade=2, perimetro=perimetro, criado_por=self.usuario)

    def test_fila_filtrada_separa_global_recorte_e_data_sem_rede(self):
        Incidencia.objects.create(id='INC-REPETIDA', ativo=self.b, vulnerabilidade=self.v)
        with patch('inventario.infraestrutura.cve_client._baixar_json', side_effect=AssertionError('rede proibida')):
            resposta = self.client.get('/fila-decisoes/', {'q': self.i.pk})
        painel = resposta.context['confiabilidade_fontes']
        self.assertEqual(painel['fontes']['epss']['total'], 2)
        self.assertEqual(painel['epss_recorte']['total'], 1)
        self.assertEqual(painel['epss_recorte']['recentes'], 1)
        self.assertEqual(painel['scanner_recorte']['ativos_recorte'], 1)
        self.assertEqual(painel['scanner_recorte']['ativos_com_relatorio'], 1)
        self.assertEqual(painel['scanner_recorte']['total'], 1)
        self.assertContains(resposta, 'NVD — amostra global')
        self.assertContains(resposta, 'não confirma cobertura')
        self.assertEqual(resposta['Cache-Control'], 'no-store')
        todos = self.client.get('/fila-decisoes/').context['confiabilidade_fontes']
        self.assertEqual(todos['epss_recorte']['total'], 2)
        self.assertEqual(todos['scanner_recorte']['ativos_recorte'], 2)

    def test_falha_da_tentativa_nao_apaga_o_cache_local(self):
        from inventario.infraestrutura.estado_consultas_fontes import registrar_estado
        registrar_estado('epss', 'falha')
        pagina = self.client.get('/fontes/')
        self.assertEqual(pagina['Cache-Control'], 'no-store')
        self.assertContains(pagina, 'falha de rede ou resposta')
        self.assertEqual(pagina.context['confiabilidade_fontes']['fontes']['epss']['recentes'], 1)
        self.assertContains(pagina, 'Uma falha na última tentativa pode coexistir com dados locais anteriores')

    def test_recorte_vazio_e_dados_incoerentes_nao_sao_tratados_como_seguros(self):
        vazio = self.client.get('/fila-decisoes/', {'q': 'SEM-INCIDENCIA'})
        painel = vazio.context['confiabilidade_fontes']
        self.assertEqual(painel['epss_recorte']['total'], 0)
        self.assertEqual(painel['scanner_recorte']['ativos_recorte'], 0)
        self.assertContains(vazio, 'Uma CVE sem observação coerente não é risco zero')
        type(self.v).objects.filter(pk=self.v.pk).update(epss=0.9)
        painel = self.client.get('/fila-decisoes/', {'q': self.i.pk}).context['confiabilidade_fontes']
        self.assertEqual(painel['epss_recorte']['recentes'], 0)
        self.assertEqual(painel['epss_recorte']['sem_dados_coerentes'], 1)

    def test_atualidade_da_fonte_nao_altera_ordenacao_da_fila(self):
        from inventario.infraestrutura.estado_consultas_fontes import registrar_estado
        anterior = [i['incidencia'].pk for i in self.client.get('/fila-decisoes/').context['itens']]
        registrar_estado('epss', 'falha')
        depois = [i['incidencia'].pk for i in self.client.get('/fila-decisoes/').context['itens']]
        self.assertEqual(anterior, depois)

    def test_relatorio_com_data_futura_exige_revisao(self):
        RelatorioScanner.objects.filter(pk=self.relatorio.pk).update(observado_em=timezone.now()+timedelta(days=1))
        pagina = self.client.get('/fila-decisoes/', {'q': self.i.pk})
        self.assertTrue(pagina.context['confiabilidade_fontes']['scanner_recorte']['observacao_futura'])
        self.assertContains(pagina, 'A observação mais recente tem data futura')

    @override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=False)
    def test_wazuh_e_scanner_informam_contexto_global_sem_inferir_saude(self):
        from inventario.infraestrutura.estado_consultas_fontes import registrar_estado
        registrar_estado('scanner', 'falha')
        ObservacaoImportada.objects.create(formato='wazuh', tipo='ALERTA', identidade_fonte='teste',
            versao_fonte='1', identificador='c' * 64, conteudo_sha256='d' * 64,
            observado_em=timezone.now()-timedelta(days=1), dados={'agente_id': '001'}, recebido_por=self.usuario)
        pagina = self.client.get('/fila-decisoes/')
        painel = pagina.context['confiabilidade_fontes']
        self.assertEqual(painel['wazuh']['total'], 1)
        self.assertFalse(painel['wazuh']['habilitado'])
        self.assertContains(pagina, 'Importação de observações: desativada')
        self.assertContains(pagina, 'falha de processamento ou gravação')
        self.assertContains(pagina, 'Não é possível inferir se pertence a este recorte')
        self.assertContains(pagina, 'não confirmam coleta contínua')

    def test_servico_usa_recorte_proprio_e_carrega_diagnostico_uma_vez(self):
        from inventario.aplicacao.estado_fontes import resumo_fontes
        servico = self.servico()
        with patch('inventario.aplicacao.estado_fontes.resumo_fontes', wraps=resumo_fontes) as chamada:
            resposta = self.client.get(f'/servicos-negocio/{servico.pk}/')
        self.assertEqual(chamada.call_count, 1)
        painel = resposta.context['confiabilidade_fontes']
        self.assertEqual(painel['epss_recorte']['total'], 1)
        self.assertEqual(painel['epss_recorte']['recentes'], 1)
        self.assertEqual(painel['scanner_recorte']['ativos_recorte'], 1)
        self.assertContains(resposta, 'inclusive encerradas')

    def test_permissoes_nao_revelam_dados_de_scanner_ou_incidencias(self):
        from inventario.aplicacao.cobertura import LEITURA
        servico = self.servico()
        usuario = get_user_model().objects.create_user('leitor-limitado', password='senha-teste-123')
        codigos = [p.split('.')[1] for p in LEITURA] + ['view_serviconegocio']
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=codigos))
        self.autenticar(usuario)
        pagina = self.client.get(f'/servicos-negocio/{servico.pk}/')
        self.assertEqual(pagina.status_code, 200)
        self.assertNotContains(pagina, 'Confiabilidade das fontes')
        self.assertNotContains(pagina, 'Fonte privada')
        usuario.user_permissions.add(*Permission.objects.filter(content_type__app_label='inventario',
            codename__in=['view_incidencia', 'view_vulnerabilidade']))
        self.autenticar(get_user_model().objects.get(pk=usuario.pk))
        pagina = self.client.get(f'/servicos-negocio/{servico.pk}/')
        self.assertContains(pagina, 'Confiabilidade das fontes')
        self.assertNotContains(pagina, 'Relatórios de scanner no recorte')
        fila = self.client.get('/fila-decisoes/')
        self.assertEqual(fila.status_code, 200)
        self.assertNotContains(fila, 'Relatórios de scanner no recorte')
        self.assertNotContains(fila, 'Wazuh — importação offline global')
        usuario.user_permissions.add(Permission.objects.get(content_type__app_label='inventario',
            codename='view_observacaoimportada'))
        self.autenticar(get_user_model().objects.get(pk=usuario.pk))
        self.assertNotContains(self.client.get('/fila-decisoes/'), 'Wazuh — importação offline global')
