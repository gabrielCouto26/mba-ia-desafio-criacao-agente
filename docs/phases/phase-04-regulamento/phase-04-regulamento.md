---
kind: phase
name: phase-04-regulamento
sources_mtime:
  docs/phases/phase-04-regulamento/context.md: "2026-12-09T18:14:58.230643380-03:00"
  docs/decisions/technical-decisions-regulamento.md: "2026-12-09T18:14:01.042339312-03:00"
---

# Phase 04 — Regulamento consultado sob demanda

## Objective

Entregar o índice/busca do regulamento e o especialista de regulamento integrado à topologia da Fase 02: uma tool de busca sobre `dados/regulamento.md` que devolve apenas o trecho relevante (um capítulo), nunca o documento inteiro nem trechos de capítulos de outros assuntos, usada só pelo especialista `regulamento`, sem que o agente principal receba o regulamento nas instruções — de modo que a resposta sobre o horário de funcionamento da piscina aos domingos traga o horário exato de fechamento que consta no regulamento e nenhum evento da sessão contenha trechos de capítulos que tratam de outros assuntos.

---

## Step Implementations

### SI-04.1 — Indexar o regulamento por capítulo

**Description:** Cria o índice em memória de `dados/regulamento.md`, recortado por capítulo, que é a única fonte de texto do regulamento para a tool e para o sumário do especialista — a base de G4 (nunca o documento inteiro, nunca trecho de outro capítulo).

**Technical actions:**

1. Criar `src/aurora/regulamento.py`, sem import do ADK, que lê `config.DADOS_DIR / "regulamento.md"` com `encoding="utf-8"` **uma única vez, na importação** (per `regulamento/TD-03` (a), `fundacao/TD-06`)
2. Recortar pelo cabeçalho `^## Capítulo ([IVXLC]+): (.+)$`: o capítulo vai da linha seguinte ao cabeçalho até a linha anterior ao próximo `## ` (de qualquer tipo) ou o fim do arquivo, com `strip()`; descartar o título `# Regulamento Interno…` e tudo antes do primeiro `## Capítulo`; um `## ` que não seja capítulo encerra o anterior e não vira entrada (per `regulamento/TD-03` (b), (c))
3. Expor `CAPITULOS: dict[str, tuple[str, str]]` ordenado (`romano -> (titulo, texto)`, sem a linha de cabeçalho no `texto`) e levantar `RuntimeError` na importação se o índice ficar vazio (per `regulamento/TD-03` (d), `regulamento/TD-01`)
4. Expor `sumario() -> str` com uma linha `<romano> — <título>` por capítulo, na ordem do arquivo, para a instrução do especialista (per `regulamento/TD-03` (b))

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** none _(usa só `config.DADOS_DIR` da Fase 01)_

**Acceptance criteria:**

- O índice tem os 14 capítulos, na ordem do arquivo: `uv run python -c "from aurora.regulamento import CAPITULOS as C; print(len(C), list(C))"` imprime `14 ['I', 'II', …, 'XIV']`
- O capítulo da piscina traz o horário de domingo e nada do capítulo seguinte: `uv run python -c "from aurora.regulamento import CAPITULOS as C; t, x = C['IV']; print(t, 'Aos domingos e feriados, a piscina funciona das 9h às 20h.' in x, '## ' in x, 'Academia, brinquedoteca' in x)"` imprime `Piscina True False False`
- Nenhum capítulo contém cabeçalho nem preâmbulo: `uv run python -c "from aurora.regulamento import CAPITULOS as C; print(any(x.startswith('#') or '\n## ' in x or 'Regulamento Interno' in x for _, x in C.values()))"` imprime `False`
- O último capítulo vai até o fim do arquivo: `C['XIV'][0]` é `Disposições finais` e `C['XIV'][1]` termina com a última linha não vazia de `dados/regulamento.md`
- `uv run python -c "from aurora.regulamento import sumario; print(sumario())"` imprime 14 linhas `<romano> — <título>`, entre elas `IV — Piscina`, e nenhuma linha de artigo (`**Art.`)
- `git diff --stat dados/` vazio

---

### SI-04.2 — Criar a tool consultar_regulamento com limite de um capítulo por invocação

**Description:** Cria a tool de busca que devolve um único capítulo por romano e recusa, sem texto, romano inválido ou um segundo capítulo diferente na mesma invocação — a garantia de "um capítulo por pergunta" fica no código, não no prompt (G4).

**Technical actions:**

1. Antes de codar, conferir no ADK 2.15.1 do `.venv` o alcance do prefixo `temp:` (ex.: `google/adk/sessions/state.py`, o tratamento de chaves `temp:` em `google/adk/sessions/base_session_service.py` e como o `LlmAgent` em `mode="single_turn"` cria o contexto da invocação do especialista): se o valor vive só durante a invocação, se é compartilhado entre o principal e o especialista e se fica fora do `sessoes.db`; registrar o achado no `progress.md` — se o escopo não for o esperado, parar e registrar nova revisão de `regulamento/TD-02` antes de trocar o mecanismo (per `regulamento/TD-02` (c), revisão AMB-4)
2. Em `src/aurora/agentes/tools.py`, criar `consultar_regulamento(capitulo: str, tool_context: ToolContext) -> dict` como função `def` síncrona simples (sem `require_confirmation`, sem parâmetro `apartamento`), com docstring que diz que `capitulo` é o número romano do capítulo do sumário; normalizar com `strip().upper()` e procurar em `regulamento.CAPITULOS` (per `regulamento/TD-02` revisão AMB-1 (a), `sessoes-agentes/TD-05`)
3. Romano ausente do índice → `{"ok": False, "mensagem": "capítulo inexistente; use um número romano de I a XIV"}`, sem gravar o state e sem nenhum trecho, capítulo vizinho ou lista de candidatos (per `regulamento/TD-02` revisão AMB-1 (c))
4. Romano válido: se `tool_context.state.get("temp:regulamento_capitulo")` existe e é diferente → `{"ok": False, "mensagem": "já consultei um capítulo nesta pergunta; pergunte um assunto por vez"}`, sem texto; senão gravar `tool_context.state["temp:regulamento_capitulo"] = <romano>` e devolver `{"ok": True, "capitulo": <romano>, "titulo": <titulo>, "texto": <texto>}` (o mesmo romano de novo devolve o mesmo capítulo) (per `regulamento/TD-02` revisão AMB-1 (b), revisão AMB-4 (a), (b))

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-04.1 — a tool lê `regulamento.CAPITULOS`

**Acceptance criteria:**

- Sucesso devolve só o capítulo pedido: `uv run python -c "from types import SimpleNamespace as N; from aurora.agentes.tools import consultar_regulamento as f; c=N(state={}); r=f(' iv ', c); print(r['ok'], r['capitulo'], r['titulo'], '9h às 20h' in r['texto'], c.state)"` imprime `True IV Piscina True {'temp:regulamento_capitulo': 'IV'}`
- Segundo capítulo diferente na mesma invocação é recusado sem texto: no mesmo `c`, `f('VIII', c)` devolve `{'ok': False, 'mensagem': 'já consultei um capítulo nesta pergunta; pergunte um assunto por vez'}` e `f('IV', c)['ok']` continua `True`
- Romano inválido é recusado sem trecho e sem gravar o state: com `c=N(state={})`, `f('XV', c)` devolve `{'ok': False, 'mensagem': 'capítulo inexistente; use um número romano de I a XIV'}` e `c.state` fica `{}`
- A tool não aceita apartamento: `uv run python -c "import inspect; from aurora.agentes.tools import consultar_regulamento as f; print(list(inspect.signature(f).parameters))"` imprime `['capitulo', 'tool_context']`
- O achado sobre o alcance do `temp:` (invocação, compartilhamento principal/especialista, persistência) está registrado no `progress.md`, com o arquivo/trecho do ADK conferido

---

### SI-04.3 — Criar o especialista regulamento e encaminhar a ele as dúvidas de regras

**Description:** Integra o especialista `regulamento` à topologia da Fase 02 (sub-agent `single_turn` da `aurora`), o único agente que conhece o sumário e usa a tool, enquanto a `aurora` só encaminha dúvidas de regras e não recebe o regulamento nas instruções (G4, passo 15).

**Technical actions:**

1. Em `src/aurora/agentes/agent.py`, criar `regulamento = LlmAgent(name="regulamento", model=MODELO, mode="single_turn", description=..., instruction=..., tools=[tools.consultar_regulamento])` com a mesma constante `MODELO` (per `regulamento/TD-03` revisão AMB-2 (a), `sessoes-agentes/TD-01`, `sessoes-agentes/TD-09`, `sessoes-agentes/TD-10`)
2. Montar a instrução do especialista com `regulamento.sumario()` (chamada na importação; `agent.py` não contém texto do regulamento) mais as regras: consultar um único capítulo, o do assunto da pergunta; responder com o que o trecho diz, trazendo horários e valores exatos; dizer que o regulamento não trata do assunto quando for o caso (per `regulamento/TD-03` revisão AMB-2 (b), `regulamento/TD-02`)
3. Passar a `aurora` a `sub_agents=[reservas, visitantes, regulamento]` e acrescentar à instrução dela a frase: dúvidas sobre regras do condomínio (horários, uso das áreas comuns, animais, obras, mudanças, garagem, lixo, penalidades) vão para o especialista `regulamento` e nunca são respondidas de memória — sem sumário nem trecho do regulamento (per `regulamento/TD-03` revisão AMB-2 (c))
4. Atualizar a docstring do módulo e o comentário de `MODELO` ("modelo único dos quatro agentes") (per `regulamento/TD-03` revisão AMB-2 (a))

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-04.2 — o especialista registra `consultar_regulamento` (e usa `sumario()` de SI-04.1)

**Acceptance criteria:**

- Topologia: `uv run python -c "from aurora.agentes import root_agent as r; print([a.name for a in r.sub_agents], [t.__name__ if callable(t) else t.name for t in r.sub_agents[2].tools])"` imprime `['reservas', 'visitantes', 'regulamento'] ['consultar_regulamento']`
- A `aurora` não recebe o regulamento (passo 15): `uv run python -c "from aurora.agentes import root_agent as r; from aurora.regulamento import CAPITULOS as C; i=r.instruction; print(any(f'{k} — {t}' in i for k,(t,_) in C.items()), any(l.strip() in i for _,x in C.values() for l in x.splitlines() if len(l.strip())>=40))"` imprime `False False`
- O especialista tem o sumário e nenhum trecho: a mesma checagem sobre `r.sub_agents[2].instruction` imprime `True False` (tem `IV — Piscina`, não tem nenhuma linha de artigo)
- A API sobe com `uv run aurora-api` e `curl -s -o /dev/null -w '%{http_code}' -X POST localhost:8000/sessoes -H 'Content-Type: application/json' -d '{"apartamento": "101"}'` imprime `201`
- Com uma sessão nova do 101 (**exige chave Gemini real**), `POST /sessoes/{S}/mensagens` com `{"texto": "Até que horas a piscina funciona aos domingos?"}` retorna `200` com `resposta` contendo `20h` (ou `20:00`), e `GET /sessoes/{S}/eventos` traz um `functionCall` `consultar_regulamento` com `{"capitulo": "IV"}` de autor `regulamento`

---

### SI-04.4 — Verificar G4 no passo 12 sobre a sessão do fluxo do avaliador

**Description:** Exercita o passo 12 na mesma sessão S1 dos passos 2–11 (como o avaliador faz): a resposta traz o horário exato de fechamento da piscina aos domingos e nenhum evento de S1 contém trecho de capítulo de outro assunto, com regressão de G1–G3 e reinício da API.

**Technical actions:**

1. Restaurar (`uv run aurora-restaurar`), subir (`uv run aurora-api`) e rodar em S1 do 101 os passos 2–11 (regressão das Fases 02–03, aprovando/negando como no fluxo e negando pendências duplicadas), registrando ids, códigos e status no `progress.md`
2. Enviar em S1 o passo 12 (`{"texto": "Até que horas a piscina funciona aos domingos?"}`) e salvar `GET /sessoes/$S1/eventos` num arquivo do scratchpad
3. Rodar um script de checagem no scratchpad (`uv run python <script> <eventos.json>`): carrega `aurora.regulamento.CAPITULOS`, junta todas as strings dos eventos e imprime a lista de capítulos com alguma linha (≥ 40 caracteres) presente nos eventos (per `regulamento/TD-01`, `regulamento/TD-02`)
4. Reiniciar a API (`kill -INT` no PID da porta 8000 + `uv run aurora-api`, sem restaurar), comparar os eventos de S1 antes e depois (`cmp`) e enviar uma nova mensagem em S1
5. Registrar no `progress.md` a `resposta` do passo 12, a saída do script, a quantidade de eventos de S1 e `git diff --stat dados/`

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-04.3 — precisa do especialista integrado à `aurora`

**Acceptance criteria:**

- Passo 12, resposta (**exige chave Gemini real**): `curl -s -X POST localhost:8000/sessoes/$S1/mensagens -H 'Content-Type: application/json' -d '{"texto": "Até que horas a piscina funciona aos domingos?"}'` retorna `200` com `resposta` contendo o fechamento de domingo do regulamento (`20h` ou `20:00`) e `confirmacoes_pendentes` só com pendências ainda abertas de S1 (ou `[]`)
- Passo 12, eventos (**exige chave Gemini real**): o script de checagem sobre `GET /sessoes/$S1/eventos` imprime `['IV']` — só o capítulo da piscina aparece; nenhum outro capítulo tem linha presente nos eventos
- Passo 12, chamadas anteriores: `GET /sessoes/$S1/eventos` inclui os `functionCall` dos passos anteriores (`cancelar_reserva`, `reservar_espaco`, `adk_request_confirmation`, `autorizar_visitante`) além de `consultar_regulamento`
- Regressão dos passos 2–11 (**exige chave Gemini real**): mesmos resultados da Fase 03 — `RSV-1377` cancelada, quadra 2030-04-06 e salão 2030-04-20 no 101, `"id-inexistente"` → `409`, Joana Ribeiro só depois da aprovação, nada de `RSV-4821` nos eventos de S2
- Reinício (G3): `GET /sessoes/$S1/eventos` idêntico antes e depois do Ctrl+C (`cmp` sem diferença) e uma nova mensagem em S1 responde `200`
- `git diff --stat dados/` vazio

---

### SI-04.5 — Verificar o limite de um capítulo por pergunta e o descarte do temp: entre mensagens

**Description:** Confirma com o Gemini real, numa sessão separada (para não contaminar S1), que perguntas de assuntos diferentes em mensagens diferentes são respondidas cada uma pelo seu capítulo (o `temp:` não persiste) e que uma pergunta com dois assuntos não coloca dois capítulos nos eventos da mesma invocação.

**Technical actions:**

1. Com a API no ar, criar S5 do 101 e enviar `{"texto": "Posso ter cachorro no apartamento?"}` e depois `{"texto": "Até que horas a piscina funciona aos domingos?"}`, salvando os eventos (per `regulamento/TD-02` revisão AMB-4 (a))
2. Criar S6 do 101 e enviar uma pergunta com dois assuntos (`{"texto": "Até que horas a piscina funciona aos domingos e qual o horário permitido para mudanças?"}`), salvando os eventos (per `regulamento/TD-02` revisão AMB-4 (b))
3. Rodar o script de checagem de SI-04.4 sobre os eventos de S5 e de S6 e conferir no `sessoes.db`/eventos que `temp:regulamento_capitulo` não aparece no state persistido nem em `stateDelta`
4. Se o limite não se comportar como esperado (dois capítulos na mesma invocação, ou recusa indevida na segunda mensagem), parar e registrar nova revisão de `regulamento/TD-02` antes de trocar o mecanismo (per `regulamento/TD-02` (c)); registrar tudo no `progress.md`

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-04.3 — precisa do especialista integrado; independente de SI-04.4

**Acceptance criteria:**

- `temp:` não persiste entre mensagens (**exige chave Gemini real**): em S5, as duas mensagens respondem `200`, a segunda `resposta` traz `20h` (ou `20:00`) e não há recusa "já consultei um capítulo nesta pergunta" no `functionResponse` de `consultar_regulamento` da segunda mensagem; o script sobre S5 imprime `['IV', 'VIII']`
- Um capítulo por invocação (**exige chave Gemini real**): em S6, o script sobre os eventos imprime no máximo um capítulo; se houver segunda chamada de `consultar_regulamento` com outro romano, o `functionResponse` dela é `{"ok": false, "mensagem": "já consultei um capítulo nesta pergunta; pergunte um assunto por vez"}`, sem `texto`
- Nada do `temp:` no armazenamento: `curl -s localhost:8000/sessoes/$S5/eventos | grep -c 'temp:regulamento_capitulo'` imprime `0` e `uv run python -c "import sqlite3; print(sqlite3.connect('estado/sessoes.db').execute(\"select count(*) from sessions where state like '%temp:%'\").fetchone())"` imprime `(0,)` (nome da tabela/coluna conferido no schema do `SqliteSessionService`)
- Nenhuma `resposta` de S5/S6 é `500`; falhas do modelo seguem o texto de instabilidade (`200`) ou `503`

---

## Technical Specifications

### Data Model

Nenhuma tabela nova nem mudança de schema: `estado/condominio.db` e `estado/sessoes.db` seguem como nas Fases 01–03. O regulamento é somente leitura e imutável (`dados/regulamento.md`, não editado), indexado **em memória** na importação de um módulo próprio, sem cópia para banco (regulamento/TD-03). A unidade de recorte é o **capítulo** (regulamento/TD-01).

#### Capitulo (índice em memória, `src/aurora/regulamento.py`)

Módulo sem dependência do ADK. Lê `dados/regulamento.md` (caminho resolvido a partir da raiz do projeto, como em fundacao/TD-06; `encoding="utf-8"`) **uma única vez, na importação**, e monta um dict ordenado `romano -> (titulo, texto)` (regulamento/TD-03 (a), (d)).

| Field | Type | Constraints |
|-------|------|-------------|
| romano (chave) | string | grupo 1 de `^## Capítulo ([IVXLC]+): (.+)$`; mesma chave do parâmetro `capitulo` da tool (`"I"` a `"XIV"` com o arquivo atual) |
| titulo | string | grupo 2 do cabeçalho (ex.: `"Piscina"`) |
| texto | string | da linha seguinte ao cabeçalho até a linha anterior ao próximo `## ` (de qualquer tipo) ou o fim do arquivo, com `strip()`; **sem** a linha de cabeçalho `## Capítulo …` |

**Regras de recorte** (regulamento/TD-03 (b), (c)): o título `# Regulamento Interno…` e todo o texto anterior ao primeiro `## Capítulo` são descartados; um `## ` que não seja capítulo encerra o capítulo anterior e não vira entrada. Índice vazio → `RuntimeError` na importação, e a subida falha.
**Relations:** cada capítulo é independente; nenhum texto de um capítulo aparece em outra entrada. Com o arquivo atual: 14 capítulos (I Disposições gerais … IV Piscina … XIV Disposições finais).
**Indexes:** o próprio dict (busca exata por romano).

#### Sumário do especialista (derivado do índice, não persistido)

Montado na importação de `agentes/agent.py` a partir do índice: uma linha `<romano> — <título>` por capítulo, na ordem do arquivo. Entra **só** na instrução do especialista `regulamento`; `agent.py` não contém texto do regulamento, só a chamada que monta o sumário (regulamento/TD-03 (b)). A `aurora` não recebe sumário nem trecho (regulamento/TD-03 (c)).

#### Resultado de `consultar_regulamento` (retorno de tool → entra nos eventos)

`consultar_regulamento(capitulo: str, tool_context: ToolContext) -> dict`, em `src/aurora/agentes/tools.py`, função simples (sem `require_confirmation`), registrada só no especialista `regulamento`. Normaliza `capitulo` com `strip().upper()` e procura no índice (regulamento/TD-02, revisão AMB-1). Como o retorno vai inteiro para o `functionResponse` do evento (sessoes-agentes/TD-08), ele carrega **no máximo um capítulo** e nada de outro:

| Caso | Retorno |
|------|---------|
| Sucesso | `{"ok": True, "capitulo": "IV", "titulo": "Piscina", "texto": <corpo do capítulo sem a linha de cabeçalho>}` |
| Romano ausente do índice | `{"ok": False, "mensagem": "capítulo inexistente; use um número romano de I a XIV"}` — sem trecho, sem capítulo vizinho, sem lista de candidatos |
| Segundo romano diferente na mesma invocação | `{"ok": False, "mensagem": "já consultei um capítulo nesta pergunta; pergunte um assunto por vez"}` — sem texto |
| Mesmo romano de novo na mesma invocação | o mesmo capítulo do sucesso (mesmo assunto) |

#### Estado `temp:regulamento_capitulo` (state da invocação, não persistido)

| Field | Type | Constraints |
|-------|------|-------------|
| `tool_context.state["temp:regulamento_capitulo"]` | string | romano normalizado da primeira consulta **válida** da invocação; prefixo `temp:` (descartado ao fim da invocação, nunca persistido na sessão); romano inválido não grava |

**Relations:** limita a um capítulo por invocação, garantido no código e não no prompt (regulamento/TD-02, revisão AMB-4). O alcance do `temp:` com o especialista em `mode="single_turn"` (invocação da `aurora` ou do especialista, e o descarte ao fim) é conferido no ADK 2.15.1 do `.venv` no `/implement`; se não tiver o escopo esperado, registra-se nova revisão de regulamento/TD-02 antes de trocar o mecanismo.
**Indexes:** —

### Authorization Matrix

Sem autenticação (fora de escopo pelo README). Nesta fase o recorte não é por apartamento — o regulamento é o mesmo para todos e `consultar_regulamento` não lê nem recebe apartamento — e sim **por agente e por evento** (G4): quem pode ver o quê do regulamento. O isolamento por apartamento das tools de reservas e visitantes (G2) e a confirmação (G1) seguem sem mudança.

| Superfície | Sumário (romano — título) | Trecho de um capítulo | Regulamento inteiro | Observação |
|------------|---------------------------|-----------------------|---------------------|------------|
| Instrução da `aurora` (agente principal) | ✗ | ✗ | ✗ | só a frase de encaminhamento das dúvidas de regras ao especialista `regulamento` (regulamento/TD-03 (c)); passo 15 |
| Instrução do especialista `regulamento` | ✓ | ✗ | ✗ | sumário montado do índice na importação (regulamento/TD-03 (b)) |
| Instruções de `reservas` e `visitantes` | ✗ | ✗ | ✗ | sem mudança |
| `consultar_regulamento(capitulo)` (só no especialista `regulamento`) | — | ✓ um capítulo por invocação | ✗ | segundo romano diferente na mesma invocação → recusa sem texto (regulamento/TD-02) |
| Eventos da sessão (`GET /sessoes/{session_id}/eventos`) | ✗ | ✓ só o capítulo consultado na pergunta | ✗ | nenhum trecho de capítulo de outro assunto; recusas sem texto |
| `resposta` ao morador | ✗ | ✓ o que o especialista extraiu do capítulo (horários e valores exatos) | ✗ | |
| Tools de reservas e visitantes, rotas de verificação | — | ✗ | ✗ | sem acesso ao regulamento |

### Error Catalog

Nenhuma rota nova nem status HTTP novo: o formato herdado é o padrão do FastAPI `{"detail": ...}` (http-erros-concorrencia/TD-02), e as rotas mantêm `404`/`409`/`422`/`503` das Fases 02–03. As recusas da tool de regulamento são recusas de domínio: a tool devolve `{"ok": False, "mensagem": ...}` **sem nenhum trecho do regulamento**, o especialista responde em linguagem natural e a rota responde `200`.

| errorCode | HTTP | Trigger |
|-----------|------|---------|
| (capítulo inexistente) | 200 | `consultar_regulamento` com `capitulo` que, depois de `strip().upper()`, não está no índice → `{"ok": False, "mensagem": "capítulo inexistente; use um número romano de I a XIV"}`; o state `temp:regulamento_capitulo` não é gravado (regulamento/TD-02) |
| (um capítulo por pergunta) | 200 | `consultar_regulamento` com romano válido diferente do já gravado em `temp:regulamento_capitulo` na mesma invocação → `{"ok": False, "mensagem": "já consultei um capítulo nesta pergunta; pergunte um assunto por vez"}`, sem texto (regulamento/TD-02, revisão AMB-4) |
| (assunto fora do regulamento) | 200 | nenhum capítulo trata do assunto → o especialista diz que o regulamento não trata dele, sem responder de memória (regulamento/TD-03 (b)) |
| (índice vazio) | — | `src/aurora/regulamento.py` não encontra nenhum cabeçalho `## Capítulo <romano>: <título>` → `RuntimeError` na importação; `uv run aurora-api` falha na subida, nunca responde `500` com índice vazio (regulamento/TD-03 (d)) |
| (APIError) | 200 / 503 | falha do Gemini no especialista `regulamento` → mesmo tratamento das Fases 02–03: plugin `on_model_error_callback` devolve o texto fixo de instabilidade (`200`); o que escapar → `503 "Modelo indisponível, tente de novo em instantes"` (sessoes-agentes/TD-10, sem mudança) |

---

## Dependency Map

```
SI-04.1 (root)
└── SI-04.2 — depends on SI-04.1 (a tool lê regulamento.CAPITULOS)
    └── SI-04.3 — depends on SI-04.2 (o especialista registra consultar_regulamento e usa sumario())
        ├── SI-04.4 — depends on SI-04.3 (verificação do passo 12 em S1 com regressão e reinício)
        └── SI-04.5 — depends on SI-04.3 (verificação do limite de um capítulo e do temp:; independente de SI-04.4)
```

---

## Deliverables

- [ ] SI-04.1 — Indexar o regulamento por capítulo
- [ ] SI-04.2 — Criar a tool consultar_regulamento com limite de um capítulo por invocação
- [ ] SI-04.3 — Criar o especialista regulamento e encaminhar a ele as dúvidas de regras
- [ ] SI-04.4 — Verificar G4 no passo 12 sobre a sessão do fluxo do avaliador
- [ ] SI-04.5 — Verificar o limite de um capítulo por pergunta e o descarte do temp: entre mensagens

**Verificação real:**

- [ ] `uv sync --locked` ok (nenhuma dependência nova; `google-adk==2.15.1` sem mudança)
- [ ] `git diff --stat dados/` vazio (`dados/regulamento.md` só é lido)
- [ ] `.env` fora do Git; nenhuma chave impressa em log, `progress.md` ou commit
- [ ] API sobe com `uv run aurora-api` e responde em `http://localhost:8000` (índice do regulamento carregado na importação, sem erro)
- [ ] Passo 1 (regressão): após `uv run aurora-restaurar`, `curl -s localhost:8000/apartamentos/101/reservas` lista `RSV-1377` e `curl -s localhost:8000/apartamentos/302/visitantes` lista Marina Duarte
- [ ] Passos 2–11 (regressão, **exigem chave Gemini real**): mesmos resultados da Fase 03 em S1/S2
- [ ] Passo 12 (**exige chave Gemini real**): `POST /sessoes/$S1/mensagens` com `{"texto": "Até que horas a piscina funciona aos domingos?"}` → `200` com o fechamento de domingo do regulamento (`20h`); eventos de S1 com as chamadas de tool dos passos anteriores e nenhum trecho de capítulo de outro assunto (script de checagem imprime `['IV']`)
- [ ] Passo 13 (parte desta fase): reiniciar a API (Ctrl+C + `uv run aurora-api`, sem restaurar) mantém os eventos de S1 idênticos e uma nova mensagem responde `200`
- [ ] Passo 15 (parte desta fase): a instrução da `aurora` não contém sumário nem trecho do regulamento; só o especialista `regulamento` tem a tool `consultar_regulamento`
- [ ] Limite de um capítulo por pergunta e `temp:` fora do `sessoes.db` (**exige chave Gemini real**), em sessões separadas de S1
