"""Concede à conta operacional acesso ao esquema preparado do PostgreSQL."""

import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from sauron_web.banco import configurar_banco


class Command(BaseCommand):
    help = "Configura a conta PostgreSQL restrita após aplicar as migrações."

    def handle(self, *args, **options):
        url = os.environ.get("SAURON_POSTGRES_APP_URL", "")
        if connection.vendor != "postgresql" or not url:
            raise CommandError("A configuração exige PostgreSQL e SAURON_POSTGRES_APP_URL.")
        try:
            destino = configurar_banco(url, {})
        except ValueError as erro:
            raise CommandError("URL da conta operacional inválida.") from erro
        admin = settings.DATABASES["default"]
        if (destino.get("ENGINE") != "django.db.backends.postgresql"
                or destino.get("USER") != "sauron_app" or not destino.get("PASSWORD")
                or any(str(destino.get(k)) != str(admin.get(k)) for k in ("NAME", "HOST", "PORT"))):
            raise CommandError("A conta operacional deve ser sauron_app, com senha, no mesmo banco e servidor.")

        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SELECT current_user")
            if cursor.fetchone()[0] == "sauron_app":
                raise CommandError("A conta de preparação deve ser distinta da operacional.")
            cursor.execute("SELECT oid, rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls FROM pg_roles WHERE rolname = %s", ["sauron_app"])
            role = cursor.fetchone()
            if role:
                oid, *privilegios = role
                cursor.execute("SELECT EXISTS (SELECT 1 FROM pg_auth_members WHERE member = %s)", [oid])
                membro = cursor.fetchone()[0]
                cursor.execute("""SELECT EXISTS (SELECT 1 FROM pg_class WHERE relowner = %s)
                    OR EXISTS (SELECT 1 FROM pg_namespace WHERE nspowner = %s)
                    OR EXISTS (SELECT 1 FROM pg_proc WHERE proowner = %s)
                    OR EXISTS (SELECT 1 FROM pg_database WHERE datdba = %s)""", [oid] * 4)
                proprietario = cursor.fetchone()[0]
                if any(privilegios) or membro or proprietario:
                    raise CommandError("A role existente possui privilégios, vínculos ou objetos; configuração recusada.")
                operacao = "ALTER ROLE %I WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L"
            else:
                operacao = "CREATE ROLE %I WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD %L"
            # format(%I, %L) produz identificador e senha SQL escapados pelo servidor.
            cursor.execute("SELECT format(%s, %s, %s)", [operacao, "sauron_app", destino["PASSWORD"]])
            cursor.execute(cursor.fetchone()[0])
            cursor.execute('REVOKE CREATE ON SCHEMA public FROM PUBLIC, "sauron_app"')
            cursor.execute('GRANT USAGE ON SCHEMA public TO "sauron_app"')
            cursor.execute('REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM "sauron_app"')
            cursor.execute('GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO "sauron_app"')
            cursor.execute('REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON TABLE django_migrations FROM "sauron_app"')
            cursor.execute('REVOKE ALL PRIVILEGES ON TABLE inventario_registroauditoria FROM "sauron_app"')
            cursor.execute('GRANT SELECT, INSERT ON TABLE inventario_registroauditoria TO "sauron_app"')
            cursor.execute('REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM "sauron_app"')
            cursor.execute('GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO "sauron_app"')
            cursor.execute("""SELECT has_schema_privilege('sauron_app', 'public', 'CREATE'),
                has_database_privilege('sauron_app', current_database(), 'CREATE'),
                has_table_privilege('sauron_app', 'inventario_registroauditoria', 'UPDATE'),
                has_table_privilege('sauron_app', 'inventario_registroauditoria', 'DELETE'),
                has_table_privilege('sauron_app', 'inventario_registroauditoria', 'TRUNCATE'),
                has_table_privilege('sauron_app', 'django_migrations', 'INSERT'),
                has_table_privilege('sauron_app', 'django_migrations', 'UPDATE'),
                has_table_privilege('sauron_app', 'django_migrations', 'DELETE'),
                has_table_privilege('sauron_app', 'django_migrations', 'TRUNCATE')""")
            if any(cursor.fetchone()):
                raise CommandError("Privilégios herdados impedem restringir a conta operacional.")
        self.stdout.write(self.style.SUCCESS("Conta PostgreSQL operacional configurada."))
