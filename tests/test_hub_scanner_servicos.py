import json

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.urls import reverse

from inventario.aplicacao.documentos import LEITURA as LEITURA_DOCUMENTOS
from inventario.aplicacao.scanner import gravar
from inventario.models import MembroPerimetro, PerimetroRelacoes, ServicoNegocio
from .base import BancoTeste


class ScannerServicosHubTeste(BancoTeste):
    def setUp(self):
        super().setUp()
        relatorio = {'SchemaVersion': 2, 'CreatedAt': '2026-01-01T12:00:00Z', 'Results': []}
        self.relatorio = gravar(self.a.pk, 'teste', 'laboratório', json.dumps(relatorio).encode(), self.usuario)[0]
        self.perimetro = PerimetroRelacoes.objects.create(nome='perimetro-hub', descricao='Teste',
            criada_por=self.usuario, atualizada_por=self.usuario)
        MembroPerimetro.objects.create(perimetro=self.perimetro, ativo=self.a)
        self.servico = ServicoNegocio.objects.create(nome='Serviço do ativo', descricao='Teste', responsavel='Equipe',
            impacto_interrupcao='Declarado', criticidade=2, perimetro=self.perimetro, criado_por=self.usuario)

    def test_relatorio_conecta_ativo_e_servico_sem_inferir_impacto(self):
        pagina = self.client.get(reverse('scanner_detalhe', args=[self.relatorio.pk]))
        self.assertContains(pagina, reverse('detalhe_ativo', args=[self.a.pk]))
        self.assertContains(pagina, reverse('servico_negocio', args=[self.servico.pk]))
        self.assertContains(pagina, 'não confirma que o serviço foi examinado ou afetado')
        MembroPerimetro.objects.filter(perimetro=self.perimetro, ativo=self.a).delete()
        pagina = self.client.get(reverse('scanner_detalhe', args=[self.relatorio.pk]))
        self.assertNotContains(pagina, self.servico.nome)
        self.assertContains(pagina, 'não comprova ausência de dependência')

    def test_servicos_nao_aparecem_sem_permissoes_de_contexto(self):
        usuario = get_user_model().objects.create_user('scanner-sem-servicos')
        codigos = [p.split('.')[1] for p in LEITURA_DOCUMENTOS]
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario', codename__in=codigos))
        self.autenticar(usuario)
        pagina = self.client.get(reverse('scanner_detalhe', args=[self.relatorio.pk]))
        self.assertEqual(pagina.status_code, 200)
        self.assertNotContains(pagina, self.servico.nome)
        self.assertIsNone(pagina.context['servicos_associados'])

    def test_lista_de_servicos_informa_truncamento(self):
        ServicoNegocio.objects.bulk_create([ServicoNegocio(nome=f'Serviço extra {i:02}', descricao='Teste',
            responsavel='Equipe', impacto_interrupcao='Declarado', criticidade=2,
            perimetro=self.perimetro, criado_por=self.usuario) for i in range(20)])
        pagina = self.client.get(reverse('scanner_detalhe', args=[self.relatorio.pk]))
        self.assertEqual(len(pagina.context['servicos_associados']), 20)
        self.assertContains(pagina, 'Existem outros serviços além dos 20 exibidos')
