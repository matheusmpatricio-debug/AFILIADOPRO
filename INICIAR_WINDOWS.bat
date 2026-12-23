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

REM --- 1. Verificar Python ---
echo [1/5] Verificando Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo ERRO: Python nao encontrado!
    echo.
    echo Instale Python 3.10 ou superior em:
    echo   https://www.python.org/downloads/
    echo.
    echo IMPORTANTE: marque "Add Python to PATH" na instalacao.
    echo.
    pause
    exit /b 1
)
for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo   Python %PYVER% encontrado.

REM --- 2. Ambiente virtual ---
echo [2/5] Verificando ambiente virtual...
if not exist ".venv\Scripts\python.exe" (
    echo   Criando ambiente virtual...
    python -m venv .venv
    if errorlevel 1 (
        echo ERRO: Falha ao criar ambiente virtual.
        pause
        exit /b 1
    )
)
set "VENV_PY=%~dp0.venv\Scripts\python.exe"
call ".venv\Scripts\activate.bat"
echo   Ambiente virtual OK.

REM --- 3. Dependencias ---
echo [3/5] Verificando dependencias...
python -c "import flask" >nul 2>&1
if errorlevel 1 (
    echo   Instalando dependencias...
    python -m pip install --quiet --upgrade pip
    if exist "requirements.txt" (
        python -m pip install --quiet -r requirements.txt
    )
)
echo   Dependencias OK.

REM --- 4. Perguntar sobre atualizacao ---
echo [4/5] Verificar atualizacoes do codigo no GitHub? (S/N)
set /p RESPOSTA="> "
if /i "%RESPOSTA%"=="S" (
    echo   Verificando atualizacoes...
    python -m src.update_check
    if errorlevel 1 (
        echo   Nenhuma atualizacao disponivel ou falha na verificacao.
        echo   Continuando com versao atual...
    )
) else (
    echo   Atualizacao pulada.
)

REM --- 5. Backup e iniciar ---
echo [5/5] Fazendo backup e iniciando...
".venv\Scripts\python.exe" -m src.main --backup-and-run
if errorlevel 1 (
    echo.
    echo ERRO: Falha ao iniciar o programa.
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