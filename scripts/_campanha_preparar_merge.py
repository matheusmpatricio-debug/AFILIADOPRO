# -*- coding: utf-8 -*-
"""Merge campanha_preparar_new.py content into scripts/campanha_preparar.py."""
import io
import os
import sys

TMP = os.path.abspath(
    r"D:/HERMES/PROJETOS/afiliadopro/scripts/_campanha_preparar_new.py"
)
TARGET = os.path.abspath(
    r"D:/HERMES/PROJETOS/afiliadopro/scripts/campanha_preparar.py"
)

new = io.open(TMP, encoding="utf-8").read()
old = io.open(TARGET, encoding="utf-8").read()

marker = "# ---------------------------------------------------------------- staging"
head, sep, _ = old.partition(marker)
assert sep, "staging marker not found in target"
idx = new.index("def definir_escalsa():")
result = head + new[idx:]
io.open(TARGET, "w", encoding="utf-8").write(result)
print("merged:", len(head), "prefix bytes /", len(result), "total bytes")
