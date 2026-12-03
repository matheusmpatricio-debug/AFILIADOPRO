"""scripts/test_monitor_dms.py - DESCONTINUADO.

A logica de DM foi consolidada em skills/monitor.py. Este teste agora valida
apenas que o modulo importa e o entrypoint responde em dry-run.

Use:  python -m skills.monitor --once --dry-run
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
sys.path.insert(0, BASE)

from skills import monitor  # noqa: E402

if __name__ == "__main__":
    print("[teste] modulo de monitor importado; rodando um ciclo dry-run...")
    sys.exit(monitor.main(["--once", "--dry-run", "--no-telegram"]))
