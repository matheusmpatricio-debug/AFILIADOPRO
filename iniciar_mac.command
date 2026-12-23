#!/usr/bin/env bash
# ============================================================
#  AfiliadoPro Desktop - Launcher macOS
#  Fluxo: requisitos -> atualização (S/N) -> backup -> app
# ============================================================
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

echo
echo "============================================"
echo "   AFILIADOPRO DESKTOP - Iniciando..."
echo "============================================"
echo

# --- 1. Verificar Python ---
echo "[1/5] Verificando Python..."
if ! command -v python3 &> /dev/null; then
    echo
    echo "ERRO: Python 3 não encontrado!"
    echo "Instale com: brew install python3"
    read -p "Pressione Enter para sair..."
    exit 1
fi
PYVER=$(python3 --version 2>&1 | cut -d' ' -f2)
echo "   Python $PYVER encontrado."

# --- 2. Ambiente virtual ---
echo "[2/5] Verificando ambiente virtual..."
if [[ ! -f ".venv/bin/python" ]]; then
    echo "   Criando ambiente virtual..."
    python3 -m venv .venv
    if [[ $? -ne 0 ]]; then
        echo "ERRO: Falha ao criar ambiente virtual."
        read -p "Pressione Enter para sair..."
        exit 1
    fi
fi
source .venv/bin/activate
echo "   Ambiente virtual OK."

# --- 3. Dependências ---
echo "[3/5] Verificando dependências..."
if ! python3 -c "import sqlite3" 2>/dev/null; then
    echo "   Instalando dependências..."
    python3 -m pip install --quiet --upgrade pip
    if [[ -f "requirements.txt" ]]; then
        python3 -m pip install --quiet -r requirements.txt
    fi
fi
echo "   Dependências OK."

# --- 4. Perguntar sobre atualização ---
echo "[4/5] Verificar atualizações do código no GitHub? (S/N)"
read -r -p "> " RESPOSTA
if [[ "${RESPOSTA^^}" == "S" ]]; then
    echo "   Verificando atualizações..."
    python3 -m src.update_check
    if [[ $? -ne 0 ]]; then
        echo "   Nenhuma atualização disponível ou falha na verificação."
        echo "   Continuando com versão atual..."
    fi
else
    echo "   Atualização pulada."
fi

# --- 5. Backup e iniciar ---
echo "[5/5] Fazendo backup e iniciando..."
python3 -m src.main --backup-and-run
if [[ $? -ne 0 ]]; then
    echo
    echo "ERRO: Falha ao iniciar o programa."
    read -p "Pressione Enter para sair..."
    exit 1
fi

echo
echo "============================================"
echo "  AFILIADOPRO ENCERRADO COM SUCESSO"
echo "============================================"
echo
read -p "Pressione Enter para fechar..."
exit 0