"""Interseção consultiva dos destinos exibidos com serviços declarados."""
from django.db.models import Count

from inventario.aplicacao.cobertura import LEITURA as LEITURA_COBERTURA
from inventario.models import ServicoNegocio

PERMISSOES = (*LEITURA_COBERTURA, 'inventario.view_serviconegocio')
LIMITE_SERVICOS = 50


def contexto_servicos(usuario, resultado):
    if not usuario.has_perms(PERMISSOES):
        return None
    # Somente os destinos efetivamente exibidos, para não insinuar análise integral.
    destinos = {item['id'] for item in resultado['itens']}
    servicos = list(ServicoNegocio.objects.filter(perimetro__membros__ativo_id__in=destinos)
        .annotate(ativos_exibidos=Count('perimetro__membros__ativo_id', distinct=True))
        .order_by('nome', 'pk').values('id', 'nome', 'criticidade', 'ativos_exibidos')[:LIMITE_SERVICOS+1])
    return {'servicos': servicos[:LIMITE_SERVICOS], 'servicos_limitados': len(servicos) > LIMITE_SERVICOS,
            'destinos_consultados': len(destinos), 'destinos_limitados': resultado['limitado']}
