from contextlib import nullcontext
from unittest.mock import MagicMock, patch

from django.core.management.base import CommandError
from django.test import SimpleTestCase

from inventario.management.commands.configurar_postgres_aplicacao import Command
from sauron_web.banco import configurar_banco


ADMIN = "postgresql://admin:senha@postgres:5432/sauron?sslmode=disable"
APP = "postgresql://sauron_app:p%40ss@postgres:5432/sauron?sslmode=disable"


class ConfiguracaoPostgresAplicacao(SimpleTestCase):
    def setUp(self):
        self.conexao = MagicMock()
        self.conexao.vendor = "postgresql"
        self.cursor = self.conexao.cursor.return_value.__enter__.return_value
        self.settings_mock = MagicMock()
        self.settings_mock.DATABASES = {"default": configurar_banco(ADMIN, {})}
        self.patches = [
            patch("inventario.management.commands.configurar_postgres_aplicacao.connection", self.conexao),
            patch("inventario.management.commands.configurar_postgres_aplicacao.settings", self.settings_mock),
            patch("inventario.management.commands.configurar_postgres_aplicacao.transaction.atomic", return_value=nullcontext()),
            patch.dict("os.environ", {"SAURON_POSTGRES_APP_URL": APP}),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def test_cria_role_e_limita_auditoria_e_migracoes(self):
        self.cursor.fetchone.side_effect = [("admin",), None, ("CREATE ROLE ja_escapada",), (False,) * 9]
        Command().handle()
        comandos = [args[0] for args, _ in self.cursor.execute.call_args_list]
        self.assertTrue(any("REVOKE ALL PRIVILEGES ON TABLE inventario_registroauditoria" in c for c in comandos))
        self.assertTrue(any("REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON TABLE django_migrations" in c for c in comandos))
        parametros = [args[1] for args, _ in self.cursor.execute.call_args_list if len(args) > 1]
        self.assertTrue(any("p@ss" in valores for valores in parametros))

    def test_recusa_role_existente_com_privilegios(self):
        self.cursor.fetchone.side_effect = [("admin",), (9, True, False, False, False, False), (False,), (False,)]
        with self.assertRaises(CommandError):
            Command().handle()
        comandos = [args[0] for args, _ in self.cursor.execute.call_args_list]
        self.assertFalse(any("GRANT " in comando for comando in comandos))

    def test_recusa_acesso_herdado_a_auditoria(self):
        self.cursor.fetchone.side_effect = [("admin",), None, ("CREATE ROLE ja_escapada",),
                                           (False, False, True, False, False, False, False, False, False)]
        with self.assertRaises(CommandError):
            Command().handle()

    def test_recusa_banco_diferente_antes_de_alterar_role(self):
        with patch.dict("os.environ", {"SAURON_POSTGRES_APP_URL": APP.replace("/sauron?", "/outro?")}):
            with self.assertRaises(CommandError):
                Command().handle()
        self.conexao.cursor.assert_not_called()
