# AfiliadoPro Desktop

Automação local de afiliados (Instagram profissional + canal no Telegram).
Roda no PC pessoal — não 24h. Interface web local (127.0.0.1, sem login).

---

## Status do Projeto

| Etapa | Componente | Status |
|-------|------------|--------|
| 1 | Esqueleto e inicialização | ✅ Concluída |
| 2 | Interface local | ✅ Concluída |
| 3 | Produtos sem publicar | ✅ Concluída |
| 4 | Arte e publicação | ✅ Concluída |
| 5 | Agendamento e monitor | ✅ Concluída |
| 6 | Encerramento e relatórios | ✅ Concluída |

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

---

## Estrutura de Pastas

```
projeto/
  INICIAR_WINDOWS.bat      # Launcher Windows
  iniciar_linux.sh         # Launcher Linux
  iniciar_mac.command      # Launcher macOS
  src/
    __init__.py
    main.py                # Entry point
    database.py            # SQLite WAL + schema migrations
    config.py              # Configurações (chaves mascaradas)
    server.py              # Flask - interface web
    products.py            # Conectores + seleção
    arte.py                # Gerador de arte Pillow
    telegram.py            # Bot API Telegram
    cloudinary_client.py   # Upload temporário Cloudinary
    instagram.py           # Graph API Instagram
    publicacao.py          # Orquestrador de publicação
    agendador.py           # Agendamento de posts
    monitor.py             # Monitor de comentários
    token_manager.py       # Renovação token Meta
    encerramento.py        # Encerramento seguro
    relatorios.py          # Geração de relatórios
  CONFIG/                    # Credenciais e config (CRIADO NA 1ª EXECUÇÃO)
  DATABASE/                  # SQLite (CRIADO NA 1ª EXECUÇÃO)
  TEMP/                      # Fotos e artes (descartável)
  BACKUPS/                   # Backups automáticos (últimos 15)
  ferramentas/               # Utilitários de manutenção
  requirements.txt
  README.md
```

---

## API REST

| Rota | Método | Descrição |
|------|--------|-----------|
| `GET /` | Index | Dashboard resumo |
| `GET /config` | Index | Configurações |
| `GET /art-editor` | Index | Editor visual da arte |
| `GET /fila` | Index | Fila de aprovação |
| `GET /api/produtos` | Index/Listar | Lista produtos |
| `POST /api/produtos` | Criar | Insere produto |
| `POST /api/fila` | Criar | Adiciona à fila de aprovação |
| `POST /api/aprovar/<id>` | Atualizar | Aprova publicação |
| `POST /api/rejeitar/<id>` | Atualizar | Rejeita publicação |
| `POST /api/processar` | Atualizar | Processa aprovadas |
| `GET /api/agendamento/status` | Obter | Status do agendador |
| `GET /api/monitor/status` | Obter | Status do monitor |
| `GET /api/token/status` | Obter | Status token Meta |
| `POST /api/token/renovar` | Criar | Renova token Meta |
| `GET /api/notificacoes` | Obter | Notificações não lidas |

---

## Como Usar

1. Abra `http://127.0.0.1:8765`
2. Preencha credenciais em **Configurações**:
   - Instagram Access Token (Standard Access)
   - Telegram Bot Token + Channel ID
   - Cloudinary (para mídia temporária)
3. Adicione produtos manualmente ou deixe o sistema buscar automaticamente
4. Publique aprovando na **Fila de Aprovação**
5. Monitore comentários automaticamente (palavra-chave "QUERO")

---

## Testes Automatizados

```bash
python -m src.test_rules      # Regras críticas (cooldown, deduplicar, cotas)
python -m src.agendador       # Lógica de atrasadas
python -m src.main --test-db  # Operações do banco
```

---

## Documentação Completa

Veja `CLAUDE.md` para especificação completa do projeto.