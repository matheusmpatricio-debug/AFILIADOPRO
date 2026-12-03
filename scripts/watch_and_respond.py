"""scripts/watch_and_respond.py - DESCONTINUADO.

Use o entrypoint unico:  python -m skills.monitor --once
"""
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
sys.path.insert(0, BASE)

from skills import monitor  # noqa: E402

if __name__ == "__main__":
    sys.exit(monitor.main())

