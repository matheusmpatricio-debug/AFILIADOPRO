@echo off
REM ============================================================
REM  AfiliadoPro Desktop - Limpeza para build/release (Windows)
REM  Remove dados de usuário e caches; mantém código-fonte.
REM  NUNCA tocar em CONFIG/ com credenciais reais sem confirmação.
REM ============================================================
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul 2>&1
cd /d "%~dp0.."

echo ========================================================
echo   LIMPEZA PARA BUILD / RELEASE
echo ========================================================
echo.
echo Esta operacao vai REMOVER o seguinte:
echo   - DATABASE/  (banco SQLite com dados do usuario)
echo   - CONFIG/    (credenciais e configuracoes)
echo   - TEMP/      (fotos baixadas e artes geradas)
echo   - BACKUPS/   (backups antigos)
echo   - __pycache__/ e *.pyc (cache Python)
echo   - .venv/     (ambiente virtual)
echo.
echo NAO sera apagado: src/, launchers, CLAUDE.md, .gitignore,
echo             requirements.txt, PROMPT-PRIMEIRA-CONSTRUCAO.md
echo.
echo ATENCAO: Se houver credenciais reais em CONFIG/, faça backup
echo           antes de continuar.
echo.

set /p CONFIRM="Digite SIM para confirmar a limpeza: "
if /i not "%CONFIRM%"=="SIM" (
    echo Operacao cancelada.
    pause
    exit /b 0
)

echo.
echo Removendo pastas de dados do usuario...
if exist "DATABASE" rmdir /s /q "DATABASE"
if exist "CONFIG" rmdir /s /q "CONFIG"
if exist "TEMP" rmdir /s /q "TEMP"
if exist "BACKUPS" rmdir /s /q "BACKUPS"

echo Removendo caches Python...
if exist "__pycache__" rmdir /s /q "__pycache__"
if exist ".venv" rmdir /s /q ".venv"
for /r %%f in (*.pyc) do del /f /q "%%f" 2>nul
for /r %%f in (*__pycache__*) do rmdir /s /q "%%f" 2>nul

echo Recriando estrutura de pastas vazia...
mkdir "DATABASE"
mkdir "CONFIG"
mkdir "TEMP"
mkdir "BACKUPS"
type nul > "DATABASE\.gitkeep" 2>nul
type nul > "CONFIG\.gitkeep" 2>nul
type nul > "TEMP\.gitkeep" 2>nul
type nul > "BACKUPS\.gitkeep" 2>nul

echo.
echo Limpeza concluida. Estrutura de pastas mantida, dados do usuario removidos.
echo Voce pode agora criar o zip de release.
pause
exit /b 0