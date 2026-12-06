"""Revisão humana de associação entre um alerta Wazuh e um ativo."""
import re
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from inventario.aplicacao.autorizacao import exigir
from inventario.aplicacao.observacoes import REVISAR
from inventario.aplicacao.retencao_observacoes import EXPIRADA, corte_retencao
from inventario.dominio.observacoes import texto
from inventario.infraestrutura.auditoria import registrar_evento, travar_escrita, usar_usuario
from inventario.models import Ativo, ObservacaoImportada, ReconciliacaoObservacao

PERMISSOES = (*REVISAR, 'inventario.view_ativo')


def validar_observacao(observacao):
    agente = observacao.dados.get('agente_id') if isinstance(observacao.dados, dict) else None
    if observacao.formato != 'wazuh' or observacao.tipo != 'ALERTA' or not isinstance(agente, str) or not re.fullmatch(r'[0-9]{1,16}', agente):
        raise ValidationError('A reconciliação exige um alerta Wazuh com identificador de agente válido.')
    if observacao.erro == EXPIRADA or observacao.recebido_em <= corte_retencao():
        raise ValidationError('Observação fora da retenção; importe evidência atual.')
    if not timezone.now()-timedelta(days=90) <= observacao.observado_em <= timezone.now():
        raise ValidationError('O alerta deve ter sido observado nos últimos 90 dias; obtenha evidência atual.')
    return agente


def candidatos(observacao, usuario):
    exigir(usuario, *PERMISSOES)
    agente = validar_observacao(observacao)
    return (ReconciliacaoObservacao.objects.filter(observacao__formato='wazuh',
        observacao__identidade_fonte=observacao.identidade_fonte, observacao__dados__agente_id=agente,
        observacao__recebido_em__gt=corte_retencao(), criada_em__gt=corte_retencao())
        .exclude(observacao__erro=EXPIRADA).select_related('ativo', 'autor', 'observacao')[:21])


@transaction.atomic
def registrar(observacao_id, ativo_id, resultado, justificativa, usuario):
    travar_escrita()
    usuario = exigir(usuario, *PERMISSOES)
    observacao = ObservacaoImportada.objects.select_for_update().get(pk=observacao_id)
    validar_observacao(observacao)
    ativo = Ativo.objects.get(pk=ativo_id)
    if resultado not in dict(ReconciliacaoObservacao.RESULTADOS):
        raise ValidationError('Escolha uma decisão válida.')
    if resultado == 'CONFIRMADA' and ativo.status in ('INATIVO', 'BAIXADO'):
        raise ValidationError('A confirmação exige um ativo ativo ou em manutenção.')
    try:
        justificativa = texto(justificativa, 'Justificativa', 500)
    except ValueError as erro:
        raise ValidationError(str(erro)) from erro
    decisao = ReconciliacaoObservacao(observacao=observacao, ativo=ativo, resultado=resultado,
                                       justificativa=justificativa, autor=usuario)
    decisao.full_clean()
    with usar_usuario(usuario):
        decisao.save()
        registrar_evento('RECONCILIAR_OBSERVACAO', 'ObservacaoImportada', observacao.pk,
                         {'reconciliacao': decisao.pk, 'ativo': ativo.pk, 'resultado': resultado})
    return decisao
