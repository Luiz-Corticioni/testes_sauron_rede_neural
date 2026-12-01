"""Resume uma origem SQLite em leitura para o planejamento da migração."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3


def inspecionar(caminho):
    origem = Path(caminho).resolve(strict=True)
    with closing(sqlite3.connect(origem.as_uri() + "?mode=ro", uri=True)) as banco:
        banco.execute("PRAGMA query_only=ON")
        banco.execute("BEGIN")
        tabelas = [linha[0] for linha in banco.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )]
        if "django_migrations" not in tabelas:
            raise ValueError("A origem não contém a tabela de migrações Django.")
        contagens = {}
        for tabela in tabelas:
            identificador = tabela.replace('"', '""')
            contagens[tabela] = banco.execute(
                f'SELECT COUNT(*) FROM "{identificador}"'
            ).fetchone()[0]
        ultima = banco.execute(
            "SELECT name FROM django_migrations WHERE app = ? ORDER BY id DESC LIMIT 1",
            ("inventario",),
        ).fetchone()
        return {
            "integridade": [linha[0] for linha in banco.execute("PRAGMA quick_check")],
            "violacoes_chaves_estrangeiras": sum(1 for _ in banco.execute("PRAGMA foreign_key_check")),
            "ultima_migracao_inventario": ultima[0] if ultima else None,
            "contagens": contagens,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origem", type=Path, help="Caminho para o SQLite existente.")
    argumentos = parser.parse_args()
    try:
        resultado = inspecionar(argumentos.origem)
    except (OSError, sqlite3.Error, ValueError) as erro:
        parser.exit(2, f"Inspeção interrompida: {erro}\n")
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    return 0 if resultado["integridade"] == ["ok"] and not resultado["violacoes_chaves_estrangeiras"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
