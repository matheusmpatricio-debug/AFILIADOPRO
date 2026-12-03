NESSE ARQUIVO ESTOU COLOCANDO AS INSTRUÇOES PARA OS PROXIMOS PASSOS QUE DEVEMOS SEGUIR PARA O PROJETO, IREI ANOTAR AQUI TUDO QUE FOR LEMBRAMDO EM TOPICOS, QUUANDO EU MANDAR VOCE ANALISAR ESSE ARQUIVO PARA SEGUIRMOS O FLUXO VOCE VAI FAZER O SEGUINTE.


PASSO 1: LER E ANALISAR TODOS OS TOPICOS, TOPICOS QUE ESTIVEREM COM (IGNORAR) ASSIM ENTRE PARETESES VOCE VAI PULAR POIS AINDA NAO ESTA PRONTO.
EXEMPLO: (IGNORAR) TOPICO: IMPLEMENTAR A OPÇAO DE TIRAR UM RELATORIO DE VENDAS DA SHOPEE DOS ULTIMOS 3 MESES.
NESSE CASO VOCE IRIA IGNORAR ESSE TOPICO.


PASSO 2: APOS ANALISAR TODOS OS TOPICOS, VOCE VAI EXECUTAR NA ORDEM, ANALISAR O QUE PRECISA SER FEITO, REVISAR DOCUMENTAÇÃO, REALIZAR AS DEVIDAS ALTERAÇOES, TESTAR, SE DER TUDO CERTO VAI FAZER UM LOG DE ALTERAÇOES, ATUALIZAR O GIT E PASSAR PARA O PROXIMO PASSO, SE NAO FUNCIONAR VAI REVER TUDO E TENTAR ATE FUNCIONAR.


PASSO 3: VOCE VAI TRABALHAR SOZINHO, PENSAR, TESTAR, REORGANIZAR, REESCREVER, SO VAI ME NOTIFICAR QUANDO MINHA INTERVENÇÃO FOR EXTREMAMENTE NECESSARIA.


PASSO 4, VOCE VAI AGIR COMO SENIOR ESPECIALISTA EM SOFTWARE, CODIGO LIMPO E SEM GAMBIARRAS.



TOPICO: ANALISAR PERFIS DA MESMA AREA DE PROMOÇOES, PROCURAR REFERENCIAS, PRODUTOS QUE PODEM PERFORMAR BEM, BUSCAR TENDENCIAS, TAGS E TODA E QUALQUER INFORMAÇÃO QUE POSSA AJUDAR NOSSO PERFIL A CRESCER, TUDO DEVE SER GUARDADO PARA USAR DE INSPIRAÇÃO.



TOPICO: PUBLICAÇÃO AUTOMATICA DE REELS, VOCE VAI PROCURAR REELS COM POTENCIAL DE CHAMAR PESSOAS PARA NOSSO INSTAGRAM, VAI SE INSPIRAR NELES, CRIAR UMA VERSAO ANIMADA OU ALGO DE NOSSA ALTORIA, CRIAR, NARRAR, EDITAR, POSTAR, TUDO COM LEGENDA BEM FEITO COMO UM PROFISSIONAL DE MARKETING. NESSA PARTE GOSTARIA QUE ANTES DE POSTAR/PROGRAMAR POSTAGEM VOCE SEMPRE ME ENVIASSE NO TELEGRAM PARA ANALISAR SE ESTA TUDO CERTO.



TOPICO: VERIFICAR SOBRE A POSSIBILIDADE DE AUTOMATIZAR AS POSTAGENS NA PAGINA DO FACEBOOK E NO THREADS, TAMBEM COM AS FUNÇOES DE RESPOSTA E COMENTARIOS QUE USAMOS NO INSTA, TUDO DENTRO DAS REGRAS DA PLATAFORMA CLARO.





TOPICO: REALIZE ALGUMAS PESQUISAS DETALHADAS, BUSCANDO OUTRAS FUNÇOES POSSIVEIS DE AUTOMAÇÃO QUE FAÇAM SENTIDO COM O QUE ESTAMOS FAZENDO, ME DE ELAS E O QUE CADA UMA FAZ PARA QUE SE FIZER SENTIDO PARA NOSSO PROJETO POSSAMOS IMPLANTAR.




---

## STATUS DA CORREÇÃO (23/11/2026)

Correção completa do núcleo (ver `handoffs/correcao_progresso.md`):

- Busca real do Shopee (paginada/deduplicada) e **link de afiliado oficial** (`offerLink`).
- Schema único + migrações idempotentes; fim do `INSERT OR REPLACE`.
- Monitor unificado (`skills/monitor.py`) com lock e anti-duplicata.
- `/testar` real, `/aprovar` `/rejeitar` funcionais.
- Suíte de testes: `python run_tests.py` (37 testes) verde.

---

## REGISTRO DE DECISÕES E CONSULTAS (18/11/2026)

| Tópico | Decisão | Estado |
|---|---|---|
| T3 (análise de métricas) | **Concluído** — módulos `reporting.py` + `scripts/generate_reports.py` prontos; rotina diária/semana/mês configurável em `config/settings.yaml` e `config.py`. | Removido do topo |
| T5 (seguir pessoas) | **Ignorado** — risco de banimento; não implementar. | Retirado |
| T11 (curtir perfis) | **Ignorado** — risco de banimento; não implementar. | Retirado |
| T13 (Mercado Livre) | **Concluído** — sem API oficial de afiliados; nenhuma forma segura de automatizar; manter manual. | Removido do topo |
| T15 (Telegram) | **Concluído** — ajustado para 12 produtos/dia (`channels.telegram.max_products_per_day`). | Removido do topo |
| **T4** (perfis/referências) | Em andamento — perfis reunidos abaixo; usado para treinar as skills e para inspiração. | Mantido |
| **T7** (Reels) | Verificado — requer edição de vídeo + publicação via API; **pendente de aprovação/implementação**. | Mantido |
| **T12** (Facebook/Threads) | Verificado — permissões e impactos documentados abaixo; **pendente de aprovação/implementação**. | Mantido |
| T8 (métricas do agente) | Concluído (já estava pronto) | Removido do topo |
| T9 (erro) | Concluído | Removido do topo |
| T10 (activação Meta) | Concluído | Removido do topo |
| T14 (descrição) | Concluído | Removido do topo |
| T16 (feed→stories) | Concluído | Removido do topo |
| T17 (marketing) | Concluído | Removido do topo |
| T18 (FUNÇÕES.MD) | Concluído | Removido do topo |
| T19 (link público) | Concluído | Removido do topo |
| T21 (agendamento) | Concluído | Removido do topo |
| T22 (banco) | Concluído | Removido do topo |

---

## T4 — Perfis de referência coletados (treinamento das skills)

Armazenados em `config/training_profiles.json` e `logs/marketing_inspiration.log`.

| Perfil | Nicho | Perfil | O que observar |
|---|---|---|---|
| `@achadoslih_` (Aline Shopee | Afiliados) | Shopee affiliate | 11,5K seguidores, 84 posts, 4k/mês como afiliada; usa comentários com links; estuda matérias para afiliados. |
| `@eu_emerson_silva_mkt` (Emerson Silva | Afiliado Shopee) | Shopee affiliate | 76 posts, 3,3K seguidores; +275K faturados; estratégias para tirar do zero. |
| `@renataalvezbe` (Renata Alves | Afiliada shopee) | Shopee affiliate | 52,4K seguidores, 601 posts; **quase tudo em Reels (23/24)**: mediana de interações 121 e reproduções médias de 4.166; alcance efetivo 4,2% dos seguidores; publica a cada ~1,2 dias. |
| `@brendagomesmkt` (BrendaGomes | Afiliada Shopee) | Shopee affiliate | 50K seguidores, 1.2K posts; mentora de mulheres, 4.000+ alunas; usa comentários "eu quero/direto"; forte CTA de comunidade. |
| `@guilhermebragah` (Guilherme Bragah) | Shopee + Mercado Livre | TOP Afiliado do FC; 55 posts, 8,4K seguidores; usa links de afiliado e vende estratégias. |

**Principais lições para o perfil:**
- **Reels são o motor de distribuição** — perfis com bom alcance usam Reels quase que exclusivamente (ex.: Renata: 23 de 24 publicações eram Reels).
- Comentários com "eu quero"/"QUERO" → link no direct (mesma estratégia que o nosso).
- Aumento de frequência (~1 post/dia) sustenta o crescimento.
- Evitar texto grande nas legends; usar "COMENTE X que eu envio o link".

---

## T7 — Publicação automática de Reels: o que precisa

- **Conta:** Instagram Business (não Creator) para publicar via API; exigido `instagram_business_basic`.
- **API:** flow de container (Graph API):
  1. `POST /{ig-id}/media` com `media_type=REELS` + `video_url` (ou `upload_type=resumable`);
  2. poll `GET /{container}?fields=status_code` até `FINISHED`;
  3. `POST /{ig-id}/media_publish` com `creation_id`.
- **Especificações do vídeo:** MP4/MOV, H.264/HEVC, 23–60fps, ≤1920px, 9:16 recomendado, 25Mbps max, **3s–15min**, ≤300MB, audio AAC 48kHz.
- **Limites:** 30 publicações de Reels/24h (movendo) e 400 containers/24h.
- **O que falta abaixo do código:**
  - Equipamento/soft de edição de vídeo (ex.: FFmpeg, capa de thumbnail);
  - Hospedagem de vídeo com URL **pública** (Stream, Vimeo, S3, etc.);
  - Criação de templates de legendas (já temos no `config/prompts`)
  e produção automática de legendas em Portuguese/BR.
- **Status:** verificado; **pendente de aprovação para implementar**. 

---

## T12 — Facebook e Threads: permissões e impacto

### Facebook (Page)
- **Para publicar (feed):** `pages_manage_posts`.
- **Para comentários/mensagens:** `pages_read_engagement` (leitura) e `pages_messaging` (envio); `pages_show_list` para listar páginas.
- **Impacto:** publicação automática é aceita, porém exige App Review e Page access token com permissões aprovadas; respeitar regras de spam e aviso claro de automação; lines de limite do Graph API (aprox. 200 chamadas/h do usuário).

### Threads
- **Para postar:** `threads_content_publish`.
- **Para responder comentários/reply chains:** `threads_content_reply`.
- **Leitura:** `threads_read_engagement`, `threads_read_user_content`.
- **Impacto:** publicação por app pode requerer App Review ou acesso avançado; responda apenas aos comentários do próprio app/usuário; restringir envio de mensagens não solicitadas.

**Decisão:** não implementar até que o usuário decida se irá liberar (App Review) ou não. Falar com Meta/revir o app para "avançado" se necessário.

---

## T3 — Relatórios básicos (já entregues)

Módulos: `skills/reporting.py` (funções `generate_daily_report`, `generate_weekly_report`, `generate_monthly_report`, `product_performance`, `top_products_by_feedback`) e `scripts/generate_reports.py` (CLI `--period daily/weekly/monthly --channel telegram`).

Configuração temporal (pt-BR):
- Diário: 7h, 15h, 23h
- Semanal: 08h do primeiro dia útil
- Mensal: 08h do primeiro dia do mês

Para testar:
```bash
python scripts/generate_reports.py --period daily
python scripts/generate_reports.py --period weekly
python scripts/generate_reports.py --period monthly
```

---

## STATUS FINAL DAS DECISÕES (18/11/2026)

| Tópico | Status |
|---|---|
| T3 - Relatórios | CONCLUÍDO — reporting.py, generate_reports.py, config/settings.yaml + config.py |
| T4 - Perfis | EM ANDAMENTO — config/training_profiles.json (5 perfis, recomendações) |
| T5 - Seguir | IGNORADO — risco de banimento |
| T7 - Reels | VERIFICADO — docs/reels_publishing_guide.md (pendente aprovação) |
| T11 - Curtir perfis | IGNORADO — risco de banimento |
| T12 - Facebook/Threads | VERIFICADO — docs/facebook_threads_permissions.md (pendente aprovação) |
| T13 - Mercado Livre | CONCLUÍDO — sem API oficial de afiliados, manter manual |
| T15 - Telegram | CONCLUÍDO — 12 produtos/dia |

---
