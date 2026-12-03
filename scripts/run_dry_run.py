#!/usr/bin/env python3
"""scripts/run_dry_run.py - entrada do fluxo DRY_RUN completo."""
import sys
sys.path.insert(0, ".")

import atexit
import os

from core.engine import AfiliadoPro
from config import SETTINGS, check_required_keys

# cleanup ao sair: libera o lock/PID (evita instancias duplicadas e fura
# fila pendente no proximo inicio)
_ProjectDir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_LockFile = os.path.join(_ProjectDir, "run.lock")


def _cleanup():
    try:
        if os.path.exists(_LockFile):
            with open(_LockFile, "r", encoding="utf-8") as _f:
                if _f.read().strip() == str(os.getpid()):
                    os.remove(_LockFile)
    except Exception:
        pass


atexit.register(_cleanup)

if __name__ == "__main__":
    dry = SETTINGS["defaults"]["dry_run"]
    print("=" * 50)
    print(f"AfiliadoPro - modo DRY_RUN: {dry}")
    print("=" * 50)

    # Checa chaves de API no incio (nao falha: so avisa e desativa modulos)
    missing = check_required_keys()
    if missing:
        print("[AVISO] Teclas de API faltando. Modulos desativados:")
        for mod, keys in missing.items():
            print(f"   - {mod}: {', '.join(keys)}")

    agent = AfiliadoPro(dry_run=dry)
    res = agent.run_cycle()
    agent.db.close()
    # a fila de posts agendados ja foi persistida no banco a cada ciclo;
    # o _cleanup libera o lock/PID ao encerrar.
    print("\n=== RESULTADO ===")
    for k, v in res.items():
        print(f"  {k}: {v}")
