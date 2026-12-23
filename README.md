# AfiliadoPro Desktop

Automação local de afiliados (Instagram profissional + canal no Telegram).
Roda no PC pessoal — não 24h. Interface web local (127.0.0.1, sem login).

---

## Início Rápido (Windows)

1. **Duplo clique** em `INICIAR_WINDOWS.bat`
2. O launcher verifica Python, cria venv, instala dependências
3. Pergunta se deseja verificar atualizações (S/N)
4. Faz backup automático (mantém últimos 15)
5. Inicia o servidor local e abre o navegador

### Linux / macOS

```bash
chmod +x iniciar_linux.sh
./iniciar_linux.sh
```

```bash
chmod +x iniciar_mac.command
./iniciar_mac.command
```

---

## Estrutura de Pastas

```
projeto/
  INICIAR_WINDOWS.bat      # Launcher Windows
  iniciar_linux.sh         # Launcher Linux
  iniciar_mac.command      # Launcher macOS
  src/                     # Código-fonte
  CONFIG/                  # Credenciais e configurações (criada na 1ª execução)
  DATABASE/                # SQLite (criada na 1ª execução)
  TEMP/                    # Fotos baixadas e artes geradas (descartável)
  BACKUPS/                 # Backups de CONFIG + DATABASE (últimos 15)
  ferramentas/             # Utilitários de manutenção
  requirements.txt         # Dependências Python
  CLAUDE.md                # Especificação completa do projeto
```

**Importante:** `CONFIG/` e `DATABASE/` são criadas automaticamente na primeira execução.
**Nunca** versionar essas pastas (`.gitignore` já cobre).

---

## Configuração Inicial

Na interface web (abre automaticamente):

1. **Configurações → Instagram**: Cole o Access Token + User ID
   - Mini tutorial + link direto para Meta Developers na própria tela
2. **Configurações → Telegram**: Cole Bot Token + Channel ID
   - Tutorial: crie bot via @BotFather, torne admin do canal
3. **Configurações → Cloudinary**: Cole Cloud Name + API Key + API Secret
   - Usado para mídia temporária (URL pública HTTPS para Instagram)
4. **Configurações → Regras**: Ajuste nicho, cotas por faixa de preço, cooldowns
5. **Configurações → Textos**: Modelos de legenda (com aviso de afiliado)
6. **Configurações → Ritmo**: Horários de feed/stories, intervalo Telegram

Tudo salvo em `CONFIG/` pelo programa — **nunca edite arquivo na mão**.

---

## Fluxo de Trabalho

1. **Produtos**: Fila manual (cola link) ou APIs (Shopee/Lomadee/Awin)
2. **Arte**: Mini editor visual (Stories 9:16, Feed/Telegram 1:1)
3. **Aprovação**: Tudo passa por fila de aprovação (modo 100% automático é opção)
4. **Publicação**: Revalida preço/estoque antes, estado pendente → publicado
5. **Comentários**: Monitora "QUERO" → curte + responde + DM com link
6. **Relatórios**: Publicações, engajamento, filas

---

## Migração para Nova Instalação (Backup/Restore)

Se o código parar de funcionar ou quiser mudar de pasta:

1. **Baixe uma release limpa** e extraia em pasta nova
2. **Da instalação antiga**, copie as pastas inteiras:
   - `CONFIG/` (credenciais)
   - `DATABASE/` (histórico, filas, configurações salvas)
   - Opcional: `BACKUPS/` (histórico de backups)
3. **Não copie** `TEMP/` nem código antigo
4. **Inicie pelo launcher** do sistema: ele verifica requisitos, faz backup do migrado e sobe o programa
5. **Confira na interface**:
   - Credenciais presentes (mascaradas)
   - Histórico de publicações e comentários visível
   - Filas retomadas

> **Compatibilidade build ↔ release:** O dono mantém duas instalações (build = desenvolvimento, release = uso real). Copie `CONFIG/` + `DATABASE/` entre elas usando as ferramentas em `ferramentas/`.

### Ferramentas de Cópia (em `ferramentas/`)

```bash
# Windows
ferramentas\copiar_dados.bat release build   # release -> build
ferramentas\copiar_dados.bat build release   # build -> release

# Linux/macOS
./ferramentas/copiar_dados.sh release build
./ferramentas/copiar_dados.command release build
```

**Avisos:**
- Feche o programa antes de copiar (nunca copie banco com o programa aberto)
- Backup automático do destino antes de sobrescrever
- Confirmação obrigatória

---

## Build / Release (Limpeza para Publicar)

Antes de publicar release no GitHub, **sempre** rode a limpeza:

```bash
# Windows
ferramentas\limpar_release.bat

# Linux/macOS
./ferramentas/limpar_release.sh
./ferramentas/limpar_release.command
```

Isso remove: `CONFIG/`, `DATABASE/`, `TEMP/`, `BACKUPS/`, `__pycache__/`, `.venv/`
Mantém estrutura vazia com `.gitkeep`. **Nunca apaga código-fonte**.

Verifique `git status` e conteúdo do zip: **nenhum arquivo de credencial ou banco pode entrar**.
`.gitignore` cobre isso desde o primeiro commit.

---

## Banco de Dados Resistente

- SQLite em **WAL mode** + `synchronous=NORMAL`
- Transações em toda escrita relevante
- Estado **pendente → concluído** na mesma transação da ação externa
- Na abertura: `PRAGMA integrity_check`; se falhar, avisa e oferece restaurar backup mais recente
- Migrações **só aditivas**: nova coluna anulável/com padrão, tabela nova ignorada pelo código antigo
- `schema_version` gravada no banco; código mais novo migra ao abrir (com backup antes)
- Código mais antigo **não** tenta "desmigrar" — ignora o que é novo e continua funcionando

---

## Regras de Ouro (do CLAUDE.md)

- **Só APIs oficiais** — nada de scraping logado ou automação de navegador
- **Credenciais nunca no código nem no Git** — ficam em `CONFIG/`, coladas na interface
- **Atualização nunca toca `CONFIG/` nem `DATABASE/`** — release substitui só código
- **Nunca duplicar post nem resposta** — estado gravado antes/depois de cada ação externa
- **Respeitar limites das APIs** — desaceleração automática, nunca retry agressivo
- **Interface simples e responsiva** vale mais que bonita
- **Encerramento gracioso**: intercepta fechamento do terminal, termina tarefa em andamento, salva fila, fecha banco

---

## Licença

Uso pessoal. Não distribuir com credenciais reais.