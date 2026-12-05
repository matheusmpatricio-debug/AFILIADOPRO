---
name: search-bug-fix
description: Correção do bug na busca de produtos Shopee - acesso incorreto a estrutura de resposta API
metadata:
  type: project
---

# Resumo do Bug e Correções

## Problema Identificado
A busca por termo na rota `/products/api/search` não retornava resultados porque a estrutura da resposta da API Shopee não estava sendo acessada corretamente.

## Causa Raiz
Em `routes/products.py` linha 106, o código tentava acessar:
```python
list_offers(page=1, limit=50).get("nodes", [])
```

Mas a estrutura real da resposta é:
```python
{"data": {"productOfferV2": {"nodes": [...]}}}
```

## Correções Aplicadas

### 1. routes/products.py (linha 106)
- **Antes**: `.get("nodes", [])`
- **Depois**: `.get("data", {}).get("productOfferV2", {}).get("nodes", [])`

### 2. skills/shopee_api.py - OFFER_FIELDS (linha 75-76)
- Adicionado campo `itemId` às queries `list_offers()` para permitir construção de `external_id`

### 3. skills/shopee_api.py - OFFER_DETAIL_FIELDS (linha 188-190)
- Adicionados campos `commissionRate` e `commission` para consulta detalhada por item_id

## Arquivos Modificados
- `routes/products.py` - Correção do acesso à estrutura da resposta API
- `skills/shopee_api.py` - Adição de campos necessários às queries GraphQL

## Resultado
- Busca por termo funciona corretamente, retornando produtos filtrados
- Busca por URL de Shopee retorna todos os dados necessários incluindo comissão
- External ID é gerado corretamente como `shopId_itemId`