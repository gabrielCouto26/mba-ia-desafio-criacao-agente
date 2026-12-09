---
scope_type: phase
related_phases: [4]
status: decided
date: 2026-12-09
scope_description: "Fase 04: unidade de recorte do regulamento (capítulo ou artigo), como a tool de busca escolhe o trecho sem trazer capítulos de outros assuntos, e como o especialista de regulamento entra na topologia herdada da Fase 02."
---

# Technical Decisions — Regulamento consultado sob demanda

_Subprojects in scope:_

- `./` — API FastAPI + ADK. Recebe o índice e a busca do regulamento (`src/aurora/agentes/tools.py` ou módulo próprio) e o terceiro especialista em `src/aurora/agentes/agent.py`. Repo-wide: nenhuma decisão em aberto (sem dependência nova; `dados/regulamento.md` só é lido).

**Herdado, não reaberto:** topologia `sessoes-agentes/TD-01` (Option B: sub_agents em `mode='single_turn'`), modelo único `gemini-3.5-flash-lite` (`sessoes-agentes/TD-09`), tratamento de falha do modelo (`sessoes-agentes/TD-10`). O especialista de regulamento segue esse mesmo padrão: não há decisão de topologia nesta fase.

**Fatos do arquivo (44 KB, 14 capítulos `## Capítulo …`, artigos `**Art. N.**` numerados de forma contínua):**
- O passo 12 é respondido pelo Art. 22, II (Capítulo IV: Piscina): "Aos domingos e feriados, a piscina funciona das 9h às 20h".
- "domingo" aparece só no Capítulo IV (Arts. 22 e 27). Já termos genéricos de uma pergunta sobre horário ("horário", "funciona", "22h", "8h") aparecem também nos Capítulos III (silêncio), V (academia), VI e X (obras). Por isso, uma busca por palavra que devolva vários resultados traria trechos de outros assuntos para os eventos.
- O capítulo inteiro da piscina tem cerca de 4 KB. Isso é aceitável num evento e é "do mesmo assunto" por definição.

---

## TD-01: Unidade de recorte devolvida pela tool

**Scope:** Backend

**Capability:** Tool de busca sobre `dados/regulamento.md` que devolve apenas o trecho relevante (capítulo ou artigo), nunca o documento inteiro nem trechos de capítulos de outros assuntos.

**Context:** O que a tool devolve vai integralmente para os eventos (G4). A unidade define o tamanho do evento, o risco de faltar contexto (ex.: o parágrafo único do Art. 22) e o quanto é fácil provar que nada de outro capítulo vazou. Os títulos de capítulo já separam os assuntos. Os artigos dependem do capítulo em que estão.

**Options:**

### Option A: Capítulo inteiro
- O arquivo é fatiado pelos cabeçalhos `## Capítulo`, e a tool devolve o título e o texto de um capítulo.
- **Pros:** a fronteira de assunto do próprio regulamento é a fronteira do recorte, então "não contém outros capítulos" vale por construção. O parsing é trivial e a resposta tem todo o contexto (exceções, parágrafo único, Art. 27 sobre domingos).
- **Cons:** devolve texto a mais (cerca de 2 a 5 KB) quando bastaria um artigo, e capítulos grandes (II) custam mais tokens.

### Option B: Artigo
- O arquivo é fatiado por `**Art. N.**` (com incisos e parágrafos até o próximo artigo), cada artigo leva o título do capítulo e a tool devolve um ou poucos artigos.
- **Pros:** evento mínimo e mais barato.
- **Cons:** artigos sem o vizinho perdem contexto. A busca precisa acertar o artigo exato, e devolver "os 3 melhores artigos" pode misturar capítulos, o que reabre o risco de G4. O parsing também é mais frágil (`Art. 1º` × `Art. 10.`, incisos).

### Option C: Capítulo com filtro de artigos
- A tool recebe o capítulo e, opcionalmente, termos, e devolve só os artigos daquele capítulo que casam (ou o capítulo todo se nada casar).
- **Pros:** fica restrito a um capítulo (G4 por construção) e ainda enxuga o texto.
- **Cons:** é mais código e mais um parâmetro para o modelo errar. O ganho é pequeno num arquivo de 44 KB.

**Recommendation:** Option A: a granularidade "capítulo" é o próprio limite de assunto que a G4 verifica ("capítulos que tratam de outros assuntos"), garante a ausência de vazamento sem heurística, e o custo de 2 a 5 KB por consulta não pesa no orçamento do Gemini.

**Decision:** A

**Libraries:** —

---

## TD-02: Como a tool escolhe o trecho

**Scope:** Backend

**Capability:** Transversal — covers: Tool de busca sobre `dados/regulamento.md` que devolve apenas o trecho relevante (capítulo ou artigo), nunca o documento inteiro nem trechos de capítulos de outros assuntos; Nenhum evento da sessão contém trechos de capítulos do regulamento que tratam de outros assuntos; A resposta sobre o horário de funcionamento da piscina aos domingos traz o horário exato de fechamento que consta no regulamento.

**Context:** Quem escolhe o capítulo (o modelo ou um algoritmo) define o risco de errar o trecho e o risco de pôr outros assuntos nos eventos. Depende da TD-01 (o raciocínio abaixo assume capítulo como unidade; com artigo, as opções se aplicam igual sobre artigos).

**Options:**

### Option A: Sumário nas instruções do especialista + tool `consultar_regulamento(capitulo)`
- A instrução do especialista de regulamento traz só a lista de títulos dos 14 capítulos, gerada do arquivo no código. O modelo escolhe o número/título e a tool devolve exatamente aquele capítulo, ou erro curto se o capítulo não existir.
- **Pros:** é determinístico e explicável: um capítulo por chamada, nunca mistura. Os títulos não são "trechos", e o principal não os recebe. A escolha de assunto é semântica (sinônimos funcionam), feita por quem entende a pergunta.
- **Cons:** o modelo pode pedir o capítulo errado (corrige-se com nova chamada, mas o capítulo errado já fica nos eventos). Depende da qualidade do flash-lite em mapear a pergunta para o título.

### Option B: Busca por palavras-chave com resultado único — `buscar_regulamento(consulta)`
- A tool pontua cada capítulo por termos (normalizados, sem acento e sem stopwords; com título de peso maior) e devolve só o melhor, ou "nada encontrado" abaixo de um limiar.
- **Pros:** é "busca" no sentido literal do README e não precisa de sumário no prompt.
- **Cons:** é heurística. Uma consulta como "horário de funcionamento" pontua academia, silêncio e obras, e o vencedor depende de pesos que ajustamos para o passo 12 (overfitting). Quando erra, o capítulo errado vai para os eventos da mesma forma.

### Option C: Busca semântica (embeddings)
- Capítulos são embutidos (API de embeddings do Gemini) e a consulta é comparada por similaridade.
- **Pros:** é robusta a sinônimos.
- **Cons:** traz dependência e chamadas extras à cota já apertada, mais um índice para persistir ou recalcular, e é desproporcional para 14 capítulos num projeto didático.

**Recommendation:** Option A: com 14 capítulos de títulos claros ("Capítulo IV: Piscina"), a escolha pelo modelo sobre um sumário é mais precisa que qualquer pontuação por palavra, mantém "um capítulo por chamada" no código (a garantia de não misturar mora na tool, não no prompt) e não gasta cota extra. A instrução do especialista pede uma única consulta por assunto da pergunta.

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-09 — Contrato da tool (AMB-1):
  - (a) `consultar_regulamento(capitulo: str, tool_context: ToolContext) -> dict`, em `src/aurora/agentes/tools.py`, como função simples (sem `require_confirmation`), registrada só no especialista `regulamento`. `capitulo` é o número romano do capítulo (`"I"` a `"XIV"`). A tool normaliza com `strip().upper()` e procura no índice de TD-03.
  - (b) Sucesso: `{"ok": True, "capitulo": "IV", "titulo": "Piscina", "texto": <corpo do capítulo sem a linha de cabeçalho "## Capítulo …">}`.
  - (c) Romano ausente do índice: `{"ok": False, "mensagem": "capítulo inexistente; use um número romano de I a XIV"}`, sem nenhum trecho do regulamento, sem capítulo vizinho e sem lista de candidatos. Rationale: Literais explicitados a partir da Option A decidida.
- 2026-12-09 — Um capítulo por invocação, garantido no código (AMB-4):
  - (a) A tool guarda o romano consultado em `tool_context.state["temp:regulamento_capitulo"]` (prefixo `temp:`, descartado ao fim da invocação e nunca persistido na sessão).
  - (b) Primeira consulta válida da invocação: grava o romano e devolve o capítulo. Nova consulta ao mesmo romano: devolve o mesmo capítulo (mesmo assunto). Consulta a um romano diferente: `{"ok": False, "mensagem": "já consultei um capítulo nesta pergunta; pergunte um assunto por vez"}`, sem texto. Romano inválido não grava o state.
  - (c) O alcance do `temp:` com o especialista em `mode="single_turn"` (se o escopo é a invocação da `aurora` ou a do especialista, e o descarte ao fim) é conferido no ADK 2.15.1 do `.venv` no `/implement`. Se o `temp:` não tiver o escopo esperado, registrar nova revisão antes de trocar o mecanismo. Rationale: A garantia de G4 sai do prompt e passa ao código (princípio do projeto); o pior caso fica limitado a um capítulo.

---

## TD-03: Onde o regulamento é carregado e indexado

**Scope:** Backend

**Capability:** Especialista de regulamento que usa essa tool; o agente principal não recebe o regulamento nas instruções.

**Context:** O passo 15 confere no repositório que o principal não recebe o regulamento nas instruções. O índice precisa existir para a tool e, na TD-02/A, o sumário precisa chegar à instrução do especialista. A pergunta é se o texto fica em memória do processo ou num artefato persistido, e quando é lido.

**Options:**

### Option A: Parse em memória, lido de `dados/regulamento.md` no import do módulo
- Uma função pura fatia o arquivo uma vez (cache em módulo). A tool consulta o dicionário, e o sumário dos títulos é montado do mesmo índice.
- **Pros:** há uma fonte só (o arquivo imutável), sem passo de build nem estado novo em `estado/`, e o `aurora-restaurar` não precisa saber do regulamento.
- **Cons:** um erro de parsing só aparece na subida, o que é mitigado porque o arquivo é imutável.

### Option B: Índice persistido (tabela SQLite ou JSON em `estado/`) gerado pelo restaurar
- O `aurora-restaurar` (ou a subida) grava capítulos numa tabela, e a tool lê do banco.
- **Pros:** segue o padrão "dados via armazenamento" das outras tools.
- **Cons:** cria duplicação de um dado que não muda e acopla o regulamento ao ciclo de restauração. Se o índice faltar, a tool falha, e não há ganho de garantia.

**Recommendation:** Option A: o regulamento é somente leitura e imutável. Indexar em memória a partir de `dados/` é o caminho mais simples, e nenhum texto dele aparece em `agent.py` além dos títulos do sumário no especialista.

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-09 — Índice e regra de recorte (AMB-3):
  - (a) Módulo próprio `src/aurora/regulamento.py`, sem dependência do ADK. Lê `dados/regulamento.md` (caminho resolvido a partir da raiz do projeto, como em fundacao/TD-06; `encoding="utf-8"`) uma única vez, na importação do módulo.
  - (b) O cabeçalho de capítulo é a linha que casa com `^## Capítulo ([IVXLC]+): (.+)$`. O capítulo vai da linha seguinte ao cabeçalho até a linha anterior ao próximo `## ` (de qualquer tipo) ou o fim do arquivo, com `strip()` no texto.
  - (c) O título `# Regulamento Interno…` e todo o texto anterior ao primeiro `## Capítulo` são descartados. Um `## ` que não seja capítulo encerra o capítulo anterior e não vira entrada.
  - (d) O índice é um dict ordenado `romano -> (titulo, texto)`, com a mesma chave do parâmetro `capitulo` de TD-02. Índice vazio levanta `RuntimeError` na importação, e a subida falha. Rationale: Literais explicitados a partir da Option A decidida.
- 2026-12-09 — Especialista e roteamento (AMB-2):
  - (a) `regulamento = LlmAgent(name="regulamento", model=MODELO, mode="single_turn", instruction=<abaixo>, tools=[consultar_regulamento])` em `agentes/agent.py`. A `aurora` passa a `sub_agents=[reservas, visitantes, regulamento]`. Usa a mesma constante de modelo de sessoes-agentes/TD-09 e TD-10, agora em quatro agentes.
  - (b) A instrução do especialista leva o sumário montado do índice na importação, uma linha `<romano> — <título>` por capítulo, mais as regras: consultar um único capítulo, o do assunto da pergunta; responder com o que o trecho diz, trazendo horários e valores exatos; dizer que o regulamento não trata do assunto quando for o caso. `agent.py` não contém texto do regulamento, só a chamada que monta o sumário.
  - (c) A instrução da `aurora` ganha uma frase: dúvidas sobre regras do condomínio (horários, uso das áreas comuns, animais, obras, mudanças, garagem, lixo, penalidades) vão para o especialista `regulamento` e nunca são respondidas de memória. A `aurora` não recebe sumário nem trecho do regulamento. Rationale: Literais explicitados a partir da Option A decidida.

---

## Decisions Summary

| ID | Scope | Decision | Recommendation | Choice |
|----|-------|----------|---------------|--------|
| TD-01 | Backend | Unidade de recorte devolvida pela tool | A — capítulo inteiro | A |
| TD-02 | Backend | Como a tool escolhe o trecho | A — sumário de títulos no especialista + tool por capítulo | A |
| TD-03 | Backend | Onde o regulamento é carregado e indexado | A — parse em memória de `dados/` | A |
