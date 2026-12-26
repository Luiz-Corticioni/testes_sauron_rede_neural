from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase
from pathlib import Path
from django.urls import reverse
from unittest.mock import patch
import numpy as np

from inventario.infraestrutura.exportacao import colecoes_json
from inventario.web.views_caso_mgm import PremissasMGM, simular_mgm
from inventario.matematica.superficie_mgm import preparar_faixa_visual
from .base import BancoTesteComBackup


PREMISSAS = {"minimo": 60, "moda": 100, "maximo": 140, "duracao": 10, "percentual_fixo": 20, "chance": 100,
             "reducao": 25, "custo": 1, "limiar": 100, "seed": 42}


class ModeloCasoMGM(SimpleTestCase):
    def test_resumo_visual_reaproveita_amostras_e_preserva_empates(self):
        amostras = np.array([0., 10., 10., 30., 100.])
        visual = preparar_faixa_visual(amostras, 10)
        self.assertEqual(visual["amostras_ordenadas"], [0., 10., 10., 30., 100.])
        self.assertEqual(visual["limiar"], 10)
        self.assertAlmostEqual(visual["p5_referencia"], np.percentile(amostras, 5))
        self.assertAlmostEqual(visual["p95_referencia"], np.percentile(amostras, 95))
        for invalida in ([], [float("nan")], [[1., 2.]], 1.):
            with self.subTest(amostras=invalida), self.assertRaises(ValueError):
                preparar_faixa_visual(invalida, 10)
        for limiar in (True, float("nan"), float("inf"), "10", None):
            with self.subTest(limiar=limiar), self.assertRaises(ValueError):
                preparar_faixa_visual(amostras, limiar)

    def test_resumo_visual_nao_modifica_amostra_ao_ordenar(self):
        amostras = np.array([3., 1., 2., 1.])
        original = amostras.copy()
        visual = preparar_faixa_visual(amostras, np.float64(2))
        np.testing.assert_array_equal(amostras, original)
        self.assertEqual(visual['amostras_ordenadas'], [1., 1., 2., 3.])
        self.assertLessEqual(visual['p5_referencia'], visual['p95_referencia'])

    def test_faixa_vem_do_mesmo_sorteio_e_tem_resultado_consistente(self):
        from inventario.matematica.montecarlo import pert
        with patch("inventario.web.views_caso_mgm.pert", wraps=pert) as sorteio:
            resultado = simular_mgm({**PREMISSAS, "chance": 30})
        self.assertEqual(sorteio.call_count, 1)
        visual = resultado.superficie
        amostras = np.asarray(visual["amostras_ordenadas"])
        self.assertEqual(len(amostras), resultado.n)
        self.assertAlmostEqual(visual["p5_referencia"], np.percentile(amostras, 5))
        self.assertAlmostEqual(visual["p95_referencia"] * .75, visual["selecionado"]["p95"])
        self.assertAlmostEqual(float((amostras * .75 > PREMISSAS["limiar"]).mean() * 100), resultado.depois_limiar)

    def test_comparacao_reprodutivel_e_histograma_completo(self):
        resultado = simular_mgm(PREMISSAS)
        repeticao = simular_mgm(PREMISSAS)
        self.assertEqual(resultado.media, repeticao.media)
        self.assertAlmostEqual(resultado.media_depois, resultado.media * .75)
        self.assertAlmostEqual(resultado.liquido, resultado.media * .25 - 1)
        self.assertEqual(sum(b["atual"] for b in resultado.barras), 10000)
        self.assertEqual(sum(b["depois"] for b in resultado.barras), 10000)
        self.assertLess(resultado.p50, resultado.p95)
        self.assertEqual(resultado.sem_perda, 0)
        self.assertAlmostEqual(resultado.superficie["selecionado"]["media"], resultado.media_depois)
        self.assertAlmostEqual(resultado.superficie["valores"][0][5], resultado.media)
        self.assertAlmostEqual(resultado.superficie["valores"][5][5], resultado.media * .5)
        self.assertEqual(resultado.superficie["valores"][10][5], 0)
        self.assertAlmostEqual(resultado.superficie["selecionado"]["p95"], resultado.p95 * .75)
        self.assertAlmostEqual(resultado.superficie["p95"][5][5], resultado.p95 * .5)
        self.assertGreaterEqual(resultado.cauda95, resultado.p95)
        self.assertGreater(resultado.erro_media, 0)
        self.assertAlmostEqual(resultado.media_analitica, 100)
        self.assertLess(resultado.depois_limiar, resultado.acima_limiar)

    def test_ocorrencia_zero_e_controle_total(self):
        sem_evento = simular_mgm({**PREMISSAS, "chance": 0})
        self.assertEqual(sem_evento.media, 0)
        self.assertEqual(sem_evento.sem_perda, 100)
        self.assertEqual(sem_evento.cauda95, 0)
        self.assertEqual(sem_evento.erro_media, 0)
        self.assertEqual(sem_evento.liquido, -1)
        completo = simular_mgm({**PREMISSAS, "reducao": 100})
        self.assertEqual(completo.media_depois, 0)
        self.assertAlmostEqual(completo.liquido, completo.media - 1)
        metade = simular_mgm({**PREMISSAS, "duracao": 5})
        integral = simular_mgm(PREMISSAS)
        self.assertAlmostEqual(metade.media, integral.media * .6)
        self.assertAlmostEqual(metade.sensibilidades[0]["media"], integral.media * .5)
        self.assertAlmostEqual(metade.sensibilidades[2]["media"], integral.media * .75)
        sem_dias = simular_mgm({**PREMISSAS, "duracao": 0})
        self.assertAlmostEqual(sem_dias.media, integral.media * .2)

    def test_equilibrio_usa_as_mesmas_amostras_e_custo_por_janela(self):
        resultado = simular_mgm(PREMISSAS)
        self.assertAlmostEqual(resultado.custo_equilibrio, resultado.media - resultado.media_depois)
        self.assertAlmostEqual(resultado.custo_equilibrio - resultado.custo, resultado.liquido)
        self.assertAlmostEqual(resultado.reducao_equilibrio, 100 / resultado.media)
        sem_evento = simular_mgm({**PREMISSAS, "chance": 0})
        self.assertEqual(sem_evento.custo_equilibrio, 0)
        self.assertIsNone(sem_evento.reducao_equilibrio)
        caro = simular_mgm({**PREMISSAS, "custo": 10000})
        self.assertTrue(caro.equilibrio_excede)
        self.assertIsNone(caro.reducao_equilibrio)
        self.assertLess(caro.liquido, 0)
        gratuito = simular_mgm({**PREMISSAS, "custo": 0})
        self.assertEqual(gratuito.reducao_equilibrio, 0)

    def test_formulario_rejeita_faixa_e_valores_invalidos(self):
        for dados in ({**PREMISSAS, "minimo": 100}, {**PREMISSAS, "chance": 101},
                      {**PREMISSAS, "custo": "NaN"}, {**PREMISSAS, "seed": -1},
                      {**PREMISSAS, "percentual_fixo": 101}):
            with self.subTest(dados=dados):
                self.assertFalse(PremissasMGM(dados).is_valid())


class PaginaCasoMGM(BancoTesteComBackup):
    def test_pagina_e_simulacao_sem_alterar_inventario(self):
        antes = colecoes_json()
        resposta = self.client.get(reverse("caso_mgm"))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Estudo MGM Resorts — Alethion")
        self.assertContains(resposta, "nome anterior do projeto, Sauron")
        self.assertContains(resposta, "ALETHION × REFERÊNCIA PÚBLICA")
        for texto in ("MGM Resorts", "Matriz SWOT", "Adjusted Property EBITDAR", "inventada para o exercício", "10000 CENÁRIOS", "Change Healthcare", "Sensibilidade à parcela", "Quando o controle empata neste cenário?", "Fontes para conferir o estudo", "Como analisar um incidente", "Documentos para estudo", "NIST SP 800-61 Rev. 3"):
            self.assertContains(resposta, texto)
        resposta = self.client.post(reverse("caso_mgm"), {**PREMISSAS, "chance": 0})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.context["resultado"].sem_perda, 100)
        self.assertEqual(antes, colecoes_json())
        self.assertContains(self.client.get(reverse("montecarlo")), reverse("caso_mgm"))

    def test_downloads_integridade_acesso_e_tipo_invalido(self):
        diretorio = Path(__file__).resolve().parent.parent / "inventario" / "recursos" / "mgm"
        for identificador, arquivo in (("pesquisa", "pesquisa_completa.pdf"), ("executivo", "relatorio_executivo.pdf")):
            url = reverse("caso_mgm_documento", args=[identificador])
            pagina = self.client.get(reverse("caso_mgm"))
            self.assertContains(pagina, url)
            resposta = self.client.get(url)
            self.assertEqual(resposta.status_code, 200)
            self.assertEqual(resposta["Content-Type"], "application/pdf")
            self.assertIn("attachment", resposta["Content-Disposition"])
            self.assertEqual(resposta["Cache-Control"], "private, no-store")
            conteudo = b"".join(resposta.streaming_content)
            resposta.close()
            self.assertTrue(conteudo.startswith(b"%PDF-"))
            self.assertEqual(conteudo, (diretorio / arquivo).read_bytes())
            self.assertEqual(self.client.post(url).status_code, 405)
        self.assertEqual(self.client.get(reverse("caso_mgm_documento", args=["outro"])).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("caso_mgm_documento", args=["pesquisa"])).status_code, 302)
        usuario = get_user_model().objects.create_user("sem-acesso-documentos")
        self.autenticar(usuario)
        self.assertEqual(self.client.get(reverse("caso_mgm_documento", args=["pesquisa"])).status_code, 403)

    def test_equilibrio_inatingivel_e_perda_zero_sao_explicados(self):
        resposta = self.client.post(reverse("caso_mgm"), {**PREMISSAS, "custo": 10000})
        self.assertContains(resposta, "não há equilíbrio no intervalo permitido")
        resposta = self.client.post(reverse("caso_mgm"), {**PREMISSAS, "chance": 0})
        self.assertContains(resposta, "não é possível calcular uma redução percentual de equilíbrio")

    def test_acesso_permissoes_csrf_e_formulario_invalido(self):
        invalido = self.client.post(reverse("caso_mgm"), {**PREMISSAS, "minimo": 100})
        self.assertIsNone(invalido.context["resultado"])
        self.assertContains(invalido, "mínimo &lt; mais provável &lt; máximo")
        self.client.logout()
        self.assertEqual(self.client.get(reverse("caso_mgm")).status_code, 302)
        usuario = get_user_model().objects.create_user("sem-permissao")
        self.autenticar(usuario)
        self.assertEqual(self.client.get(reverse("caso_mgm")).status_code, 403)
        seguro = Client(enforce_csrf_checks=True)
        self.autenticar(self.usuario, cliente=seguro)
        self.assertEqual(seguro.post(reverse("caso_mgm"), PREMISSAS).status_code, 403)
