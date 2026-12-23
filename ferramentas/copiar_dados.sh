#!/bin/bash
# ============================================================
#  AfiliadoPro Desktop - Copiar dados do usuário (release <-> build)
#  Copia CONFIG/ e DATABASE/ da release para a build (ou vice-versa).
#  Requisito: backup automático do destino antes de sobrescrever.
#  Aviso: feche o programa antes de copiar (nunca copie banco com o programa aberto).
# ============================================================
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

SOURCE="${1:-release}"
DEST="${2:-build}"

echo "===================================================="
echo "  COPIAR DADOS DO USUARIO (release <-> build)"
echo "===================================================="
echo
echo "ATENCAO: Feche o programa antes de copiar."
echo "As pastas CONFIG/ (credenciais) e DATABASE/ serao copiadas."
echo "O destino recebe backup automatico antes da sobrescrita."
echo
echo "Fonte: $SOURCE"
echo "Destino: $DEST"
echo

# Verifica se a pasta source existe
if [[ ! -d "$SOURCE" ]]; then
    echo "ERRO: Pasta fonte '$SOURCE' nao encontrada."
    echo "Uso: ./copiar_dados.sh release build"
    exit 1
fi

# Verifica se o programa está rodando
echo "Verificando se o programa esta rodando..."
if pgrep -f "main.py" >/dev/null 2>&1; then
    echo "O programa parece estar rodando. Feche-o antes de copiar."
    echo
fi

read -r -p "Digitar SIM para continuar com a copia: " CONFIRM
if [[ "${CONFIRM^^}" != "SIM" ]]; then
    echo "Operacao cancelada."
    exit 0
fi

echo
echo "Fazendo backup do destino antes da sobrescrita..."
if [[ -d "$DEST" ]]; then
    mkdir -p BACKUPS
    # Backup do destino
    if [[ -d "$DEST/CONFIG" ]]; then
        cp -r "$DEST/CONFIG" "BACKUPS/CONFIG-$(date +%Y%m%d-%H%M%S)" 2>/dev/null || true
    fi
    if [[ -d "$DEST/DATABASE" ]]; then
        cp -r "$DEST/DATABASE" "BACKUPS/DATABASE-$(date +%Y%m%d-%H%M%S)" 2>/dev/null || true
    fi
fi

echo "Copiando pastas CONFIG/ e DATABASE/ da fonte '$SOURCE' para o destino '$DEST'..."
mkdir -p "$DEST"
if [[ -d "$SOURCE/CONFIG" ]]; then
    cp -r "$SOURCE/CONFIG" "$DEST/"
    echo "  CONFIG/ copiado"
fi
if [[ -d "$SOURCE/DATABASE" ]]; then
    cp -r "$SOURCE/DATABASE" "$DEST/"
    echo "  DATABASE/ copiado"
fi

echo
echo "Copia concluida."
echo "Lembre-se de fechar o programa antes de copiar o banco."
exit 0
