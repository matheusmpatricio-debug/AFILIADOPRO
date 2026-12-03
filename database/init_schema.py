"""Inicializa o banco de dados do AfiliadoPro.

A criacao/evolucao do schema e feita por core.migrations (idempotente, sem
DROP TABLE). Este script apenas executa as migracoes e confere o resultado.

Uso:
    python database/init_schema.py
"""
import os
import sqlite3
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core.migrations import run_migrations  # noqa: E402

DB_PATH = os.path.join(BASE_DIR, "database", "afiliadopro.db")


def main():
    print("Banco:", DB_PATH)
    changed = run_migrations(DB_PATH, verbose=True)
    if changed:
        print("Alteracoes aplicadas:")
        for c in changed:
            print("  -", c)
    else:
        print("Schema ja estava atualizado (nenhuma alteracao).")

    conn = sqlite3.connect(DB_PATH)
    print("\n--- Tabelas ---")
    for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"):
        print("  -", row[0])
    print("\n--- Indices ---")
    for row in conn.execute(
            "SELECT name, tbl_name FROM sqlite_master WHERE type='index' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"):
        print("  -", row[0], "->", row[1])
    conn.close()
    print("\nBanco pronto em:", DB_PATH)


if __name__ == "__main__":
    main()
