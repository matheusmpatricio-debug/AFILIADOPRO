# Script para push ao GitHub
# Execute este script no PowerShell após configurar o token de acesso

param(
    [string]$Token,
    [string]$Branch = "main"
)

# Verificar se está no diretório certo
if (-not (Test-Path ".git")) {
    Write-Error "Execute este script no diretório raiz do projeto"
    exit 1
}

# Configurar URL remoto com token
$remoteUrl = "https://matheusmpatricio-debug`:$Token@github.com/matheusmpatricio-debug/AFILIADOPRO.git"
git remote set-url origin $remoteUrl

# Fazer push
git push -u origin $Branch