"""Guardas e metadados compartilhados pelos ensaios PostgreSQL."""
from django.apps import apps
from django.core.management.base import CommandError
from django.db import connection, connections


def validar_destino_descartavel(confirmado):
    nome = str(connection.settings_dict['NAME'])
    if connection.vendor != 'postgresql' or not nome.startswith('sauron_migracao_') or not confirmado:
        raise CommandError('Exige PostgreSQL descartável com nome sauron_migracao_* e --destino-descartavel.')


def modelos_transferidos():
    return [m for m in apps.get_models(include_auto_created=True) if m._meta.managed and not m._meta.proxy
            and m._meta.label_lower != 'sessions.session']


def tabelas_e_migracoes(banco):
    with connections[banco].cursor() as cursor:
        tabelas = set(connections[banco].introspection.table_names(cursor))
        if 'django_migrations' not in tabelas:
            raise CommandError('A origem ou o destino não contém migrações Django.')
        cursor.execute('SELECT app, name FROM django_migrations')
        migracoes = set(cursor.fetchall())
    return tabelas, migracoes
