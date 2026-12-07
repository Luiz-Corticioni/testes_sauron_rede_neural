from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import OuterRef, Subquery
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from datetime import timedelta

from inventario.aplicacao.remediacao import sugerir_correcao
from inventario.aplicacao.vex_emissao import emitir_vex
from inventario.aplicacao.tickets import criar_ticket, registrar_verificacao
from inventario.dominio.observacoes import LIMITE_BYTES
from inventario.models import Incidencia, ObservacaoImportada, SugestaoCorrecao, TicketRemediacao, VerificacaoTicket


class ComparacaoForm(forms.Form):
    observacao = forms.IntegerField(min_value=1, label="Número da observação Trivy revisada")
    observado_em = forms.CharField(max_length=40, label="Data do novo scan com fuso", help_text="Exemplo: 2026-11-20T14:30:00-03:00")
    fonte = forms.CharField(max_length=120, label="Identidade declarada da fonte")
    versao = forms.CharField(max_length=120, label="Versão declarada da fonte")
    declaracao = forms.CharField(max_length=500, label="Vínculo e cobertura", help_text="Explique por que o alvo pertence ao ativo e o que foi coberto pelo scan.")
    confirmar = forms.BooleanField(label="Confirmei que o alvo e o escopo do novo scan são comparáveis à observação anterior.")
    arquivo = forms.FileField(label="Novo relatório Trivy JSON (até 2 MiB)")

    def clean_arquivo(self):
        arquivo = self.cleaned_data["arquivo"]
        if arquivo.size > LIMITE_BYTES:
            raise forms.ValidationError("Arquivo excede 2 MiB.")
        return arquivo


class EmissaoVEXForm(forms.Form):
    autor = forms.CharField(max_length=200, label="Autor da declaração (pessoa ou organização)")
    confirmar = forms.BooleanField(label="Revisei a identidade do produto e a evidência, e autorizo incluí-la no arquivo.")


class TicketForm(forms.Form):
    provedor = forms.ChoiceField(choices=[("jira", "Jira"), ("glpi", "GLPI")], label="Sistema de chamados")
    confirmar = forms.BooleanField(label="Autorizo enviar a identificação da incidência, CVE e prazo para o sistema escolhido.")


class VerificacaoTicketForm(forms.Form):
    resultado = forms.ChoiceField(choices=VerificacaoTicket.RESULTADOS, label='Resultado da consulta manual')
    referencia = forms.CharField(max_length=40, required=False, label='Identificador externo encontrado')
    justificativa = forms.CharField(max_length=500, label='Como e quando verificou',
        help_text='Não inclua credenciais, dados pessoais desnecessários ou conteúdo confidencial.')
    confirmar = forms.BooleanField(label='Consultei o sistema externo e esta é uma declaração minha.')


@require_http_methods(["GET", "POST"])
def ticket_web(request, pk):
    incidencia = get_object_or_404(Incidencia.objects.select_related("ativo", "vulnerabilidade"), pk=pk)
    form = TicketForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            ticket = criar_ticket(pk, form.cleaned_data["provedor"], request.user)
            messages.info(request, f"Chamado #{ticket.pk}: {ticket.get_estado_display()}.")
            return redirect("ticket_remediacao", pk=pk)
        except ValidationError as erro:
            form.add_error(None, erro)
    ultima = VerificacaoTicket.objects.filter(ticket_id=OuterRef('pk')).order_by('-criada_em', '-pk')
    tickets = list(TicketRemediacao.objects.filter(incidencia=incidencia).select_related("solicitado_por")
        .annotate(ultima_verificacao=Subquery(ultima.values('resultado')[:1]),
                  data_verificacao=Subquery(ultima.values('criada_em')[:1])).order_by('pk'))
    limite = timezone.now() - timedelta(minutes=5)
    for ticket in tickets:
        ticket.envio_prolongado = ticket.estado == 'ENVIANDO' and ticket.atualizado_em <= limite
        ticket.ultima_verificacao_rotulo = dict(VerificacaoTicket.RESULTADOS).get(ticket.ultima_verificacao)
    resposta = render(request, "inventario/remediacao_ticket.html", {"inc": incidencia, "form": form, "tickets": tickets})
    resposta["Cache-Control"] = "no-store"
    return resposta


@require_http_methods(['GET', 'POST'])
def verificar_ticket_web(request, pk):
    ticket = get_object_or_404(TicketRemediacao.objects.select_related('incidencia'), pk=pk)
    form = VerificacaoTicketForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            registrar_verificacao(ticket.pk, form.cleaned_data['resultado'], form.cleaned_data['referencia'],
                                  form.cleaned_data['justificativa'], request.user)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            messages.success(request, 'Verificação declarada registrada; nenhum chamado foi reenviado.')
            return redirect('verificar_ticket', pk=ticket.pk)
    verificacoes = list(ticket.verificacoes.select_related('autor')[:21])
    resposta = render(request, 'inventario/remediacao_ticket_verificar.html', {'ticket': ticket, 'form': form,
        'verificacoes': verificacoes[:20], 'limitadas': len(verificacoes) > 20})
    resposta['Cache-Control'] = 'no-store'
    return resposta


@require_http_methods(["GET", "POST"])
def exportar_vex(request, pk):
    incidencia = get_object_or_404(Incidencia.objects.select_related("ativo", "vulnerabilidade", "software"), pk=pk)
    form = EmissaoVEXForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            conteudo = emitir_vex(pk, form.cleaned_data["autor"], request.user)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            resposta = HttpResponse(conteudo, content_type="application/json; charset=utf-8")
            resposta["Content-Disposition"] = f'attachment; filename="openvex-{incidencia.pk}.json"'
            resposta["Cache-Control"] = "no-store"
            return resposta
    resposta = render(request, "inventario/remediacao_vex.html", {"inc": incidencia, "form": form})
    resposta["Cache-Control"] = "no-store"
    return resposta


@require_http_methods(["GET", "POST"])
def comparar(request, pk):
    incidencia = get_object_or_404(Incidencia.objects.select_related("ativo", "vulnerabilidade"), pk=pk)
    form = ComparacaoForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            sugestao = sugerir_correcao(pk, d["observacao"], d["arquivo"].read(LIMITE_BYTES + 1),
                                       d["observado_em"], d["declaracao"], d["fonte"], d["versao"], request.user)
            messages.success(request, f"Sugestão #{sugestao.pk} registrada. A incidência não foi alterada.")
            return redirect("comparar_correcao", pk=pk)
        except ValidationError as erro:
            form.add_error(None, erro)
        except Incidencia.DoesNotExist:
            form.add_error(None, "Incidência não encontrada.")
        except ObservacaoImportada.DoesNotExist:
            form.add_error("observacao", "Observação não encontrada.")
    from inventario.aplicacao.retencao_observacoes import corte_retencao
    sugestoes = SugestaoCorrecao.objects.filter(incidencia=incidencia, criado_em__gt=corte_retencao(),
        dados_eliminados=False).select_related("observacao", "criado_por").order_by("-criado_em")[:50]
    resposta = render(request, "inventario/remediacao_comparar.html", {"inc": incidencia, "form": form, "sugestoes": sugestoes})
    resposta["Cache-Control"] = "no-store"
    return resposta
