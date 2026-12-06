"""Ensaia uma transferência SQLite para um PostgreSQL explicitamente descartável."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core import serializers
from django.core.management.base import BaseCommand, CommandError, no_translations
from django.core.management.color import no_style
from django.db import DatabaseError, connection, connections, transaction
from django.db.models.signals import m2m_changed

from inventario.infraestrutura.auditoria import calcular_hash, conectar_sinais_autenticacao, verificar_cadeia
from inventario.infraestrutura.backup import PrecisaoJSONEncoder


ALIAS = "ensaio_origem_sqlite"
EXCLUIDOS = {"sessions.session"}


def validar_destino_descartavel(confirmado):
    nome = str(connection.settings_dict["NAME"])
    if connection.vendor != "postgresql" or not nome.startswith("sauron_migracao_") or not confirmado:
        raise CommandError("Exige PostgreSQL descartável com nome sauron_migracao_* e --destino-descartavel.")


def modelos_transferidos():
    return [m for m in apps.get_models(include_auto_created=True) if m._meta.managed and not m._meta.proxy
            and m._meta.label_lower not in EXCLUIDOS]


def registros(modelo, banco):
    campos = [campo.name for campo in modelo._meta.local_fields]
    return serializers.serialize("python", modelo.objects.using(banco).order_by(modelo._meta.pk.name).iterator(), fields=campos)


def cadeia_origem_integra():
    modelo = apps.get_model("inventario", "RegistroAuditoria")
    anterior = ""
    for registro in modelo.objects.using(ALIAS).order_by("id").iterator():
        if registro.hash_anterior != anterior or registro.hash != calcular_hash(registro):
            return False
        anterior = registro.hash
    return True


def tabelas_e_migracoes(banco):
    with connections[banco].cursor() as cursor:
        tabelas = set(connections[banco].introspection.table_names(cursor))
        if "django_migrations" not in tabelas:
            raise CommandError("A origem ou o destino não contém migrações Django.")
        cursor.execute("SELECT app, name FROM django_migrations")
        migracoes = set(cursor.fetchall())
    return tabelas, migracoes


class Command(BaseCommand):
    help = "Transfere uma cópia SQLite para PostgreSQL vazio e descartável; não é ferramenta de produção."

    def add_arguments(self, parser):
        parser.add_argument("--origem", required=True, type=Path)
        parser.add_argument("--destino-descartavel", action="store_true")

    @no_translations
    def handle(self, *args, **options):
        validar_destino_descartavel(options["destino_descartavel"])
        try:
            origem = options["origem"].resolve(strict=True)
            if not origem.is_file():
                raise ValueError("A origem precisa ser um arquivo SQLite existente.")
            with TemporaryDirectory(prefix="sauron-migracao-") as pasta:
                copia = Path(pasta) / "origem.sqlite3"
                with closing(sqlite3.connect(origem.as_uri() + "?mode=ro", uri=True)) as fonte, closing(sqlite3.connect(copia)) as destino:
                    fonte.backup(destino)
                self._transferir(copia)
        except (OSError, sqlite3.Error, ValueError) as erro:
            raise CommandError(f"Ensaio interrompido: {erro}") from erro
        except DatabaseError as erro:
            raise CommandError("Ensaio interrompido por erro ou bloqueio no banco; verifique o destino isolado.") from erro

    def _transferir(self, copia):
        if ALIAS in connections.databases:
            raise CommandError("Conexão temporária já está em uso.")
        # SQLite não usa credenciais: estes valores removem a configuração PostgreSQL herdada.
        connections.databases[ALIAS] = {
            **connections.databases["default"], "ENGINE": "django.db.backends.sqlite3",
            "NAME": str(copia), "USER": "", "PASSWORD": "", "HOST": "", "PORT": "",  # nosec B105
            "OPTIONS": {}, "CONN_MAX_AGE": 0,
        }
        relacoes = (get_user_model().groups.through, get_user_model().user_permissions.through, Group.permissions.through)
        try:
            with connections[ALIAS].cursor() as cursor:
                cursor.execute("PRAGMA quick_check")
                if cursor.fetchall() != [("ok",)]:
                    raise CommandError("Integridade SQLite inválida.")
                cursor.execute("PRAGMA foreign_key_check")
                if cursor.fetchone():
                    raise CommandError("A origem tem chaves estrangeiras inválidas.")
            tabelas_origem, migracoes_origem = tabelas_e_migracoes(ALIAS)
            tabelas_destino, migracoes_destino = tabelas_e_migracoes("default")
            if tabelas_origem != tabelas_destino or migracoes_origem != migracoes_destino:
                raise CommandError("Esquema ou migrações da origem e destino diferem.")
            modelos = modelos_transferidos()
            tabelas_conhecidas = {m._meta.db_table for m in modelos} | {"django_migrations", "django_session"}
            if tabelas_origem != tabelas_conhecidas:
                raise CommandError("Há tabelas não reconhecidas; a transferência foi recusada.")
            if not cadeia_origem_integra():
                raise CommandError("Cadeia de origem inválida ou chave de auditoria incorreta.")
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_try_advisory_xact_lock(1396786514)")
                    if not cursor.fetchone()[0]:
                        raise CommandError("Destino em uso; o ensaio foi recusado.")
                    nomes = ", ".join(connection.ops.quote_name(t) for t in sorted(tabelas_destino))
                    cursor.execute(f"LOCK TABLE {nomes} IN ACCESS EXCLUSIVE MODE NOWAIT")
                    if tabelas_e_migracoes("default") != (tabelas_destino, migracoes_destino):
                        raise CommandError("O esquema do destino mudou durante o ensaio.")
                    tecnicas = {"inventario_contadorativo": "ultimo", "inventario_travadominio": "versao"}
                    ignoradas = {"django_migrations", "django_content_type", "auth_permission", *tecnicas}
                    # Tabelas foram comparadas à lista de modelos conhecidos; identificadores são escapados pelo backend.
                    for tabela in sorted(tabelas_destino - ignoradas):
                        cursor.execute(f"SELECT EXISTS (SELECT 1 FROM {connection.ops.quote_name(tabela)})")  # nosec B608
                        if cursor.fetchone()[0]:
                            raise CommandError("Destino não está vazio; nenhuma carga foi realizada.")
                    for tabela, coluna in tecnicas.items():
                        cursor.execute(f"SELECT id, {connection.ops.quote_name(coluna)} FROM {connection.ops.quote_name(tabela)}")  # nosec B608
                        if cursor.fetchall() not in ([], [(1, 0)]):
                            raise CommandError("Estado técnico do destino não é inicial; carga recusada.")
                        cursor.execute(f"DELETE FROM {connection.ops.quote_name(tabela)}")  # nosec B608
                for relacao in relacoes:
                    m2m_changed.disconnect(sender=relacao, dispatch_uid=f"audit.m2m.{relacao.__name__}")
                Permission.objects.all().delete()
                ContentType.objects.all().delete()
                for modelo in modelos:
                    dados = registros(modelo, ALIAS)
                    texto = json.dumps(dados, cls=PrecisaoJSONEncoder, ensure_ascii=False)
                    for objeto in serializers.deserialize("json", texto):
                        objeto.save(using="default")
                for modelo in modelos:
                    origem = json.dumps(registros(modelo, ALIAS), cls=PrecisaoJSONEncoder, ensure_ascii=False, sort_keys=True)
                    destino = json.dumps(registros(modelo, "default"), cls=PrecisaoJSONEncoder, ensure_ascii=False, sort_keys=True)
                    if origem != destino:
                        raise CommandError(f"Divergência na comparação de {modelo._meta.label}; carga cancelada.")
                if not verificar_cadeia(verificar_ancora=False)["integra"]:
                    raise CommandError("Cadeia no destino inválida; carga cancelada.")
                with connection.cursor() as cursor:
                    for sql in connection.ops.sequence_reset_sql(no_style(), modelos):
                        cursor.execute(sql)
                    cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
            self.stdout.write(self.style.SUCCESS("Ensaio concluído: registros comparados e cadeia íntegra; sessões não foram transferidas."))
        finally:
            conectar_sinais_autenticacao()
            connections[ALIAS].close()
            del connections[ALIAS]
            del connections.databases[ALIAS]
