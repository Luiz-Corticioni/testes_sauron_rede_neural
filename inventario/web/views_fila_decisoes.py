from django.core.paginator import Paginator
from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.db.models import OuterRef, Q, Subquery
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from inventario.aplicacao.fila_decisoes import consultar_fila, explicar
from inventario.models import Incidencia, Vulnerabilidade
from inventario.web.paginacao import buscar


@require_GET
def fila(request):
    qs = buscar(consultar_fila(), request.GET,
                ("id", "ativo__hostname", "ativo__nome", "vulnerabilidade__cve_id"))
    status = request.GET.get("status", "")
    decisao = request.GET.get("decisao", "")
    status_validos = [valor for valor, _ in Incidencia.Status.choices if valor != Incidencia.Status.CORRIGIDA]
    if status:
        qs = qs.filter(status=status) if status in status_validos else qs.none()
    if decisao == "pendente":
        qs = qs.exclude(decisao_pendente="")
    elif decisao == "sem_pendencia":
        qs = qs.filter(decisao_pendente="")
    elif decisao:
        qs = qs.none()
    from inventario.aplicacao.documentos import LEITURA as LEITURA_DOCUMENTOS
    from inventario.aplicacao.estado_fontes import painel_confiabilidade, resumo_fontes
    fontes = resumo_fontes()
    vulnerabilidades = Vulnerabilidade.objects.filter(pk__in=qs.order_by().values("vulnerabilidade_id"))
    confiabilidade = painel_confiabilidade(fontes, vulnerabilidades=vulnerabilidades,
        ativos=qs.order_by().values("ativo_id"), escopo="incidências selecionadas pelos filtros da fila, em todas as páginas",
        ver_scanner=request.user.has_perms(LEITURA_DOCUMENTOS),
        ver_observacoes=request.user.has_perms(("inventario.view_observacaoimportada", "inventario.view_revisaoobservacao")))
    pagina = Paginator(qs, 50).get_page(request.GET.get("page"))
    parametros = request.GET.copy()
    parametros.pop("page", None)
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
        "status_filtro": status, "decisao_filtro": decisao,
        "status_opcoes": [(valor, rotulo) for valor, rotulo in Incidencia.Status.choices if valor in status_validos],
        "parametros": parametros.urlencode(),
        "observacoes": observacoes,
        "confiabilidade_fontes": confiabilidade,
        "limiar_cvss": settings.SAURON_FILA_CVSS_LIMIAR,
        "limiar_epss": settings.SAURON_FILA_EPSS_LIMIAR,
    })
    resposta["Cache-Control"] = "no-store"
    return resposta


@require_POST
def exportar_tecnico(request):
    from inventario.aplicacao.relatorio_tecnico import exportar
    try:
        conteudo = exportar(request.user)
    except ValidationError:
        return HttpResponse("Não foi possível gerar o relatório.", status=400)
    resposta = HttpResponse(conteudo, content_type="text/html; charset=utf-8")
    resposta["Content-Disposition"] = 'attachment; filename="sauron-tecnico.html"'
    resposta["Cache-Control"] = "no-store"
    resposta["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
    return resposta
