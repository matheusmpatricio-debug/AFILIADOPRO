---
name: search-page-filters
description: Página de busca com filtros de preço e avaliação para produtos Shopee
metadata:
  type: project
---

# Página de Busca com Filtros

## Nova Página Criada
- **Template**: `templates/products/search.html`
- **Rota**: `/products/search`
- **Link no menu**: Adicionado em `base.html`

## Funcionalidades

### Busca
- Busca por termo ou URL do produto
- Integração com API Shopee via `/products/api/search`

### Filtros
- **Preço**: Faixa mínima/máxima
- **Avaliação**: Estrelas (1-5)
- **Marketplace**: Shopee, Mercado Livre, Amazon

### Seleção Múltipla
- Checkboxes para selecionar múltiplos produtos
- Botão "Preencher Formulário" - preenche com o primeiro produto selecionado
- Botão "Adicionar Produtos" - redireciona para página de cadastro

### Experiência do Usuário
- Estrelas de avaliação visuais
- Badge de desconto quando aplicável
- Comissão mostrada quando disponível
- Cards com imagem do produto
- Scroll suave para o formulário

## Campos Preenchidos Automaticamente
- Título
- Preço (formatado com 2 casas decimais)
- URL afiliado
- URL do produto
- Imagem
- Categoria
- Avaliação
- Desconto (%)
- Nome do vendedor
- Taxa de comissão
- ID externo
- Marketplace (Shopee)
- Contagem de avaliações
- Contagem de vendas

[[search-url-fix]]