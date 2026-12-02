"""Exportação limitada e auditada da fila de incidências."""
import hashlib
from django.conf import settings
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone
from inventario.aplicacao.autorizacao import exigir
from inventario.aplicacao.fila_decisoes import consultar_fila, explicar
from inventario.infraestrutura.auditoria import registrar_evento, travar_escrita, usar_usuario

PERMISSOES = ("inventario.view_incidencia", "inventario.view_ativo", "inventario.view_vulnerabilidade", "inventario.change_incidencia")
LIMITE = 200


@transaction.atomic
def exportar(usuario):
    travar_escrita()
    usuario = exigir(usuario, *PERMISSOES)
    fila = consultar_fila()
    total = fila.count()
    itens = [explicar(i) for i in fila[:LIMITE]]
    conteudo = render_to_string("inventario/relatorio_tecnico_exportacao.html", {
        "gerado_em": timezone.now(), "itens": itens, "total": total, "limite": LIMITE,
        "limiar_epss": settings.SAURON_FILA_EPSS_LIMIAR, "limiar_cvss": settings.SAURON_FILA_CVSS_LIMIAR,
    })
    with usar_usuario(usuario):
        registrar_evento("EXPORTAR_TECNICO", "RelatorioTecnico", "html", {
            "sha256": hashlib.sha256(conteudo.encode("utf-8")).hexdigest(), "total": total, "exibidos": len(itens)})
    return conteudo
