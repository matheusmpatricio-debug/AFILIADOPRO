# Facebook (Page) • Threads — permissões e impacto

> Documento de verificação para **T12 (automate Facebook Page e Threads)**.
> Não implementado ainda. Permissões e riscos abaixo.

## 1. Facebook (Page) — Publicação e respostas

### Permissões necessárias

| Função | Permissão |
|---|---|
| Publicar no feed | `pages_manage_posts` |
| Ler comentários/mensagens | `pages_read_engagement` |
| Enviar mensagens (resposta) | `pages_messaging` |
| Listar páginas | `pages_show_list` |

### Impacto

- Publicação automática de conteúdo é permitida, mas o app deve passar pela
  **App Review**; o Page access token precisa ter as permissões aprovadas.
- Respostas automáticas são aceitas dentro dos limites das regras da Meta.
- Evitar spam, mensagens não solicitadas em massa e Davidson.
- Limite de chamadas: o Graph API por usuário tem um orçamento de chamadas
  (aproximadamente 200 chamadas/h do usuário) — planejar sem atingir o limite.

## 2. Threads — Publicação e respostas

### Permissões necessárias

| Função | Permissão |
|---|---|
| Publicar post | `threads_content_publish` |
| Responder comentários | `threads_content_reply` |
| Ler métricas/engajamento | `threads_read_engagement` |
| Acessar perfil | `threads_read_user_content` |

### Impacto

- Para publicar em nome de qualquer usuário, o app precisa passar por App Review
  (ou ter acesso avançado). Com testes, é possível publicar apenas para contas
  dos "testadores" do app.
- Responder comentários/autoreplies é possível após aprovação.
- Não enviar mensagens não solicitadas; seguir asregras da Meta de
  "mensagem não solicitada".
- Threads compartilha o orçamento de chamadas do Graph API; manter o volume
  baixo nos primeiros dias.

## 3. Comparação rápida

| Recurso | Facebook (Page) | Threads |
|---|---|---|
| Publicar feed | `pages_manage_posts` (exige App Review) | `threads_content_publish` (exige App Review ou acesso avançado) |
| Responder comentários | `pages_read_engagement` + `pages_messaging` | `threads_content_reply` |
| Leitura de métricas | `pages_read_engagement` | `threads_read_engagement` |
| Risco de punição | Baixo–médio | Baixo; respeitar mensagens não solicitadas |
| Lógica atual | Já usamos `pages_read_engagement` + `pages_messaging` | Sem integração própria |

## 4. Próximo passo

- Definir se vai liberar App Review ou manter o app "somente teste".
- Opção mais segura: implementar **somente publicação e resposta via webhook**
  mantendo o processo manual até aprovação.
- Everificar permissões no Facebook Graph API Explorer após o App Review.
