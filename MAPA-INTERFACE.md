# Mapa da interface — programa de automação de afiliados

> Esqueleto de navegação definido pelo Matheus em 25/12/2026, no estilo
> dos sistemas antigos de menu no topo ("atua antigo", palavras dele),
> só que moderno. Este arquivo é a referência de layout/menus para a
> construção; o `CLAUDE.md` continua sendo a especificação completa.
> Construir o esqueleto completo desde o início, mesmo que algumas
> telas comecem vazias ("em breve"), para não redesenhar depois.

## Princípios de layout

- **Barra fixa no topo**, ocupando a largura inteira da janela,
  sempre visível ao rolar a página.
- À esquerda da barra: nome/logo do programa (clicável = página inicial)
  e o botão **Página inicial**.
- Menus principais na barra; ao **passar o mouse** sobre um menu, abre
  um **dropdown** logo abaixo com os subitens. Clicar também abre
  (acessibilidade/toque); clicar fora ou Esc fecha.
- À direita da barra: **status do programa** (rodando/pausado, com
  botão pausar/retomar), **sininho de notificações** com contador,
  indicador de fila de comentários (tamanho/tempo estimado) e o
  **botão Sair** (ver abaixo).
- Abaixo da barra, a área de conteúdo da página atual. Título da tela
  + caminho (ex.: Configurações › Instagram) no topo do conteúdo.
- Responsivo: em janela estreita, os menus colapsam num botão "☰"
  que abre a mesma estrutura em lista vertical.
- Visual moderno e limpo (não imitar a estética antiga, só a lógica
  de menus): espaçamento generoso, ícones simples ao lado dos itens,
  item ativo destacado. Simples > bonito, conforme o CLAUDE.md.
- Sem login, só 127.0.0.1 (regra do CLAUDE.md, não muda aqui).

## Estrutura de menus

### Página inicial (botão direto na barra, sem dropdown)

Painel-resumo do dia:
- Posts de hoje por canal (feed, Stories, Telegram): feitos / agendados
  / atrasados aguardando a janela de 10 min.
- Produtos pendentes de aprovação (se a fila de aprovação estiver
  ligada), com atalho para aprovar.
- Próximos horários de postagem.
- Alertas recentes (mesmos do sininho): token do Meta vencendo,
  erro de API, fila de comentários atrasada.
- Atalhos rápidos: cadastrar produto manual, buscar produtos agora,
  pausar/retomar tudo.

### Produtos ▾

- **Pendentes de aprovação** — fila para aprovar/rejeitar antes de
  postar (quando o modo 100% automático estiver desligado). Mostrar
  foto, preço, desconto, comissão estimada, loja e a arte gerada.
- **Agendados** — próximos a postar, por canal e horário; permitir
  cancelar/reagendar um item.
- **Já postados** — histórico de publicações com data, canal, preço
  no momento do post e link do post; filtro por canal/período/loja.
- **Todos os produtos** — base completa, com busca e filtros (loja,
  faixa de preço, status). Mostrar cooldown restante por canal.
- **Em cooldown / bloqueados** — produtos que não podem repostar ainda
  e até quando, com a exceção de queda de 30% indicada quando valer.
- **Buscar produtos agora** — dispara a busca nas fontes configuradas
  fora do agendamento e mostra o resultado para revisão.

### Cadastro ▾

- **Produto manual (colar o link)** — o usuário só **cola o link de
  afiliado** gerado à mão (Mercado Livre, Magalu direto, LTK, SHEIN)
  e o sistema **puxa o resto automaticamente**: resolve o link,
  extrai título, foto, preço atual, preço original/desconto e loja
  dos metadados públicos da página do produto, e monta a prévia da
  arte e da legenda para ele só conferir e confirmar. Campos vêm
  preenchidos e editáveis (correção rápida se algo vier errado);
  preencher dado por dado é só o plano B quando a página não deixar
  extrair. Regras: manter o link de afiliado original intacto (é ele
  que paga a comissão); nada de login/scraping logado — só metadados
  públicos da página; se a extração falhar ou vier incompleta, abrir
  os campos para completar à mão sem perder o link colado. Entra na
  mesma fila dos automáticos, com os mesmos cooldowns.
- **Reel manual (enviar vídeo)** — página própria para Reels, já que
  o vídeo vem do usuário e não de busca automática: arrastar o vídeo
  (prévia + validação de formato/duração/proporção), capa, legenda
  editável a partir do texto padrão, compartilhar no feed sim/não,
  publicar agora ou agendar. Destino da palavra-chave à escolha:
  **com produto** (colar o link; o sistema puxa os dados e converte
  para o link de afiliado do usuário quando a API oficial da fonte
  permitir — Shopee/Lomadee/Awin —, mantém intacto se já for dele e,
  sem API, pede o link gerado no painel, avisando que link comum não
  paga comissão) ou **sem produto** (a DM manda o link do canal do
  Telegram). Mostrar produto/preço/link final para conferir antes de
  publicar. Ao publicar, o Reel entra sozinho no monitoramento de
  comentários. Também aceita colar o permalink de um Reel já
  publicado manualmente para só vincular produto/Telegram e monitorar.
- **Conta / chave de API** — cadastro de cada integração (Shopee,
  Lomadee, Awin, Meta/Instagram, Telegram, Cloudinary), campo
  mascarado, link da plataforma + mini tutorial na própria tela,
  botão "testar conexão". Preencher é opcional por conta.
- **Texto padrão** — legendas por rede (ou uma geral), várias opções
  por produto/plataforma para variar, com divulgação de afiliado.
- **Modelo da arte** — abre o mini editor visual (Stories 9:16 e
  Feed/Telegram quadrado).

### Configurações ▾

- **Contas** — visão geral das contas/chaves cadastradas, status de
  cada uma (ok, sem chave, token vencendo em X dias) e atalho para o
  cadastro. Renovação do token do Meta aparece aqui e no sininho.
- **Instagram** — conta conectada, horários do feed, quantidade de
  Stories/dia, palavra-chave dos comentários ("QUERO"), textos de
  resposta pública e de DM, limites de requisições/segundo.
- **Telegram** — canal, bot, intervalo entre produtos (2–5 min),
  texto padrão do canal.
- **Postagem e agendamento** — horários fixos por canal, regra dos
  atrasados (intervalo de 10 min ao abrir tarde), modo 100%
  automático ou fila de aprovação, pausar tudo.
- **Produtos (regras de escolha)** — lojas onde buscar, nicho/
  palavras-chave opcionais, preço mínimo/máximo, desconto e comissão
  mínimos, nota/confiabilidade do vendedor, cotas por faixa de preço,
  cooldown por canal (feed 90d, Stories 30d, Telegram 15d) e
  percentual de queda para repostar antes (30%).
- **Shopping / fontes** — quais fontes automáticas estão ativas
  (Shopee, Lomadee, Awin; fase 2: AliExpress, TikTok Shop), ordem de
  preferência e limites de chamada de cada API.
- **Comentários** — tempo de monitoramento por post (mín. 120 dias),
  frequência por idade do post, teto de requisições/segundo, tempo
  máximo de fila ao fechar (5 min).
- **Canais futuros** — lista de canais de publicação com ativar/
  desativar por canal. Hoje: Instagram feed, Instagram Stories,
  Telegram. **WhatsApp entra aqui no futuro** (e outras redes), sem
  redesenhar o menu: a arquitetura trata cada destino como um
  "canal" com suas próprias regras de ritmo/cooldown/texto.
- **Sistema** — backups (quantidade mantida: 15), retenção de fotos
  TEMP (15 dias ou 1 GB), verificação de atualização ao iniciar,
  versão atual do programa, botão de encerramento seguro.

### Relatórios ▾

- **Publicações** — posts por período/canal, produtos mais postados.
- **Comentários e engajamento** — comentários por post, respostas
  "QUERO" enviadas, produtos que mais geraram comentários
  (retenção de 5 anos prevista no CLAUDE.md).
- **Filas** — tamanho, ritmo e tempo estimado para esvaziar a fila de
  comentários e a de postagens; checagens por dia.
- **Cliques e vendas** — quando a fonte fornecer (Shopee/Lomadee/Awin):
  cliques, vendas e comissão por produto/fonte/período.

### Ajuda ▾ (sugestão)

- **Como funciona** — resumo do fluxo em linguagem simples (pensado
  para a cópia da namorada).
- **Tutoriais das chaves** — os mesmos mini tutoriais do cadastro,
  reunidos num lugar só.
- **Sobre / versão** — versão, onde ficam CONFIG/DATABASE/BACKUPS e
  como migrar para uma instalação nova.

## Esqueleto visual (referência)

```
┌──────────────────────────────────────────────────────────────────┐
│ [Logo] Página inicial  Produtos▾  Cadastro▾  Configurações▾    │
│         Relatórios▾  Ajuda▾   ● Rodando  🔔3  Fila: 12  [Sair]  │
├──────────────────────────────────────────────────────────────────┤
│ Configurações › Instagram                                        │
│                                                                  │
│  (conteúdo da tela: formulários, tabelas, listas)                │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘

Dropdown ao passar o mouse (exemplo: Configurações):
┌────────────────────┐
│ Contas             │
│ Instagram          │
│ Telegram           │
│ Postagem/agenda    │
│ Produtos (regras)  │
│ Shopping / fontes  │
│ Comentários        │
│ Canais futuros     │
│ Sistema            │
└────────────────────┘
```

## Regras de construção deste esqueleto

1. Criar a barra, os dropdowns e **todas as telas do mapa** já na
   primeira construção, mesmo que algumas comecem como página vazia
   com título e "em breve". O esqueleto completo evita redesenho.
2. Cada tela de configuração salva em `CONFIG/` ao confirmar, com
   mensagem de sucesso/erro visível (e no sininho quando for erro).
3. Nenhuma tela pede para editar arquivo na mão; tudo pela página.
4. Canais são genéricos desde o início (nome, ativo/inativo, ritmo,
   cooldown, texto padrão), para WhatsApp e outras redes entrarem
   depois só como um canal novo + conector, sem mudar menus.
5. Manter as regras do CLAUDE.md: localhost sem login, chaves
   mascaradas, mini tutorial por conta, sininho de notificações,
   responsivo.

## Botão Sair (barra superior)

- Botão **Sair** fixo na barra do topo, à direita. Faz exatamente o
  mesmo encerramento seguro do **Ctrl+C no terminal**: para de aceitar
  tarefas novas, termina ou marca como pendente a postagem em curso,
  roda a fila de comentários por no máximo ~5 minutos com log visível
  (regra já definida), salva a fila pendente, fecha o banco com
  checkpoint do WAL e **encerra o processo por completo, fechando
  também a janela do terminal** — nada fica aberto mostrando resto de
  log. A página mostra "encerrando..." e depois pode ser fechada.
- Pedir confirmação rápida antes ("Encerrar o programa?") para não
  fechar sem querer num clique errado.
- Ctrl+C no terminal e o X da janela continuam funcionando com o
  mesmo encerramento seguro; o botão é só o caminho mais fácil, sem
  precisar ir ao terminal.
