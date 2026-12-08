"""Restauração lógica direta em PostgreSQL vazio, exclusivamente para ensaio."""
import json
from collections import defaultdict
from pathlib import Path

from cryptography.fernet import InvalidToken
from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core import serializers
from django.core.exceptions import FieldDoesNotExist
from django.core.management.base import CommandError
from django.core.management.color import no_style
from django.db import DatabaseError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.models.signals import m2m_changed

from inventario.infraestrutura.auditoria import conectar_sinais_autenticacao, verificar_cadeia
from inventario.infraestrutura.backup import PrecisaoJSONEncoder, cifra, decodificar_fixture
from inventario.infraestrutura.ensaio_postgres import modelos_transferidos, tabelas_e_migracoes, validar_destino_descartavel


EXCLUIDOS = {'sessions.session', 'inventario.limitelogin', 'inventario.credencialapi', 'inventario.limiteorigemapi'}


def _ler_fixture(arquivo):
    try:
        dados, migracoes = decodificar_fixture(cifra().decrypt(Path(arquivo).read_bytes()))
        itens = json.loads(dados)
    except (InvalidToken, UnicodeError, json.JSONDecodeError, ValueError) as erro:
        raise CommandError('Backup inválido ou chave Fernet incorreta.') from erro
    if not isinstance(itens, list) or not itens:
        raise CommandError('Formato de backup inválido.')
    permitidos = {m._meta.label_lower: m for m in apps.get_models()
                  if m._meta.managed and not m._meta.proxy and m._meta.label_lower not in EXCLUIDOS}
    grupos = defaultdict(list)
    vistos = set()
    for item in itens:
        if not isinstance(item, dict) or set(item) != {'model', 'pk', 'fields'}:
            raise CommandError('Registro de backup inválido.')
        nome, pk, campos = item['model'], item['pk'], item['fields']
        if not isinstance(nome, str) or nome not in permitidos or pk is None or not isinstance(campos, dict):
            raise CommandError('Modelo ou registro não permitido no backup.')
        chave = (nome, str(pk))
        if chave in vistos:
            raise CommandError('Registro duplicado no backup.')
        vistos.add(chave)
        grupos[nome].append(item)
    if not {'contenttypes.contenttype', 'auth.permission'}.issubset(grupos):
        raise CommandError('Backup incompleto: tipos de conteúdo ou permissões ausentes.')
    return dados, grupos, permitidos, migracoes


def _comparar(grupos, permitidos):
    for nome in permitidos.keys() - grupos.keys():
        if permitidos[nome].objects.exists():
            raise CommandError('O destino contém registros ausentes do backup.')
    for nome, itens in grupos.items():
        modelo = permitidos[nome]
        obtidos = serializers.serialize('python', modelo.objects.order_by(modelo._meta.pk.name).iterator())
        obtidos = json.loads(json.dumps(obtidos, cls=PrecisaoJSONEncoder, ensure_ascii=False))
        por_pk = {str(item['pk']): item for item in obtidos}
        if len(por_pk) != len(itens):
            raise CommandError('Divergência na quantidade de registros restaurados.')
        for esperado in itens:
            atual = por_pk.get(str(esperado['pk']))
            if atual is None:
                raise CommandError('Registro restaurado não encontrado.')
            for campo, valor in esperado['fields'].items():
                try:
                    muitos = modelo._meta.get_field(campo).many_to_many
                    outro = atual['fields'][campo]
                except (FieldDoesNotExist, KeyError) as erro:
                    raise CommandError('Campo do backup incompatível com o esquema.') from erro
                if muitos:
                    valor = sorted(valor, key=str)
                    outro = sorted(outro, key=str)
                if valor != outro:
                    raise CommandError('Divergência nos dados restaurados.')


def restaurar_direto(arquivo, confirmado=False):
    """Exige confirmação explícita e um destino de ensaio vazio."""
    validar_destino_descartavel(confirmado)
    dados, grupos, permitidos, migracoes_origem = _ler_fixture(arquivo)
    modelos = modelos_transferidos()
    tabelas, migracoes = tabelas_e_migracoes('default')
    conhecidas = {m._meta.db_table for m in modelos} | {'django_migrations', 'django_session'}
    executor = MigrationExecutor(connection)
    if tabelas != conhecidas or executor.migration_plan(executor.loader.graph.leaf_nodes()):
        raise CommandError('Esquema desconhecido ou migrações pendentes; restauração recusada.')
    usuario = get_user_model()
    relacoes = (usuario.groups.through, usuario.user_permissions.through, Group.permissions.through)
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('SELECT pg_try_advisory_xact_lock(1396786514)')
                if not cursor.fetchone()[0]:
                    raise CommandError('Destino em uso; restauração recusada.')
                nomes = ', '.join(connection.ops.quote_name(t) for t in sorted(tabelas))
                cursor.execute(f'LOCK TABLE {nomes} IN ACCESS EXCLUSIVE MODE NOWAIT')
                if tabelas_e_migracoes('default') != (tabelas, migracoes):
                    raise CommandError('O esquema mudou durante a restauração.')
                if migracoes_origem is not None and migracoes_origem != migracoes:
                    raise CommandError('Migrações do backup diferem do destino; restauração recusada.')
                tecnicas = {'inventario_contadorativo': 'ultimo', 'inventario_travadominio': 'versao'}
                ignoradas = {'django_migrations', 'django_content_type', 'auth_permission', *tecnicas}
                for tabela in sorted(tabelas - ignoradas):
                    cursor.execute(f'SELECT EXISTS (SELECT 1 FROM {connection.ops.quote_name(tabela)})')  # nosec B608
                    if cursor.fetchone()[0]:
                        raise CommandError('Destino não está vazio; restauração recusada.')
                for tabela, coluna in tecnicas.items():
                    cursor.execute(f'SELECT id, {connection.ops.quote_name(coluna)} FROM {connection.ops.quote_name(tabela)}')  # nosec B608
                    if cursor.fetchall() not in ([], [(1, 0)]):
                        raise CommandError('Estado técnico do destino não é inicial.')
                    cursor.execute(f'DELETE FROM {connection.ops.quote_name(tabela)}')  # nosec B608
            for relacao in relacoes:
                m2m_changed.disconnect(sender=relacao, dispatch_uid=f'audit.m2m.{relacao.__name__}')
            Permission.objects.all().delete()
            ContentType.objects.all().delete()
            for objeto in serializers.deserialize('json', dados):
                objeto.save(using='default')
            with connection.cursor() as cursor:
                cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
            _comparar(grupos, permitidos)
            if not verificar_cadeia(verificar_ancora=False)['integra']:
                raise CommandError('Cadeia de auditoria inválida; restauração cancelada.')
            with connection.cursor() as cursor:
                for sql in connection.ops.sequence_reset_sql(no_style(), modelos):
                    cursor.execute(sql)
    except (DatabaseError, serializers.base.DeserializationError, TypeError, ValueError) as erro:
        raise CommandError('Erro ou bloqueio no banco; restauração cancelada.') from erro
    finally:
        conectar_sinais_autenticacao()
