"""tests/conftest.py - configuração comum da suíte.

Garante que:
- o projeto está no `sys.path`;
- DRY_RUN vem ligado por padrao (nenhum teste publica nada);
- testes que precisam de banco usem arquivo TEMPORARIO, nunca o banco real.
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

os.environ.setdefault("DRY_RUN", "true")


def banco_temporario():
    """Path de um banco SQLite temporário (arquivo já criado e fechado)."""
    import tempfile
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    return path
