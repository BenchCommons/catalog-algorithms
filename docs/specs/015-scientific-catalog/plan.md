# Plano — 015

Cada etapa é independente, verificável e tem um PR próprio. Depois da etapa 0, nenhuma etapa move arquivos antes da 4. O `check` e o README gerado devem passar em cada etapa.

## Ordem e dependências
| Etapa | Entrega | Depende de | Verificação |
|---|---|---|---|
| 0 | Esta proposta: spec 015, ADR 0002, ROADMAP | — | links e estrutura (sem código) |
| 1 | Matriz de compatibilidade com tools-benchmark (spec 010, tools-benchmark#41), tools-dataset (spec 001) e perfratio (`CROSS_LANGUAGE.md`, schema de exportação); pedidos aos donos | 0; tools-benchmark#29 em revisão | documento aprovado pelos donos; issues dos pedidos abertas |
| 2 | `problems/` com `family.json`, `problem.json`, `<metodo>.json` só dos problemas **já implementados** (n-body, fannkuch-redux, spectral-norm) e o baseline; schemas; regras no `check` | 1; PR #16 mergeado; issues #25, #26, #27 | `check` valida o grafo; testes novos em `tests/`; README idêntico |
| 3 | Campos `problem` e `method` em cada `meta.json` dos 9 programas e mapa legado; `check` exige consistência (R2) | 2 | `check` falha ao remover um campo ou apontar para método inexistente |
| 4 | `git mv algorithms/<id>.json problems/<familia>/<problema>/problem.json` (e o reader aceita os dois caminhos durante a transição) | 3 | `git log --follow` nos arquivos movidos; `test` igual antes e depois |
| 5 | `hello.py test --problem X --method Y`; `changed_scope` entende `problems/`; correção da leitura de caminhos (#28) | 3 | testes de `changed_scope` e E2E seletivo |
| 6 | README gerado por família, problema e método, mantendo as tabelas de linguagens | 3 | README determinístico; `check` em dia |
| 7 | Problemas com entrada de dataset, usando a referência do tools-dataset | tools-dataset#1, dataset-names#24 | referência fixada por versão e sha256 |
| 8 | Decisão sobre `catalog-science` (ADR próprio, aprovação do mantenedor) | 1 a 6 | ADR aceito; nenhuma ação de renomear sem aprovação |

## Inventário a preservar (etapas 2 a 6)
- 452 `language.json`, 452 `hello-world/meta.json` e 1360 arquivos em `languages/` (contagem da `master` a866fab, mais o que o PR #16 acrescentar).
- Todos os campos de `language.json`: `name`, `tiobe`, `section`, `year`, `notes`, `tags`, `brazilian_notes`.
- Os ids `<lang>/<chave>` e as pastas; as tabelas do README por TIOBE e seção.
- Os comandos listados na spec 015 (Compatibilidade preservada).

## Estratégia de migração
- **Primeiro lógica, depois física.** Etapas 2, 3, 5 e 6 só acrescentam arquivos e campos. Só a etapa 4 move, e move só definições, não programas.
- **Histórico.** `git mv` em commits só de movimentação, sem editar o conteúdo no mesmo commit.
- **Leitor duplo.** Durante a etapa 4, `load_algorithms` lê `problems/` e `algorithms/`; o `check` falha se o mesmo id existir nos dois.
- **CI seletivo.** Uma mudança em `problems/<f>/<p>/` seleciona as implementações do problema, como hoje `algorithms/<id>.json` seleciona as do algoritmo.
- **README.** A geração continua em `scripts/hello.py readme`; cada etapa regenera e o `check` compara.
- **Reversão.** Cada etapa pode ser revertida sem tocar `languages/`.

## Decisões
- Família e método entram quando o primeiro problema real os pede; não há diretórios vazios nem catálogo global antecipado.
- `kind` de validação fica restrito a `exact-output` até o contrato aceitar outro.
- A chave de implementação é a pasta atual; o par (problema, método) é derivado dos metadados.
