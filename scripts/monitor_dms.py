"""scripts/monitor_dms.py - DESCONTINUADO.

A logica de monitoramento foi consolidada em skills/monitor.py (entrypoint unico,
com lock e estado unico). Este arquivo so delega para ele e existe para nao quebrar
quem ainda chama o nome antigo.

Use:  python -m skills.monitor --once --dry-run
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
sys.path.insert(0, BASE)

from skills import monitor  # noqa: E402

if __name__ == "__main__":
    sys.exit(monitor.main())

