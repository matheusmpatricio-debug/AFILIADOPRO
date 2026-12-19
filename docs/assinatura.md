# Assinatura Digital - AfiliadoPro Desktop

## Visão Geral

Esta documentação descreve o processo de assinatura digital dos executáveis e instaladores do AfiliadoPro Desktop.

## Por que assinar?

A assinatura digital serve para:
- Identificar o editor do software
- Passar pelo SmartScreen do Windows (evita avisos de "publicação desconhecida")
- Garantir a integridade dos arquivos

## Requisitos

### Windows (certificado code signing)

1. **Certificado Code Signing** (emissão por autoridade certificadora)
   - Comprar certificado de uma AC confiável (Sectigo, DigiCert, etc.)
   - Ou usar certificado gratuito de desenvolvedor Microsoft (para testes)

2. **Ferramentas**
   - `signtool.exe` (parte do Windows SDK)
   - Ou `osslsigncode` para uso alternativo

## Processo de Assinatura

### 1. Gerar/Chocar certificado (desenvolvimento/testes)

```powershell
# Gerar certificado autoassinado para testes
# NÃO USE EM PRODUÇÃO!
$cert = New-SelfSignedCertificate -Type CodeSigning `
    -Subject "CN=Matheus Patricio" `
    -KeyExportPolicy Exportable `
    -KeySpec Signature `
    -NotAfter (Get-Date).AddYears(1) `
    -CertStoreLocation Cert:\CurrentUser\My

# Exportar para PFX
Export-PfxCertificate -Cert $cert -FilePath "code-signing-dev.pfx" -Password (ConvertTo-SecureString -String "senha" -Force -AsPlainText)
```

### 2. Assinar executáveis

```powershell
# Assinar usando signtool
signtool sign /f "code-signing.pfx" /p "senha" /t http://timestamp.digicert.com /td sha256 /fd sha256 /v "AfiliadoPro.exe"

# Verificar assinatura
signtool verify /pa /v "AfiliadoPro.exe"
```

### 3. Assinar usando script

Um script de assinatura pode ser integrado ao build.ps1:

```powershell
function Invoke-Sign {
    param(
        [string]$PfxPath,
        [string]$Password
    )

    $Executable = Get-ChildItem -Path $PublishDir -Filter "AfiliadoPro.exe"
    if ($Executable) {
        & signtool sign /f $PfxPath /p $Password /t http://timestamp.digicert.com /td sha256 /fd sha256 $Executable.FullName
    }
}
```

## Velopack e Assinatura

O Velopack suporta uploads de pacotes assinados. A assinatura é feita **antes** do upload para o GitHub Releases.

### Fluxo recomendado:

1. Publicar versão Release no GitHub
2. Verificar assinatura dos arquivos
3. Fazer download do .vpk
4. Executar: `vpk publish -t github -r owner/repo -k GITHUB_TOKEN -c stable`

## Notas sobre SmartScreen

- O SmartScreen pode mostrar avisos para:
  - Primeira publicação do software
  - Softwares com baixa reputação/repositório novo
  - Executáveis não assinados ou com certificado desconhecido

- **Soluções:**
  - Usar certificado de uma AC confiável
  - Coletar "whitelist" do Microsoft (requer empresa registrada)
  - Avisar o usuário sobre o aviso na primeira execução

## Segurança

### Proteção de chaves

⚠️ **NUNCA** commitar arquivos .pfx ou chaves privadas no repositório!

### Recomendações

1. Usar variáveis de ambiente para armazenar senha do certificado
2. Não expor o certificado em logs ou CI sem proteção
3. Revogar certificado comprometido imediatamente
4. Usar certificados com validação de identidade mais forte para releases públicas

## CI/CD (GitHub Actions)

Exemplo de workflow para assinatura automática:

```yaml
name: Build & Sign

on:
  workflow_dispatch:
    inputs:
      channel:
        type: choice
        options: [stable, beta]

jobs:
  build:
    runs-on: windows-latest
    steps:
      - uses: actions/checkout@v4

      - name: Setup .NET
        uses: actions/setup-dotnet@v4
        with:
          dotnet-version: '10.0.x'

      - name: Build
        run: |
          dotnet publish src/AfiliadoPro.App -c Release -r win-x64 --self-contained

      - name: Import Certificate
        run: |
          echo ${{ secrets.CERT_PASSWORD }} | openssl pkcs12 -in cert.pfx -out cert.pem -nodes
        env:
          CERT_PASSWORD: ${{ secrets.CERT_PASSWORD }}

      - name: Sign
        run: |
          signtool sign /f cert.pfx /p ${{ secrets.CERT_PASSWORD }} /t http://timestamp.digicert.com /td sha256 /fd sha256 AfiliadoPro.exe
```

## Troubleshooting

### Erro: "The certificate chain was issued by an authority that is not trusted"

- Certificado de teste não é confiável
- Usar certificado emitido por uma CA pública

### Erro: "Invalid certificate"

- Verificar validade do certificado
- Verificar se a senha está correta
- Verificar se o certificado é Code Signing

### SmartScreen ainda mostra aviso

- Isso é normal para novos softwares
- Não há garantia de "whitelist" automática
- O aviso desaparece com o tempo e uso