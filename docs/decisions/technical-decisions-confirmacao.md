---
scope_type: phase
related_phases: [3]
status: decided
date: 2026-12-09
scope_description: "Fase 03: como as tools de cobrança e acesso pedem confirmação ao ADK, qual `id` a API expõe e como as pendências da sessão são reconstruídas, como a resposta volta ao Runner (com ou sem `ResumabilityConfig`) o que acontece com uma pendência não respondida quando chega nova mensagem e o que a API faz em volta de duas aprovações simultâneas em sessões diferentes."
---

# Technical Decisions — Confirmação de cobrança e acesso

_Subprojects in scope:_

- `.` (raiz do repositório): único subprojeto, papel backend. Recebe a tool `autorizar_visitante`, a confirmação em `reservar_espaco`, a reconstrução de `confirmacoes_pendentes` nas rotas de mensagens e de confirmações e a rota `POST /sessoes/{session_id}/confirmacoes`. Todos os TDs abaixo cobrem este subprojeto.

_Herdado (não reaberto aqui):_

- **fundacao/TD-01 C**: `google-adk==2.15.1`. Tudo o que se afirma sobre o ADK abaixo foi conferido no código instalado em `.venv/`.
- **fundacao/TD-04 A + http-erros-concorrencia/TD-04 A**: índice parcial `UNIQUE` em área+data para reservas ativas, `BEGIN IMMEDIATE`, `timeout=5.0`; a violação vira `RESERVA_OCUPADA` e o lock esgotado vira `ARMAZENAMENTO_OCUPADO`, nunca exceção. **Cobre a capacidade "Duas aprovações simultâneas ... resultam em exatamente uma reserva"**: as duas execuções retomadas chegam ao mesmo `INSERT`, só uma passa, e a outra recebe uma recusa amigável (sessoes-agentes/TD-07). A disputa acontece no armazenamento, não no fluxo de confirmação. O TD-05 decide o que a API faz em volta dessa disputa (as duas respostas `200` e a recusa à perdedora).
- **sessoes-agentes/TD-01 B**: `aurora` com `sub_agents=[reservas, visitantes]` em `mode="single_turn"`. A confirmação é autorada pelo especialista e retoma nele.
- **sessoes-agentes/TD-02 A**: `SqliteSessionService` em `estado/sessoes.db` (WAL). Duas sessões gravando ao mesmo tempo serializam no `BEGIN IMMEDIATE` do próprio serviço (timeout de 30 s).
- **sessoes-agentes/TD-03 A**: `app_name="aurora"`, `user_id="morador"`; sessão inexistente → `404`.
- **sessoes-agentes/TD-05 A**: nenhuma tool recebe apartamento; ele vem de `tool_context.state["apartamento"]`. Vale também para `autorizar_visitante`.
- **sessoes-agentes/TD-07 A**: tool única `reservar_espaco(area, data)` com a taxa lida de `dados/areas.json` pelo código. A própria TD já prevê que, na Fase 03, a recusa "reserva com taxa ainda não disponível" dá lugar a `require_confirmation=<callable: taxa(area) > 0>`. O TD-01 abaixo só decide a forma desse pedido (e o equivalente para visitantes), sem mudar a interface que o modelo vê. As mensagens de recusa (`RESERVA_OCUPADA` → "data indisponível", sem código nem apartamento alheio) **cobrem a capacidade "Pedido de reserva com taxa para data já ocupada ... não expõe o código nem o número do outro apartamento"**.
- **sessoes-agentes/TD-08 A**: `resposta` = texto do último evento final de `aurora` na execução, ou `""` quando a execução pausa. A rota de confirmações usa a mesma regra.
- **sessoes-agentes/TD-10 B**: plugin `on_model_error_callback` + `except APIError` → `503`. Vale também para a rota de confirmações.
- **http-erros-concorrencia/TD-02 A**: erros via `HTTPException` (`{"detail": "..."}`); o `409` segue o mesmo formato.

_Fontes consultadas (2026-12-09):_ código do ADK 2.15.1 em `.venv/`:
- `tools/function_tool.py`: `require_confirmation: bool | Callable`, `check_require_confirmation` e o ramo de `run_async` que pede a confirmação ou devolve `{"error": "This tool call is rejected."}`.
- `agents/context.py`: `request_confirmation(hint, payload)`.
- `tools/tool_confirmation.py`: `ToolConfirmation(hint, confirmed, payload)` e `from_response_dict`.
- `flows/llm_flows/tools/_functions.py`: `generate_request_confirmation_event`. O evento é autorado pelo agente que chamou a tool e traz o function call `adk_request_confirmation` com id `adk-<uuid>`, `args.originalFunctionCall` e `args.toolConfirmation`, marcado em `long_running_tool_ids`.
- `flows/llm_flows/tools/_confirmation.py`, onde o processor:
  - lê a confirmação só do último evento do usuário;
  - descarta confirmações já consumidas (deduplicação nativa);
  - ignora pedidos de outro autor;
  - valida o call original em três checks: tool registrada, confirmação exigida (ou pedida no histórico) e args idênticos aos do histórico;
  - lança `ValueError` quando algum check falha.
- `runners.py`: `run_async`; sem `ResumabilityConfig`, o `invocation_id` é inferido da `FunctionResponse` (`_resolve_invocation_id_from_fr`).
- `apps/_configs.py`: `ResumabilityConfig`, cuja docstring diz "at-least-once" ao retomar e pede tools idempotentes.
- Para o TD-05:
  - `sessions/sqlite_session_service.py`: `append_event` com `BEGIN IMMEDIATE` e checagem "stale"; `_BUSY_TIMEOUT_SECONDS = 30.0`.
  - `errors/_stale_session_error.py`: `StaleSessionError(ValueError)`.
  - `utils/_sync_runner.py`: `_invoke_callable` roda a função síncrona inline quando não há runner de thread pool.
  - `agents/run_config.py`: `ToolThreadPoolConfig`, que só vale com `RunConfig.tool_thread_pool_config`.
  - README, "Fora do escopo": duas respostas simultâneas para a mesma confirmação têm comportamento livre.

Também valem o experimento de sessoes-agentes (tabela de topologias) e a pista do README (Dicas finais).

_Experimento de validação (2026-12-09):_ mesmo método de sessoes-agentes: LLM roteirizado (subclasse de `BaseLlm`, sem Gemini) e topologia literal da Fase 02 (`aurora` + `reservas` em `single_turn`). A tool usada foi uma `reservar_espaco` fictícia com `FunctionTool(..., require_confirmation=<callable>)`. Os quatro cenários rodaram com `SqliteSessionService` em arquivo e "reinício" (serviço, agentes e `Runner` recriados). A pendência foi reconstruída varrendo os eventos (TD-02 A) e respondida com `FunctionResponse(id=<id do adk_request_confirmation>, name="adk_request_confirmation", response={"confirmed": ...})`. Resultado idêntico com `ResumabilityConfig(is_resumable=False)` e `True`:

| Cenário | Resultado |
|---|---|
| pedir → reiniciar → aprovar → reenviar a mesma resposta | `resposta` do pedido = `""`; 1 pendência (autor `reservas`, args `area`/`data`); aprovação executa **1×** e a lista fica vazia; o reenvio não executa (deduplicação do ADK) |
| pedir → negar | nada executa; o especialista recebe `{"error": "This tool call is rejected."}`; a lista fica vazia |
| pedir → mensagem de texto → reiniciar → aprovar a pendência antiga | executa **1×** (a pendência órfã continua retomável) |
| pedir em S3 (101) e S4 (201) → aprovar as duas com `asyncio.gather` | as duas execuções terminam sem erro do serviço de sessões; cada uma chega à tool, e é ali que o `UNIQUE` real decide o vencedor |

Achado do experimento: o callable de `require_confirmation` recebe `tool_context` como argumento nomeado, então a assinatura dele precisa aceitar esse parâmetro (`TypeError` em caso contrário). Como o LLM foi simulado, o comportamento do Gemini (por exemplo, repetir a chamada depois de uma negação) fica para a verificação com `curl` no `/implement`.

---

## TD-01: Forma do pedido de confirmação nas tools de cobrança e de acesso

**Scope:** Backend

**Capability:** Transversal — covers: Reservar espaço comum com taxa maior que zero e autorizar visitante (nome e data) usam o mecanismo de confirmação de tools do ADK e ficam pendentes; nada é gravado antes da aprovação, mesmo que o morador escreva que já confirmou.; Pedido de reserva com taxa para data já ocupada por outro apartamento não cria reserva e não expõe o código nem o número do outro apartamento nas respostas ou nos eventos.

**Context:** O ADK 2.15.1 oferece dois caminhos para o mesmo mecanismo:
- **Declarativo:** `FunctionTool(func, require_confirmation=bool | callable)`. O `FunctionTool` pede a confirmação **antes** de rodar o corpo, rejeita sozinho quando `confirmed=false` e reavalia o callable na retomada.
- **Dinâmico:** dentro do corpo, `tool_context.request_confirmation(hint, payload)`, e na retomada a própria tool consulta `tool_context.tool_confirmation`.

A reserva com taxa e a nova tool `autorizar_visitante(nome, data)` (no especialista `visitantes`, sobre `armazenamento.autorizar_visitante`, que já existe) precisam desse pedido. A forma escolhida também define o que acontece quando a data já está ocupada (passo 10), que é a capacidade de "data ocupada" desta fase.

**Options:**

### Option A: Declarativo: `require_confirmation` callable na reserva e `True` no visitante
- `FunctionTool(reservar_espaco, require_confirmation=<callable(area, data, tool_context) → taxa(area) > 0>)`, que devolve `False` para área inválida e deixa o corpo recusar. `FunctionTool(autorizar_visitante, require_confirmation=True)`.
- Data ocupada: a confirmação é pedida mesmo assim. Depois de aprovada, o `INSERT` bate no `UNIQUE` e a resposta é "data indisponível" (passo 10: "Se aparecer confirmação pendente, aprova").
- **Pros:** o corpo, que é o único lugar que grava, não roda antes da aprovação: G1 vem do framework, não de um `if` nosso; a negação é tratada pelo ADK; a Fase 02 já previa exatamente isso (sessoes-agentes/TD-07 A); validado no experimento.
- **Cons:** pede confirmação de cobrança para uma data que vai ser recusada; o `hint` é o texto genérico do ADK, em inglês, e vai para os eventos (os detalhes vêm dos args, TD-02).

### Option B: A + o callable da reserva também consulta a agenda
- O callable passa a ser `taxa(area) > 0 and not area_ocupada(area, data)`. Com a data ocupada, não há confirmação: o corpo roda na hora e o `UNIQUE` recusa.
- **Pros:** sem confirmação inútil no passo 10.
- **Cons:** **abre uma janela em G1.** O callable é reavaliado na retomada. Se a data estava ocupada nesse instante e é liberada por um cancelamento antes do `INSERT`, o corpo grava sem checar a confirmação, mesmo que o morador tenha negado. A regra crítica passa a depender de uma leitura feita antes da gravação, que é justamente o que o README proíbe para G5.

### Option C: Dinâmico: `tool_context.request_confirmation(hint, payload)` dentro do corpo
- Na primeira chamada, a tool valida a área e a agenda: se estiver ocupada, recusa; se não, pede a confirmação com `hint` em pt-BR e `payload` com os detalhes. Na retomada, grava só se `tool_context.tool_confirmation.confirmed`.
- **Pros:** recusa direta para data ocupada; texto e detalhes sob nosso controle; o ADK aceita a retomada porque o pedido fica no histórico (`requested_tool_confirmations`).
- **Cons:** G1 passa a depender do nosso ramo `if confirmed`: um erro ali grava sem aprovação. O corpo roda duas vezes, e cada tool reimplementa o que o `FunctionTool` já faz.

**Recommendation:** Option A. É a única em que nada que grava roda antes da aprovação por construção do ADK, sem leitura prévia nem ramo nosso no caminho crítico. O custo é uma confirmação a mais no passo 10, que o próprio README prevê ("Se aparecer confirmação pendente, aprova"), e a recusa continua vindo do `UNIQUE` sem vazar dado alheio. O callable precisa aceitar `tool_context` (achado do experimento).

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-09 — Literais (AMB-1):
  - (a) `reservar_espaco` entra no especialista `reservas` como `FunctionTool(reservar_espaco, require_confirmation=_reserva_exige_confirmacao)`, com `def _reserva_exige_confirmacao(area: str, data: str, tool_context: ToolContext) -> bool`, que devolve `taxa(area) > 0` lendo a taxa de `dados/areas.json` pelo código.
  - (b) O callable devolve `False` para taxa 0 e para área inválida. Nesses casos o corpo roda na hora: grava a reserva sem taxa ou recusa a área inválida. Cancelar continua sem confirmação.
  - (c) Nova tool `autorizar_visitante(nome: str, data: str, tool_context: ToolContext) -> dict` no especialista `visitantes`, como `FunctionTool(autorizar_visitante, require_confirmation=True)` (sempre pede confirmação). Chama `armazenamento.autorizar_visitante(_apartamento(tool_context), nome, data)` e devolve `{"ok": True, "nome": nome, "data": data}` ou `{"ok": False, "mensagem": <recusa amigável>}` (`ARMAZENAMENTO_OCUPADO` → mesma mensagem de sistema ocupado), sem dado de outro apartamento. Nenhum parâmetro `apartamento`.
  - (d) `reservar_espaco` perde o placeholder "reserva com taxa ainda não disponível" e mantém os retornos atuais, depois da aprovação ou na hora (taxa 0): `{"ok": True, "codigo", "area", "data"}`; `RESERVA_OCUPADA` → `{"ok": False, "mensagem": "data indisponível"}`; `ARMAZENAMENTO_OCUPADO` → mensagem de sistema ocupado. Rationale: Literais explicitados a partir da Option A decidida.

---

## TD-02: `id` exposto na API e reconstrução das pendências da sessão

**Scope:** Backend

**Capability:** Transversal — covers: `confirmacoes_pendentes` lista todas as confirmações pendentes da sessão com `id`, `acao` e `detalhes` (espaço comum e data, ou nome e data), nas respostas de mensagens e de confirmações.; `POST /sessoes/{session_id}/confirmacoes` aceita apenas `id` pendente naquela sessão; `id` inexistente, de outra sessão ou já respondido recebe `409` e nada é executado.; A aprovação funciona com sessão persistida e depois de reiniciar a API.

**Context:** O ADK grava o pedido como function call `adk_request_confirmation` (id `adk-<uuid>`) com o call original em `args.originalFunctionCall` (nome e args: `area`/`data` ou `nome`/`data`). A resposta do cliente é uma `FunctionResponse` de autor `user` com esse mesmo id. Um `id` desconhecido enviado ao Runner faz o processor lançar `ValueError` (→ `500`). Um reenvio é ignorado em silêncio. Por isso a API precisa validar o `id` **antes** de chamar o Runner, contra as pendências **daquela sessão**, e responder `409` sem executar. A lista vale para `/mensagens` e `/confirmacoes` e precisa sobreviver ao reinício (G3).

**Options:**

### Option A: `id` = id do `adk_request_confirmation`; pendências reconstruídas dos eventos da sessão
- Pendente = function call `adk_request_confirmation` nos eventos da sessão sem `FunctionResponse` de autor `user` com o mesmo id.
- `acao` = nome da tool original. `detalhes` = `originalFunctionCall.args` (`{"area","data"}` ou `{"nome","data"}`).
- A rota relê a sessão (`get_session`) antes de validar e depois de rodar, para listar todas as pendentes.
- **Pros:** fonte única, já persistida pelo serviço de sessões (G3 sem esforço extra); `id` de outra sessão some naturalmente (só os eventos desta sessão são lidos); o `id` é exatamente o que o Runner espera, sem tradução; validado no experimento, inclusive depois de reiniciar.
- **Cons:** a varredura percorre todos os eventos a cada requisição (irrelevante no volume do desafio); a API depende do formato do evento do ADK (`adk_request_confirmation`, `originalFunctionCall`), que é contrato público do mecanismo.

### Option B: Tabela própria `confirmacoes` em `condominio.db`
- Depois de cada execução, a API grava (`id` próprio, `session_id`, id do function call, `acao`, `detalhes`, status). A rota valida e marca o status ali.
- **Pros:** `id` com formato próprio; consulta direta, sem varrer eventos; status "negada"/"aprovada" explícito.
- **Cons:** segunda fonte da verdade, escrita fora da transação do ADK: um crash entre os dois bancos deixa a pendência dessincronizada (aceita na tabela, inexistente no ADK, ou o contrário), justamente a armadilha silenciosa do README. Também exige schema novo e tradução de `id` em toda resposta.

### Option C: `id` = id do function call original (da tool), traduzido para o `adk_request_confirmation` ao responder
- Também reconstrói pelos eventos, mas expõe o id do call da tool.
- **Pros:** o id aponta para a ação, não para o pedido.
- **Cons:** é preciso traduzir de volta a cada resposta; nenhum ganho no contrato (o formato do `id` é livre).

**Recommendation:** Option A. A sessão persistida já é a fonte da verdade do mecanismo do ADK; derivar dela a lista e a validação do `409` mantém API e Runner sempre de acordo, inclusive depois do reinício, sem segundo armazenamento.

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-09 — Literais (AMB-2):
  - (a) O `id` exposto na API é o id do function call `adk_request_confirmation` (`adk-<uuid>`), não o do call original da tool.
  - (b) Reconstrução, a partir de `get_session(...).events` em ordem: cada `function_call` com `name == "adk_request_confirmation"` é candidata; sai da lista se algum evento da sessão tiver `function_response` com o mesmo `id` (autor `user`). Candidata sem resposta = pendente; `id` respondido ou ausente da sessão → `409`, sem chamar o Runner.
  - (c) `acao` = `originalFunctionCall.name`, sem tradução (`"reservar_espaco"` ou `"autorizar_visitante"`). `detalhes` = `originalFunctionCall.args` filtrado para `{"area", "data"}` ou `{"nome", "data"}`. Rationale: Literais explicitados a partir da Option A decidida.

---

## TD-03: Devolução da resposta ao Runner e `ResumabilityConfig` do `App`

**Scope:** Backend

**Capability:** Transversal — covers: Aprovar devolve a resposta ao Runner, a execução retoma no agente que pediu a confirmação e a ação executa uma única vez; negar não grava nada.; A aprovação funciona com sessão persistida e depois de reiniciar a API.

**Context:** É a questão em aberto da Fase 03 no `project-plan.md` ("configuração de retomada do `App`"). No ADK 2.15.1, `runner.run_async(new_message=Content(role="user", parts=[Part(function_response=FunctionResponse(id=<id>, name="adk_request_confirmation", response={"confirmed": bool}))]))` encaminha a resposta ao agente que autorou o function call (`find_agent_to_run`). Sem resumability, o `invocation_id` é inferido da própria `FunctionResponse`. Com `ResumabilityConfig(is_resumable=True)`, o Runner retoma a invocação pausada, e a docstring avisa: "at-least-once ... tool call to resume needs to be idempotent". O `INSERT` de visitante não é idempotente (a tabela não tem `UNIQUE`). Nos experimentos de sessoes-agentes e desta fase, o roteamento e a contagem de execuções foram idênticos com e sem resumability.

**Options:**

### Option A: Sem `ResumabilityConfig`; `FunctionResponse` como `new_message`
- O `App` continua como está. A rota monta o `Content` acima com `{"confirmed": <confirmado>}` e roda o Runner, e `resposta` segue sessoes-agentes/TD-08.
- **Pros:** zero configuração nova; foi validada com sessão SQLite e reinício (aprovar 1×, negar 0×, reenvio 0×); não ativa a semântica "at-least-once" de retomada sobre uma tool não idempotente.
- **Cons:** uma invocação que falhar no meio não é "continuada": a sessão segue utilizável (sessoes-agentes/TD-10), mas o morador precisa repetir o pedido.

### Option B: `ResumabilityConfig(is_resumable=True)` no `App`
- Mesma mensagem; o Runner trata a pausa como invocação resumível.
- **Pros:** é o caminho que a documentação de HITL costuma mostrar; permite retomar invocações interrompidas por erro.
- **Cons:** nenhum ganho observado no roteamento; introduz a garantia "at-least-once" na retomada, que poderia duplicar a autorização de visitante e obrigaria a torná-la idempotente; mais uma variável numa combinação que o README descreve como frágil.

**Recommendation:** Option A. O comportamento exigido (retomar no especialista, executar uma vez, negar sem gravar, inclusive depois do reinício) já acontece sem resumability, e ela só traria a semântica "at-least-once" sobre uma tool que grava sem `UNIQUE`.

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-09 — Chamada literal (AMB-3): `runner.run_async(user_id="morador", session_id=<session_id>, new_message=types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(id=<id>, name="adk_request_confirmation", response={"confirmed": <confirmado>}))]))`, sem `invocation_id` (o ADK o infere da `FunctionResponse`, validado no experimento com reinício). Rationale: Literais explicitados a partir da Option A decidida.
- 2026-12-09 — Regra de `resposta` nas rotas de mensagens e de confirmações (AMB-4), substituindo a de sessoes-agentes/TD-08 para as duas: texto do último evento final (`is_final_response()`) com texto de autor `aurora` na invocação; se não houver, texto do último evento final com texto de qualquer agente da invocação (cobre a retomada que começa no especialista e a recusa amigável da perdedora no passo 14); se nenhum, `""`. Rationale: A retomada começa no especialista e não há garantia de evento final de `aurora`.

---

## TD-04: Pendência não respondida quando o morador envia nova mensagem

**Scope:** Backend

**Capability:** Transversal — covers: `confirmacoes_pendentes` lista todas as confirmações pendentes da sessão com `id`, `acao` e `detalhes` (espaço comum e data, ou nome e data), nas respostas de mensagens e de confirmações.; `POST /sessoes/{session_id}/confirmacoes` aceita apenas `id` pendente naquela sessão; `id` inexistente, de outra sessão ou já respondido recebe `409` e nada é executado.

**Context:** O README deixa livre o comportamento de uma nova mensagem com confirmação pendente, "desde que nada execute sem confirmação". Mas a definição de "pendente" alimenta a lista e o `409`, e o caso acontece no fluxo do avaliador: no passo 7, depois da negação, o modelo pode chamar a tool de novo e gerar outra pendência; no passo 8, o morador "repete o pedido" com uma mensagem nova. Se a lista mostra um `id` cuja aprovação não executa, cai-se na armadilha silenciosa. O experimento mostrou que, no ADK 2.15.1, uma pendência antiga aprovada depois de uma mensagem de texto e de um reinício **executa 1×**. Depende de TD-02.

**Options:**

### Option A: Continua pendente até ser respondida
- A regra de TD-02 A vale sem filtro de tempo: toda `adk_request_confirmation` sem resposta do usuário aparece na lista e pode ser aprovada ou negada.
- **Pros:** é a leitura literal de "lista todas as confirmações pendentes da sessão"; nenhuma regra extra; a aprovação tardia funciona (experimento); se duas pendências para a mesma área e data forem aprovadas, o `UNIQUE` grava só uma.
- **Cons:** uma pendência esquecida fica na lista de todas as respostas seguintes da sessão.

### Option B: Expira quando chega nova mensagem de texto
- Só contam como pendentes os pedidos posteriores à última mensagem de texto do morador. Os anteriores saem da lista e recebem `409`, sem chamar o Runner.
- **Pros:** a lista mostra só o que a conversa atual pediu (no passo 8, só a nova confirmação).
- **Cons:** regra a mais na reconstrução; um morador que mande "ok" antes de aprovar perde a pendência; os eventos continuam com um pedido sem resposta, que o ADK descarta da requisição seguinte.

### Option C: A API nega automaticamente as pendências antes de processar a nova mensagem
- A rota envia `confirmed=false` ao Runner para cada pendência e só depois a mensagem nova.
- **Pros:** os eventos ficam "fechados", e a lista, limpa.
- **Cons:** uma execução extra (e chamadas ao modelo) por pendência; uma negação que o morador não deu passa a aparecer nos eventos; mais tempo de resposta.

**Recommendation:** Option A. Cumpre o contrato ao pé da letra, não acrescenta regra e foi verificada (a aprovação tardia executa uma vez; o `UNIQUE` segura duplicatas). A Option B é uma revisão barata se, com o Gemini real, pendências repetidas depois de uma negação poluírem a lista no fluxo do avaliador.

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-09 — Comportamento literal (AMB-5): uma pendência não respondida continua em `confirmacoes_pendentes` e pode ser aprovada ou negada em qualquer momento, mesmo depois de novas mensagens e de reinícios. Se o modelo pedir de novo a mesma ação, surge outra pendência com outro `id`: as duas são listadas e independentes (a reserva duplicada é barrada pelo `UNIQUE`; um visitante aprovado duas vezes grava duas linhas, o que é aceito). A instrução dos especialistas ganha a frase "não repita o pedido de uma ação que já está pendente ou que foi negada, a menos que o morador peça de novo". Isso é só UX: G1 continua no `require_confirmation`. Rationale: Literais explicitados a partir da Option A decidida, com instrução de UX.

---

## TD-05: Aprovações simultâneas em sessões diferentes (passo 14)

**Scope:** Backend

**Capability:** Duas aprovações simultâneas para o mesmo espaço comum e data, em sessões diferentes, respondem `200` e resultam em exatamente uma reserva; a perdedora recebe recusa amigável.

**Context:** Este TD não reabre a exclusividade, que já está decidida no armazenamento: fundacao/TD-04 A (índice parcial `UNIQUE` + `INSERT ... ON CONFLICT DO NOTHING RETURNING`) e http-erros-concorrencia/TD-04 A (`BEGIN IMMEDIATE`, `timeout=5.0`, lock esgotado → `ARMAZENAMENTO_OCUPADO`). Com eles, sai exatamente uma reserva em qualquer ordem. Falta decidir se a API precisa fazer algo a mais para que as **duas** respostas saiam `200` e a perdedora receba a recusa. Fatos conferidos no ADK 2.15.1:
- **Tools síncronas rodam no event loop.** Sem `RunConfig.tool_thread_pool_config`, `_invoke_callable` (`utils/_sync_runner.py`) chama a função diretamente. O thread pool só entra com essa configuração (`agents/run_config.py`, `ToolThreadPoolConfig`), e a API não passa `run_config`. Por isso, as duas `criar_reserva` do passo 14 rodam uma depois da outra no loop do uvicorn, sem disputar o lock do `condominio.db` entre si: o segundo `INSERT` bate no índice e devolve `RESERVA_OCUPADA`. Isso corrige a nota "Herdado" de sessoes-agentes ("tools síncronas rodam em thread pool"), mas a garantia não muda, porque quem decide é o índice.
- **`sessoes.db`.** Cada `append_event` abre uma conexão `aiosqlite` com `timeout=30` s (`_BUSY_TIMEOUT_SECONDS`) e faz `BEGIN IMMEDIATE` + checagem "stale": se o `update_time` do banco for maior que o `last_update_time` do objeto, sai `StaleSessionError`. Em sessões diferentes essa checagem nunca dispara, e os escritores só fazem fila no lock (WAL, transações de milissegundos). Se o lock esgotar os 30 s, sai `sqlite3.OperationalError: database is locked`, que hoje nada captura (o plugin de sessoes-agentes/TD-10 só trata erro do modelo) → `500`.
- **Caminho da recusa até a perdedora.**
  1. A aprovação retoma em `reservas` (TD-03 A) e o `FunctionTool` roda o corpo.
  2. O armazenamento devolve `RESERVA_OCUPADA`, e a tool responde `{"ok": false, "mensagem": "data indisponível"}`, sem código nem apartamento alheio (sessoes-agentes/TD-07).
  3. O especialista termina e `aurora` responde na mesma invocação (experimento de sessoes-agentes, linha `single_turn`). Essa fala vira `resposta` pela regra de sessoes-agentes/TD-08.

  A regra literal de `resposta` na rota de confirmações é o AMB-4 do `validation.md` e não é decidida aqui.
- **Modelo.** As duas retomadas chamam o Gemini ao mesmo tempo. `429`/`503` são absorvidos pelo retry e pelo plugin de sessoes-agentes/TD-10 B, e a resposta continua `200`.
- **Experimento desta fase** (linha S3/S4 com `asyncio.gather`): as duas execuções terminaram sem erro do serviço de sessões e chegaram à tool.

**Fora do escopo, registrado a pedido:** o duplo clique no mesmo `id`. O README diz "Duas respostas simultâneas para a mesma confirmação: o comportamento é livre", e o `project-plan.md` também exclui o caso. O `409` de TD-02 vale para o reenvio **sequencial**. Em dois envios simultâneos na mesma sessão, os dois podem passar pela validação antes de qualquer gravação. Então a checagem "stale" do `append_event` derruba um deles com `StaleSessionError` (`500`). A leitura do código também sugere uma janela estreita em que os dois executariam a tool: a reserva duplicada é barrada pelo `UNIQUE`, o visitante não. Isso não foi exercitado. Se for preciso fechar, um `asyncio.Lock` por `session_id` em volta de validação + execução nas rotas de mensagens e confirmações faz o segundo envio receber `409`. É uma revisão barata, não exigida pelo contrato.

Depende de TD-02 (validação do `id` antes do Runner) e de TD-03 (forma da retomada).

**Options:**

### Option A: Nenhuma serialização na API; a disputa fica no armazenamento herdado
- As rotas rodam o Runner sem lock. A exclusividade vem do índice; `sessoes.db` e `condominio.db` ordenam os escritores com os timeouts que já existem.
- **Pros:** zero código novo; o passo 14 exercita a garantia como o README pede (decide a gravação, não a ordem das requisições); nenhuma requisição espera a outra.
- **Cons:** sobra um caminho teórico até `500`: o lock do `sessoes.db` esgotar os 30 s, o que só acontece se algo de fora segurar o arquivo.

### Option B: A + lock esgotado do `sessoes.db` vira `503`
- O `except` que já existe para `APIError` (rede de segurança de sessoes-agentes/TD-10 B) passa a capturar também `sqlite3.OperationalError` de lock na execução do Runner. Ele responde `503 {"detail": "sistema ocupado, tente de novo"}` nas rotas de mensagens e de confirmações.
- **Pros:** estende ao `sessoes.db` a política de http-erros-concorrencia/TD-04 (lock esgotado nunca vira `500`) ao custo de uma cláusula.
- **Cons:** continua não sendo `200`. Se o lock esgotar depois de a tool gravar, a reserva fica sem o evento da resposta e a pendência volta à lista: aprovar de novo dá "data indisponível", e um visitante seria gravado duas vezes. O cenário é improvável, e o `503` não o desfaz.

### Option C: Lock global (`asyncio.Lock`) em volta de toda execução do Runner
- Uma requisição de mensagens ou de confirmações só roda o Runner depois que a anterior terminar.
- **Pros:** nenhuma escrita concorrente da API no `sessoes.db`; ordem determinística no passo 14; de quebra, fecha o duplo clique.
- **Cons:**
  - A segunda aprovação espera a primeira inteira, com as chamadas ao Gemini (segundos, até ~20 s com backoff), e todos os moradores ficam serializados.
  - O índice continua necessário (a restauração roda em outro processo).
  - O passo 14 deixa de exercitar a disputa no armazenamento, o que contraria o espírito de G5 ("a exclusividade vale no instante da gravação").

**Recommendation:** Option B. A disputa continua decidida pelo índice herdado, e o único acréscimo fecha o último caminho até `500` com a mesma política já adotada para o `condominio.db`. A Option C pagaria latência e serialização por uma garantia que o índice já dá. A verificação real fica para o `/implement`: passo 14 com dois `curl ... &`, repetido algumas vezes, conferindo `200` nas duas respostas, soma de exatamente uma reserva e `resposta` amigável na perdedora.

**Decision:** B

**Libraries:** —

**Revisions:**
- 2026-12-09 — Literais (AMB-6):
  - (a) Captura `sqlite3.OperationalError` cuja mensagem contém `"locked"` ou `"busy"`. Os demais `OperationalError` sobem.
  - (b) Responde `HTTPException(status_code=503, detail="Sistema ocupado, tente de novo em instantes")` (formato de http-erros-concorrencia/TD-02).
  - (c) O `try` envolve o loop `async for` de `runner.run_async` em `POST /sessoes/{session_id}/mensagens` e `POST /sessoes/{session_id}/confirmacoes`, ao lado do `except errors.APIError` que já existe. O `get_session` de validação/listagem fica fora (leitura em WAL não espera lock).
  - (d) Nenhuma serialização é acrescentada: nem lock global, nem por sessão. Rationale: Literais explicitados a partir da Option B decidida.

---

## Decisions Summary

| ID | Scope | Decision | Recommendation | Choice |
|----|-------|----------|---------------|--------|
| TD-01 | Backend | Forma do pedido de confirmação nas tools | A: `require_confirmation` declarativo (callable de taxa na reserva, `True` no visitante) | A |
| TD-02 | Backend | `id` exposto e reconstrução das pendências | A: id do `adk_request_confirmation`, pendências reconstruídas dos eventos da sessão | A |
| TD-03 | Backend | Devolução ao Runner e `ResumabilityConfig` | A: sem resumability; `FunctionResponse` como `new_message` | A |
| TD-04 | Backend | Pendência não respondida com nova mensagem | A: continua pendente até ser respondida | A |
| TD-05 | Backend | Aprovações simultâneas em sessões diferentes | B: sem lock na API; lock esgotado do `sessoes.db` → `503` | B |
