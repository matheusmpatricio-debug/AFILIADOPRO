#!/usr/bin/env bash
# ============================================================
#  AfiliadoPro Desktop - Limpeza para build/release (macOS)
#  Remove dados de usuário e caches; mantém código-fonte.
# ============================================================
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

echo "===================================================="
echo "  LIMPEZA PARA BUILD / RELEASE"
echo "===================================================="
echo
echo "Esta operacao vai REMOVER o seguinte:"
echo "  - DATABASE/  (banco SQLite com dados do usuario)"
echo "  - CONFIG/    (credenciais e configuracoes)"
echo "  - TEMP/      (fotos baixadas e artes geradas)"
echo "  - BACKUPS/   (backups antigos)"
echo "  - __pycache__/ e *.pyc (cache Python)"
echo "  - .venv/     (ambiente virtual)"
echo
echo NAO sera apagado: src/, launchers, CLAUDE.md, .gitignore,
echo             requirements.txt, PROMPT-PRIMEIRA-CONSTRUCAO.md
echo
echo ATENCAO: Se houver credenciais reais em CONFIG/, faça backup
echo           antes de continuar.
echo

read -r -p "Digite SIM para confirmar a limpeza: " CONFIRM
if [[ "${CONFIRM^^}" != "SIM" ]]; then
    echo "Operacao cancelada."
    exit 0
fi

echo
echo "Removendo pastas de dados do usuario..."
rm -rf DATABASE CONFIG TEMP BACKUPS
echo "Removendo caches Python..."
rm -rf __pycache__ .venv
find . -name "*.pyc" -delete 2>/dev/null || true
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true

echo "Recriando estrutura de pastas vazia..."
mkdir -p DATABASE CONFIG TEMP BACKUPS
touch DATABASE/.gitkeep CONFIG/.gitkeep TEMP/.gitkeep BACKUPS/.gitkeep

echo
echo "Limpeza concluida. Estrutura de pastas mantida, dados do usuario removidos."
echo "Voce pode agora criar o zip de release."
exit 0
