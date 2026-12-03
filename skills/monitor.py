"""skills/monitor.py - monitor unico do AfiliadoPro (Instagram + Telegram).

Este e o UNICO entrypoint de monitoramento. Os scripts legados
(monitor_dms.py, watch_and_respond.py, watch_instagram_comments.py,
monitor_routine.py) foram descontinuados: a logica vive aqui.

- Lock por arquivo (evita duas varreduras ao mesmo tempo).
- Estado unico em assets/.monitor_full_state.json.
- Um comentario e respondido uma unica vez (anti-duplicata por comment_id).

Uso:
  python -m skills.monitor --once --dry-run
  python -m skills.monitor --duration 3600
"""
import argparse
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
if os.path.join(BASE_DIR, "scripts") not in sys.path:
    sys.path.insert(0, os.path.join(BASE_DIR, "scripts"))

# reusa a implementacao consolidada em scripts/monitor_full.py
import monitor_full  # noqa: E402

LOCK_FILE = os.path.join(BASE_DIR, "assets", ".monitor.lock")


class Lock:
    """Lock simples por arquivo (pid). Nao bloqueia se outro processo rodar."""

    def __init__(self, path):
        self.path = path
        self.held = False

    def acquire(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    old = f.read().strip()
                if old and int(old) != os.getpid():
                    # processo vivo?
                    os.kill(int(old), 0)
                    print(f"[MONITOR] ja existe uma varredura ativa (pid {old}).")
                    return False
            except (ValueError, ProcessLookupError, PermissionError, OSError):
                # pid morto ou arquivo corrompido: assume o lock
                pass
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
        self.held = True
        return True

    def release(self):
        if self.held and os.path.exists(self.path):
            try:
                os.remove(self.path)
            except OSError:
                pass
        self.held = False


def main(argv=None):
    args = monitor_full.parse_args(argv)
    lock = Lock(LOCK_FILE)
    if not lock.acquire():
        return 1
    try:
        return monitor_full.main(argv)
    finally:
        lock.release()


if __name__ == "__main__":
    sys.exit(main())
