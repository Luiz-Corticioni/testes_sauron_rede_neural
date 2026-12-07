from django import forms
from django.contrib import messages
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError
from django.db.models import OuterRef, Subquery
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from inventario.aplicacao.investigacoes import abrir, registrar
from inventario.models import DecisaoAchadoScanner, Incidencia, Investigacao, RegistroInvestigacao, RevisaoAchadoScanner


def contexto_evidencias(usuario, incidencia):
    from inventario.aplicacao.documentos import LEITURA
    if not usuario.has_perms(LEITURA):
        return {'decisoes_scanner': None, 'decisoes_scanner_limitadas': False}
    ultima = RevisaoAchadoScanner.objects.filter(relatorio_id=OuterRef('revisao__relatorio_id'),
        indice=OuterRef('revisao__indice')).order_by('-pk')
    registros = list(DecisaoAchadoScanner.objects.filter(incidencia=incidencia)
        .select_related('autor', 'arquivo', 'revisao__autor', 'revisao__relatorio').annotate(ultima_revisao_id=Subquery(ultima.values('pk')[:1]))[:21])
    for registro in registros:
        relatorio, indice = registro.revisao.relatorio, registro.revisao.indice
        achado = relatorio.achados[indice] if isinstance(relatorio.achados, list) and 0 <= indice < len(relatorio.achados) else None
        cve = achado.get('cve') if isinstance(achado, dict) else None
        registro.contexto_divergente = (relatorio.ativo_id != incidencia.ativo_id
            or not isinstance(cve, str) or not incidencia.vulnerabilidade.cve_id
            or cve.upper() != incidencia.vulnerabilidade.cve_id.upper()
            or bool(registro.arquivo_id and registro.arquivo.relatorio_id != relatorio.pk))
    return {'decisoes_scanner': registros[:20], 'decisoes_scanner_limitadas': len(registros) > 20}


class InvestigacaoForm(forms.Form):
    titulo = forms.CharField(label='Título', max_length=160)


class RegistroForm(forms.Form):
    tipo = forms.ChoiceField(label='Tipo', choices=RegistroInvestigacao.TIPOS)
    descricao = forms.CharField(label='Descrição', max_length=2000, widget=forms.Textarea(attrs={'rows': 4}))


@require_GET
def lista(request, incidencia_id):
    incidencia = get_object_or_404(Incidencia.objects.select_related('ativo', 'vulnerabilidade'), pk=incidencia_id)
    investigacoes = Paginator(incidencia.investigacoes.select_related('autor'), 50).get_page(request.GET.get('page'))
    resposta = render(request, 'inventario/investigacoes_lista.html', {
        'incidencia': incidencia, 'investigacoes': investigacoes, 'form': InvestigacaoForm(),
        **contexto_evidencias(request.user, incidencia)})
    resposta['Cache-Control'] = 'no-store'
    return resposta


@require_POST
def criar(request, incidencia_id):
    incidencia = get_object_or_404(Incidencia, pk=incidencia_id)
    form = InvestigacaoForm(request.POST)
    if form.is_valid():
        try:
            investigacao = abrir(request.user, incidencia.pk, form.cleaned_data['titulo'])
            return redirect('investigacao_detalhe', pk=investigacao.pk)
        except ValidationError as erro:
            form.add_error(None, erro)
    resposta = render(request, 'inventario/investigacoes_lista.html', {
        'incidencia': incidencia, 'investigacoes': Paginator(incidencia.investigacoes.select_related('autor'), 50).get_page(1), 'form': form,
        **contexto_evidencias(request.user, incidencia)}, status=400)
    resposta['Cache-Control'] = 'no-store'
    return resposta


@require_GET
def detalhe(request, pk):
    investigacao = get_object_or_404(Investigacao.objects.select_related('incidencia__ativo', 'incidencia__vulnerabilidade', 'autor'), pk=pk)
    resposta = render(request, 'inventario/investigacao_detalhe.html', {'investigacao': investigacao,
        'registros': Paginator(investigacao.registros.select_related('autor'), 50).get_page(request.GET.get('page')), 'form': RegistroForm()})
    resposta['Cache-Control'] = 'no-store'
    return resposta


@require_POST
def adicionar_registro(request, pk):
    investigacao = get_object_or_404(Investigacao.objects.select_related('incidencia__ativo', 'incidencia__vulnerabilidade', 'autor'), pk=pk)
    form = RegistroForm(request.POST)
    if form.is_valid():
        try:
            registrar(request.user, pk, form.cleaned_data['tipo'], form.cleaned_data['descricao'])
            messages.success(request, 'Registro adicionado à investigação.')
            return redirect('investigacao_detalhe', pk=pk)
        except ValidationError as erro:
            form.add_error(None, erro)
    resposta = render(request, 'inventario/investigacao_detalhe.html', {'investigacao': investigacao,
        'registros': Paginator(investigacao.registros.select_related('autor'), 50).get_page(1), 'form': form}, status=400)
    resposta['Cache-Control'] = 'no-store'
    return resposta
