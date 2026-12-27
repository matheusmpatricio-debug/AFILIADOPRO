#!/bin/bash
# ============================================================
#  AfiliadoPro Desktop - Launcher Linux
#  Fluxo: requisitos -> atualização (S/N) -> backup -> app
# ============================================================
set -uo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

# --- helpers -------------------------------------------------

# Cria pasta de logs e define caminho do log de inicialização
mkdir -p logs
LOG_FILE="logs/inicializacao-$(date +%Y%m%d).log"

# Retorna 0 se a versão "Python x.y.z" (ou similar) for >= 3.10
ver_ge_310() {
    local v="${1#Python }"
    local major="${v%%.*}"
    local minor="${v#*.}"; minor="${minor%%.*}"
    if [ "$major" -lt 3 ]; then return 1; fi
    if [ "$major" -gt 3 ]; then return 0; fi
    [ "$minor" -ge 10 ]
}

# Detecta um Python >= 3.10 entre os comandos disponíveis.
# Ignora o atalho falso da Microsoft Store (não imprime "Python X.Y").
detect_python() {
    local c exe out
    for c in "py -3" "python3" "python"; do
        exe="${c%% *}"
        command -v "$exe" >/dev/null 2>&1 || continue
        out=$($c --version 2>&1 | head -1)
        if echo "$out" | grep -qE '^Python [0-9]+\.[0-9]+'; then
            if ver_ge_310 "$out"; then
                echo "$c"
                return 0
            fi
        fi
    done
    return 1
}

# Detecta uv pelo caminho absoluto padrão ou PATH
find_uv() {
    if command -v uv >/dev/null 2>&1; then
        command -v uv
        return 0
    fi
    if [ -x "$HOME/.local/bin/uv" ]; then
        echo "$HOME/.local/bin/uv"
        return 0
    fi
    return 1
}

# Instala uv pela fonte oficial (sem administrador)
install_uv() {
    if [ -z "$(find_uv)" ]; then
        echo "   Instalando uv..."
        if command -v curl >/dev/null 2>&1; then
            curl -LsSf https://astral.sh/uv/install.sh | sh >>"$LOG_FILE" 2>&1 || return 1
        elif command -v wget >/dev/null 2>&1; then
            wget -q https://astral.sh/uv/install.sh -O - | sh >>"$LOG_FILE" 2>&1 || return 1
        else
            return 1
        fi
    fi
    find_uv
}

# Instala Python 3.12 via uv
install_python_uv() {
    local uv_bin
    uv_bin="$(find_uv)" || return 1
    echo "   Instalando Python 3.12 com uv..."
    "$uv_bin" python install 3.12 >>"$LOG_FILE" 2>&1 || return 1
    return 0
}

# Instala Python via gerenciador de pacotes do sistema (fallback)
install_python_system() {
    echo "   Tentando instalar Python via gerenciador de pacotes..."
    if command -v apt-get >/dev/null 2>&1; then
        sudo apt-get update >>"$LOG_FILE" 2>&1
        sudo apt-get install -y python3.12 python3.12-venv >>"$LOG_FILE" 2>&1 && return 0
    elif command -v dnf >/dev/null 2>&1; then
        sudo dnf install -y python3.12 python3.12-venv >>"$LOG_FILE" 2>&1 && return 0
    elif command -v pacman >/dev/null 2>&1; then
        sudo pacman -Syu python3.12 >>"$LOG_FILE" 2>&1 && return 0
    fi
    return 1
}

# Cria/repara o .venv com o interpretador indicado
create_venv() {
    local py="$1"
    if [ -x ".venv/bin/python" ] || [ -x ".venv/Scripts/python.exe" ]; then
        echo "   Ambiente virtual já existe. Reutilizando."
        return 0
    fi
    echo "   Criando ambiente virtual..."
    "$py" -m venv .venv >>"$LOG_FILE" 2>&1 || return 1
    echo "   Ambiente virtual OK."
    return 0
}

# Instala dependências se necessário (apenas se faltarem ou venv quebrado)
install_deps() {
    local venv_py=".venv/bin/python"
    [ -x "$venv_py" ] || venv_py=".venv/Scripts/python.exe"

    echo "   Verificando dependências..."
    if "$venv_py" -c "import flask" >/dev/null 2>&1; then
        echo "   Dependências já instaladas."
        return 0
    fi

    echo "   Instalando dependências..."
    if command -v uv >/dev/null 2>&1; then
        if [ -f "pyproject.toml" ] || [ -f "uv.lock" ]; then
            uv sync >>"$LOG_FILE" 2>&1
        elif [ -f "requirements.txt" ]; then
            uv pip install -r requirements.txt >>"$LOG_FILE" 2>&1
        fi
    else
        "$venv_py" -m pip install --quiet --upgrade pip >>"$LOG_FILE" 2>&1
        if [ -f "requirements.txt" ]; then
            "$venv_py" -m pip install --quiet -r requirements.txt >>"$LOG_FILE" 2>&1
        fi
    fi
    echo "   Dependências OK."
}

# Pergunta sobre atualização de código
check_updates() {
    echo "[4/5] Verificar atualizações do código no GitHub? (S/N)"
    read -r -p "> " RESPOSTA
    if [[ "${RESPOSTA^^}" == "S" ]]; then
        echo "   Verificando atualizações..."
        python -m src.update_check >>"$LOG_FILE" 2>&1 || true
        if [[ $? -ne 0 ]]; then
            echo "   Nenhuma atualização disponível ou falha na verificação."
            echo "   Continuando com versão atual..."
        fi
    else
        echo "   Atualização pulada."
    fi
}

# Faz backup de CONFIG/ + DATABASE/ e inicia o app
backup_and_run() {
    echo "[5/5] Fazendo backup e iniciando..."
    python -m src.main --backup-and-run >>"$LOG_FILE" 2>&1
    if [[ $? -ne 0 ]]; then
        echo
        echo "ERRO: Falha ao iniciar o programa."
        echo "Verifique o log: $LOG_FILE"
        exit 1
    fi
}

# ============================================================
# Fluxo principal
# ============================================================

echo
echo "============================================"
echo "   AFILIADOPRO DESKTOP - Iniciando..."
echo "============================================"
echo

# --- 1. Verificar/Instalar Python ----------------------------
echo "[1/5] Verificando Python..."

PY_CMD=""

# 1a) .venv já existe e tem Python compatível? Usar direto (rápido)
if [ -x ".venv/bin/python" ] || [ -x ".venv/Scripts/python.exe" ]; then
    if [ -x ".venv/bin/python" ]; then VENV_PY=".venv/bin/python"; else VENV_PY=".venv/Scripts/python.exe"; fi
    OUT=$("$VENV_PY" --version 2>&1 | head -1)
    if echo "$OUT" | grep -qE '^Python [0-9]+\.[0-9]+'; then
        if ver_ge_310 "$OUT"; then
            PY_CMD="$VENV_PY"
            echo "   Python do ambiente virtual encontrado ($OUT)."
        fi
    fi
fi

# 1b) Senão, procurar Python instalado no sistema
if [ -z "$PY_CMD" ]; then
    DETECTED="$(detect_python)" || true
    if [ -n "$DETECTED" ]; then
        PY_CMD="$DETECTED"
        echo "   Python do sistema encontrado: $PY_CMD"
    else
        echo "   Python não encontrado ou incompatível. Instalando automaticamente..."
        echo "   (Isso pode levar alguns minutos. Log: $LOG_FILE)"

        # Tentativa 1: instalar uv + Python 3.12 via uv
        if UV_BIN="$(install_uv)" && install_python_uv; then
            # Após instalar com uv, tentar detectar novamente
            DETECTED="$(detect_python)" || true
            if [ -n "$DETECTED" ]; then
                PY_CMD="$DETECTED"
            fi
        fi

        # Tentativa 2: gerenciador de pacotes do sistema
        if [ -z "$PY_CMD" ]; then
            if install_python_system; then
                DETECTED="$(detect_python)" || true
                if [ -n "$DETECTED" ]; then PY_CMD="$DETECTED"; fi
            fi
        fi

        # Tentativa 3: qualquer Python >= 3.10 que apareça no PATH
        if [ -z "$PY_CMD" ]; then
            DETECTED="$(detect_python)" || true
            if [ -n "$DETECTED" ]; then PY_CMD="$DETECTED"; fi
        fi

        if [ -z "$PY_CMD" ]; then
            echo
            echo "ERRO: Falha ao instalar Python automaticamente."
            echo "Verifique o log: $LOG_FILE"
            echo
            echo "Para continuar, instale Python 3.12 manualmente e execute o launcher novamente."
            echo "   https://www.python.org/downloads/"
            exit 1
        fi
    fi
fi

# --- 2. Ambiente virtual -------------------------------------
echo "[2/5] Verificando ambiente virtual..."

if [ -z "$PY_CMD" ]; then
    echo "ERRO: Nenhum Python compatível encontrado."
    exit 1
fi

if [ ! -x ".venv/bin/python" ] && [ ! -x ".venv/Scripts/python.exe" ]; then
    echo "   Criando ambiente virtual..."
    "$PY_CMD" -m venv .venv >>"$LOG_FILE" 2>&1 || {
        echo "ERRO: Falha ao criar ambiente virtual."
        exit 1
    }
fi

if [ -x ".venv/bin/python" ]; then VENV_PY=".venv/bin/python"; else VENV_PY=".venv/Scripts/python.exe"; fi
echo "   Ambiente virtual OK."

# --- 3. Dependências -----------------------------------------
echo "[3/5] Verificando dependências..."
install_deps

# Ativar venv para os próximos passos
export PATH="$(dirname "$VENV_PY"):$PATH"

# --- 4. Perguntar sobre atualização --------------------------
check_updates

# --- 5. Backup e iniciar -------------------------------------
backup_and_run

echo
echo "============================================"
echo "  AFILIADOPRO ENCERRADO COM SUCESSO"
echo "============================================"
echo
read -p "Pressione Enter para fechar..."
exit 0
