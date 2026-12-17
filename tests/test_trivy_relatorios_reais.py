"""Ensaio opcional com dois relatórios reais fornecidos fora do repositório."""
import hashlib
import json
import os
from pathlib import Path
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from inventario.aplicacao.comparacao_scanner import comparar_relatorios
from inventario.management.commands.configurar_grupos import configurar_grupos
from inventario.models import (DecisaoAchadoScanner, Incidencia, MembroPerimetro, PerimetroRelacoes,
    RelatorioScanner, RevisaoAchadoScanner, ServicoNegocio, Vulnerabilidade)
from .base import BancoTeste


DIRETORIO = os.environ.get("SAURON_TRIVY_REPORTS_DIR")
HASHES_ESPERADOS = (
    'c93d65ee739cf7b3402b5eca3e5adc017a1379a29de42e6c7a529bbcf4dab31a',
    'dbacae43990745f25197b0a58e17528fc1386d01e5d53318ada9d9064fdf2065',
)


@skipUnless(DIRETORIO, "Forneça SAURON_TRIVY_REPORTS_DIR com relatórios reais autorizados.")
class FluxoTrivyReal(BancoTeste):
    def test_dois_relatorios_com_perfis_e_contexto_inalterado(self):
        arquivos = [Path(DIRETORIO) / nome for nome in ("relatorio-antes.json", "relatorio-depois.json")]
        conteudos = [p.read_bytes() for p in arquivos]
        self.assertEqual(tuple(hashlib.sha256(conteudo).hexdigest() for conteudo in conteudos), HASHES_ESPERADOS,
                         'Os arquivos não são o par do ensaio documentado.')
        documentos = [json.loads(c) for c in conteudos]
        configurar_grupos()
        contas = {}
        for nome, grupo in (("gestora", "Gerentes"), ("revisora", "Gerentes"),
                            ("operador", "Operadores"), ("auditor", "Auditores")):
            usuario = get_user_model().objects.create_user(nome, password="senha-teste-123")
            usuario.groups.add(Group.objects.get(name=grupo))
            contas[nome] = usuario

        def upload(conteudo):
            return SimpleUploadedFile("relatorio.json", conteudo, content_type="application/json")

        dados = {"ativo": self.a.pk, "escopo": "laboratorio-local", "origem": "Trivy 0.76.2"}
        antes = Incidencia.objects.count()
        self.autenticar(contas["gestora"])
        previa = self.client.post(reverse("scanner_importar"), dados | {"arquivo": upload(conteudos[0])})
        self.assertEqual(previa.status_code, 200)
        self.assertIsNotNone(previa.context["previa"])
        token = previa.context["form"].initial["confirmacao"]
        self.autenticar(contas["revisora"])
        trocada = self.client.post(reverse("scanner_importar"), dados | {"arquivo": upload(conteudos[0]), "confirmacao": token})
        self.assertContains(trocada, "mudou")
        self.assertFalse(RelatorioScanner.objects.exists())
        self.autenticar(contas["gestora"])
        resposta = self.client.post(reverse("scanner_importar"), dados | {"arquivo": upload(conteudos[0]), "confirmacao": token})
        self.assertEqual(resposta.status_code, 302)
        previa = self.client.post(reverse("scanner_importar"), dados | {"arquivo": upload(conteudos[1])})
        token = previa.context["form"].initial["confirmacao"]
        self.assertEqual(self.client.post(reverse("scanner_importar"), dados | {
            "arquivo": upload(conteudos[1]), "confirmacao": token}).status_code, 302)
        anterior, atual = RelatorioScanner.objects.order_by("observado_em")
        resultado = comparar_relatorios(anterior, atual)

        def chaves(doc):
            return {(v["VulnerabilityID"], v["PkgName"], v["InstalledVersion"])
                    for grupo in doc["Results"] for v in grupo["Vulnerabilities"]}
        originais = [chaves(d) for d in documentos]
        self.assertEqual(len(resultado["adicionados"]), len(originais[1] - originais[0]))
        self.assertEqual(len(resultado["persistentes"]), len(originais[0] & originais[1]))
        self.assertEqual(len(resultado["ausentes"]), len(originais[0] - originais[1]))
        self.assertEqual((anterior.ignorados, atual.ignorados), (0, 0))
        self.assertTrue(resultado["persistentes"])
        url = reverse("scanner_comparar")
        revisar = reverse("scanner_revisao", args=[atual.pk, resultado["persistentes"][0]["indice_atual"]])
        for papel in ("operador", "auditor"):
            with self.subTest(papel=papel):
                self.autenticar(contas[papel])
                self.assertEqual(self.client.get(url, {"anterior": anterior.pk, "atual": atual.pk}).status_code, 200)
                self.assertEqual(self.client.get(revisar).status_code, 403)
                self.assertEqual(self.client.post(reverse("scanner_importar"), {}).status_code, 403)
        self.autenticar(contas["revisora"])
        resposta = self.client.post(revisar, {"classificacao": "INCONCLUSIVO", "justificativa": "Revisão do ensaio de laboratório"})
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(RevisaoAchadoScanner.objects.filter(relatorio=atual, autor=contas["revisora"]).exists())
        self.assertEqual(Incidencia.objects.count(), antes)
        indice = resultado['persistentes'][0]['indice_atual']
        revisao = RevisaoAchadoScanner.objects.get(relatorio=atual, indice=indice, autor=contas['revisora'])
        cve = atual.achados[indice]['cve']
        vulnerabilidade = Vulnerabilidade.objects.create(id='VUL-TRIVY-LAB', cve_id=cve,
            descricao='CVE do ensaio de laboratório', categoria='OUTRA', cvss=5)
        incidencia = Incidencia.objects.create(id='INC-TRIVY-LAB', ativo=self.a, vulnerabilidade=vulnerabilidade)
        estado = incidencia.status
        perimetro = PerimetroRelacoes.objects.create(nome='trivy-lab-servico', descricao='Recorte fictício',
            criada_por=self.usuario, atualizada_por=self.usuario)
        MembroPerimetro.objects.create(perimetro=perimetro, ativo=self.a)
        servico = ServicoNegocio.objects.create(nome='Serviço do ensaio Trivy', descricao='Serviço fictício',
            responsavel='Equipe fictícia', impacto_interrupcao='Não estimado', criticidade=4,
            perimetro=perimetro, criado_por=self.usuario)
        hash_arquivo = atual.arquivos_origem.get().sha256_arquivo
        contexto = self.client.get(revisar, {'arquivo': hash_arquivo, 'incidencia': incidencia.pk}).context['decisao_form'].initial['contexto_identidade']
        resposta = self.client.post(revisar, {'acao': 'decidir', 'revisao_id': revisao.pk,
            'incidencia_id': incidencia.pk, 'decisao': 'INVESTIGAR', 'justificativa': 'Revisar aplicabilidade',
            'arquivo_sha256': hash_arquivo, 'confirmar': 'on', 'contexto_identidade': contexto})
        self.assertEqual(resposta.status_code, 302)
        decisao = DecisaoAchadoScanner.objects.get(revisao=revisao, incidencia=incidencia)
        self.assertEqual(decisao.arquivo.sha256_arquivo, HASHES_ESPERADOS[1])
        incidencia.refresh_from_db()
        self.assertEqual(incidencia.status, estado)
        fila = self.client.get(reverse('fila_decisoes'), {'servico': servico.pk, 'q': incidencia.pk})
        self.assertContains(fila, incidencia.pk)
        self.assertContains(fila, 'Última decisão histórica de scanner')
        self.assertContains(fila, 'Serviço do ensaio Trivy')
