<#
.SYNOPSIS
    Inicializa o AfiliadoPro automaticamente no logon do Windows.
    Portátil: todos os caminhos relativos a este script (sem depender do
    usuário "mathe" ou de caminhos absolutos). Bloqueia instancias duplicadas
    via arquivo run.lock (PID), registra start/fim + uptime no log.
#>
$ErrorActionPreference = "Stop"

# 1) Caminhos relativos ao script => funciona em qualquer maquina
$ScriptDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = $ScriptDir
Set-Location $ProjectDir
$Env:PYTHONIOENCODING = "utf-8"

# 2) Lock de instancia (PID) -> nao deixa rodar duas copias
$LockFile = Join-Path $ProjectDir "run.lock"
$Now      = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
$LogDir   = Join-Path $ProjectDir "logs"
$LogFile  = Join-Path $LogDir "startup_$(Get-Date -Format 'yyyyMMdd').log"

if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir -Force | Out-Null }

function Write-Log { param([string]$Msg) Add-Content -Path $LogFile -Value "[$Now] $Msg" -Force }

Write-Log "== Inicio | PID $PID | $Now =="

if (Test-Path $LockFile) {
    $OldPid = Get-Content $LockFile -Raw
    if ($OldPid -and (Get-Process -Id $OldPid -ErrorAction SilentlyContinue)) {
        Write-Host "[START] Instancia ja em execucao (PID $OldPid). Abandonando."
        exit 0
    }
}
$PID | Set-Content $LockFile
$Exit = $null
$Env:PYTHONPATH = $ProjectDir
try {
    python scripts/run_dry_run.py
    $Exit = $LASTEXITCODE
}
finally {
    if ((Get-Content $LockFile -Raw) -eq "$PID") {
        Remove-Item $LockFile -ErrorAction SilentlyContinue
    }
    Write-Log "== Fim | PID $PID | saida=$Exit | $Now =="
}
