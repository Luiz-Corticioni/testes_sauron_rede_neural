import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from scripts.inspecionar_sqlite_migracao import inspecionar


class InspecaoSQLite(TestCase):
    def test_leitura_inclui_transacoes_confirmadas_no_wal(self):
        with TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "origem.sqlite3"
            with closing(sqlite3.connect(caminho)) as banco:
                banco.execute("PRAGMA journal_mode=WAL")
                banco.execute("PRAGMA wal_autocheckpoint=0")
                banco.execute("CREATE TABLE django_migrations (id INTEGER PRIMARY KEY, app TEXT, name TEXT)")
                banco.execute("CREATE TABLE ativos (id INTEGER PRIMARY KEY)")
                banco.execute("INSERT INTO ativos VALUES (1)")
                banco.commit()
                self.assertTrue(Path(str(caminho) + "-wal").exists())
                self.assertEqual(inspecionar(caminho)["contagens"]["ativos"], 1)

    def test_inventaria_sem_modificar_e_detecta_chave_invalida(self):
        with TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "origem.sqlite3"
            with closing(sqlite3.connect(caminho)) as banco, banco:
                banco.executescript("""
                    CREATE TABLE django_migrations (id INTEGER PRIMARY KEY, app TEXT, name TEXT);
                    INSERT INTO django_migrations VALUES (1, 'inventario', '0049_teste');
                    CREATE TABLE pai (id INTEGER PRIMARY KEY);
                    CREATE TABLE filho (pai_id INTEGER REFERENCES pai(id));
                    INSERT INTO filho VALUES (42);
                """)
            antes = caminho.read_bytes()
            resultado = inspecionar(caminho)
            self.assertEqual(resultado["integridade"], ["ok"])
            self.assertEqual(resultado["violacoes_chaves_estrangeiras"], 1)
            self.assertEqual(resultado["contagens"]["filho"], 1)
            self.assertEqual(resultado["ultima_migracao_inventario"], "0049_teste")
            self.assertEqual(caminho.read_bytes(), antes)

    def test_recusa_arquivo_ausente_ou_sem_esquema_django(self):
        with TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "ausente.sqlite3"
            with self.assertRaises(FileNotFoundError):
                inspecionar(caminho)
            sqlite3.connect(caminho).close()
            with self.assertRaises(ValueError):
                inspecionar(caminho)
