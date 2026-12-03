# BRIEFING — Atlas: ML-desativa + diagnóstico post + descontos + legenda

**Projeto:** AfiliadoPro (`/d/HERMES/PROJETOS/afiliadopro`)
**Perfil do Executor:** `atlas-dev-senior`
**Objetivo:** Desativar a integração Mercado Livre (ML) e resolver os pontos correntes do fluxo de publicação: diagnóstico do post que só teve desenho, confirmação do desconto, padronização da legenda.

## 1) Desativar a integração Mercado Livre (ML)
Mercado Livre não tem API pública de publicação; a integração ML deve ser desativada.
Arquivos e o que mudar:
- `config.py` — remover `"mercado_livre"` das chaves exigidas em `check_required_keys()` (não deve mais pedir ML_APP_ID/Secret/Token/Tag).
- `skills/product_research.py` — remover `_ml_search` e o tratamento de `marketplace == "ML"` (nenhuma busca/retorno de produtos ML).
- `skills/affiliate_links.py` — remover o ramo `if marketplace == "ML"`.
- `scripts/demo.py` — remover a chamada `product_research.search(marketplace="ML", ...)`.
- `database/afiliadopro.db` — produtos ML (ids 1 e 5, marketplace ML) passam a `status='arquivado'` e `updated_at=now()` (UPDATE; NÃO DELETE).
- `README.md`, `FUNÇOES.MD`, `MODO_DE_USO.md`, `PROXIMOS_PASSOS.MD`, `docs/campanha_20261125.md` — retirar menções a publicação/ML.
- `config/.env.example` — sem chaves `ML_APP_ID`/Secret/Token/Tag.

## 2) Diagnóstico do post que só teve desenho (sem foto do produto)
- Representantes publicados em 2026-11-25 23:37: produtos ids **1** (Fone TWS) e **5** (Moto G86), mercado `ML`, status `aprovado`.
- Verificar no banco `database/afiliadopro.db` se esses produtos possuem `image_path`/`image_url` reais.
- Explicar por que o artwork gerou apenas um desenho/ilustração:
  - ML é preenchido por MOCK (core/constants.py `MOCK_PRODUCTS`), sem imagem real.
  - `art_creator.ensure_image()` exige `image_path` ou `image_url` reais; sem elas não se gera a foto.
- Indicar a causa raiz e o quanto o código gera arte para produto sem imagem.

## 3) Confirmação do desconto
- Para cada produto publicado (ids 1 e 5): calcular `desconto = (original_price − price) / original_price × 100`.
- Comparar com o `discount_pct` salvo no banco e confirmar se está correto.
- Reportar: produto, preço, preço original, desconto real, valor do banco, está correto?

## 4) Padronização da legenda (próxima publicação)
Trocar o formato de legenda:
- ANTES: `💸 R$ 2.096,00 (de R$ 2.999,00)`
- DEPOIS: `de: R$2.999,00 PARA: R$2.096,00`
- Ocorrer nos arquivos que geram a legenda/copy do produto (ex.: `skills/copywriter.py` e o fluxo que monta o post).

## Restrições
- No banco NUNCA `DELETE`. Somente `UPDATE ... SET status='arquivado', updated_at=now()`.
- NUNCA `INSERT OR REPLACE` em nenhum arquivo.
- Não alterar a integração Shopee, Telegram, Instagram nem o dispatcher.
- Não publicar nada no Instagram/Telegram como resultado deste trabalho.
- Manter os testes verdes.

## Critério de pronto
- `config.py`'s `check_required_keys()` não mais reporta `mercado_livre`/ML.
- `product_research.py` sem `_ml_search`/busca marketplace ML; `affiliate_links.py` senza ML; `scripts/demo.py` sem ML.
- Produtos ML (ids 1,5) ficam `status='arquivado'` e `updated_at` atualizado no db.
- Doc (`README.md`, `FUNÇOES.MD`, `MODO_DE_USO.md`, `PROXIMOS_PASSOS.MD`, `docs/campanha_20261125.md`) atualizada; `config/.env.example` sem chaves ML.
- Testes: `python run_tests.py` e `python scripts/check_setup.py` green.
- Diagnosticado: causa do desenho do post (produto sem imagem real) e explicado.
- Desconto confirmado (produto, preço original, preço, desconto real, DB, correto?).
- Legenda padronizada para `de: R$2.999,00 PARA: R$2.096,00`.

## Retorno esperado
- Tabela de arquivos alterados + diff/resumo de cada mudança.
- Comando de teste rodado e resultado (green).
- Evidências:
  - SQL de atualização do banco (ids, status=arquivado, updated_at).
  - Código atual do `check_required_keys` (sem ML).
  - Comando de validação de desconto e resultado.
  - Trecho do código da legenda no novo formato.
- Causa raiz do desenho do post (explicita).
- Riscos e pendências.
