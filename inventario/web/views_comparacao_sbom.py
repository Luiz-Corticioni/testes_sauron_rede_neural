from django import forms
from django.core.exceptions import ValidationError
from django.shortcuts import render
from django.views.decorators.http import require_GET

from inventario.aplicacao.comparacao_sbom import comparar
from inventario.models import DocumentoInventario


class CompararSBOMForm(forms.Form):
    anterior = forms.IntegerField(min_value=1, label="Número da SBOM anterior")
    atual = forms.IntegerField(min_value=1, label="Número da SBOM atual")


@require_GET
def comparar_web(request):
    form = CompararSBOMForm(request.GET or None)
    resultado = None
    if request.GET and form.is_valid():
        documentos = DocumentoInventario.objects.select_related("ativo").in_bulk(
            [form.cleaned_data["anterior"], form.cleaned_data["atual"]])
        anterior = documentos.get(form.cleaned_data["anterior"])
        atual = documentos.get(form.cleaned_data["atual"])
        if not anterior or not atual:
            form.add_error(None, "Documento não encontrado.")
        else:
            try:
                resultado = comparar(anterior, atual, request.user)
            except ValidationError as erro:
                form.add_error(None, erro)
    resposta = render(request, "inventario/comparacao_sbom.html", {"form": form, "resultado": resultado})
    resposta["Cache-Control"] = "no-store"
    return resposta
