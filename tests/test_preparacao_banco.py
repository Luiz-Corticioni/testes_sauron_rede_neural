
from pathlib import Path
from unittest.mock import patch, Mock
from sauron_web.banco import configurar_banco
from inventario.management.commands.preparar_servidor import Command
from .base import BancoTeste


class PreparacaoBanco(BancoTeste):
    def test_exigencia_postgres_recusa_fallback_e_url_sqlite(self):
        for url in (None, '', 'sqlite:///tmp/exemplo.sqlite3'):
            with self.subTest(url=url), self.assertRaisesMessage(ValueError, 'PostgreSQL obrigatório'):
                configurar_banco(url, {'ENGINE': 'django.db.backends.sqlite3'}, exigir_postgres=True)
        config = configurar_banco('postgresql://app:senha@db/sauron', {}, exigir_postgres=True)
        self.assertEqual(config['ENGINE'], 'django.db.backends.postgresql')

    def test_parser_e_preparacao_sem_caminho_no_postgres(self):
        config=configurar_banco("postgresql://usuario:p%40ss@banco:5432/sauron?sslmode=require",{})
        self.assertEqual(config["PASSWORD"],"p@ss")
        self.assertEqual(config["ENGINE"],"django.db.backends.postgresql")
        settings=Mock(DATA_DIR=Path(self.diretorio.name),DATABASES={"default":config})
        with patch("inventario.management.commands.preparar_servidor.settings",settings), patch(
                "inventario.management.commands.preparar_servidor.call_command"):
            Command().handle(sem_estaticos=True)

