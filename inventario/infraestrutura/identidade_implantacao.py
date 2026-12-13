"""Indicadores declarados e observados; não autentica a implantação."""
import hashlib
import json
import os
import re

from django.db import DatabaseError, connection
from django.db.migrations.recorder import MigrationRecorder


def identidade_implantacao():
    commit = os.environ.get('SAURON_REVISAO_DECLARADA', '')
    imagem = os.environ.get('SAURON_IMAGEM_SHA256_DECLARADO', '')
    resultado = {
        'versao': 'alethion.identidade-implantacao/1',
        'revisao_declarada': commit if re.fullmatch(r'[0-9a-f]{40}', commit) else None,
        'imagem_sha256_declarado': imagem if re.fullmatch(r'sha256:[0-9a-f]{64}', imagem) else None,
        'banco': connection.vendor,
        'migracoes': None,
    }
    try:
        linhas = list(MigrationRecorder.Migration.objects.using(connection.alias)
                      .order_by('app', 'name').values_list('app', 'name')[:10001])
        if len(linhas) <= 10000:
            canonico = json.dumps(linhas, ensure_ascii=True, separators=(',', ':')).encode('ascii')
            resultado['migracoes'] = {'quantidade': len(linhas), 'sha256': hashlib.sha256(canonico).hexdigest()}
    except DatabaseError:
        pass
    return resultado


def comparar_identidade_implantacao(esperado, atual):
    campos = ('revisao_declarada', 'imagem_sha256_declarado', 'banco', 'migracoes')
    if not isinstance(esperado, dict) or esperado.get('versao') != 'alethion.identidade-implantacao/1':
        return {campo: False for campo in campos}
    return {campo: esperado.get(campo) is not None and esperado.get(campo) == atual.get(campo)
            for campo in campos}
