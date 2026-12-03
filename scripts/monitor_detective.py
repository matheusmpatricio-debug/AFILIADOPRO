"""monitor_detective.py - entrypoint do monitor detetive do AfiliadoPro.

Monitoramento por canal (Instagram + Telegram):
  - PUBLICACOES  : lista (cache) todas as midias da conta
  - COMENTARIOS  : le os comentarios de todas as midias (DM -> like + reply)
  - DM           : le a caixa de entrada do Instagram
  - TELEGRAM     : le o canal/admin

A logica vive em monitor_full.py; este arquivo e o ponto de entrada unico.

Uso:
  python scripts/monitor_detective.py --once --dry-run   # 1 ciclo, nao age
  python scripts/monitor_detective.py --once              # 1 ciclo real
  python scripts/monitor_detective.py                    # 60 min (padrao)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import monitor_full  # noqa: E402


if __name__ == "__main__":
    monitor_full.main()
