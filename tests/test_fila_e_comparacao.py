import json
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth.models import Permission
from django.test import SimpleTestCase, override_settings
from django.utils import timezone

from inventario.aplicacao.comparacao_trivy import comparar_trivy
from inventario.aplicacao.fila_decisoes import consultar_fila, explicar
from inventario.models import Incidencia, ObservacaoEPSS, ObservacaoImportada, Vulnerabilidade
from .base import BancoTeste


def relatorio(itens, alvo="imagem:v1"):
    return json.dumps({"SchemaVersion": 2, "Results": [{"Target": alvo, "Class": "os-pkgs", "Type": "alpine",
        "Vulnerabilities": [{"VulnerabilityID": cve, "PkgName": pacote, "InstalledVersion": versao}
                            for cve, pacote, versao in itens]}]}).encode()


class ComparacaoTrivy(SimpleTestCase):
    def test_novos_persistentes_ausentes_e_versao(self):
        anterior = relatorio([("CVE-2021-1111", "a", "1"), ("CVE-2021-2222", "b", "1")])
        atual = relatorio([("CVE-2021-1111", "a", "2"), ("CVE-2021-3333", "c", "1")])
        r = comparar_trivy(anterior, atual)
        self.assertEqual([i["cve"] for i in r["novos"]], ["CVE-2021-3333"])
        self.assertEqual([i["cve"] for i in r["ausentes"]], ["CVE-2021-2222"])
        self.assertEqual(r["persistentes"][0]["anterior"]["versao"], "1")
        self.assertEqual(r["persistentes"][0]["atual"]["versao"], "2")

    def test_recusa_alvo_diferente_ou_cobertura_ausente(self):
        anterior = relatorio([("CVE-2021-1111", "a", "1")])
        with self.assertRaisesMessage(ValueError, "Alvos"):
            comparar_trivy(anterior, relatorio([], alvo="outra"))
        with self.assertRaisesMessage(ValueError, "listas explícitas"):
            comparar_trivy(anterior, b'{"SchemaVersion":2,"Results":[{"Target":"imagem:v1"}]}')

    def test_deduplica_identicos_e_rejeita_conflitantes(self):
        mesmo = ("CVE-2021-1111", "a", "1")
        r = comparar_trivy(relatorio([mesmo, mesmo]), relatorio([mesmo]))
        self.assertEqual(len(r["persistentes"]), 1)
        self.assertEqual(r["duplicados_antes"], 1)
        with self.assertRaisesMessage(ValueError, "conflitante"):
            comparar_trivy(relatorio([mesmo, ("CVE-2021-1111", "a", "2")]), relatorio([mesmo]))


class FilaEComparacaoWeb(BancoTeste):
    def test_fila_por_servico_nao_aumenta_consultas_por_incidencia(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        from inventario.models import MembroPerimetro, PerimetroRelacoes, ServicoNegocio
        perimetro = PerimetroRelacoes.objects.create(nome='carga-sintetica', descricao='Teste local',
            criada_por=self.usuario, atualizada_por=self.usuario)
        MembroPerimetro.objects.create(perimetro=perimetro, ativo=self.a)
        servico = ServicoNegocio.objects.create(nome='Serviço de teste de consultas', descricao='Teste',
            responsavel='Equipe fictícia', impacto_interrupcao='Não avaliado', criticidade=4,
            perimetro=perimetro, criado_por=self.usuario)
        with CaptureQueriesContext(connection) as poucas:
            resposta = self.client.get('/fila-decisoes/', {'servico': servico.pk})
        self.assertEqual(resposta.status_code, 200)
        vulnerabilidades = [Vulnerabilidade(id=f'VUL-CARGA-{n}', cve_id=f'CVE-2025-{10000+n}',
            descricao='Sintética', categoria='OUTRA', cvss=5) for n in range(20)]
        Vulnerabilidade.objects.bulk_create(vulnerabilidades)
        Incidencia.objects.bulk_create([Incidencia(id=f'INC-CARGA-{n}', ativo=self.a, vulnerabilidade=v)
                                        for n, v in enumerate(vulnerabilidades)])
        with CaptureQueriesContext(connection) as muitas:
            resposta = self.client.get('/fila-decisoes/', {'servico': servico.pk})
        self.assertEqual(resposta.context['pagina'].paginator.count, 21)
        self.assertLessEqual(len(muitas), len(poucas) + 2)

    def test_recorte_por_servico_exige_permissoes_e_preserva_ordem(self):
        from django.contrib.auth import get_user_model
        from inventario.aplicacao.cobertura import LEITURA
        from inventario.models import MembroPerimetro, PerimetroRelacoes, ServicoNegocio
        perimetro = PerimetroRelacoes.objects.create(nome='critico-teste', descricao='Perímetro declarado',
            criada_por=self.usuario, atualizada_por=self.usuario)
        MembroPerimetro.objects.create(perimetro=perimetro, ativo=self.a)
        servico = ServicoNegocio.objects.create(nome='Serviço crítico sintético', descricao='Teste',
            responsavel='Equipe', impacto_interrupcao='Estimativa', criticidade=4,
            perimetro=perimetro, criado_por=self.usuario)
        esperado = list(consultar_fila().filter(ativo=self.a).values_list('pk', flat=True))
        resposta = self.client.get('/fila-decisoes/', {'servico': servico.pk})
        self.assertEqual([item['incidencia'].pk for item in resposta.context['itens']], esperado)
        self.assertContains(resposta, 'Serviço crítico sintético')
        self.assertContains(resposta, 'não comprova impacto no serviço')
        self.assertNotContains(resposta, 'INC-0002')
        self.assertContains(self.client.get(f'/servicos-negocio/{servico.pk}/'),
                            f'/fila-decisoes/?servico={servico.pk}')
        for invalido in ('invalido', '999999999999999999', '9999999999999999999', '-1'):
            with self.subTest(servico=invalido):
                pagina = self.client.get('/fila-decisoes/', {'servico': invalido})
                self.assertContains(pagina, 'Não foi possível aplicar o filtro de serviço')
                self.assertEqual(pagina.context['pagina'].paginator.count, 0)
        leitor = get_user_model().objects.create_user('leitor-fila-servico')
        leitor.user_permissions.set(Permission.objects.filter(content_type__app_label='inventario',
            codename__in=['view_incidencia', 'view_ativo', 'view_vulnerabilidade']))
        self.autenticar(leitor)
        pagina = self.client.get('/fila-decisoes/', {'servico': servico.pk})
        self.assertNotContains(pagina, 'Serviço crítico sintético')
        self.assertContains(pagina, 'Não foi possível aplicar o filtro de serviço')
        self.assertEqual(pagina.context['pagina'].paginator.count, 0)
        leitor.user_permissions.add(*Permission.objects.filter(content_type__app_label='inventario',
            codename__in=[p.split('.')[1] for p in (*LEITURA, 'inventario.view_serviconegocio')]))
        self.autenticar(leitor)
        self.assertContains(self.client.get('/fila-decisoes/', {'servico': servico.pk}), 'Serviço crítico sintético')

    def test_filtra_estado_e_decisao_sem_alterar_dados(self):
        Incidencia.objects.filter(pk=self.i.pk).update(status="TRATAMENTO", decisao_pendente="MITIGADA")
        outra = Incidencia.objects.exclude(pk=self.i.pk).first()
        resposta = self.client.get("/fila-decisoes/", {"status": "TRATAMENTO", "decisao": "pendente"})
        self.assertContains(resposta, self.i.pk)
        self.assertNotContains(resposta, outra.pk)
        self.assertContains(resposta, 'value="pendente" selected')
        self.assertEqual(Incidencia.objects.get(pk=self.i.pk).decisao_pendente, "MITIGADA")
        for filtros in ({"status": "invalido"}, {"decisao": "invalido"}):
            self.assertEqual(self.client.get("/fila-decisoes/", filtros).context["pagina"].paginator.count, 0)

    @override_settings(SAURON_FILA_EPSS_LIMIAR=0.5, SAURON_FILA_CVSS_LIMIAR=9)
    def test_regra_epss_apenas_recente_e_limiares_configuraveis(self):
        hoje = timezone.now().date()
        observacao = ObservacaoEPSS.objects.create(cve_id=self.v.cve_id, data=hoje, epss=.8, percentil=.9, assinatura='a' * 64)
        Vulnerabilidade.objects.filter(pk=self.v.pk).update(kev=False, cvss=5, epss=.8,
                                                           epss_data=hoje, epss_observacao=observacao)
        Incidencia.objects.filter(pk=self.i.pk).update(prazo_correcao=None)
        item = consultar_fila().get(pk=self.i.pk)
        self.assertEqual(explicar(item)["titulo"], "EPSS recente acima do limiar")
        for data in (timezone.now().date()-timedelta(days=3), timezone.now().date()+timedelta(days=1), None):
            with self.subTest(data=data):
                Vulnerabilidade.objects.filter(pk=self.v.pk).update(epss_data=data)
                self.assertEqual(consultar_fila().get(pk=self.i.pk).ordem_fila, 7)
        Vulnerabilidade.objects.filter(pk=self.v.pk).update(epss_data=timezone.now().date())
        with self.settings(SAURON_FILA_EPSS_LIMIAR=.9, SAURON_FILA_CVSS_LIMIAR=4):
            self.assertEqual(explicar(consultar_fila().get(pk=self.i.pk))["titulo"], "CVSS acima do limiar")

    @override_settings(SAURON_FILA_EPSS_LIMIAR=.5, SAURON_FILA_CVSS_LIMIAR=9)
    def test_epss_exige_observacao_coerente_e_respeita_precedencia(self):
        from inventario.aplicacao.estado_fontes import estado_epss
        hoje = timezone.now().date()
        Vulnerabilidade.objects.filter(pk=self.v.pk).update(kev=False, cvss=5, epss=.8, epss_data=hoje)
        Incidencia.objects.filter(pk=self.i.pk).update(prazo_correcao=None)
        observacao = ObservacaoEPSS.objects.create(cve_id=self.v.cve_id, data=hoje, epss=.8, percentil=.9, assinatura='b' * 64)
        outra_cve = ObservacaoEPSS.objects.create(cve_id='CVE-2024-9999', data=hoje, epss=.8, percentil=.9, assinatura='c' * 64)
        outra_data = ObservacaoEPSS.objects.create(cve_id=self.v.cve_id, data=hoje-timedelta(days=1), epss=.8, percentil=.9, assinatura='d' * 64)
        outro_valor = ObservacaoEPSS.objects.create(cve_id=self.v.cve_id, data=hoje, epss=.7, percentil=.9, assinatura='e' * 64)
        for origem in (None, outra_cve, outra_data, outro_valor):
            with self.subTest(origem=origem):
                Vulnerabilidade.objects.filter(pk=self.v.pk).update(epss_observacao=origem)
                item = consultar_fila().get(pk=self.i.pk)
                self.assertEqual(item.ordem_fila, 7)
                self.assertEqual(explicar(item)['estado_epss'], 'Observação ausente ou incoerente')
                self.assertEqual(estado_epss(Vulnerabilidade.objects.filter(pk=self.v.pk), 1)['sem_dados_coerentes'], 1)
        Vulnerabilidade.objects.filter(pk=self.v.pk).update(epss_observacao=observacao)
        self.assertEqual(consultar_fila().get(pk=self.i.pk).ordem_fila, 5)
        self.assertEqual(estado_epss(Vulnerabilidade.objects.filter(pk=self.v.pk), 1)['recentes'], 1)
        pagina = self.client.get('/fila-decisoes/', {'q': self.i.pk})
        self.assertContains(pagina, 'EPSS recente acima do limiar')
        self.assertContains(pagina, 'sauron.fila/2')
        Vulnerabilidade.objects.filter(pk=self.v.pk).update(cve_id=None)
        self.assertEqual(consultar_fila().get(pk=self.i.pk).ordem_fila, 7)
        Vulnerabilidade.objects.filter(pk=self.v.pk).update(cve_id=observacao.cve_id)
        for dias, esperado in ((2, 5), (3, 7), (-1, 7)):
            with self.subTest(dias=dias):
                data = hoje-timedelta(days=dias)
                nova = ObservacaoEPSS.objects.create(cve_id=self.v.cve_id, data=data, epss=.8, percentil=.9,
                                                      assinatura=str(dias).ljust(64, 'x'))
                Vulnerabilidade.objects.filter(pk=self.v.pk).update(epss_data=data, epss_observacao=nova)
                self.assertEqual(consultar_fila().get(pk=self.i.pk).ordem_fila, esperado)
        Vulnerabilidade.objects.filter(pk=self.v.pk).update(epss_observacao=None, cvss=9)
        self.assertEqual(consultar_fila().get(pk=self.i.pk).ordem_fila, 6)
        Incidencia.objects.filter(pk=self.i.pk).update(prazo_correcao=timezone.localdate()-timedelta(days=1))
        self.assertEqual(consultar_fila().get(pk=self.i.pk).ordem_fila, 2)

    def test_fila_explicavel_e_filtravel_sem_alterar_incidencias(self):
        hoje = timezone.localdate()
        Incidencia.objects.filter(pk=self.i.pk).update(status="SUGERIDA")
        outra = Incidencia.objects.exclude(pk=self.i.pk).first()
        Incidencia.objects.filter(pk=outra.pk).update(prazo_correcao=hoje-timedelta(days=1))
        fila = list(consultar_fila())
        self.assertEqual([i.pk for i in fila], [self.i.pk, outra.pk])
        self.assertEqual(explicar(fila[0])["titulo"], "Confirmar evidência")
        self.assertEqual(explicar(fila[1])["titulo"], "Prazo vencido")
        resposta = self.client.get("/fila-decisoes/", {"q": self.i.pk})
        self.assertContains(resposta, self.i.pk)
        self.assertContains(resposta, "Exposição declarada:")
        self.assertContains(resposta, "data: não informada")
        self.assertNotContains(resposta, outra.pk)
        self.assertEqual(Incidencia.objects.get(pk=self.i.pk).status, "SUGERIDA")
        self.assertEqual(resposta["Cache-Control"], "no-store")

    def test_fila_exige_permissoes(self):
        usuario = self.usuario
        usuario.is_superuser = usuario.is_staff = False
        usuario.save()
        self.autenticar(usuario)
        self.assertEqual(self.client.get("/fila-decisoes/").status_code, 403)

    def test_texto_descreve_regras_efetivas_para_risco_aceito(self):
        Incidencia.objects.filter(pk=self.i.pk).update(status='ACEITA', prazo_correcao=timezone.localdate()-timedelta(days=1),
            aceita_por=self.usuario, aceita_ate=timezone.localdate()+timedelta(days=1), justificativa='Aceite para ensaio')
        item = consultar_fila().get(pk=self.i.pk)
        self.assertEqual(item.ordem_fila, 7)
        pagina = self.client.get('/fila-decisoes/')
        self.assertContains(pagina, 'Para incidências abertas ou em tratamento')
        self.assertContains(pagina, 'SSVC e criticidade de serviços não alteram esta ordenação')
        self.assertContains(pagina, 'A primeira regra aplicável define a posição')

    def test_fila_mostra_observacao_nao_revisada_sem_alterar_status(self):
        observacao = ObservacaoImportada.objects.create(
            formato="trivy", tipo="ACHADO", identidade_fonte="teste", versao_fonte="1",
            identificador="a" * 64, conteudo_sha256="b" * 64, observado_em=timezone.now(),
            dados={"cve": "CVE-2021-1111"}, recebido_por=self.usuario)
        resposta = self.client.get("/fila-decisoes/")
        self.assertContains(resposta, f"Observação #{observacao.pk}")
        self.assertEqual(observacao.revisoes.count(), 0)

    def test_fila_omite_observacoes_sem_permissao_especifica(self):
        usuario = self.usuario
        usuario.is_superuser = usuario.is_staff = False
        usuario.save()
        usuario.user_permissions.set(Permission.objects.filter(content_type__app_label="inventario",
            codename__in=["view_incidencia", "view_ativo", "view_vulnerabilidade"]))
        self.autenticar(usuario)
        resposta = self.client.get("/fila-decisoes/")
        self.assertEqual(resposta.status_code, 200)
        self.assertNotContains(resposta, "Observações a revisar")

    @override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=True)
    def test_comparacao_web_nao_altera_banco(self):
        antes = Incidencia.objects.count()
        dados = {"anterior": SimpleUploadedFile("antes.json", relatorio([("CVE-2021-1111", "a", "1")])),
                 "atual": SimpleUploadedFile("depois.json", relatorio([])), "confirmar": "on"}
        resposta = self.client.post("/observacoes/comparar-trivy/", dados)
        self.assertContains(resposta, "Ausentes no relatório atual: 1")
        self.assertContains(resposta, "Nenhuma incidência foi alterada")
        self.assertEqual(Incidencia.objects.count(), antes)

    @override_settings(SAURON_IMPORTACAO_OBSERVACOES_ENABLED=False)
    def test_comparacao_nao_executa_quando_desativada(self):
        resposta = self.client.post("/observacoes/comparar-trivy/", {})
        self.assertContains(resposta, "desativada")
