# build.ps1 - Script de build para AfiliadoPro Desktop
# Uso: .\build.ps1 [-Configuration <Debug|Release>] [-Channel <stable|beta>] [-Version <version>]

param(
    [ValidateSet("Debug", "Release")]
    [string]$Configuration = "Release",

    [ValidateSet("stable", "beta")]
    [string]$Channel = "stable",

    [string]$Version = "",

    [switch]$Pack,
    [switch]$Publish,
    [switch]$Clean
)

# Configurações
$ProjectName = "AfiliadoPro"
$SolutionDir = (Split-Path -Parent $MyInvocation.MyCommand.Path)
$SrcDir = Join-Path $SolutionDir "..\src"
$OutputDir = Join-Path $SolutionDir "..\build"
$VersionSuffix = if ($Channel -eq "beta") { "-beta" } else { "" }

# Determinar versão
if ([string]::IsNullOrEmpty($Version)) {
    $VersionFile = Join-Path $SolutionDir "..\src\AfiliadoPro.App\Properties\Version.cs"
    if (Test-Path $VersionFile) {
        $VersionContent = Get-Content $VersionFile -Raw
        if ($VersionContent -match 'Version\s*=\s*"([^"]+)"') {
            $Version = $matches[1]
        }
    }
    if ([string]::IsNullOrEmpty($Version)) {
        $Version = "0.9.0"
    }
}

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "AfiliadoPro Build Script" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Configuration: $Configuration" -ForegroundColor Yellow
Write-Host "Channel: $Channel" -ForegroundColor Yellow
Write-Host "Version: $Version$VersionSuffix" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan

# Função para limpar
function Invoke-Clean {
    Write-Host "Limpando diretórios de build..." -ForegroundColor Yellow

    # Limpar bin/obj
    Get-ChildItem -Path $SrcDir -Recurse -Directory -Include "bin","obj" | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

    # Limpar diretório de saída
    if (Test-Path $OutputDir) {
        Remove-Item -Path $OutputDir -Recurse -Force
    }

    # Limpar TestResults
    $TestResultsDir = Join-Path $SolutionDir "..\tests\AfiliadoPro.Tests\TestResults"
    if (Test-Path $TestResultsDir) {
        Remove-Item -Path $TestResultsDir -Recurse -Force -ErrorAction SilentlyContinue
    }

    Write-Host "Limpeza concluída!" -ForegroundColor Green
}

# Função para restaurar dependências
function Invoke-Restore {
    Write-Host "Restaurando dependências..." -ForegroundColor Yellow
    Push-Location $SrcDir
    try {
        dotnet restore
    }
    finally {
        Pop-Location
    }
}

# Função para compilar
function Invoke-Build {
    Write-Host "Compilando projeto..." -ForegroundColor Yellow
    Push-Location $SrcDir
    try {
        dotnet build -c $Configuration -v minimal
    }
    finally {
        Pop-Location
    }
}

# Função para executar testes
function Invoke-Test {
    Write-Host "Executando testes..." -ForegroundColor Yellow
    Push-Location $SrcDir
    try {
        dotnet test -c $Configuration --no-build
    }
    finally {
        Pop-Location
    }
}

# Função para publicar
function Invoke-Publish {
    Write-Host "Publicando aplicativo..." -ForegroundColor Yellow

    $AppDir = Join-Path $SrcDir "AfiliadoPro.App"
    $PublishDir = Join-Path $OutputDir "publish\$Channel"

    # Criar diretório de saída
    New-Item -ItemType Directory -Force -Path $PublishDir | Out-Null

    # Publicar como self-contained para Windows x64
    $PublishArgs = @(
        "publish",
        $AppDir,
        "-c", $Configuration,
        "-r", "win-x64",
        "--self-contained",
        "true",
        "-o", $PublishDir,
        "--no-restore"
    )

    if ($Configuration -eq "Release") {
        $PublishArgs += "/p:PublishTrimmed=true"
        $PublishArgs += "/p:DebugType=none"
        $PublishArgs += "/p:DebugSymbols=false"
    }

    Push-Location $SrcDir
    try {
        dotnet @PublishArgs
    }
    finally {
        Pop-Location
    }

    Write-Host "Publicação concluída em: $PublishDir" -ForegroundColor Green
}

# Função para empacotar com Velopack
function Invoke-Pack {
    Write-Host "Empacotando com Velopack..." -ForegroundColor Yellow

    $PublishDir = Join-Path $OutputDir "publish\$Channel"
    $PackDir = Join-Path $OutputDir "pack\$Channel"

    # Verificar se o Velopack CLI está installado
    $VpkPath = Get-Command vpk -ErrorAction SilentlyContinue
    if (-not $VpkPath) {
        Write-Host "Velopack CLI não encontrado. Instalando..." -ForegroundColor Yellow
        dotnet tool install --global Velopack.Cli
    }

    # Criar diretório de empacotamento
    New-Item -ItemType Directory -Force -Path $PackDir | Out-Null

    # Empacotar
    Push-Location $PublishDir
    try {
        vpk pack -o $PackDir -c $Channel -v "$Version`$(if ($Channel -eq 'beta') { '.beta' } else { '' })"
    }
    finally {
        Pop-Location
    }

    Write-Host "Empacotamento concluído em: $PackDir" -ForegroundColor Green

    # Listar arquivos criados
    Get-ChildItem -Path $PackDir -Filter "*.vpk" | ForEach-Object {
        Write-Host "  - $($_.Name) ($([math]::Round($_.Length / 1MB, 2)) MB)" -ForegroundColor Cyan
    }
}

# Função para upload (requer configuração)
function Invoke-PublishRelease {
    param(
        [string]$GithubToken,
        [string]$Repository = "matheusmpatricio-debug/AFILIADOPRO"
    )

    Write-Host "Fazendo upload para GitHub Releases..." -ForegroundColor Yellow

    $PackDir = Join-Path $OutputDir "pack\$Channel"
    $VpkPath = Get-Command vpk -ErrorAction SilentlyContinue

    if (-not $VpkPath) {
        Write-Error "Velopack CLI é necessário para upload"
        return
    }

    Push-Location $PackDir
    try {
        if ([string]::IsNullOrEmpty($GithubToken)) {
            $GithubToken = $env:GITHUB_TOKEN
        }

        if ([string]::IsNullOrEmpty($GithubToken)) {
            Write-Error "GitHub token não fornecido. Use -GithubToken ou defina \$env:GITHUB_TOKEN"
            return
        }

        vpk publish -t github -r $Repository -k $GithubToken -c $Channel
    }
    finally {
        Pop-Location
    }
}

# Executar comandos
if ($Clean) {
    Invoke-Clean
}

Invoke-Restore
Invoke-Build

if ($Pack) {
    Invoke-Pack
}

if ($Publish) {
    Invoke-Publish
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "Build concluído com sucesso!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green