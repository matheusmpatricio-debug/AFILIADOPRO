"""scripts/generate_reports.py - Gera relatórios básicos (T3).

Rotina diária/semana/mês. Pode ser chamado manualmente ou por cron.

Exemplos:
  python scripts/generate_reports.py --period daily
  python scripts/generate_reports.py --period weekly
  python scripts/generate_reports.py --period monthly --chanel telegram

Saída: texto formatado. Se o Telegram estiver habilitado, envia para o canal
(veja o parâmetro --chanel). O envio real está fora deste script;
ele só prepara a mensagem e imprime quando --send nao é informado.
"""
import argparse
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from skills.reporting import (  # noqa: E402
    generate_daily_report,
    generate_monthly_report,
    generate_weekly_report,
)


def render(report):
    """
    Render texto com cabeçalho, estatísticas e rodapé.
    O texto já vem formatado no reporting.py, mas adicionamos log.
    """
    txt = report + "\n"
    return txt


def main():
    parser = argparse.ArgumentParser(description="Gerar relatório básico do AfiliadoPro.")
    parser.add_argument("--period", choices=["daily", "weekly", "monthly"], default="daily")
    parser.add_argument("--channel", choices=["telegram", "email"], default="telegram")
    parser.add_argument("--send", action="store_true",
                        help="(não usado) indica se deve ser enviado no canal.")
    args = parser.parse_args()

    if args.period == "daily":
        txt = generate_daily_report()
    elif args.period == "weekly":
        txt = generate_weekly_report()
    else:
        txt = generate_monthly_report()

    print(f"[REPORT][{args.period}] Enviar para: {args.channel}")
    print("=" * 50)
    print(txt)
    print("=" * 50)

    # Aqui caberia integrar envio real se o agente de IA for criado.
    # Por enquanto, apenas registra que o relatório foi gerado.
    print("[OK] Relatório gerado. Instale no cron do agente para rotina automática.")


if __name__ == "__main__":
    main()
