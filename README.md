# AfiliadoPro Desktop

**Versão Desktop** — Aplicação de afiliados instalável diretamente no computador, sem dependência de agentes de IA.

---

## 📌 Diferença do AfiliadoPro (com agentes)

| Recurso | AfiliadoPro (IA) | AfiliadoPro Desktop |
|---|---|---|
| **Interface** | Agentes de IA (Claude Code) | Aplicação desktop (Python/Tkinter/PySide) |
| **Controle** | Conversação + comandos | Interface gráfica |
| **Agentes** | Depende de agentes externos | Autônomo completo |
| **Modo** | DRY_RUN + APPROVAL_MODE | Execução direta com logs |

---

## 🎯 Objetivo

Automatizar a gestão de afiliados (Shopee/Instagram/Telegram) de forma **autônoma** no computador, com:

- Interface gráfica intuitiva
- Gerenciamento de posts e stories
- Monitor de comentários/DMs
- Relatórios automatizados
- Atualizações via GitHub

---

## 🚀 Tecnologias

- **Linguagem:** Python 3.10+
- **Interface:** PySide6 (Qt) ou Tkinter
- **Autoexecução:** Script de inicialização no logon
- **Sincronização:** Git + GitHub
- **Agendamento:** Windows Task Scheduler

---

## 📦 Instalação

```bash
# Clone o repositório
git clone https://github.com/matheusmpatricio/afiliadopro-desktop.git
cd afiliadopro-desktop

# Instale as dependências
python -m pip install -r requirements.txt

# Configure as variáveis de ambiente
cp .env.example .env
# Editar .env com suas credenciais

# Executar a aplicação
python main.py
```

---

## 🏗️ Estrutura do projeto

```
afiliadopro-desktop/
├── src/                    # Código fonte da interface
│   ├── ui/                 # Telas e widgets
│   ├── controllers/        # Lógica de negócio
│   └── widgets/            # Componentes reutilizáveis
├── assets/                 # Imagens, ícones
├── scripts/
│   ├── install.bat         # Instalação automática
│   └── start.bat           # Início rápido
├── config/
│   ├── settings.yaml       # Configurações do app
│   └── .env.example        # Variáveis de API
├── database/
│   └── afiliadopro.db      # Banco local
├── requirements.txt
├── main.py                 # Entry point
└── README.md
```

---

## 📋 Recursos principais

1. **Dashboard principal** — Visão geral de posts, engagement, comissões
2. **Editor de conteúdo** — Criar feed, stories e legendas
3. **Agendador** — Programar publicações
4. **Monitor de comentários** — Responder automaticamente
5. **Relatórios** — Exportar dados em PDF/CSV
6. **Configurações** — Ajustar API, horários, filtros

---

## ⚙️ Configuração inicial

### Passo 1: Credenciais de API

Preencher no `.env`:

```
# Shopee Affiliate
SHOPEE_APP_ID=seu_app_id
SHOPEE_SECRET=seu_secret

# Instagram (Meta)
META_ACCESS_TOKEN=seu_token
INSTAGRAM_BUSINESS_ID=seu_id

# Telegram
TELEGRAM_BOT_TOKEN=seu_token
TELEGRAM_CHANNEL_ID=seu_id
```

### Passo 2: Configurar agendamento

No `config/settings.yaml`:

- Horários de publicação
- Limites diários (6 feed + 10 stories)
- Categoria de produtos
- Preços máximos

### Passo 3: Instalar como serviço

```
scripts/install.bat    # Instala no logon
```

---

## 🔄 Atualizações

Todas as atualizações são feitas via GitHub:

```bash
git pull origin main
```

---

## 📚 Documentação

- `MODO_DE_USO.md` — Manual do usuário
- `SETUP-STEP-BY-STEP.md` — Configuração detalhada
- `docs/` — Documentação técnica

---

## 🤖 Integração com Claude Code (quando necessário)

Quando precisar de análise complexa ou melhorias de código:

1. Usar o agente `brain-section` com a pasta `PROJETOS/afiliadopro/`
2. O agente pode sugerir melhorias baseadas no `MODO_DE_USO.md`
3. Mudanças são versionadas via Git

---

## 📝 Notas importantes

- **Nunca** commitar o arquivo `.env`
- O banco `afiliadopro.db` é local e privado
- Respeitar rate limits das APIs
- Sempre incluir aviso de afiliado nas legendas