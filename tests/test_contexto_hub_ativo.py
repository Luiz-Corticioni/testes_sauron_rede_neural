from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.urls import reverse

from inventario.models import MembroPerimetro, PerimetroRelacoes, ServicoNegocio
from .base import BancoTeste


class ContextoHubAtivoTeste(BancoTeste):
    def setUp(self):
        super().setUp()
        perimetro = PerimetroRelacoes.objects.create(nome='servico-ativo-lab', descricao='Teste',
            criada_por=self.usuario, atualizada_por=self.usuario)
        MembroPerimetro.objects.create(perimetro=perimetro, ativo=self.a)
        self.servico = ServicoNegocio.objects.create(nome='Serviço associado reservado', descricao='Teste',
            responsavel='Equipe', impacto_interrupcao='Teste', criticidade=3, perimetro=perimetro, criado_por=self.usuario)

    def test_ficha_conecta_servico_e_investigacao_com_aviso(self):
        resposta = self.client.get(reverse('detalhe_ativo', args=[self.a.pk]))
        self.assertContains(resposta, reverse('servico_negocio', args=[self.servico.pk]))
        self.assertContains(resposta, reverse('investigacoes_lista', args=[self.i.pk]))
        self.assertContains(resposta, 'associação não comprova impacto')
        outra = self.client.get(reverse('detalhe_ativo', args=[self.b.pk]))
        self.assertNotContains(outra, self.servico.nome)

    def test_ficha_abre_importacao_com_ativo_pre_selecionado(self):
        from inventario.models import RelatorioScanner
        ficha = self.client.get(reverse('detalhe_ativo', args=[self.a.pk]))
        self.assertContains(ficha, reverse('scanner_importar') + '?ativo=' + self.a.pk)
        antes = RelatorioScanner.objects.count()
        resposta = self.client.get(reverse('scanner_importar'), {'ativo': self.a.pk})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.context['form']['ativo'].value(), self.a.pk)
        self.assertEqual(RelatorioScanner.objects.count(), antes)

    def test_importacao_recusa_contexto_invalido_e_parametro_nao_substitui_post(self):
        for parametro in ('naoexiste', '', 'x' * 100):
            with self.subTest(parametro=parametro):
                resposta = self.client.get(reverse('scanner_importar'), {'ativo': parametro})
                self.assertContains(resposta, 'Ativo informado não encontrado ou inválido')
                self.assertIsNone(resposta.context['form']['ativo'].value())
        resposta = self.client.post(reverse('scanner_importar') + '?ativo=' + self.a.pk, {'ativo': self.b.pk})
        self.assertEqual(resposta.context['form']['ativo'].value(), self.b.pk)

    def test_formato_e_ativo_podem_ser_sugeridos_sem_afetar_o_post(self):
        resposta = self.client.get(reverse('scanner_importar'), {'ativo': self.a.pk, 'formato': 'osv'})
        self.assertEqual(resposta.context['form']['ativo'].value(), self.a.pk)
        self.assertEqual(resposta.context['form']['formato'].value(), 'osv')
        resposta = self.client.get(reverse('scanner_importar'), {'formato': 'outro'})
        self.assertContains(resposta, 'Formato informado inválido')
        resposta = self.client.post(reverse('scanner_importar') + '?formato=osv', {'formato': 'grype'})
        self.assertEqual(resposta.context['form']['formato'].value(), 'grype')

    def test_ativo_abre_cenario_financeiro_com_contexto_sem_criar_registro(self):
        from inventario.models import CenarioFinanceiro
        ficha = self.client.get(reverse('detalhe_ativo', args=[self.a.pk]))
        self.assertContains(ficha, reverse('cenario_financeiro_novo') + '?ativo=' + self.a.pk)
        antes = CenarioFinanceiro.objects.count()
        resposta = self.client.get(reverse('cenario_financeiro_novo'), {'ativo': self.a.pk})
        self.assertEqual(resposta.context['form']['ativo'].value(), self.a.pk)
        self.assertEqual(CenarioFinanceiro.objects.count(), antes)
        resposta = self.client.post(reverse('cenario_financeiro_novo') + '?ativo=' + self.a.pk, {'ativo': self.b.pk})
        self.assertEqual(resposta.context['form']['ativo'].value(), self.b.pk)
        self.assertEqual(CenarioFinanceiro.objects.count(), antes)

    def test_contexto_invalido_ou_repetido_nao_seleciona_ativo(self):
        for rota in ('scanner_importar', 'cenario_financeiro_novo'):
            for query in ('?ativo=naoexiste', '?ativo=' + self.a.pk + '&ativo=' + self.b.pk):
                with self.subTest(rota=rota, query=query):
                    resposta = self.client.get(reverse(rota) + query)
                    self.assertContains(resposta, 'Ativo informado não encontrado ou inválido')
                    self.assertIsNone(resposta.context['form']['ativo'].value())

    def test_sem_permissao_financeira_ficha_nao_oferece_novo_cenario(self):
        usuario = get_user_model().objects.create_user('leitor-sem-financeiro')
        usuario.user_permissions.add(Permission.objects.get(content_type__app_label='inventario', codename='view_ativo'))
        self.autenticar(usuario)
        ficha = self.client.get(reverse('detalhe_ativo', args=[self.a.pk]))
        self.assertNotContains(ficha, reverse('cenario_financeiro_novo'))
        self.assertEqual(self.client.get(reverse('cenario_financeiro_novo'), {'ativo': self.a.pk}).status_code, 403)

    def test_sem_permissoes_de_importacao_ficha_nao_oferece_atalho(self):
        usuario = get_user_model().objects.create_user('leitor-sem-importacao')
        usuario.user_permissions.add(Permission.objects.get(content_type__app_label='inventario', codename='view_ativo'))
        self.autenticar(usuario)
        ficha = self.client.get(reverse('detalhe_ativo', args=[self.a.pk]))
        self.assertNotContains(ficha, reverse('scanner_importar'))
        self.assertEqual(self.client.get(reverse('scanner_importar'), {'ativo': self.a.pk}).status_code, 403)

    def test_sem_permissoes_nao_expoe_associacao_nem_investigacao(self):
        usuario = get_user_model().objects.create_user('leitor-ativo-hub')
        usuario.user_permissions.add(*Permission.objects.filter(content_type__app_label='inventario',
            codename__in=['view_ativo', 'view_incidencia', 'view_vulnerabilidade']))
        self.autenticar(usuario)
        resposta = self.client.get(reverse('detalhe_ativo', args=[self.a.pk]))
        self.assertEqual(resposta.status_code, 200)
        self.assertNotContains(resposta, self.servico.nome)
        self.assertNotContains(resposta, reverse('investigacoes_lista', args=[self.i.pk]))

    def test_avisa_quando_a_lista_e_limitada(self):
        ServicoNegocio.objects.bulk_create([ServicoNegocio(nome=f'Serviço {i:02}', descricao='Teste', responsavel='Equipe',
            impacto_interrupcao='Teste', criticidade=2, perimetro=self.servico.perimetro, criado_por=self.usuario)
            for i in range(21)])
        resposta = self.client.get(reverse('detalhe_ativo', args=[self.a.pk]))
        self.assertEqual(len(resposta.context['servicos_associados']), 20)
        self.assertContains(resposta, 'Exibidos os primeiros 20 serviços')
