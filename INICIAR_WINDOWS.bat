@echo off
REM ============================================================
REM  AfiliadoPro Desktop - Launcher Windows
REM  Fluxo: requisitos -> atualizacao (S/N) -> backup -> app
REM ============================================================
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul 2>&1
title AfiliadoPro Desktop
cd /d "%~dp0"

echo.
echo ============================================
echo   AFILIADOPRO DESKTOP - Iniciando...
echo ============================================
echo.

REM --- pasta de logs e nome do log de inicialização ----------
if not exist "logs" mkdir logs
powershell -NoProfile -Command "Get-Date -Format yyyyMMdd" > "%TEMP%\afdate.tmp" 2>nul
set /p LOGDATE=<"%TEMP%\afdate.tmp" 2>nul
if not defined LOGDATE set LOGDATE=%date:~6,4%%date:~3,2%%date:~0,2%
set "LOG_FILE=logs\inicializacao-%LOGDATE%.log"

REM --- 1. Verificar/Instalar Python --------------------------
echo [1/5] Verificando Python...

set "PY_CMD="

REM 1a) .venv já existe e tem Python compatível? Usar direto (rápido)
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" --version >nul 2>&1
    if !errorlevel! equ 0 (
        set "PY_CMD=.venv\Scripts\python.exe"
        echo   Python do ambiente virtual encontrado.
    )
)

REM 1b) Senão, procurar Python instalado no sistema
if not defined PY_CMD (
    for %%c in ("py -3" "python" "python3") do (
        set "CMD=%%~c"
        "!CMD!" --version >nul 2>&1
        if !errorlevel! equ 0 (
            for /f "tokens=2" %%v in ('"!CMD!" --version 2^>^&1') do set "VER=%%v"
            for /f "tokens=1,2 delims=." %%a in ("!VER!") do (
                set "MAJ=%%a"
                set "MIN=%%b"
            )
            if defined MAJ (
                if !MAJ! equ 3 (
                    if !MIN! geq 10 set "PY_CMD=!CMD!"
                ) else if !MAJ! gtr 3 set "PY_CMD=!CMD!"
            )
        )
    )
)

REM 1c) Se ainda não há Python compatível, instalar uv + Python 3.12
if not defined PY_CMD (
    echo   Python não encontrado ou incompatível. Instalando automaticamente...
    echo   (Isso pode levar alguns minutos. Log: %LOG_FILE%)

    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" > "%LOG_FILE%" 2>&1 || winget install --id=astral-sh.uv -e --silent >> "%LOG_FILE%" 2>&1

    if exist "%USERPROFILE%\.local\bin\uv.exe" set "UV=%USERPROFILE%\.local\bin\uv.exe"
    if not defined UV set "UV=uv"

    "%UV%" python install 3.12 >> "%LOG_FILE%" 2>&1

    rem detectar novamente
    for %%c in ("py -3" "python" "python3") do (
        set "CMD=%%~c"
        "!CMD!" --version >nul 2>&1
        if !errorlevel! equ 0 (
            for /f "tokens=2" %%v in ('"!CMD!" --version 2^>^&1') do set "VER=%%v"
            for /f "tokens=1,2 delims=." %%a in ("!VER!") do (
                set "MAJ=%%a"
                set "MIN=%%b"
            )
            if defined MAJ (
                if !MAJ! equ 3 (
                    if !MIN! geq 10 set "PY_CMD=!CMD!"
                ) else if !MAJ! gtr 3 set "PY_CMD=!CMD!"
            )
        )
    )

    if not defined PY_CMD (
        echo.
        echo ERRO: Falha ao instalar Python automaticamente.
        echo Verifique o log: %LOG_FILE%
        echo.
        echo Para continuar, instale Python 3.12 manualmente em:
        echo   https://www.python.org/downloads/
        echo.
        pause
        exit /b 1
    )
)

echo   Python encontrado.

REM --- 2. Ambiente virtual -----------------------------------
echo [2/5] Verificando ambiente virtual...

if not exist ".venv\Scripts\python.exe" (
    echo   Criando ambiente virtual...
    "%PY_CMD%" -m venv .venv > "%LOG_FILE%" 2>&1
    if !errorlevel! neq 0 (
        echo ERRO: Falha ao criar ambiente virtual.
        echo Verifique o log: %LOG_FILE%
        pause
        exit /b 1
    )
)

set "VENV_PY=%~dp0.venv\Scripts\python.exe"
call ".venv\Scripts\activate.bat"
echo   Ambiente virtual OK.

REM --- 3. Dependências ---------------------------------------
echo [3/5] Verificando dependências...
"%VENV_PY%" -c "import flask" >nul 2>&1
if !errorlevel! neq 0 (
    echo   Instalando dependências...
    "%VENV_PY%" -m pip install --quiet --upgrade pip >> "%LOG_FILE%" 2>&1
    if exist "requirements.txt" (
        "%VENV_PY%" -m pip install --quiet -r requirements.txt >> "%LOG_FILE%" 2>&1
    )
)
echo   Dependências OK.

REM --- 4. Perguntar sobre atualização ------------------------
echo [4/5] Verificar atualizacoes do codigo no GitHub? (S/N)
set /p RESPOSTA="> "
if /i "%RESPOSTA%"=="S" (
    echo   Verificando atualizacoes...
    "%VENV_PY%" -m src.update_check >> "%LOG_FILE%" 2>&1 || (
        echo   Nenhuma atualizacao disponivel ou falha na verificacao.
        echo   Continuando com versao atual...
    )
) else (
    echo   Atualizacao pulada.
)

REM --- 5. Backup e iniciar -----------------------------------
echo [5/5] Fazendo backup e iniciando...
"%VENV_PY%" -m src.main --backup-and-run >> "%LOG_FILE%" 2>&1
if !errorlevel! neq 0 (
    echo.
    echo ERRO: Falha ao iniciar o programa.
    echo Verifique o log: %LOG_FILE%
    pause
    exit /b 1
)

echo.
echo ============================================
echo   AFILIADOPRO ENCERRADO COM SUCESSO
echo ============================================
echo.
pause
exit /b 0
