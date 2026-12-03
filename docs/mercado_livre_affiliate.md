# Mercado Livre — automação e API

> Documento de verificação para **T13 (automatizar Mercado Livre)**.
> Conclusão: **sem forma segura de automatizar** com a atual configuração.

## 1. O que o Mercado Livre oferece

- **API de itens/vendedores** (`mercadolivre.com.br`): disponível, mas voltada
  para **vendedores/automação de loja**, não para afiliados. Não inclui
  marketing de afiliados (link de afiliado, comissão, controle de oferta).
- **Programa de afiliados**: não fornece API pública oficial para
  "gerar link de afiliado" nem para consultar produtos para afiliados.
- Scrape/extração de dados de anúncios: **não recomendado** — viola os
  termos de uso, pode gerar bloqueio de IP e riscos legais.

## 2. Por que não é seguro automatizar

- Sem API oficial: qualquer automação envolve scraping ou endpoints não
  oficiais, o que pode:
  - Acionar bloqueios de IP/endereço;
  - Gerar banimento temporário/permanente de anúncios ou conta;
  - Afetar outras pessoas que usam o mesmo IP/Cloud.
- Sem controle de comissão e link de afiliado via API: qualquer postagem
  deveria ter link de afiliado próprio; sem isso, não há comissão.
- Limites rígidos de taxa e termos de uso, difíceis de prever.

## 3. Alternativas (seguras) no curto prazo

| Opção | Como funciona | Impacto |
|---|---|---|
| **Manual** | Verificar produtos no Mercado Livre e usar link de afiliado gerado manualmente | Seguro; baixa velocidade |
| **Situações** | Usar "Sale" / "Oferta" dentro da própria loja (se tiver loja) | Dentro da plataforma |
| **API de loja (vendedor)** | Se tiver loja cadastrada, usar a API de produtos/vendedores para gerenciar itens próprios | Pode automatizar produtos próprios, mas não afiliados |

## 4. Recomendação

- **Manter o Mercado Livre como manual** até que haja API oficial de
  afiliados ou um plano de parceiro que permita integração via API.
- Registrar isso como "não automatizado" no arquivo de estado e na agenda
  de verificação mensal.

## 5. Observação

- Se o usuário tiver uma loja/Mercado Livre ligada, pode avaliar a API de
  vendedor para automatizar apenas produtos próprios (sem afiliado).
- Nunca usar scraping e/ou contornar restrições da plataforma.
