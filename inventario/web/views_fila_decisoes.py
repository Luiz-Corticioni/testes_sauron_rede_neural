from django.core.paginator import Paginator
from django.conf import settings
from django.db.models import OuterRef, Q, Subquery
from django.shortcuts import render
from django.views.decorators.http import require_GET

from inventario.aplicacao.fila_decisoes import consultar_fila, explicar
from inventario.web.paginacao import buscar


@require_GET
def fila(request):
    qs = buscar(consultar_fila(), request.GET,
                ("id", "ativo__hostname", "ativo__nome", "vulnerabilidade__cve_id"))
    pagina = Paginator(qs, 50).get_page(request.GET.get("page"))
    observacoes = None
    if request.user.has_perms(("inventario.view_observacaoimportada", "inventario.view_revisaoobservacao")):
        from inventario.aplicacao.retencao_observacoes import visiveis
        from inventario.models import RevisaoObservacao
        ultima = RevisaoObservacao.objects.filter(observacao_id=OuterRef("pk")).order_by("-criada_em", "-pk")
        observacoes = (visiveis().annotate(ultima_classificacao=Subquery(ultima.values("classificacao")[:1]))
                       .filter(Q(ultima_classificacao__isnull=True) | Q(ultima_classificacao="INCONCLUSIVA"))[:20])
    resposta = render(request, "inventario/fila_decisoes.html", {
        "itens": [explicar(i) for i in pagina], "pagina": pagina,
        "busca": request.GET.get("q", "").strip()[:100],
        "observacoes": observacoes,
        "limiar_cvss": settings.SAURON_FILA_CVSS_LIMIAR,
        "limiar_epss": settings.SAURON_FILA_EPSS_LIMIAR,
    })
    resposta["Cache-Control"] = "no-store"
    return resposta
