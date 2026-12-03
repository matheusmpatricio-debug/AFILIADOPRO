# -*- coding: utf-8 -*-
"""Publica o 6o produto reaproveitando o pipeline da campanha original.

Usage:
    python scripts/publicar_6o_produto.py --preview
    python scripts/publicar_6o_produto.py
"""
import os, sys, argparse
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import config
config.load_env()

import scripts.campanha_20261126 as camp

camp.MANIFEST = os.path.join(ROOT, "assets", "campanha_20261126_6o_manifest.json")
camp.EVIDENCIA = os.path.join(ROOT, "assets", "campanha_20261126_6o_evidencia.json")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    sys.exit(camp.publicar(preview=a.preview))
