"""Fila consultiva baseada em regras explícitas, independente do modelo linear."""
from datetime import timedelta
from django.db.models import Case, IntegerField, Value, When
from django.utils import timezone

from inventario.aplicacao.epss import filtro_epss_coerente, situacao_epss_fila
from inventario.models import Incidencia


def consultar_fila(politica=None):
    if politica is None:
        from inventario.aplicacao.politica_fila import vigente
        politica = vigente()
    hoje = timezone.localdate()
    hoje_epss = timezone.now().date()
    return (Incidencia.objects.exclude(status=Incidencia.Status.CORRIGIDA)
            .select_related("ativo", "vulnerabilidade", "vulnerabilidade__epss_observacao", "solicitada_por")
            .annotate(ordem_fila=Case(
                When(decisao_pendente__gt="", then=Value(0)),
                When(status=Incidencia.Status.SUGERIDA, then=Value(1)),
                When(status__in=[Incidencia.Status.ABERTA, Incidencia.Status.TRATAMENTO],
                     prazo_correcao__lt=hoje, then=Value(2)),
                When(status__in=[Incidencia.Status.ABERTA, Incidencia.Status.TRATAMENTO],
                     vulnerabilidade__kev=True, ativo__exposto_internet=True, then=Value(3)),
                When(status__in=[Incidencia.Status.ABERTA, Incidencia.Status.TRATAMENTO],
                     vulnerabilidade__kev=True, then=Value(4)),
                When(filtro_epss_coerente("vulnerabilidade__"),
                     status__in=[Incidencia.Status.ABERTA, Incidencia.Status.TRATAMENTO],
                     vulnerabilidade__epss__gte=politica['limiar_epss'],
                     vulnerabilidade__epss_data__range=(hoje_epss-timedelta(days=2), hoje_epss), then=Value(5)),
                When(status__in=[Incidencia.Status.ABERTA, Incidencia.Status.TRATAMENTO],
                     vulnerabilidade__cvss__gte=politica['limiar_cvss'], then=Value(6)),
                default=Value(7), output_field=IntegerField(),
            )).order_by("ordem_fila", "detectada_em", "pk"))


def explicar(incidencia):
    descricoes = {
        0: ("Aprovação pendente", "Uma decisão aguarda revisão por outra pessoa."),
        1: ("Confirmar evidência", "O vínculo é sugerido; a afetação ainda não foi confirmada."),
        2: ("Prazo vencido", "O prazo interno de correção foi ultrapassado."),
        3: ("KEV e exposição declarada", "A CVE consta como KEV e o ativo foi marcado como exposto."),
        4: ("KEV", "A CVE consta como KEV no registro local."),
        5: ("EPSS recente acima do limiar", "O EPSS local recente atinge o limiar configurado."),
        6: ("CVSS acima do limiar", "A severidade base atinge o limiar configurado."),
        7: ("Acompanhar", "Nenhuma das regras anteriores se aplicou."),
    }
    titulo, motivo = descricoes[incidencia.ordem_fila]
    return {"incidencia": incidencia, "titulo": titulo, "motivo": motivo,
            "estado_epss": situacao_epss_fila(incidencia.vulnerabilidade)}
