import json
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from inventario.aplicacao.scanner import gravar
from inventario.aplicacao.comparacao_scanner import comparar_relatorios
from inventario.models import Incidencia
from .base import BancoTeste


def documento(data, achados, alvo="imagem:v1", grupos=None):
    resultados = [{"Target": alvo, "Class": "os-pkgs", "Type": "alpine", "Vulnerabilities": [
        {"VulnerabilityID": c, "PkgName": p, "InstalledVersion": v} for c, p, v in achados]}]
    return json.dumps({"SchemaVersion": 2, "CreatedAt": data, "Results": resultados if grupos is None else grupos}).encode()


class ComparacaoScannerTeste(BancoTeste):
    def criar(self, dia, achados, alvo="imagem:v1", ativo=None, escopo="producao", origem="Trivy"):
        return gravar((ativo or self.a).pk, escopo, origem,
                      documento(f"2026-11-{dia:02d}T12:00:00Z", achados, alvo), self.usuario)[0]

    def test_comparacao_e_revisao_sem_mutacao(self):
        a = self.criar(1, [("CVE-2021-1111", "a", "1"), ("CVE-2021-2222", "b", "1")])
        b = self.criar(2, [("CVE-2021-1111", "a", "2"), ("CVE-2021-2222", "b", "1")])
        contagem = Incidencia.objects.count()
        r = comparar_relatorios(a, b)
        self.assertEqual([len(r[k]) for k in ("adicionados", "persistentes", "ausentes")], [1, 1, 1])
        resposta = self.client.get(reverse("scanner_comparar"), {"anterior": a.pk, "atual": b.pk})
        self.assertContains(resposta, "CVE-2021-1111")
        self.assertContains(resposta, "não comprova correção")
        self.assertEqual(Incidencia.objects.count(), contagem)

    def test_contextos_incompativeis_sao_recusados(self):
        a = self.criar(1, [])
        for outro in (self.criar(2, [], alvo="outro"), self.criar(3, [], ativo=self.b),
                      self.criar(4, [], escopo="outro"), self.criar(5, [], origem="outro"), a):
            with self.subTest(pk=outro.pk), self.assertRaises(ValidationError):
                comparar_relatorios(a, outro)
        b = self.criar(6, [])
        with self.assertRaises(ValidationError):
            comparar_relatorios(b, a)
        b.formato = "legado"
        with self.assertRaises(ValidationError):
            comparar_relatorios(a, b)

    def test_alvo_sem_cobertura_e_duplicado_nao_sao_comparaveis(self):
        for grupos in ([{"Target": "imagem:v1"}], [],
                       [{"Target": "a", "Vulnerabilities": []}, {"Target": "a", "Vulnerabilities": []}]):
            relatorio, _ = gravar(self.a.pk, "x", "y", documento("2026-11-01T12:00:00Z", [], grupos=grupos), self.usuario)
            self.assertEqual(relatorio.alvo_sha256, "")

    def test_previa_vincula_bytes_inclusive_alvo(self):
        dados = {"ativo": self.a.pk, "escopo": "x", "origem": "y"}
        arquivo = lambda alvo: SimpleUploadedFile("trivy.json", documento("2026-11-01T12:00:00Z", [], alvo))
        previa = self.client.post(reverse("scanner_importar"), dados | {"arquivo": arquivo("primeiro")})
        token = previa.context["form"].initial["confirmacao"]
        resposta = self.client.post(reverse("scanner_importar"), dados | {"arquivo": arquivo("segundo"), "confirmacao": token})
        self.assertContains(resposta, "mudou")
        self.assertFalse(self.a.relatorioscanner_set.exists())

    def test_identidade_colidente_nao_reutiliza_relatorio_de_outro_alvo(self):
        self.criar(1, [], alvo="primeiro")
        with self.assertRaises(ValidationError):
            self.criar(1, [], alvo="segundo")

    def test_grupos_preservam_alvo_e_ordem_nao_importa(self):
        item = {"VulnerabilityID": "CVE-2021-1111", "PkgName": "lib", "InstalledVersion": "1"}
        grupo_a = {"Target": "alvo-a", "Class": "os-pkgs", "Type": "alpine", "Vulnerabilities": [item]}
        grupo_b = {"Target": "alvo-b", "Class": "os-pkgs", "Type": "alpine", "Vulnerabilities": []}
        antigo, _ = gravar(self.a.pk, "x", "y", documento("2026-11-01T12:00:00Z", [], grupos=[grupo_a, grupo_b]), self.usuario)
        grupo_a_vazio = grupo_a | {"Vulnerabilities": []}
        grupo_b_com_achado = grupo_b | {"Vulnerabilities": [item]}
        atual, _ = gravar(self.a.pk, "x", "y", documento("2026-11-02T12:00:00Z", [], grupos=[grupo_b_com_achado, grupo_a_vazio]), self.usuario)
        resultado = comparar_relatorios(antigo, atual)
        self.assertEqual([len(resultado[k]) for k in ("adicionados", "persistentes", "ausentes")], [1, 0, 1])
        self.assertNotEqual(resultado["adicionados"][0]["alvo_sha256"], resultado["ausentes"][0]["alvo_sha256"])
        resposta = self.client.get(reverse("scanner_comparar"), {"anterior": antigo.pk, "atual": atual.pk})
        self.assertContains(resposta, "Alvo (SHA-256)")

    def test_colisao_de_associacao_entre_alvos_e_recusada(self):
        item = {"VulnerabilityID": "CVE-2021-1111", "PkgName": "lib", "InstalledVersion": "1"}
        a = {"Target": "a", "Vulnerabilities": [item]}
        b = {"Target": "b", "Vulnerabilities": []}
        gravar(self.a.pk, "x", "y", documento("2026-11-01T12:00:00Z", [], grupos=[a, b]), self.usuario)
        with self.assertRaisesMessage(ValidationError, "associação"):
            gravar(self.a.pk, "x", "y", documento("2026-11-01T12:00:00Z", [], grupos=[a | {"Vulnerabilities": []}, b | {"Vulnerabilities": [item]}]), self.usuario)

    def test_relatorios_de_alvo_unico_anteriores_continuam_comparaveis(self):
        a = self.criar(1, [("CVE-2021-1111", "lib", "1")])
        b = self.criar(2, [("CVE-2021-1111", "lib", "1")])
        a.grupos_comparacao = []
        self.assertEqual(len(comparar_relatorios(a, b)["persistentes"]), 1)

    def test_pagina_exige_permissoes_de_leitura(self):
        from django.contrib.auth import get_user_model
        usuario = get_user_model().objects.create_user("sem_acesso", password="senha-teste-123")
        self.autenticar(usuario)
        resposta = self.client.get(reverse("scanner_comparar"))
        self.assertEqual(resposta.status_code, 403)

    def test_fluxo_web_liga_comparacao_servico_e_revisao_sem_alterar_incidencias(self):
        from inventario.models import MembroPerimetro, PerimetroRelacoes, ServicoNegocio, RevisaoAchadoScanner

        perimetro = PerimetroRelacoes.objects.create(nome="vendas", descricao="Serviço de testes",
            criada_por=self.usuario, atualizada_por=self.usuario)
        MembroPerimetro.objects.create(perimetro=perimetro, ativo=self.a)
        servico = ServicoNegocio.objects.create(nome="Pedidos", descricao="Teste", responsavel="Equipe A",
            impacto_interrupcao="Pedidos indisponíveis", criticidade=3, perimetro=perimetro,
            criado_por=self.usuario)
        dados = {"ativo": self.a.pk, "escopo": "producao", "origem": "Trivy"}

        def importar(data, achados):
            conteudo = documento(data, achados)
            def arquivo():
                return SimpleUploadedFile("trivy.json", conteudo)
            previa = self.client.post(reverse("scanner_importar"), dados | {"arquivo": arquivo()})
            token = previa.context["form"].initial["confirmacao"]
            resposta = self.client.post(reverse("scanner_importar"), dados | {"arquivo": arquivo(), "confirmacao": token})
            self.assertEqual(resposta.status_code, 302)
            return resposta.url

        antes = Incidencia.objects.count()
        importar("2026-11-01T12:00:00Z", [("CVE-2021-1111", "lib", "1")])
        importar("2026-11-02T12:00:00Z", [("CVE-2021-2222", "lib", "2")])
        from inventario.models import RelatorioScanner
        anterior, atual = RelatorioScanner.objects.order_by("observado_em")
        comparacao = self.client.get(reverse("scanner_comparar"), {"anterior": anterior.pk, "atual": atual.pk})
        self.assertEqual(comparacao["Cache-Control"], "no-store")
        self.assertContains(comparacao, reverse("servico_negocio", args=[servico.pk]))
        self.assertContains(comparacao, "não comprova dependência")
        url_anterior = reverse("scanner_revisao", args=[anterior.pk, 0])
        url_atual = reverse("scanner_revisao", args=[atual.pk, 0])
        self.assertContains(comparacao, url_anterior)
        self.assertContains(comparacao, url_atual)
        resposta = self.client.post(url_atual, {"classificacao": "INCONCLUSIVO", "justificativa": "Confirmar aplicabilidade"})
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(RevisaoAchadoScanner.objects.filter(relatorio=atual, indice=0, autor=self.usuario).exists())
        self.assertEqual(Incidencia.objects.count(), antes)

    def test_comparacao_nao_expoe_servico_ou_link_de_revisao_sem_permissoes(self):
        from django.contrib.auth import get_user_model
        from django.contrib.auth.models import Permission
        from inventario.aplicacao.documentos import LEITURA
        from inventario.models import MembroPerimetro, PerimetroRelacoes, ServicoNegocio

        perimetro = PerimetroRelacoes.objects.create(nome="privado", descricao="Teste",
            criada_por=self.usuario, atualizada_por=self.usuario)
        MembroPerimetro.objects.create(perimetro=perimetro, ativo=self.a)
        ServicoNegocio.objects.create(nome="Serviço reservado", descricao="Teste", responsavel="Equipe",
            impacto_interrupcao="Teste", criticidade=2, perimetro=perimetro, criado_por=self.usuario)
        a = self.criar(1, [("CVE-2021-1111", "lib", "1")])
        b = self.criar(2, [("CVE-2021-1111", "lib", "1")])
        leitor = get_user_model().objects.create_user("leitor-scanner", password="senha-teste-123")
        leitor.user_permissions.set(Permission.objects.filter(content_type__app_label="inventario",
            codename__in=[p.split(".")[1] for p in LEITURA]))
        self.autenticar(leitor)
        resposta = self.client.get(reverse("scanner_comparar"), {"anterior": a.pk, "atual": b.pk})
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "permissões de leitura adicionais")
        self.assertNotContains(resposta, "Serviço reservado")
        self.assertNotContains(resposta, reverse("scanner_revisao", args=[a.pk, 0]))
        self.assertEqual(self.client.get(reverse("scanner_revisao", args=[a.pk, 0])).status_code, 403)

    def test_revisao_mostra_apenas_incidencia_do_mesmo_ativo_e_cve(self):
        relatorio = self.criar(1, [("CVE-2021-44228", "log4j", "1")])
        Incidencia.objects.create(id="INC-OUTRO-ATIVO", ativo=self.b, vulnerabilidade=self.v)
        resposta = self.client.get(reverse("scanner_revisao", args=[relatorio.pk, 0]))
        self.assertEqual(resposta["Cache-Control"], "no-store")
        self.assertContains(resposta, self.i.pk)
        self.assertNotContains(resposta, "INC-OUTRO-ATIVO")
        self.assertContains(resposta, "Não é um vínculo automático")
