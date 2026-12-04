# Guia de Uso Local - AfiliadoPro

## Requisitos do Sistema

| Requisito | Status | Observações |
|-----------|--------|-------------|
| Python 3.10+ | ✅ 3.14.10 | Instalado |
| Flask | ✅ 3.0.0 | Framework web principal |
| Flask-Login | ✅ 0.6.3 | Autenticação de usuário |
| sqlite3 | ✅ embutido | Banco de dados |
| requests | ✅ 2.31.0 | Chamadas API |

## Como Iniciar o Site

### Opção 1: Desde a pasta do projeto (recomendado)
```bash
# Navegue até a pasta do projeto
cd D:\ESTUDOS\site-afiliadopro

# Inicie o servidor Flask
python app.py
```

### Opção 2: Usando o módulo Flask
```bash
# Navegue até a pasta do projeto
cd D:\ESTUDOS\site-afiliadopro

# Inicie com Flask CLI
flask run --host=0.0.0.0 --port=5000
```

### Opção 3: Debug mode (para desenvolvimento)
```bash
# Navegue até a pasta do projeto
cd D:\ESTUDOS\site-afiliadopro

# Inicie em modo debug
FLASK_DEBUG=1 python app.py
```

## URL para Acesso

Uma vez iniciado, abra no seu navegador:

**URL Principal:** `http://localhost:5000`

### URLs Específicas

| Funcionalidade | URL |
|----------------|-----|
| Tela inicial | http://localhost:5000 |
| Login | http://localhost:5000/auth/login |
| Registrar | http://localhost:5000/auth/register |
| Dashboard | http://localhost:5000/dashboard |
| Adicionar Produto | http://localhost:5000/products/add |
| Lista de Produtos | http://localhost:5000/products/ |
| Programar Post | http://localhost:5000/posting/ |
| Publicar Reels | http://localhost:5000/reels/ |
| Configurações API | http://localhost:5000/settings/api |
| Configurações Instagram | http://localhost:5000/settings/instagram |
| Configurações de Automação | http://localhost:5000/settings/automation |
| Comentários | http://localhost:5000/comments/ |

## Primeiro Passos

1. **Registrar uma conta**
   - Acesse: http://localhost:5000/auth/register
   - Crie seu usuário com e-mail e senha

2. **Configurar API Keys** (obrigatório para funcionalidades)
   - Acesse: http://localhost:5000/settings/api
   - Configure as chaves:
     - **Shopee Affiliate**: App ID e Secret Key
     - **Meta/Instagram**: Access Token e Instagram Business ID
     - **Telegram**: Bot Token e Channel ID (opcional)

3. **Adicionar Produtos**
   - Acesse http://localhost:5000/products/add
   - Cole URL do produto Shopee ou digite termo de busca
   - Clique em "Buscar" para preencher os campos automaticamente
   - Clique em "Adicionar Produto"

4. **Programar Publicações**
   - Acesse http://localhost:5000/posting/
   - Insira URL da imagem/video hospedada publicamente
   - Selecione um produto associado
   - Escreva a legenda
   - Defina data/hora de publicação (opcional)
   - Clique em "Agendar Publicação"

## Notas Importantes

- O banco de dados é SQLite e fica em `database/afiliadopro.db`
- As sessões são gerenciadas automaticamente com CSRF tokens
- A publicação automática requer configuração de credenciais do Instagram
- Para produção, altere a `SECRET_KEY` do Flask

## Arquivos Principais

| Arquivo | Função |
|---------|--------|
| `app.py` | Aplicação Flask principal |
| `routes/` | Rotas da aplicação |
| `services/scheduler.py` | Scheduler de tarefas em background |
| `skills/` | Integrações com APIs (Shopee, Instagram, Telegram) |
| `database/schema.sql` | Schema do banco de dados |
| `templates/` | Templates HTML |