from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.urls import reverse
from django.utils import timezone

from inventario.aplicacao.relacoes import salvar_relacao
from inventario.models import MembroPerimetro, PerimetroRelacoes, ServicoNegocio
from .base import BancoTeste


class GrafoServicosTeste(BancoTeste):
    def setUp(self):
        super().setUp()
        hoje = timezone.localdate()
        self.relacao = salvar_relacao({'origem_id': self.a.pk, 'destino_id': self.b.pk, 'tipo': 'REDE', 'escopo': 'laboratorio',
            'protocolo': 'tcp', 'porta': 443, 'principal': '', 'privilegio': '', 'fonte': 'Teste',
            'evidencia': 'Relação declarada para o ensaio.', 'observada_em': hoje,
            'revisar_em': hoje + timedelta(days=30), 'vigente': True}, self.usuario)
        perimetro = PerimetroRelacoes.objects.create(nome='perimetro-servico', descricao='Teste',
            criada_por=self.usuario, atualizada_por=self.usuario)
        MembroPerimetro.objects.create(perimetro=perimetro, ativo=self.b)
        self.servico = ServicoNegocio.objects.create(nome='Serviço reservado', descricao='Teste', responsavel='Equipe',
            impacto_interrupcao='Teste', criticidade=3, perimetro=perimetro, criado_por=self.usuario)

    def consulta(self, **kwargs):
        return {'tipo': 'REDE', 'escopo': 'laboratorio', 'origem': self.a.pk, 'limite': 50, **kwargs}

    def test_intersecao_respeita_cenario_e_contexto_declarado(self):
        resposta = self.client.get(reverse('grafo_relacoes'), self.consulta())
        self.assertContains(resposta, 'Serviço reservado')
        self.assertContains(resposta, reverse('relacao', args=[self.relacao.pk]))
        self.assertContains(resposta, '1 destino(s) exibido(s) no perímetro')
        resposta = self.client.get(reverse('grafo_relacoes'), self.consulta(remover_ativo=self.b.pk))
        self.assertNotContains(resposta, 'Serviço reservado')
        self.assertContains(resposta, 'não prova ausência de impacto')

    def test_sem_permissao_nao_exibe_nome_nem_quantidade_de_servicos(self):
        usuario = get_user_model().objects.create_user('leitor-grafo')
        usuario.user_permissions.add(*Permission.objects.filter(content_type__app_label='inventario',
            codename__in=['view_ativo', 'view_relacaoativos']))
        self.autenticar(usuario)
        resposta = self.client.get(reverse('grafo_relacoes'), self.consulta())
        self.assertEqual(resposta.status_code, 200)
        self.assertNotContains(resposta, 'Serviço reservado')
        self.assertNotContains(resposta, 'Serviços associados aos destinos exibidos')

    def test_limites_de_destinos_e_de_servicos_sao_explicitos(self):
        from inventario.aplicacao.contexto_grafo_servicos import contexto_servicos
        ServicoNegocio.objects.bulk_create([
            ServicoNegocio(nome=f'Serviço {i:02}', descricao='Teste', responsavel='Equipe',
                impacto_interrupcao='Teste', criticidade=2, perimetro=self.servico.perimetro, criado_por=self.usuario)
            for i in range(51)
        ])
        contexto = contexto_servicos(self.usuario, {'itens': [{'id': self.b.pk}], 'limitado': True})
        self.assertEqual(len(contexto['servicos']), 50)
        self.assertTrue(contexto['servicos_limitados'])
        self.assertTrue(contexto['destinos_limitados'])
