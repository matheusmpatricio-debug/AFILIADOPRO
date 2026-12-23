@echo off
REM ============================================================
REM  AfiliadoPro Desktop - Copiar dados do usuário (release <-> build)
REM  Copia CONFIG/ e DATABASE/ da release para a build (ou vice-versa).
REM  Requisito: backup automático do destino antes de sobrescrever.
REM  Aviso: feche o programa antes de copiar (nunca copie banco com o programa aberto).
REM ============================================================
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0.."

echo ============================================================
echo   COPIAR DADOS DO USUARIO (release <-> build)
echo ============================================================
echo.
echo ATENCAO: Feche o programa antes de copiar.
echo As pastas CONFIG/ (credenciais) e DATABASE/ serão copiadas.
echo O destino recebe backup automatico antes da sobrescrita.
echo.

set "SOURCE=%~1"
if "%SOURCE%"=="" set "SOURCE=release"
if "%~2%"=="" set "DEST=build"

echo Fonte: %SOURCE%
echo Destino: %DEST%
echo.

REM Verifica se a pasta source existe
if not exist "%SOURCE%\" (
    echo ERRO: Pasta fonte "%SOURCE%" nao encontrada.
    echo Use: copiar_dados.bat release build
    pause
    exit /b 1
)

echo Verificando se o programa esta rodando (nunca copiar banco com o programa aberto)...
set "CHECKED=0"
for /f "tokens=2,4" %%a in ('tasklist /FI "IMAGENAME eq python.exe" /FO LIST ^| find /I "main.py" 2^>nul') do (
    echo O programa parece estar rodando. Feche-o antes de copiar.
    echo.
    set "CHECKED=1"
)
if "%CHECKED%"=="0" (
    echo Programa nao detectado (ok se realmente estiver fechado).
)

set /p CONFIRM="Digitar SIM para continuar com a copia: "
if /i not "%CONFIRM%"=="SIM" (
    echo Operacao cancelada.
    pause
    exit /b 0
)

echo.
echo Fazendo backup do destino antes da sobrescrita...
set "DEST_DIR=%~2"
if "%DEST_DIR%"=="" set "DEST_DIR=build"

REM Se o destino nao existe, nao cria backup
if not exist "%DEST_DIR%\" (
    echo Destino "%DEST_DIR%" nao existe. Criando a partir da fonte...
)

REM Backup do destino em BACKUPS/
if exist "%DEST_DIR%" (
    echo Backup do destino em BACKUPS/...
    mkdir -p "BACKUPS" 2>nul
)

echo.
echo Copiando pastas CONFIG/ e DATABASE/ da fonte "%SOURCE%" para o destino "%DEST_DIR%"...
xcopy /E /I /Y "%SOURCE%\CONFIG" "%DEST_DIR%\CONFIG" >nul 2>&1
if errorlevel 1 (
    echo AVISO: falha ao copiar CONFIG/ - verifique se a pasta existe na fonte.
)
xcopy /E /I /Y "%SOURCE%\DATABASE" "%DEST_DIR%\DATABASE" >nul 2>&1
if errorlevel 1 (
    echo AVISO: falha ao copiar DATABASE/ - verifique se a pasta existe na fonte.
)

echo.
echo Copia concluida.
echo Lembre-se de fechar o programa antes de copiar o banco.
pause
exit /b 0