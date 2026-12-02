from django import forms
from django.conf import settings
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from inventario.aplicacao.comparacao_trivy import comparar_trivy
from inventario.dominio.observacoes import LIMITE_BYTES


class CompararTrivyForm(forms.Form):
    anterior = forms.FileField(label="Relatório Trivy anterior (JSON)")
    atual = forms.FileField(label="Relatório Trivy atual (JSON)")
    confirmar = forms.BooleanField(label="Confirmei que os relatórios têm origem e escopo comparáveis.")

    def clean(self):
        dados = super().clean()
        for nome in ("anterior", "atual"):
            if nome in dados and dados[nome].size > LIMITE_BYTES:
                self.add_error(nome, "Arquivo excede 2 MiB.")
        return dados


@require_http_methods(["GET", "POST"])
def comparar(request):
    form = CompararTrivyForm(request.POST if request.method == "POST" else None,
                            request.FILES if request.method == "POST" else None)
    resultado = None
    if request.method == "POST" and not settings.SAURON_IMPORTACAO_OBSERVACOES_ENABLED:
        form.is_valid()
        form.add_error(None, "A importação de observações está desativada.")
    elif request.method == "POST" and form.is_valid():
        try:
            resultado = comparar_trivy(form.cleaned_data["anterior"].read(LIMITE_BYTES + 1),
                                       form.cleaned_data["atual"].read(LIMITE_BYTES + 1))
        except (ValueError, TypeError, RecursionError) as erro:
            form.add_error(None, str(erro))
    resposta = render(request, "inventario/comparacao_trivy.html", {
        "form": form, "resultado": resultado, "habilitado": settings.SAURON_IMPORTACAO_OBSERVACOES_ENABLED,
    })
    resposta["Cache-Control"] = "no-store"
    return resposta
