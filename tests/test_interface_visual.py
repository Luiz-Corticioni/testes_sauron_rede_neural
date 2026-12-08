"""Contrato da interface: navegação, permissões e estados compreensíveis."""
from html.parser import HTMLParser
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import override_settings
from django.urls import reverse
from .base import BancoTeste


class InterfaceVisual(BancoTeste):
    def test_selo_preserva_indice_e_substitui_a_forma_antiga(self):
        for rota in ('dashboard', 'prioridades'):
            with self.subTest(rota=rota):
                resposta = self.client.get(reverse(rota))
                self.assertContains(resposta, 'class="selo-base"')
                self.assertContains(resposta, 'data-global-index')
                self.assertContains(resposta, 'Índice global: média')
                self.assertNotContains(resposta, 'class="eye-slit"')

    def test_recorte_filtra_dados_sem_mutar_cache_global(self):
        resposta = self.client.get(reverse('dashboard'), {'severidade': 'critica'})
        self.assertEqual(resposta.status_code, 200)
        recorte = resposta.context['recorte']
        self.assertTrue(recorte['ativo'])
        self.assertIn(self.a.pk, recorte['grafico']['ids_ativos'])
        self.assertEqual(recorte['total_ativos'], 1)
        self.assertContains(resposta, 'O índice acima permanece global')
        normal = self.client.get(reverse('dashboard'))
        self.assertFalse(normal.context['recorte']['ativo'])
        self.assertEqual(normal.context['total_ativos'], 2)
        self.assertEqual(self.client.get(reverse('dashboard'), {'severidade': 'inválida'}).status_code, 400)

    def test_linha_do_tempo_exige_auditoria(self):
        from inventario.models import RegistroAuditoria
        RegistroAuditoria.objects.create(acao='CRIAR', entidade='Ativo', entidade_id='marco-teste')
        RegistroAuditoria.objects.create(acao='ALTERAR', entidade='Incidencia', entidade_id='alteracao-teste')
        resposta = self.client.get(reverse('dashboard'))
        self.assertContains(resposta, 'marco-teste')
        self.assertContains(resposta, 'alteracao-teste')
        usuario = get_user_model().objects.create_user('leitor-timeline', password='senha-teste-123')
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario',
            codename__in=['view_ativo', 'view_vulnerabilidade', 'view_incidencia', 'view_dependencia']))
        self.autenticar(usuario)
        resposta = self.client.get(reverse('dashboard'))
        self.assertNotContains(resposta, 'marco-teste')
        self.assertNotContains(resposta, 'REGISTROS AUDITADOS')

    def test_linha_do_tempo_respeita_recorte(self):
        from inventario.models import Ativo, RegistroAuditoria
        Ativo.objects.filter(pk=self.a.pk).update(responsavel='Dona A')
        RegistroAuditoria.objects.create(acao='CRIAR', entidade='Ativo', entidade_id=self.a.pk)
        RegistroAuditoria.objects.create(acao='CRIAR', entidade='Ativo', entidade_id=self.b.pk)
        resposta = self.client.get(reverse('dashboard'), {'responsavel': 'Dona A'})
        ids = [evento['entidade_id'] for evento in resposta.context['eventos_painel'] if evento['entidade'] == 'Ativo']
        self.assertIn(self.a.pk, ids)
        self.assertNotIn(self.b.pk, ids)

    def test_tendencia_usa_somente_amostras_registradas_do_perfil(self):
        from inventario.models import SnapshotRisco
        SnapshotRisco.objects.create(perfil='puro', risco_total=23, chave='DEMO-visual')
        SnapshotRisco.objects.create(perfil='operacional', risco_total=91, chave='outro-perfil')
        resposta = self.client.get(reverse('dashboard'))
        self.assertContains(resposta, 'Evolução do risco total')
        self.assertEqual([s['risco_total'] for s in resposta.context['amostras_risco']], [23])
        self.assertContains(resposta, 'pontos de demonstração podem ser artificiais')

    def test_cadastro_exibe_confirmacao_sem_confundir_edicao(self):
        dados = {'tipo':'1', 'nome':'Novo equipamento', 'fabricante':'Dell', 'sala':self.sala.pk,
                 'criticidade':'2', 'status':'ATIVO', 'atributos':'{}', 'portas_servicos':'[]',
                 'confidencialidade':'1', 'integridade':'1', 'disponibilidade':'1'}
        resposta = self.client.post(reverse('criar_ativo'), dados, follow=True)
        self.assertContains(resposta, 'vinculado ao Observatório')
        self.assertContains(resposta, 'ativo-criado')
        from inventario.models import Ativo
        ativo = Ativo.objects.get(nome='Novo equipamento')
        dados['hostname'] = ativo.hostname
        resposta = self.client.post(reverse('editar_ativo', args=[ativo.pk]), dados, follow=True)
        self.assertContains(resposta, 'salvo com auditoria')
        self.assertNotContains(resposta, 'vinculado ao Observatório')

    def test_painel_conta_ativos_e_severidade_sem_confundir_incidentes(self):
        resposta = self.client.get(reverse('dashboard'))
        self.assertContains(resposta, 'Ativos com pendências')
        self.assertEqual(resposta.context['ativos_com_pendencias'], 2)
        self.assertEqual(sum(s['total'] for s in resposta.context['severidades']), 2)
        self.assertEqual(sum(s['total'] for s in resposta.context['ativos_por_tipo']), 2)
        self.assertContains(resposta, 'Abrir análises FAIR')
        self.assertContains(resposta, '?severidade=critica')
        filtrada = self.client.get(reverse('vulnerabilidades'), {'severidade': 'critica'})
        self.assertContains(filtrada, 'VUL-RCE-0001')
        self.assertNotContains(filtrada, 'VUL-DOS-0002')
        self.assertContains(filtrada, 'value="critica" selected')

    def test_mapa_inclui_contexto_das_incidencias_e_criticidade(self):
        resposta = self.client.get(reverse('mapa'))
        self.assertEqual(resposta.status_code, 200)
        no = next(n for n in resposta.context['grafo']['nos'] if n['id'] == self.a.pk)
        self.assertEqual(no['criticidade'], self.a.criticidade)
        self.assertEqual(no['maior_cvss'], 10)
        self.assertEqual(no['cves'][0]['id'], 'CVE-2021-44228')
        self.assertContains(resposta, 'não demonstram exploração')

    def test_tabelas_de_uso_diario_identificam_contexto_e_colunas(self):
        for url, legenda in (("ativos", "Ativos que correspondem aos filtros"),
                             ("vulnerabilidades", "Vulnerabilidades que correspondem aos filtros"),
                             ("alertas", "Alertas na seleção atual")):
            with self.subTest(url=url):
                resposta = self.client.get(reverse(url))
                self.assertContains(resposta, f"<caption>{legenda}</caption>")
                self.assertContains(resposta, 'scope="col"')

    def test_atalhos_do_painel_financeiro_apontam_para_secoes_presentes(self):
        resposta = self.client.get(reverse("montecarlo"))
        for destino in ("mc-executivo-titulo", "mc-controles-titulo", "mc-corrigir-titulo", "mc-tabelas-titulo"):
            self.assertContains(resposta, f'href="#{destino}"')
            self.assertContains(resposta, f'id="{destino}"')

    def test_erros_de_formulario_tem_descricoes_existentes(self):
        class Campos(HTMLParser):
            def __init__(self):
                super().__init__()
                self.ids, self.descricoes_invalidas = [], []
            def handle_starttag(self, tag, attrs):
                dados = dict(attrs)
                if "id" in dados:
                    self.ids.append(dados["id"])
                if dados.get("aria-invalid") == "true":
                    self.descricoes_invalidas.append(dados.get("aria-describedby", "").split())

        resposta = self.client.post(reverse("criar_ativo"), {})
        self.assertContains(resposta, "Confira os campos indicados")
        parser = Campos()
        parser.feed(resposta.content.decode("utf-8"))
        self.assertTrue(parser.descricoes_invalidas)
        for referencias in parser.descricoes_invalidas:
            self.assertTrue(referencias)
            for referencia in referencias:
                self.assertEqual(parser.ids.count(referencia), 1)

    def test_erro_de_campo_oculto_permanece_visivel(self):
        from django import forms
        from django.template.loader import render_to_string
        from django.test import RequestFactory

        class FormularioTeste(forms.Form):
            versao = forms.CharField(widget=forms.HiddenInput, label="Versão")

        request = RequestFactory().get("/")
        request.user = self.usuario
        form = FormularioTeste(data={})
        self.assertFalse(form.is_valid())
        pagina = render_to_string("inventario/formulario.html", {"form": form, "titulo": "Teste"}, request)
        self.assertIn("Versão:", pagina)
        self.assertIn("Este campo é obrigatório", pagina)

    @override_settings(SAURON_EMAIL_ENABLED=False)
    def test_totp_fica_visivel_quando_email_nao_esta_configurado(self):
        resposta = self.client.get(reverse("mfa"))
        self.assertContains(resposta, 'class="decision" open')
        self.assertContains(resposta, "código atual de seis dígitos")

    def test_painel_tem_inventario_e_nao_diz_monitoramento_automatico(self):
        resposta = self.client.get(reverse("dashboard"))
        self.assertContains(resposta, "Visão geral de segurança")
        self.assertContains(resposta, "Ativos cadastrados")
        self.assertContains(resposta, "Incidências pendentes")
        self.assertContains(resposta, "buscar-menu")
        self.assertContains(resposta, "inventario/interface.css")
        self.assertNotContains(resposta, 'class="nav-index"')

    def test_menu_de_usuario_comum_nao_expoe_acoes_restritas(self):
        usuario = get_user_model().objects.create_user("leitor-interface", password="senha-teste-123")
        self.autenticar(usuario)
        resposta = self.client.get(reverse("guia"))
        self.assertContains(resposta, "buscar-menu")
        self.assertNotContains(resposta, 'href="/admin/"')
        self.assertNotContains(resposta, 'href="/alertas/"')
        self.assertNotContains(resposta, 'href="/imune/"')
        self.assertContains(resposta, 'class="brand" href="/guia/"')
        self.assertNotContains(resposta, "Cadastrar ativo</a>")
        self.assertNotContains(resposta, "Importar CSV</b>")

    def test_certificados_sem_permissao_nao_parecem_lista_vazia(self):
        usuario = get_user_model().objects.create_user("leitor-dashboard", password="senha-teste-123")
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label="inventario",
            codename__in=["view_ativo", "view_vulnerabilidade", "view_incidencia", "view_dependencia"]))
        self.autenticar(usuario)
        resposta = self.client.get(reverse("dashboard"))
        self.assertContains(resposta, "Sua conta não tem permissão para consultar certificados.")

    def test_ausencia_de_dados_nao_se_apresenta_como_indice_zero(self):
        from unittest.mock import patch
        from inventario.aplicacao.painel import contexto_painel
        contexto = contexto_painel()
        contexto.update(risco=None, risco_json={}, indicadores=[], indice_medio=0, erro_risco="indisponível")
        with patch("inventario.aplicacao.painel.contexto_painel", return_value=contexto):
            resposta = self.client.get(reverse("dashboard"))
        self.assertContains(resposta, "Índice global indisponível")
        self.assertContains(resposta, "Índice indisponível; confira")
        self.assertNotContains(resposta, 'data-global-index>0')
