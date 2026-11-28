# 015 — Catálogo científico problem-first

Issue: #11. Depende da 010 e da 011 (na `master`) e da 012 e da 014 (PR #16, ainda aberto). ADR: [0002](../../adr/0002-catalogo-cientifico-problem-first.md).

## O quê
Evoluir o catálogo de "coleção de programas por linguagem" para um **catálogo científico problem-first**: o centro é o **problema** medido, com entrada, validação e métodos definidos; as linguagens são um registro transversal. Esta spec é só documentação e planejamento. Nenhum código, diretório de dados ou migração é criado aqui.

O nome arquitetural futuro pode ser `catalog-science`. O repositório **não** é renomeado e nenhum repositório novo é criado.

## Contexto

### Estado real (verificado no código, `master` a866fab)
| Item | Evidência |
|---|---|
| 452 linguagens, cada uma com `language.json` e `hello-world/meta.json` | `git ls-tree`: 452 + 452 arquivos, 1360 arquivos em `languages/` |
| `language.json`: `name` (452), `tiobe` (100), `section` (353), `year` (52), `notes` (34), `tags` (8, todas `brazilian`), `brazilian_notes` (2) | contagem sobre os 452 arquivos |
| `meta.json`: `files` (452) e `test` (377); grupos `docker` 191, `apt` 120, `base` 51, `macos` 5, `windows` 4, `extra` 6, sem teste 75 | idem |
| Só existe o algoritmo `hello-world`; a spec 010 define 9 algoritmos, mas nada deles está implementado na `master` | `languages/*/` |
| `scripts/hello.py`: `check`, `readme`, `test` (`--lang`, `--group`, `--shard`, `--changed-since`), `apt-packages`; o id de implementação é `<lang>/<algoritmo>` e o README só usa as entradas `hello-world` | `scripts/hello.py` |
| `scripts/esolang.py` é um interpretador próprio usado por 7 linguagens esotéricas | issue #21 |
| CI: `hello-world.yml` com jobs `check`, `base`, `apt`, `extra`, `docker` (4 shards), `macos`, `windows`; seletivo em PR por linguagem | workflow |
| PR #16 (aberto) acrescenta `algorithms/<id>.json` (id, `check`, `expected` por tamanho), o verificador por SHA-256 do stdout, 9 implementações (n-body, fannkuch-redux, spectral-norm em C, JavaScript e Python) e os testes de `hello.py` | PR #16 |

A documentação (specs 010 e 011) descreve a intenção; esta tabela vem do código. Divergências conhecidas estão nas issues #18, #24, #25, #26 e #27.

### Contratos externos que limitam o desenho
| Contrato | Dono | O que dita | Fonte |
|---|---|---|---|
| Catálogo: glob `languages/*/*`, id `<lang>.<algoritmo>`, `catalog.json`, índice, runner canônico, `BENCH_*` | tools-benchmark (spec 010, rascunho, tools-benchmark#41) | `name` do manifesto é enumeração fechada (`ssg`, `algorithms`, `web-frameworks`); tipo de teste `algorithm` tem só `algorithm`, `n` e `dataset`; checksum esperado vem de "definição de algoritmo" sem nome de chave fixado | `schema/catalog.schema.json`, R-12 |
| Suítes por catálogo | tools-benchmark R-18 | células de `algorithm` são `{algorithm, n}`; não há seleção por problema ou método | spec 010 R-18 |
| Entradas: id `<dataset>/<nome>`, amostras determinísticas, referência `{input, repo, release, size, sha256}` | tools-dataset (spec 001, issue #1 aberta) | o formato da referência é do tools-dataset; onde o catálogo a guarda é decisão do catálogo/contrato | spec 001 R7.1 |
| Saída de medição: JSON versionado (`schemaVersion` 1.48), `labels` livres (`additionalProperties: string`) | perfratio (issue #240 aberta; v1.0.0 publicada) | rótulos `problem`, `method` cabem sem mudança no perfratio | `docs/schema/perfratio-export.schema.json`, `docs/CROSS_LANGUAGE.md` |
| Resultados publicados | tools-benchmark / website-results#5 | uma família por vez hoje | `.product` CONTRACTS.md |

### Lacunas e incompatibilidades (com evidência)
1. **Hierarquia ausente.** Não há onde registrar família, problema e método; `algorithms/<id>.json` (PR #16) funde problema, método e validação.
2. **Validação só por SHA-256 de stdout.** Adequada a saídas inteiras e de texto; para ponto flutuante depende do formato `%.9f` do Benchmarks Game. O contrato do tools-benchmark também exige checksum (R-12). Tolerância numérica ou invariantes **não existem** em nenhum contrato.
3. **Manifesto fechado.** `catalog.json` `name` não aceita `science`.
4. **Ids diferentes.** O catálogo usa `<lang>/<algoritmo>`; o contrato usa `<lang>.<algoritmo>` (issue #18).
5. **Entradas por dataset.** Os algoritmos de nomes dependem do tools-dataset#1 e do dataset-names#24, abertas.
6. **Metadados frágeis.** `language.json` e `meta.json` são lidos sem proteção (issues #25 e #26), e caminhos de `files` não são confinados (#27). Um modelo com mais metadados herda esse risco até corrigi-los.
7. **Seleção de CI.** `changed_scope` só conhece `languages/` e `algorithms/`, e lê caminhos sem tratar aspas do git (#28).

## Arquitetura proposta

### Modelo
```
Família ──< Problema ──< Método ──< Implementação >── Linguagem
                                         (registro transversal)
```
| Entidade | Identificador | Onde mora (alvo) | Conteúdo |
|---|---|---|---|
| Família | `<familia>` (kebab-case) | `problems/<familia>/family.json` | nome, descrição |
| Problema | `<familia>/<problema>` | `problems/<familia>/<problema>/problem.json` | pergunta, entradas, tamanhos (`check` e medição), **validação**, referência |
| Método | `<familia>/<problema>/<metodo>` | `problems/<familia>/<problema>/<metodo>.json` | descrição, paradigma, restrições (por exemplo "sem sort da biblioteca") |
| Implementação | `<lang>/<chave>` | `languages/<lang>/<chave>/` (inalterado) | programa, `meta.json` com `problem` e `method` |
| Linguagem | `<lang>` | `languages/<lang>/language.json` (inalterado) | metadados, incluindo os históricos |

`<chave>` é o nome da pasta atual (o "algoritmo" da spec 011). Ela **nunca muda** por causa do modelo: o id `<lang>/<chave>` continua o id canônico de implementação, e o par (problema, método) é derivado de `meta.json`. Para o Hello World, o problema é `baseline/hello-world` (família `baseline`, custo de inicialização, sem entrada).

### Validação científica por problema
`problem.json` declara um bloco `validation` com:
- `kind`: `exact-output`, `numeric-tolerance` ou `invariant`;
- a **fonte da referência** (arquivo publicado, implementação de referência ou concordância entre linguagens, como no `source` da spec 012);
- o **tamanho `check`** (CI, sem medição) e os tamanhos de medição;
- os **riscos conhecidos** (formato de ponto flutuante, ordenação, locale, fim de linha).

`exact-output` é a regra atual (SHA-256 do stdout, spec 012). `numeric-tolerance` e `invariant` só podem ser **usados** depois que o contrato de catálogo os aceitar (R-12 hoje só prevê checksum); até lá o `check` rejeita qualquer `kind` diferente de `exact-output`. Nenhum limite de tolerância é fixado nesta spec: ele é um dado de cada problema, com justificativa, definido quando o primeiro problema o pedir.

### Entradas e datasets
Datasets grandes ficam nos repositórios `dataset-*`. `problem.json` guarda apenas a **referência de entrada** no formato do tools-dataset (spec 001 R7.1), sem copiar dados. O repositório só contém saídas esperadas pequenas (checksums e, no tamanho `check`, o texto).

### Suítes
Suítes (donas: tools-benchmark) selecionam por `problem`, `method` ou `implementation` e por `n`; o catálogo publica no índice os campos `problem` e `method` de cada implementação, e nenhum código é copiado.

### Compatibilidade preservada
- Ids `<lang>/<chave>`, 452 linguagens, `language.json` (incluindo `tiobe`, `section`, `year`, `notes`, `tags`, `brazilian_notes`) e os `meta.json` existentes continuam válidos e sem mudança de conteúdo.
- Comandos `hello.py check`, `readme`, `test --lang/--group/--shard/--algorithm/--changed-since` e `apt-packages` mantêm o significado.
- O README continua gerado; nunca editado à mão.

## Alternativas
| Opção | Prós | Contras | Veredito |
|---|---|---|---|
| A. Registro lógico `problems/` + campos em `meta.json`, pastas inalteradas | zero movimentação, ids estáveis, migração reversível, CI seletivo mantido | dois lugares para manter coerentes (resolvido por `check`) | **adotada** |
| B. Mover implementações para `problems/<f>/<p>/<m>/<lang>/` | hierarquia física | quebra ids, links, `--changed-since` por linguagem e o histórico de 1356+ arquivos | rejeitada |
| C. Repositório novo `catalog-science` | corte limpo | duplica linguagens, cria segundo catálogo sem contrato | rejeitada por ora |
| D. Só adicionar `problem` ao `algorithms/<id>.json` da spec 012 | simples | continua sem método, família e validação por problema | rejeitada |

## Requisitos
- **R1** Identificadores: família, problema e método em kebab-case; `<familia>/<problema>` e `<familia>/<problema>/<metodo>` únicos; a chave de implementação continua `<lang>/<chave>`.
- **R2** Toda implementação (exceto o baseline) declara em `meta.json` `problem` e `method` existentes; `check` falha se não existirem ou se o método não pertencer ao problema.
- **R3** Toda linguagem presente hoje continua presente: `check` compara o número de `language.json` com o da `master` e falha ao diminuir sem decisão registrada.
- **R4** `problem.json` define `validation` (`kind`, fonte da referência, `check`, tamanhos de medição, riscos) e o expected por tamanho; o conteúdo atual de `algorithms/<id>.json` é aproveitado, não reescrito.
- **R5** Nada de dados de dataset no repositório; referências de entrada seguem o formato do tools-dataset.
- **R6** Os campos novos nunca são requisitos de quem só contribui um Hello World em uma linguagem nova.
- **R7** `check`, `readme` e `test` aceitam o layout antigo e o novo durante toda a migração, e nunca imprimem traceback com metadados malformados (issues #25 e #26).
- **R8** O README gerado separa: linguagens suportadas, problemas/métodos implementados e verificados, e o que está medido (hoje, nada). Não afirma medição enquanto tools-benchmark#29/#30 estiverem pendentes.
- **R9** Movimentações de arquivo usam `git mv`, em commits que só movem, para preservar `git log --follow`.
- **R10** Os schemas só são fixados depois da matriz de compatibilidade (etapa 1) estar aprovada pelo dono de cada contrato.

## Migração
Detalhada em `plan.md`; resumo das etapas independentes: (0) esta proposta; (1) matriz de compatibilidade e issues nos repositórios donos; (2) registro `problems/` com os problemas já implementados, sem mover nada; (3) campos `problem`/`method` e mapa legado; (4) mover as definições de `algorithms/` para `problems/`; (5) comandos e CI seletivo por problema e método; (6) README por família e problema; (7) problemas com entradas de dataset; (8) decisão sobre renomear para `catalog-science`.

## Impactos em outros repositórios
| Repo | O que precisa | Issue |
|---|---|---|
| tools-benchmark | manifesto aceitar o catálogo (`name`) e o índice carregar `problem`/`method`; suítes selecionarem por problema, método ou implementação | abertas no repositório dono (links no PR) |
| tools-dataset | nenhuma mudança: a referência de entrada já é definida lá; este catálogo só a guarda | — |
| perfratio | nenhuma: `labels` aceita `problem` e `method` como strings | — |
| website-results | agrupar por família (já é objetivo de website-results#5) | referência, sem issue nova |
| .product | atualizar linhas de CONTRACTS.md/ROADMAP.md se o nome mudar (etapa 8) | só na etapa 8 |

## Riscos
| Risco | Mitigação |
|---|---|
| Ordem de merge com o PR #16 (mesmo `ROADMAP.md`, mesma lógica de `algorithms/`) | etapas 2 em diante esperam o merge do PR #16; a etapa 0 só toca documentação |
| Modelo sofisticado para 3 problemas | a etapa 2 cria só o que existe; famílias novas entram com o primeiro problema |
| Contrato exige SHA-256, ciência pede tolerância | `kind` restrito a `exact-output` até o contrato aceitar outro (R-12) |
| Metadados malformados quebrarem o `check` | etapas dependem das issues #25, #26 e #27 |
| Perda de histórico ou links | R9; ids e pastas inalterados até a etapa 4 |
| Custo de CI ao validar o grafo | o `check` é estático e roda no job `check` (segundos) |
| Nome `catalog-science` antecipar decisão | etapa 8 separada, com aprovação explícita |

## Critérios de aceite (desta etapa documental)
- Spec, plano, tarefas, ADR 0002 e ROADMAP atualizados, com links válidos.
- O ADR referencia a spec 011 e o ADR 0001.
- Diagnóstico com evidência do código real e dos contratos.
- Issues abertas por fase e nos repositórios donos, sem duplicatas.
- Nenhuma mudança em código, workflows, `languages/` ou `algorithms/`.

## Fora de escopo
- Implementar qualquer etapa da migração.
- Renomear o repositório, criar repositórios ou alterar configurações da organização.
- Definir o número de tolerância de qualquer problema.
- Medição (tools-benchmark#29/#30, perfratio#240).
