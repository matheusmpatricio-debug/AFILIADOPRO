# vpk-publish.ps1 - Script de publicação com Velopack
# Uso: .\vpk-publish.ps1 -Channel <stable|beta> -Version <version> [-Token <github-token>]

param(
    [Parameter(Mandatory=$true)]
    [ValidateSet("stable", "beta")]
    [string]$Channel,

    [Parameter(Mandatory=$true)]
    [string]$Version,

    [string]$Token,

    [string]$Repository = "matheusmpatricio-debug/AFILIADOPRO",

    [switch]$Force
)

# Verificar se o projeto foi publicado
$PublishDir = Join-Path $PSScriptRoot "..\build\publish\$Channel"
if (-not (Test-Path $PublishDir)) {
    Write-Error "Diretório de publicação não encontrado: $PublishDir"
    Write-Host "Execute primeiro: .\build.ps1 -Configuration Release -Channel $Channel -Pack"
    exit 1
}

# Verificar se o VPK foi criado
$VpkFile = Get-ChildItem -Path $PublishDir -Filter "*.vpk" -ErrorAction SilentlyContinue

# Encontrar o VPK no diretório pack
$PackDir = Join-Path $PSScriptRoot "..\build\pack\$Channel"
if (Test-Path $PackDir) {
    $VpkFile = Get-ChildItem -Path $PackDir -Filter "*.vpk" -ErrorAction SilentlyContinue | Select-Object -First 1
}

if (-not $VpkFile) {
    Write-Error "Arquivo .vpk não encontrado. Execute .\build.ps1 -Pack primeiro."
    exit 1
}

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Velopack Publish Script" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Channel: $Channel" -ForegroundColor Yellow
Write-Host "Version: $Version" -ForegroundColor Yellow
Write-Host "VPK: $($VpkFile.FullName)" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan

# Obter token
if ([string]::IsNullOrEmpty($Token)) {
    $Token = $env:GITHUB_TOKEN
}

if ([string]::IsNullOrEmpty($Token)) {
    Write-Error "GitHub token não fornecido."
    Write-Host "Use -Token <token> ou defina a variável de ambiente GITHUB_TOKEN"
    Write-Host ""
    Write-Host "⚠️  IMPORTANTE: Esta ação requer AUTORIZAÇÃO EXPLICITA do usuário!"
    Write-Host "Nenhuma tag, release ou push deve ser feito sem permissão explícita."
    exit 1
}

# Confirmar publicação
Write-Host ""
Write-Host "⚠️  ATENÇÃO: Este script criará/atualizará uma Release pública no GitHub!" -ForegroundColor Red
Write-Host "   Repositório: $Repository" -ForegroundColor Red
Write-Host "   Canal: $Channel" -ForegroundColor Red
Write-Host "   Versão: $Version" -ForegroundColor Red
Write-Host ""

if (-not $Force) {
    $confirmation = Read-Host "Tem certeza que deseja prosseguir? (escreva 'confirm' para continuar)"
    if ($confirmation -ne 'confirm') {
        Write-Host "Publicação cancelada pelo usuário." -ForegroundColor Yellow
        exit 0
    }
}

# Publicar com Velopack
Write-Host ""
Write-Host "Publicando via Velopack..." -ForegroundColor Yellow

try {
    $Result = & vpk publish -t github -r $Repository -k $Token -c $Channel -v $Version -Path $VpkFile.FullName 2>&1

    if ($LASTEXITCODE -eq 0) {
        Write-Host ""
        Write-Host "========================================" -ForegroundColor Green
        Write-Host "Publicação concluída com sucesso!" -ForegroundColor Green
        Write-Host "========================================" -ForegroundColor Green
        Write-Host ""
        Write-Host "Verifique em: https://github.com/$Repository/releases" -ForegroundColor Cyan
        Write-Host "O canal $Channel já está configurado para receber atualizações automáticas." -ForegroundColor Cyan
    }
    else {
        Write-Error "Falha na publicação: $Result"
        exit 1
    }
}
catch {
    Write-Error "Erro durante a publicação: $_"
    exit 1
}