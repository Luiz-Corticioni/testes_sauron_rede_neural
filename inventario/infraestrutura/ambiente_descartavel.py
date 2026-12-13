"""Configura um processo de ensaio antes de inicializar o Django."""
import os
from pathlib import Path


def configurar(pasta):
    pasta = Path(pasta)
    for chave in tuple(os.environ):
        if chave.startswith('SAURON_') or chave in {'DATABASE_URL', 'NVD_API_KEY'}:
            del os.environ[chave]
    os.environ.update(DJANGO_SETTINGS_MODULE='sauron_web.settings', SAURON_DEBUG='1',
        SAURON_DATA_DIR=str(pasta), SAURON_DB_PATH=str(pasta / 'descartavel.sqlite3'),
        SAURON_AUDIT_ANCHOR_PATH=str(pasta / 'ancora.jsonl'), SAURON_ALLOWED_HOSTS='testserver',
        SAURON_EXIGIR_POSTGRES='0', DATABASE_URL='', SAURON_ROTINAS_SEM_REDE='1')
