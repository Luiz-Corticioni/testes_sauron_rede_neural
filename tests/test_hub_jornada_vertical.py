import json

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from inventario.models import CenarioFinanceiro, MembroPerimetro, PerimetroRelacoes, RelatorioScanner, ServicoNegocio
from .base import BancoTeste


class JornadaVerticalHubTeste(BancoTeste):
    def test_ativo_evidencia_fila_servico_e_cenario_compartilham_contexto_sem_automatizar_decisao(self):
        perimetro = PerimetroRelacoes.objects.create(nome='jornada-hub', descricao='Sintético',
            criada_por=self.usuario, atualizada_por=self.usuario)
        MembroPerimetro.objects.create(perimetro=perimetro, ativo=self.a)
        servico = ServicoNegocio.objects.create(nome='Serviço da jornada', descricao='Sintético', responsavel='Equipe',
            impacto_interrupcao='Hipotético', criticidade=3, perimetro=perimetro, criado_por=self.usuario)
        cliente = Client(enforce_csrf_checks=True)
        self.autenticar(self.usuario, cliente)
        ficha = cliente.get(reverse('detalhe_ativo', args=[self.a.pk]))
        self.assertContains(ficha, reverse('scanner_importar') + '?ativo=' + self.a.pk)
        form = cliente.get(reverse('scanner_importar'), {'ativo': self.a.pk, 'formato': 'trivy'})
        self.assertEqual(form.context['form']['ativo'].value(), self.a.pk)
        csrf = cliente.cookies['csrftoken'].value
        dados = {'ativo': self.a.pk, 'formato': 'trivy', 'escopo': 'imagem de laboratório',
                 'origem': 'Exemplo sintético', 'csrfmiddlewaretoken': csrf}
        documento = {'SchemaVersion': 2, 'CreatedAt': '2026-01-01T12:00:00Z', 'Results': [
            {'Vulnerabilities': [{'VulnerabilityID': self.v.cve_id, 'PkgName': 'lib-exemplo', 'InstalledVersion': '1'}]}]}

        def arquivo():
            return SimpleUploadedFile('relatorio.json', json.dumps(documento).encode(), content_type='application/json')

        previa = cliente.post(reverse('scanner_importar'), dados | {'arquivo': arquivo()})
        self.assertEqual(previa.status_code, 200)
        self.assertFalse(RelatorioScanner.objects.exists())
        confirmacao = previa.context['form'].initial['confirmacao']
        gravacao = cliente.post(reverse('scanner_importar'), dados | {'arquivo': arquivo(), 'confirmacao': confirmacao})
        relatorio = RelatorioScanner.objects.get()
        self.assertRedirects(gravacao, reverse('scanner_detalhe', args=[relatorio.pk]))
        detalhe = cliente.get(reverse('scanner_detalhe', args=[relatorio.pk]))
        self.assertContains(detalhe, reverse('servico_negocio', args=[servico.pk]))
        revisao = cliente.get(reverse('scanner_revisao', args=[relatorio.pk, 0]))
        self.assertContains(revisao, reverse('fila_decisoes') + '?incidencia=' + self.i.pk)
        fila = cliente.get(reverse('fila_decisoes'), {'incidencia': self.i.pk, 'servico': servico.pk})
        self.assertEqual([item['incidencia'].pk for item in fila.context['itens']], [self.i.pk])
        self.i.refresh_from_db()
        self.assertEqual(self.i.status, 'ABERTA')
        self.assertFalse(CenarioFinanceiro.objects.exists())
        financeiro = cliente.get(reverse('cenario_financeiro_novo'), {'ativo': self.a.pk})
        self.assertEqual(financeiro.context['form']['ativo'].value(), self.a.pk)
        self.assertFalse(CenarioFinanceiro.objects.exists())
