from copy import deepcopy
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from inventario.aplicacao.comparacao_sbom import comparar
from inventario.aplicacao.documentos import importar
from inventario.models import DocumentoInventario, Incidencia, Software
from .base import BancoTeste
from .test_documentos_componentes import PURL, dados, sbom, vex


class ComparacaoSBOM(BancoTeste):
    def documento(self, conteudo, ativo=None, escopo="App", origem="Scanner"):
        r = importar((ativo or self.a).pk, dados(conteudo), self.usuario, escopo, origem, True)
        return DocumentoInventario.objects.get(pk=r["documento"])

    def versao_nova(self):
        nova = deepcopy(sbom())
        nova["version"] = 2
        nova["components"][0]["version"] = "2.17.1"
        nova["components"][0]["purl"] = PURL.replace("2.14.1", "2.17.1")
        nova["vulnerabilities"] = []
        return nova

    def test_compara_conteudo_exato_e_nao_altera_incidencias(self):
        anterior = self.documento(sbom())
        atual = self.documento(self.versao_nova())
        self.i.refresh_from_db()
        estado = self.i.status
        contagem = Incidencia.objects.count()
        r = comparar(anterior, atual, self.usuario)
        self.assertEqual(r["componentes_ausentes"], [PURL])
        self.assertEqual(r["componentes_novos"], [PURL.replace("2.14.1", "2.17.1")])
        self.assertEqual(r["achados_ausentes"], [(PURL, "CVE-2021-44228")])
        self.assertEqual(r["achados_novos"], [])
        self.assertEqual(Incidencia.objects.count(), contagem)
        self.i.refresh_from_db()
        self.assertEqual(self.i.status, estado)

    def test_recusa_escopo_ativo_tipo_e_integridade_divergentes(self):
        anterior = self.documento(sbom())
        outro_ativo = self.documento(sbom(), ativo=self.b)
        outro_escopo = self.documento(sbom(), escopo="Outra aplicação")
        outro_tipo = self.documento(vex())
        for outro in (outro_ativo, outro_escopo, outro_tipo, anterior):
            with self.subTest(pk=outro.pk), self.assertRaises(ValidationError):
                comparar(anterior, outro, self.usuario)
        atual = self.documento(self.versao_nova())
        DocumentoInventario.objects.filter(pk=atual.pk).update(conteudo="{}")
        atual.refresh_from_db()
        with self.assertRaises(ValidationError):
            comparar(anterior, atual, self.usuario)

    def test_referencias_diferentes_da_mesma_purl_nao_criam_falso_delta(self):
        primeiro = sbom()
        segundo = deepcopy(primeiro)
        segundo["version"] = 2
        segundo["components"][0]["bom-ref"] = "referencia-nova"
        segundo["dependencies"][0]["dependsOn"] = ["referencia-nova"]
        segundo["vulnerabilities"][0]["affects"] = [{"ref": "referencia-nova"}]
        r = comparar(self.documento(primeiro), self.documento(segundo), self.usuario)
        self.assertEqual(r["componentes_comuns"], 1)
        self.assertEqual(r["achados_comuns"], 1)
        self.assertFalse(r["componentes_novos"] or r["componentes_ausentes"])
        self.assertFalse(r["achados_novos"] or r["achados_ausentes"])

    def test_permissoes_e_pagina_sem_cache(self):
        anterior = self.documento(sbom())
        atual = self.documento(self.versao_nova(), origem="Fornecedor B")
        r = self.client.get("/documentos/comparar-sbom/", {"anterior": anterior.pk, "atual": atual.pk})
        self.assertContains(r, "As origens declaradas são diferentes")
        self.assertContains(r, PURL)
        self.assertEqual(r["Cache-Control"], "no-store")
        sem_acesso = get_user_model().objects.create_user("sem-acesso-sbom", password="senha-ficticia")
        self.autenticar(sem_acesso)
        self.assertEqual(self.client.get("/documentos/comparar-sbom/").status_code, 403)
        with self.assertRaises(PermissionDenied):
            comparar(anterior, atual, sem_acesso)


class ConfirmacaoPreviaSBOM(BancoTeste):
    def upload(self, doc=None):
        return SimpleUploadedFile("sbom.json", dados(doc or sbom()), content_type="application/json")

    def campos(self):
        return {"ativo": self.a.pk, "escopo": "App", "origem": "Scanner"}

    def previa(self):
        r = self.client.post("/documentos/", {**self.campos(), "arquivo": self.upload()})
        self.assertContains(r, "Prévia concluída")
        self.assertContains(r, PURL)
        self.assertContains(r, "CVE-2021-44228")
        return r.context["form"].initial["confirmacao"]

    def test_gravacao_direta_sem_previa_e_recusada(self):
        r = self.client.post("/documentos/", {**self.campos(), "arquivo": self.upload(), "aplicar": "on"})
        self.assertContains(r, "Prévia ausente")
        self.assertEqual(DocumentoInventario.objects.count(), 0)
        self.assertEqual(Software.objects.count(), 0)

    def test_rejeita_alteracao_de_arquivo_ou_contexto(self):
        token = self.previa()
        mudado = deepcopy(sbom())
        mudado["version"] = 2
        for campos, arquivo in ((self.campos(), self.upload(mudado)),
                                ({**self.campos(), "origem": "Outra"}, self.upload())):
            with self.subTest(origem=campos["origem"]):
                r = self.client.post("/documentos/", {**campos, "arquivo": arquivo,
                                                       "aplicar": "on", "confirmacao": token})
                self.assertContains(r, "Arquivo ou contexto mudou")
        self.assertEqual(DocumentoInventario.objects.count(), 0)

    def test_token_expirado_e_recusado(self):
        token = self.previa()
        with patch("inventario.web.views_documentos.signing") as assinador:
            assinador.BadSignature = signing.BadSignature
            assinador.loads.side_effect = signing.SignatureExpired("expirou")
            r = self.client.post("/documentos/", {**self.campos(), "arquivo": self.upload(),
                                                   "aplicar": "on", "confirmacao": token})
        self.assertContains(r, "inválida ou expirada")
        self.assertFalse(DocumentoInventario.objects.exists())

    def test_previa_de_outro_usuario_nao_autoriza_gravacao(self):
        token = self.previa()
        outro = get_user_model().objects.create_superuser("outro-analista", "outro@example.org", "senha-ficticia")
        self.autenticar(outro)
        r = self.client.post("/documentos/", {**self.campos(), "arquivo": self.upload(),
                                               "aplicar": "on", "confirmacao": token})
        self.assertContains(r, "Arquivo ou contexto mudou")
        self.assertFalse(DocumentoInventario.objects.exists())

    def test_revogacao_de_permissao_depois_da_previa_bloqueia_gravacao(self):
        token = self.previa()
        usuario = self.usuario
        usuario.is_superuser = usuario.is_staff = False
        usuario.save()
        self.autenticar(usuario)
        r = self.client.post("/documentos/", {**self.campos(), "arquivo": self.upload(),
                                               "aplicar": "on", "confirmacao": token})
        self.assertEqual(r.status_code, 403)
        self.assertFalse(DocumentoInventario.objects.exists())

    def test_previa_exige_csrf(self):
        cliente = Client(enforce_csrf_checks=True)
        self.autenticar(self.usuario, cliente)
        resposta = cliente.post("/documentos/", {**self.campos(), "arquivo": self.upload()})
        self.assertEqual(resposta.status_code, 403)
        self.assertFalse(DocumentoInventario.objects.exists())
