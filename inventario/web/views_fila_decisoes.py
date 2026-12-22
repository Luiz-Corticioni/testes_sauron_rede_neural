import re
from django.core.paginator import Paginator
from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import HttpResponse
from django.db.models import OuterRef, Q, Subquery
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from inventario.aplicacao.fila_decisoes import consultar_fila, explicar
from inventario.aplicacao.politica_fila import publicar, vigente
from inventario.models import Incidencia, PoliticaFila, Vulnerabilidade
from inventario.web.paginacao import buscar

LIMITE_RELATORIOS_CONTEXTO = 10


@require_GET
def fila(request):
    try:
        politica = vigente()
    except ValidationError:
        resposta = HttpResponse('A política da fila é inválida ou usa regras não suportadas.', status=503)
        resposta['Cache-Control'] = 'no-store'
        return resposta
    qs = buscar(consultar_fila(politica), request.GET,
                ("id", "ativo__hostname", "ativo__nome", "vulnerabilidade__cve_id"))
    ids = request.GET.getlist('incidencia')
    incidencia_filtro = ids[0].strip() if len(ids) == 1 else ''
    incidencia_invalida = len(ids) > 1 or len(incidencia_filtro) > Incidencia._meta.pk.max_length
    if incidencia_invalida:
        qs = qs.none()
    elif incidencia_filtro:
        qs = qs.filter(pk=incidencia_filtro)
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
    from inventario.aplicacao.cobertura import LEITURA as LEITURA_COBERTURA
    pode_filtrar_servico = request.user.has_perms((*LEITURA_COBERTURA, 'inventario.view_serviconegocio'))
    servico_texto = request.GET.get('servico', '').strip()
    servico_selecionado = None
    servico_invalido = False
    if servico_texto:
        if (pode_filtrar_servico and re.fullmatch(r'[1-9][0-9]{0,18}', servico_texto)
                and int(servico_texto) <= 2**63 - 1):
            from inventario.models import MembroPerimetro, ServicoNegocio
            servico_selecionado = ServicoNegocio.objects.filter(pk=int(servico_texto)).only(
                'id', 'nome', 'criticidade', 'perimetro_id').first()
        if servico_selecionado is None:
            qs = qs.none()
            servico_invalido = True
        else:
            membros = MembroPerimetro.objects.filter(perimetro_id=servico_selecionado.perimetro_id).values('ativo_id')
            qs = qs.filter(ativo_id__in=membros)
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
    itens = [explicar(i) for i in pagina]
    from inventario.models import AvaliacaoSSVC
    from inventario.aplicacao.ssvc import comparar_contexto_basico, comparar_politica, conferir_contexto_historico
    ultima_ssvc = AvaliacaoSSVC.objects.filter(incidencia_id=OuterRef('incidencia_id')).order_by('-criada_em', '-pk')
    avaliacoes = AvaliacaoSSVC.objects.filter(incidencia_id__in=[item['incidencia'].pk for item in itens],
        pk=Subquery(ultima_ssvc.values('pk')[:1])).only('incidencia_id', 'resultado', 'revisar_em', 'criada_em', 'contexto', 'contexto_sha256')
    ssvc_por_incidencia = {avaliacao.incidencia_id: avaliacao for avaliacao in avaliacoes}
    assinatura_ssvc = None
    if ssvc_por_incidencia:
        from inventario.dominio.ssvc import politica as politica_ssvc
        try:
            assinatura_ssvc = politica_ssvc()[2]
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            pass
    hoje = timezone.localdate()
    for item in itens:
        avaliacao = ssvc_por_incidencia.get(item['incidencia'].pk)
        item['ssvc'] = avaliacao
        item['ssvc_prazo_vencido'] = bool(avaliacao and avaliacao.revisar_em <= hoje)
        item['ssvc_contexto_basico'] = comparar_contexto_basico(item['incidencia'], avaliacao.contexto) if avaliacao else None
        item['ssvc_politica'] = comparar_politica(avaliacao.contexto, assinatura_ssvc) if avaliacao else None
        if avaliacao:
            consulta = request.GET.copy()
            consulta['verificar_contexto'] = item['incidencia'].pk
            item['ssvc_verificar_url'] = '?' + consulta.urlencode()
            if request.GET.get('verificar_contexto') == item['incidencia'].pk:
                item['ssvc_completo'] = conferir_contexto_historico(item['incidencia'], avaliacao, request.user)
    if request.user.has_perms(LEITURA_DOCUMENTOS):
        from inventario.models import DecisaoAchadoScanner, RelatorioScanner, RevisaoAchadoScanner
        from inventario.aplicacao.decisao_achado_scanner import contexto_divergente
        ultima_decisao = DecisaoAchadoScanner.objects.filter(incidencia_id=OuterRef('incidencia_id')).order_by('-criada_em', '-pk')
        ultima_revisao = RevisaoAchadoScanner.objects.filter(relatorio_id=OuterRef('revisao__relatorio_id'),
            indice=OuterRef('revisao__indice')).order_by('-pk')
        registros = DecisaoAchadoScanner.objects.filter(incidencia_id__in=[item['incidencia'].pk for item in itens],
            pk=Subquery(ultima_decisao.values('pk')[:1])).select_related('revisao', 'arquivo').annotate(
                ultima_revisao_id=Subquery(ultima_revisao.values('pk')[:1]))
        por_incidencia = {registro.incidencia_id: registro for registro in registros}
        ids_relatorios = list(dict.fromkeys(por_incidencia[item['incidencia'].pk].revisao.relatorio_id
            for item in itens if item['incidencia'].pk in por_incidencia))[:LIMITE_RELATORIOS_CONTEXTO]
        relatorios = {r.pk: r for r in RelatorioScanner.objects.filter(pk__in=ids_relatorios).only('id', 'ativo_id', 'achados')}
        for item in itens:
            registro = por_incidencia.get(item['incidencia'].pk)
            item['decisao_scanner'] = registro
            if registro:
                relatorio = relatorios.get(registro.revisao.relatorio_id)
                item['contexto_scanner'] = ('nao_verificado' if relatorio is None else
                    'divergente' if contexto_divergente(registro, item['incidencia'], relatorio) else 'compativel')
    resposta = render(request, "inventario/fila_decisoes.html", {
        "itens": itens, "pagina": pagina,
        "busca": request.GET.get("q", "").strip()[:100],
        'incidencia_filtro': incidencia_filtro[:Incidencia._meta.pk.max_length],
        'incidencia_invalida': incidencia_invalida,
        "status_filtro": status, "decisao_filtro": decisao,
        "status_opcoes": [(valor, rotulo) for valor, rotulo in Incidencia.Status.choices if valor in status_validos],
        "parametros": parametros.urlencode(),
        "observacoes": observacoes,
        "confiabilidade_fontes": confiabilidade,
        "limiar_cvss": politica['limiar_cvss'],
        "limiar_epss": politica['limiar_epss'], "politica": politica,
        'pode_filtrar_servico': pode_filtrar_servico, 'servico_selecionado': servico_selecionado,
        'servico_invalido': servico_invalido,
    })
    resposta["Cache-Control"] = "no-store"
    return resposta


class PoliticaFilaForm(forms.Form):
    limiar_epss = forms.FloatField(min_value=0, max_value=1, label='Limiar EPSS (0 a 1)')
    limiar_cvss = forms.FloatField(min_value=0, max_value=10, label='Limiar CVSS (0 a 10)')
    justificativa = forms.CharField(max_length=500, label='Justificativa', widget=forms.Textarea(attrs={'rows': 3}))
    base = forms.CharField(widget=forms.HiddenInput)


@require_http_methods(['GET', 'POST'])
def politica(request):
    try:
        atual = vigente()
    except ValidationError:
        resposta = HttpResponse('A política é inválida ou usa regras não suportadas; procure o administrador.', status=503)
        resposta['Cache-Control'] = 'no-store'
        return resposta
    form = PoliticaFilaForm(request.POST or None, initial=atual)
    if request.method == 'POST' and form.is_valid():
        dados = form.cleaned_data
        try:
            publicar(request.user, dados['limiar_epss'], dados['limiar_cvss'], dados['justificativa'], dados['base'])
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, 'Nova revisão da política registrada.')
            return redirect('politica_fila')
    resposta = render(request, 'inventario/politica_fila.html', {'form': form, 'atual': atual,
        'historico': PoliticaFila.objects.select_related('criado_por')[:50]})
    resposta['Cache-Control'] = 'no-store'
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
