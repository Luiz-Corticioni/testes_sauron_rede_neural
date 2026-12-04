"""Estudo didático baseado em divulgações públicas; não acessa dados da MGM."""
from types import SimpleNamespace
from pathlib import Path
import math

import numpy as np
from django import forms
from django.http import FileResponse, Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_http_methods

from inventario.infraestrutura.limite_simulacoes import LimiteSimulacoes, vaga_simulacao
from inventario.matematica.montecarlo import pert
from inventario.matematica.superficie_mgm import preparar_faixa_visual

DOCUMENTOS_MGM = {
    "pesquisa": ("pesquisa_completa.pdf", "pesquisa-completa-mgm.pdf"),
    "executivo": ("relatorio_executivo.pdf", "relatorio-executivo-mgm.pdf"),
}


@require_GET
def baixar_documento(request, documento):
    arquivo = DOCUMENTOS_MGM.get(documento)
    if arquivo is None:
        raise Http404("Documento não encontrado.")
    caminho = Path(__file__).resolve().parent.parent / "recursos" / "mgm" / arquivo[0]
    try:
        conteudo = caminho.open("rb")
    except FileNotFoundError as erro:
        raise Http404("Documento indisponível nesta instalação.") from erro
    resposta = FileResponse(conteudo, as_attachment=True, filename=arquivo[1], content_type="application/pdf")
    resposta["Cache-Control"] = "private, no-store"
    resposta["X-Content-Type-Options"] = "nosniff"
    return resposta


class PremissasMGM(forms.Form):
    minimo = forms.FloatField(label="Impacto mínimo (US$ milhões)", min_value=0, max_value=10000, initial=60)
    moda = forms.FloatField(label="Impacto mais provável (US$ milhões)", min_value=0, max_value=10000, initial=100)
    maximo = forms.FloatField(label="Impacto máximo (US$ milhões)", min_value=0, max_value=10000, initial=140)
    duracao = forms.FloatField(label="Duração hipotética da interrupção (dias)", min_value=0, max_value=30, initial=10)
    percentual_fixo = forms.FloatField(label="Parcela hipotética não proporcional aos dias (%)", min_value=0, max_value=100, initial=20)
    chance = forms.FloatField(label="Chance hipotética de ocorrência em 30 dias (%)", min_value=0, max_value=100, initial=100)
    reducao = forms.FloatField(label="Redução hipotética do impacto com controles (%)", min_value=0, max_value=100, initial=25)
    custo = forms.FloatField(label="Custo incremental dos controles em 30 dias (US$ milhões)", min_value=0, max_value=10000, initial=1)
    limiar = forms.FloatField(label="Limite de perda para comparação (US$ milhões)", min_value=0, max_value=10000, initial=100)
    seed = forms.IntegerField(label="Semente", min_value=0, max_value=2**32 - 1, initial=42)

    def clean(self):
        dados = super().clean()
        for campo in ("minimo", "moda", "maximo", "duracao", "percentual_fixo", "chance", "reducao", "custo", "limiar"):
            if campo in dados and not math.isfinite(dados[campo]):
                self.add_error(campo, "Informe um número finito.")
        if all(chave in dados for chave in ("minimo", "moda", "maximo")) and not dados["minimo"] < dados["moda"] < dados["maximo"]:
            raise forms.ValidationError("A faixa deve obedecer mínimo < mais provável < máximo.")
        return dados


def simular_mgm(dados, n=10000):
    """Uma causa hipotética por janela; mesmas amostras no antes e depois.

    Montantes em US$ milhões; o custo de controle não depende da ocorrência.
    """
    rng = np.random.default_rng(dados["seed"])
    impactos_referencia = pert(dados["minimo"], dados["moda"], dados["maximo"], n, rng)
    fixo = dados["percentual_fixo"] / 100
    fator = fixo + (1 - fixo) * dados["duracao"] / 10
    impactos = impactos_referencia * fator
    ocorreu = rng.random(n) < dados["chance"] / 100
    antes = np.where(ocorreu, impactos, 0.0)
    depois = antes * (1 - dados["reducao"] / 100)
    apos_custo = depois + dados["custo"]
    bordas = np.linspace(0, max(1.0, float(max(antes.max(), depois.max()))), 21)
    cont_antes, _ = np.histogram(antes, bins=bordas)
    cont_depois, _ = np.histogram(depois, bins=bordas)
    max_contagem = max(1, int(max(cont_antes.max(), cont_depois.max())))
    barras = [{"x": round(58 + i * 35, 2), "atual": int(a), "depois": int(d),
               "altura_atual": round(170 * int(a) / max_contagem, 2),
               "altura_depois": round(170 * int(d) / max_contagem, 2),
               "y_atual": round(205 - 170 * int(a) / max_contagem, 2),
               "y_depois": round(205 - 170 * int(d) / max_contagem, 2),
               "inicio": float(bordas[i]), "fim": float(bordas[i + 1])}
              for i, (a, d) in enumerate(zip(cont_antes, cont_depois))]
    amostra_referencia = np.where(ocorreu, impactos_referencia, 0.0)
    referencia_condicional = float(amostra_referencia.mean())
    p95_referencia = float(np.percentile(amostra_referencia, 95))
    sensibilidades = [{"percentual": percentual, "media": referencia_condicional * (percentual / 100 + (1 - percentual / 100) * dados["duracao"] / 10)}
                      for percentual in (0, 20, 50)]
    def media_cenario(dias, reducao):
        return referencia_condicional * (fixo + (1 - fixo) * dias / 10) * (1 - reducao / 100)
    superficie = {"dias": list(range(0, 31, 2)), "reducoes": list(range(0, 101, 10)),
                  "valores": [[media_cenario(d, r) for d in range(0, 31, 2)] for r in range(0, 101, 10)],
                  "p95": [[p95_referencia * (fixo + (1 - fixo) * d / 10) * (1 - r / 100)
                           for d in range(0, 31, 2)] for r in range(0, 101, 10)],
                  "media_referencia": referencia_condicional, "p95_referencia": p95_referencia,
                  "fixo": fixo,
                  "selecionado": {"dias": dados["duracao"], "reducao": dados["reducao"],
                                  "media": float(depois.mean()), "p95": float(np.percentile(depois, 95))}}
    superficie.update(preparar_faixa_visual(amostra_referencia, dados["limiar"]))
    tabela_superficie = [{"dias": d, "sem": media_cenario(d, 0), "metade": media_cenario(d, 50),
                          "integral": media_cenario(d, 100)} for d in (0, 5, 10, 20, 30)]
    quantidade_cauda = max(1, math.ceil(n * .05))
    cauda95 = float(np.partition(antes, n - quantidade_cauda)[n - quantidade_cauda:].mean())
    erro_media = float(antes.std(ddof=1) / np.sqrt(n)) if n > 1 else 0.0
    media_analitica = ((dados["minimo"] + 4 * dados["moda"] + dados["maximo"]) / 6
                       * dados["chance"] / 100 * fator)
    custo_equilibrio = float((antes - depois).mean())
    media_antes = float(antes.mean())
    equilibrio_excede = media_antes > 0 and dados["custo"] > media_antes
    reducao_equilibrio = (100 * (dados["custo"] / media_antes)
                          if media_antes > 0 and not equilibrio_excede else None)
    return SimpleNamespace(n=n, media=float(antes.mean()), p50=float(np.percentile(antes, 50)),
        p95=float(np.percentile(antes, 95)), media_depois=float(depois.mean()),
        liquido=float(antes.mean() - apos_custo.mean()), sem_perda=float((~ocorreu).mean() * 100),
        acima_referencia=float((antes > 100).mean() * 100), barras=barras,
        eixo_max=float(bordas[-1]), max_contagem=max_contagem, chance=dados["chance"],
        reducao=dados["reducao"], custo=dados["custo"], seed=dados["seed"], duracao=dados["duracao"],
        percentual_fixo=dados["percentual_fixo"], sensibilidades=sensibilidades, cauda95=cauda95,
        erro_media=erro_media, media_analitica=media_analitica, limiar=dados["limiar"],
        acima_limiar=float((antes > dados["limiar"]).mean() * 100),
        depois_limiar=float((depois > dados["limiar"]).mean() * 100),
        custo_equilibrio=custo_equilibrio, reducao_equilibrio=reducao_equilibrio, equilibrio_excede=equilibrio_excede,
        superficie=superficie, tabela_superficie=tabela_superficie)


@require_http_methods(["GET", "POST"])
def caso_mgm(request):
    form = PremissasMGM(request.POST or None)
    resultado = None
    if request.method == "GET":
        form = PremissasMGM(initial={"minimo": 60, "moda": 100, "maximo": 140, "duracao": 10, "percentual_fixo": 20, "chance": 100,
                                     "reducao": 25, "custo": 1, "limiar": 100, "seed": 42})
        validacao = PremissasMGM(data=form.initial)
        if validacao.is_valid():
            try:
                with vaga_simulacao():
                    resultado = simular_mgm(validacao.cleaned_data)
            except LimiteSimulacoes as erro:
                form.add_error(None, str(erro))
    elif form.is_valid():
        try:
            with vaga_simulacao():
                resultado = simular_mgm(form.cleaned_data)
        except LimiteSimulacoes as erro:
            form.add_error(None, str(erro))
    return render(request, "inventario/caso_mgm.html", {"form": form, "resultado": resultado})
