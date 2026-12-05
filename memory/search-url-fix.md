---
name: search-url-fix
description: Correção da busca por URL na Shopee - erro "Assignment to constant variable"
metadata:
  type: project
---

# Resumo da Correção

## Problema
A busca por URL na Shopee gerava o erro "Assignment to constant variable" ao clicar no botão "Buscar".

## Causa Raiz
Em `templates/products/form.html`, havia uma reatribuição inválida de uma variável declarada com `const`:

```javascript
const products = data.products || [];  // ❌ const
if (product) {
    products = [product];  // ❌ Reatribuição de const!
}
```

## Correções Aplicadas

### 1. form.html - Solução principal
Substitui por declaração const única com operador ternário:

```javascript
const products = data.product
    ? [data.product]
    : (data.products || []);  // ✅ const, sem reatribuição
```

### 2. form.html - Melhorias de segurança
- Substituí `onclick` inline por `addEventListener` 
- Substituí `JSON.stringify` no atributo HTML por `data-*` attributes individuais
- Isso evita quebra de HTML com caracteres especiais (Unicode, aspas, etc.)

### 3. add.html - Simplificação
- Removi lógica redundante de manipulação do array
- Corrigi preço usando `parseFloat` em vez de `Math.abs()`

### 4. UX
- Adicionei scroll smooth para focar no campo de título
- Melhorei o destaque visual do resultado selecionado
- Adicionei console.log de erros para debugging

## Arquivos Modificados
- `templates/products/form.html`
- `templates/products/add.html`

[[search-bug-fix]]