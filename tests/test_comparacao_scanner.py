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

    def test_alvo_sem_cobertura_e_multiplos_nao_sao_comparaveis(self):
        for grupos in ([{"Target": "imagem:v1"}], [],
                       [{"Target": "a", "Vulnerabilities": []}, {"Target": "b", "Vulnerabilities": []}]):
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

    def test_pagina_exige_permissoes_de_leitura(self):
        from django.contrib.auth import get_user_model
        usuario = get_user_model().objects.create_user("sem_acesso", password="senha-teste-123")
        self.autenticar(usuario)
        resposta = self.client.get(reverse("scanner_comparar"))
        self.assertEqual(resposta.status_code, 403)
