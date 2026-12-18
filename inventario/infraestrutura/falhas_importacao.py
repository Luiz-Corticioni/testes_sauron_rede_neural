"""Última falha sanitizada por fluxo; telemetria não transacional, não auditoria."""
import json
import logging
from datetime import datetime, timezone

from django.conf import settings

from inventario.dominio.observacoes import FORMATOS
from inventario.infraestrutura.arquivos import salvar_json_atomico, trava_arquivo

LOGGER = logging.getLogger(__name__)
FORMATOS_POR_FLUXO = {'scanner': ('trivy', 'osv', 'grype'), 'observacoes': FORMATOS}
ETAPAS = ('formulario', 'previa', 'gravacao', 'desconhecida')


def registrar(fonte, formato, etapa):
    if fonte not in FORMATOS_POR_FLUXO:
        raise ValueError('Fluxo de importação desconhecido.')
    formato = formato if formato in FORMATOS_POR_FLUXO[fonte] else 'desconhecido'
    etapa = etapa if etapa in ETAPAS else 'desconhecida'
    dados = {'formato': formato, 'etapa': etapa, 'data': datetime.now(timezone.utc).isoformat()}
    LOGGER.warning('Falha de importação: fluxo=%s formato=%s etapa=%s.', fonte, formato, etapa)
    caminho = settings.DATA_DIR / 'diagnostico_importacoes' / f'{fonte}.json'
    try:
        with trava_arquivo(caminho.with_suffix('.lock')):
            salvar_json_atomico(caminho, dados)
    except OSError:
        LOGGER.error('Não foi possível salvar o diagnóstico local: fluxo=%s.', fonte)


def ler(fonte):
    if fonte not in FORMATOS_POR_FLUXO:
        raise ValueError('Fluxo de importação desconhecido.')
    caminho = settings.DATA_DIR / 'diagnostico_importacoes' / f'{fonte}.json'
    try:
        if caminho.stat().st_size > 1024:
            return None
        dados = json.loads(caminho.read_text(encoding='utf-8'))
        if (not isinstance(dados, dict) or set(dados) != {'formato', 'etapa', 'data'}
                or dados['formato'] not in (*FORMATOS_POR_FLUXO[fonte], 'desconhecido')
                or dados['etapa'] not in ETAPAS):
            return None
        data = datetime.fromisoformat(dados['data'])
        if data.tzinfo is None or data.utcoffset() is None:
            return None
        return dados
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return None
