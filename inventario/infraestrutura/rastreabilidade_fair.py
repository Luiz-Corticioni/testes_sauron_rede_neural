"""Observações limitadas do processo FAIR; não autenticam o ambiente."""
from hashlib import sha256
from pathlib import Path
import platform
import sys

import django
import numpy
from django.conf import settings

ARQUIVOS = ('inventario/aplicacao/fair.py', 'inventario/matematica/fair.py',
            'inventario/matematica/montecarlo.py')


def observar():
    hashes = {}
    for nome in ARQUIVOS:
        try:
            hashes[nome] = sha256((Path(settings.BASE_DIR) / nome).read_bytes()).hexdigest()
        except OSError:
            hashes[nome] = None
    return {'python': '.'.join(str(v) for v in sys.version_info[:3]),
            'implementacao_python': platform.python_implementation(),
            'arquitetura': platform.machine() or None, 'django': django.get_version(),
            'numpy': numpy.__version__, 'arquivos_sha256': hashes}


def resumir(antes, depois):
    completos = all(antes.get(chave) and depois.get(chave)
                    for chave in ('python', 'implementacao_python', 'arquitetura', 'django', 'numpy'))
    completos = completos and all(antes.get('arquivos_sha256', {}).get(nome)
                                   and depois.get('arquivos_sha256', {}).get(nome) for nome in ARQUIVOS)
    estado = ('indisponivel' if not completos else
              'sem_alteracao_detectada' if antes == depois else 'alteracao_detectada')
    return {'versao': 'alethion.fair-observacoes/1', 'antes': antes, 'depois': depois, 'estado': estado,
            'limite': 'Arquivos em disco e versões observadas não autenticam código carregado, imagem ou dependências.'}


def comparar(registro):
    """Compara somente os indicadores disponíveis, sem autenticar o registro."""
    atual = observar()
    if not isinstance(registro, dict):
        registro = {}
    antes, depois = registro.get('antes'), registro.get('depois')
    if not isinstance(antes, dict) or not isinstance(depois, dict):
        antes, depois = {}, {}
    valido = registro.get('versao') == 'alethion.fair-observacoes/1' and registro.get('estado') == 'sem_alteracao_detectada'
    campos = ('python', 'implementacao_python', 'arquitetura', 'django', 'numpy', 'arquivos_sha256')
    verificacoes = {}
    for campo in campos:
        valor = atual[campo]
        disponivel = bool(valor) and (campo != 'arquivos_sha256' or all(valor.values()))
        verificacoes[campo] = bool(valido and disponivel and antes.get(campo) == depois.get(campo) == valor)
    return verificacoes
