"""Fila consultiva baseada em regras explícitas, independente do modelo linear."""
from django.db.models import Case, IntegerField, Value, When
from django.utils import timezone

from inventario.aplicacao.epss import situacao_epss
from inventario.models import Incidencia


def consultar_fila():
    hoje = timezone.localdate()
    return (Incidencia.objects.exclude(status=Incidencia.Status.CORRIGIDA)
            .select_related("ativo", "vulnerabilidade", "solicitada_por")
            .annotate(ordem_fila=Case(
                When(decisao_pendente__gt="", then=Value(0)),
                When(status=Incidencia.Status.SUGERIDA, then=Value(1)),
                When(status__in=[Incidencia.Status.ABERTA, Incidencia.Status.TRATAMENTO],
                     prazo_correcao__lt=hoje, then=Value(2)),
                When(status__in=[Incidencia.Status.ABERTA, Incidencia.Status.TRATAMENTO],
                     vulnerabilidade__kev=True, ativo__exposto_internet=True, then=Value(3)),
                When(status__in=[Incidencia.Status.ABERTA, Incidencia.Status.TRATAMENTO],
                     vulnerabilidade__kev=True, then=Value(4)),
                When(status__in=[Incidencia.Status.ABERTA, Incidencia.Status.TRATAMENTO],
                     vulnerabilidade__cvss__gte=9, then=Value(5)),
                default=Value(6), output_field=IntegerField(),
            )).order_by("ordem_fila", "detectada_em", "pk"))


def explicar(incidencia):
    descricoes = {
        0: ("Aprovação pendente", "Uma decisão aguarda revisão por outra pessoa."),
        1: ("Confirmar evidência", "O vínculo é sugerido; a afetação ainda não foi confirmada."),
        2: ("Prazo vencido", "O prazo interno de correção foi ultrapassado."),
        3: ("KEV e exposição declarada", "A CVE consta como KEV e o ativo foi marcado como exposto."),
        4: ("KEV", "A CVE consta como KEV no registro local."),
        5: ("CVSS crítico", "A severidade base informada é igual ou superior a 9."),
        6: ("Acompanhar", "Nenhuma das regras anteriores se aplicou."),
    }
    titulo, motivo = descricoes[incidencia.ordem_fila]
    return {"incidencia": incidencia, "titulo": titulo, "motivo": motivo,
            "estado_epss": situacao_epss(incidencia.vulnerabilidade)}
