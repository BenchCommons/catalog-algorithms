# 0002 — Catálogo científico problem-first sobre o layout language-first

## Status
Proposto (2026-11-28). Estende o [ADR 0001](0001-uma-pasta-por-linguagem.md) e a [spec 011](../specs/011-lang-layout/spec.md); não os substitui. Detalhes na [spec 015](../specs/015-scientific-catalog/spec.md).

## Contexto
A spec 011 fez da **linguagem** a unidade de organização: `languages/<lang>/<algoritmo>/`, id de implementação `<lang>/<algoritmo>`. Isso serve ao Hello World (452 linguagens) e à contribuição por linguagem. A pergunta científica do catálogo, porém, é outra: "como as linguagens se comparam **no mesmo problema**, com a mesma entrada e a mesma validação?". Hoje o código não tem onde dizer que `n-body` e `fannkuch-redux` são problemas de famílias diferentes, que um problema pode ter vários métodos (por exemplo ordenar por intercalação ou por outro método), nem que a validação de um problema numérico pode pedir tolerância e a de um de texto pede saída exata. A definição por algoritmo (`algorithms/<id>.json`, spec 012 no PR #16) mistura problema, método e validação em um arquivo só.

O contrato de catálogo (tools-benchmark, spec 010) é language-agnostic quanto à hierarquia: globs, ids `<lang>.<algoritmo>` e tipo de teste `algorithm` com `n`. Qualquer modelo novo tem de caber nele.

## Decisão
1. Adotar o modelo **Família → Problema → Método → Implementação**, com **linguagens como registro transversal**.
   - Família agrupa problemas (por exemplo `simulation`, `linear-algebra`).
   - Problema define a pergunta, as entradas, os tamanhos e a **validação científica**.
   - Método é uma forma de resolver o problema.
   - Implementação é um programa numa linguagem para um método.
   - `languages/<lang>/language.json` continua sendo o registro de linguagens.
2. **Primeiro etapa lógica, depois física.** O modelo entra como registro (`problems/`) e campos novos em `meta.json`, sem mover nenhuma implementação. O id `<lang>/<algoritmo>` e os 452 diretórios de linguagem permanecem válidos.
3. **Dados ficam nos repositórios `dataset-*`.** Um problema só referencia entradas pelo objeto de referência do contrato de entradas do tools-dataset.
4. **Schemas só depois da verificação de compatibilidade** com os contratos do tools-benchmark, do tools-dataset e do perfratio (spec 015, etapa 1).
5. **Não renomear o repositório nem criar `catalog-science` agora.** Renomear exige aprovação do mantenedor e um ADR próprio (etapa final da spec 015).

## Consequências
- Quem contribui com uma linguagem continua tocando só `languages/<lang>/`.
- A validação passa a ser decidida por problema, e não por convenção do script.
- Suítes de medição podem selecionar problema, método ou implementação sem copiar código.
- Há mais um nível de metadados para manter e validar; a migração tem custo de CI e de revisão.
- O contrato de catálogo precisará aceitar os campos novos (issues no tools-benchmark).
- Enquanto o contrato aceitar só validação por SHA-256, só `exact-output` pode ser usada.

## Alternativas consideradas
- **Mover tudo para `problems/<familia>/<problema>/<metodo>/<lang>/`.** Quebra ids, links e o CI seletivo por linguagem, e apaga a vantagem da spec 011. Rejeitada.
- **Repositório novo `catalog-science`.** Duplica 452 linguagens e histórico, e cria um segundo catálogo antes de existir contrato. Rejeitada por ora.
- **Ficar como está.** Mantém o modelo plano; a validação científica continua implícita. Rejeitada.
