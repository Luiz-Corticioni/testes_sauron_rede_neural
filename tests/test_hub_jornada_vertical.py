import json

from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from inventario.models import CenarioFinanceiro, MembroPerimetro, PerimetroRelacoes, RelatorioScanner, ServicoNegocio
from .base import BancoTeste


class JornadaVerticalHubTeste(BancoTeste):
    def test_perfis_acessam_evidencia_e_revisao_conforme_suas_funcoes(self):
        from inventario.aplicacao.decisao_achado_scanner import decidir
        from inventario.aplicacao.scanner import gravar, revisar
        documento = {'SchemaVersion': 2, 'CreatedAt': '2026-01-01T12:00:00Z', 'Results': [
            {'Vulnerabilities': [{'VulnerabilityID': self.v.cve_id, 'PkgName': 'lib', 'InstalledVersion': '1'}]}]}
        relatorio, _ = gravar(self.a.pk, 'teste', 'sintético', json.dumps(documento).encode(), self.usuario)
        revisar(relatorio.pk, 0, 'APLICAVEL', 'Revisão sintética', self.usuario)
        revisao = relatorio.revisoes.get()
        arquivo = relatorio.arquivos_origem.get().sha256_arquivo
        decidir(self.usuario, revisao.pk, self.i.pk, False, 'TRATAR', 'Decisão sintética', arquivo)
        call_command('configurar_grupos', verbosity=0)
        for grupo, pode_revisar in [('Gerentes', True), ('Operadores', False), ('Auditores', False)]:
            with self.subTest(grupo=grupo):
                usuario = get_user_model().objects.create_user('jornada-' + grupo.lower())
                usuario.groups.add(Group.objects.get(name=grupo))
                self.autenticar(usuario)
                pagina = self.client.get(reverse('investigacoes_lista', args=[self.i.pk]))
                historico = reverse('scanner_historico', args=[relatorio.pk, 0])
                self.assertContains(pagina, historico)
                self.assertEqual(self.client.get(historico).status_code, 200)
                self.assertEqual(self.client.get(reverse('scanner_revisao', args=[relatorio.pk, 0])).status_code,
                                 200 if pode_revisar else 403)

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
        revisao_url = reverse('scanner_revisao', args=[relatorio.pk, 0])
        revisao_gravada = cliente.post(revisao_url, {'acao': 'revisar', 'classificacao': 'APLICAVEL',
            'justificativa': 'Revisão sintética', 'csrfmiddlewaretoken': csrf})
        self.assertEqual(revisao_gravada.status_code, 302)
        revisao_atual = relatorio.revisoes.get()
        pagina_decisao = cliente.get(revisao_url, {'incidencia': self.i.pk})
        inicial = pagina_decisao.context['decisao_form'].initial
        arquivo_hash = relatorio.arquivos_origem.get().sha256_arquivo
        decisao = cliente.post(revisao_url, {'acao': 'decidir', 'revisao_id': revisao_atual.pk,
            'incidencia_id': self.i.pk, 'decisao': 'TRATAR', 'justificativa': 'Decisão sintética',
            'arquivo_sha256': arquivo_hash, 'contexto_identidade': inicial['contexto_identidade'],
            'confirmar': 'on', 'csrfmiddlewaretoken': csrf})
        self.assertEqual(decisao.status_code, 302)
        investigacoes = cliente.get(reverse('investigacoes_lista', args=[self.i.pk]))
        self.assertContains(investigacoes, reverse('scanner_historico', args=[relatorio.pk, 0]))
        self.assertContains(investigacoes, reverse('fila_decisoes') + '?incidencia=' + self.i.pk)
        self.assertContains(investigacoes, 'Decisão sintética')
        fila = cliente.get(reverse('fila_decisoes'), {'incidencia': self.i.pk, 'servico': servico.pk})
        self.assertEqual([item['incidencia'].pk for item in fila.context['itens']], [self.i.pk])
        self.i.refresh_from_db()
        self.assertEqual(self.i.status, 'ABERTA')
        self.assertFalse(CenarioFinanceiro.objects.exists())
        financeiro = cliente.get(reverse('cenario_financeiro_novo'), {'ativo': self.a.pk})
        self.assertEqual(financeiro.context['form']['ativo'].value(), self.a.pk)
        self.assertFalse(CenarioFinanceiro.objects.exists())
