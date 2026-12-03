"""scripts/watch_instagram_comments.py - DESCONTINUADO.

O DM era feito em /{IG}/messages (endpoint errado) e o token lido de
os.environ em vez do config. A logica correta vive em skills/monitor.py.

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
