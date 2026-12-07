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
