"""Sugestões de navegação não substituem validação nem confirmação do formulário."""
from inventario.models import Ativo


def ativo_sugerido(request):
    if request.method != 'GET' or 'ativo' not in request.GET:
        return None, False
    ids = request.GET.getlist('ativo')
    limite = Ativo._meta.pk.max_length
    if len(ids) == 1 and len(ids[0]) <= limite and Ativo.objects.filter(pk=ids[0]).exists():
        return ids[0], False
    return None, True
