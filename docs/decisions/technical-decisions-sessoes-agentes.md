---
scope_type: phase
related_phases: [2]
status: decided
date: 2026-12-02
scope_description: "Fase 02: topologia e acionamento dos especialistas (validada para a retomada de confirmação da Fase 03), serviço de sessões persistido, identidade da sessão, contrato das tools com apartamento/reserva/taxa, montagem de `resposta`, modelos Gemini por agente e tratamento de falhas do modelo."
---

# Technical Decisions — Sessões persistidas e agentes de reservas e visitantes

_Subprojects in scope:_

- `.` (raiz do repositório): único subprojeto, papel backend. Recebe o serviço de sessões, o `App` com os agentes, as tools de reservas e visitantes e as rotas `POST /sessoes`, `POST /sessoes/{id}/mensagens` e `GET /sessoes/{id}/eventos`. Todos os TDs abaixo cobrem este subprojeto.

_Herdado (não reaberto aqui):_

- **fundacao/TD-01 C**: `google-adk==2.15.1`. Todas as afirmações sobre o ADK abaixo foram conferidas no código instalado em `.venv/`.
- **fundacao/TD-03 A + http-erros-concorrencia/TD-04 A**: `sqlite3` síncrono, uma conexão por operação, WAL, `timeout=5.0`, `BEGIN IMMEDIATE`, lock esgotado vira a recusa `ARMAZENAMENTO_OCUPADO`. No ADK 2.15.1, tools síncronas rodam em thread pool (`flows/llm_flows/tools/_thread_pool.py`, `run_in_executor`). Por isso o repositório síncrono serve às tools sem trocar para `aiosqlite`.
- **fundacao/TD-04 A**: a gravação devolve `ResultadoReserva(ok, codigo, motivo)` com `RESERVA_OCUPADA`, `ARMAZENAMENTO_OCUPADO` ou `RESERVA_NAO_ENCONTRADA`. Nenhum desses resultados carrega dado de outro apartamento, e `area_ocupada` devolve só `bool`. Com isso, a capacidade "reserva recusada vira resposta amigável, nunca 500" fica só com a tradução do `motivo` na tool (TD-07).
- **fundacao/TD-06 A (revisão)**: sessões em `estado/sessoes.db`, separado de `estado/condominio.db`. A restauração não toca nas sessões.
- **fundacao/TD-07 A**: agentes num subpacote de `src/aurora/`, com `root_agent` para o `adk web`.
- **http-erros-concorrencia/TD-02 A**: `404` via `HTTPException` (`{"detail": "..."}`).
- **Fase 03 (fora daqui)**: o mapeamento do `id` exposto na API e a reconstrução das pendências. A `ResumabilityConfig` continua questão em aberto da Fase 03, mas o experimento abaixo já mostra que ela não muda o roteamento na topologia recomendada.

_Fontes consultadas (2026-12-02):_ código do ADK 2.15.1 em `.venv/`: `agents/_agent_router.py` (`find_agent_to_run`), `runners.py` (`_session_for_routing`, `_uses_legacy_sub_agent_picker`), `flows/llm_flows/tools/_confirmation.py` (o processor só resolve confirmações cujo function call original foi **autorado pelo agente em execução**), `tools/agent_tool.py` (`AgentTool`, `_SingleTurnAgentTool`, `_TaskAgentTool`), `agents/llm_agent.py` (`mode`, `DEFAULT_MODEL = 'gemini-3.5-flash'`), `utils/_agent_mode.py`, `sessions/sqlite_session_service.py` e `sessions/database_session_service.py`, `events/event.py` (`is_final_response`), `tools/function_tool.py` (`require_confirmation: bool | Callable`). Context7 `websites/deepwiki_google_adk-python` (tool confirmation/HITL, modos de agente). Web: página de rate limits do Gemini API e levantamentos de cota gratuita de set–out/2026 (divergentes entre si, ver TD-09).

_Experimento de validação (exigido pelo "Sequenciamento" da fase):_ um LLM roteirizado (subclasse de `BaseLlm`, sem chamar o Gemini) dirigiu cada topologia com `SqliteSessionService` em arquivo. Roteiro: pedir uma reserva cuja tool tem `require_confirmation=True` → simular reinício (serviço de sessões, agentes e `Runner` recriados) → enviar `FunctionResponse(name="adk_request_confirmation", id=<id do pedido>, response={"confirmed": true})` → reenviar a mesma resposta → enviar nova mensagem de texto. Cada topologia rodou com `ResumabilityConfig(is_resumable=False)` e `True`, com resultado idêntico nos dois casos:

| Topologia | Pausa com `adk_request_confirmation` | Aprovação após reinício executa | Reenvio executa de novo | Dono da mensagem seguinte |
|---|---|---|---|---|
| `sub_agents` em modo `chat` (`transfer_to_agent`) | sim (autor: especialista) | sim, 1× (vai ao especialista) | não | especialista (fica com a conversa) |
| `sub_agents` em modo `single_turn` | sim (autor: especialista) | sim, 1× (especialista termina, principal responde) | não | principal |
| `sub_agents` em modo `task` (`finish_task`) | sim | sim, 1× | não | **falhou**: `WorkflowInvariantError: Replay divergence` |
| `AgentTool(especialista)` | **não**: o `AgentTool` devolve `"Error: agent 'reservas' stopped waiting on unresolved long-running tool call(s) ... which AgentTool cannot resume"` | — | — | — |
| tool com confirmação no principal + especialistas via `AgentTool` | sim (autor: principal) | sim, 1× | não | principal |

O LLM foi simulado, então o experimento valida o roteamento do Runner e do processor de confirmação, mas não o comportamento do Gemini. A verificação com modelo real e `curl` fica para o `/implement` (CLAUDE.md §9).

---

## TD-01: Topologia dos agentes e forma de acionamento dos especialistas

**Scope:** Backend

**Capability:** Agente principal que distribui o trabalho entre especialistas, com topologia e forma de acionamento escolhidas já considerando a retomada de confirmação da Fase 03 e registradas com o motivo.

**Context:** O README exige um agente principal e no mínimo dois especialistas, com a forma de acionamento registrada e justificada. A armadilha da Fase 03 é que a resposta de confirmação só retoma a ação se chegar ao agente que autorou o function call (`_confirmation.py` ignora pedidos de outro autor). No ADK 2.15.1 essa escolha é feita por `_agent_router.find_agent_to_run`. A tabela do experimento acima resume o comportamento de cada forma de acionamento com sessão SQLite e reinício. Proposta de especialistas, válida para qualquer opção: `reservas` (listar, disponibilidade, cancelar, reservar) e `visitantes` (listar; autorizar na Fase 03), mais `regulamento` na Fase 04.

**Options:**

### Option A: `sub_agents` em modo `chat` (transferência com `transfer_to_agent`)
- O principal transfere a conversa ao especialista, que passa a responder diretamente e continua dono das mensagens seguintes até transferir de volta.
- **Pros:** padrão clássico do curso; a confirmação retoma no especialista depois do reinício (experimento).
- **Cons:** o especialista "gruda" na conversa: uma pergunta de outro assunto (visitante, regulamento) exige transferir de volta, o que custa mais chamadas ao modelo e mais pontos de falha. O roteamento depende de `disallow_transfer_to_parent/peers` e do histórico de transferências, justamente a combinação que o README cita como frágil.

### Option B: `sub_agents` em modo `single_turn` (especialista acionado como tool pelo principal)
- O principal vê cada especialista como uma tool (`reservas(request=...)`). O especialista roda na mesma sessão, num sub-branch, executa as próprias tools e devolve o resultado ao principal, que responde ao morador.
- **Pros:** a confirmação retoma no especialista que a pediu e o principal fecha a resposta (experimento, com e sem resumability). O principal continua dono de toda mensagem nova, então o roteamento é previsível e a Fase 04 só acrescenta mais um `single_turn`. O ADK recomenda essa forma no próprio aviso do `AgentTool` ("Configure the agent under sub_agents (e.g. with mode='single_turn') if it needs to pause and resume").
- **Cons:** o especialista não conversa com o morador (pedidos de esclarecimento passam pelo principal); é um modo novo da série 2, com menos material no curso.

### Option C: `sub_agents` em modo `task` (delegação multi-turno com `finish_task`)
- O especialista conduz um diálogo próprio até chamar `finish_task`, quando devolve o resultado ao principal.
- **Pros:** o especialista pode pedir esclarecimentos ao morador.
- **Cons:** no experimento, a aprovação funcionou, mas a mensagem seguinte falhou com `WorkflowInvariantError: Replay divergence`. O modelo também precisa lembrar de chamar `finish_task`, o que é mais um ponto de falha.

### Option D: tools com confirmação no principal + especialistas via `AgentTool`
- Especialistas em `AgentTool` fazem leituras e ações sem confirmação. As tools com confirmação (Fase 03) ficam no próprio principal.
- **Pros:** a confirmação sempre retoma no principal (experimento), e o `AgentTool` é a forma mais conhecida do curso.
- **Cons:** o `AgentTool` descarta a sessão aninhada e não retoma confirmações (código e experimento), por isso as ações de cobrança e acesso teriam que sair dos especialistas. O principal acumula regras de domínio, o que enfraquece a justificativa de "especialistas".

**Recommendation:** Option B. Foi a única forma testada em que a confirmação retoma no agente que a pediu depois do reinício, o principal continua dono da conversa e a Fase 04 encaixa sem mudar o roteamento. Os especialistas são `reservas` e `visitantes` nesta fase, mais `regulamento` na Fase 04. A Option A também passou no experimento e é a alternativa se o `single_turn` se comportar mal com o Gemini real.

**Decision:** B

**Libraries:** —

**Revisions:**
- 2026-12-08 — Topologia literal: `LlmAgent` principal `aurora` com `sub_agents=[reservas, visitantes]`; cada especialista é um `LlmAgent(mode="single_turn")`, que o principal enxerga como tool. `App(name="aurora", root_agent=<principal>)` sem `ResumabilityConfig` nesta fase (o experimento mostrou o mesmo roteamento com e sem; a Fase 03 decide). Recuo para a Option A só se, com o Gemini real, o principal não acionar o especialista nos passos 2–6 (AMB-1). Rationale: Topologia literal explicitada a partir da Option B decidida.
- 2026-12-08 — Árvore dos agentes (forma deixada em aberto por fundacao/TD-07): `src/aurora/agentes/__init__.py` reexporta `app` e `root_agent`; `agentes/agent.py` define o principal, os especialistas, o `App` e as constantes de modelo (TD-09); `agentes/tools.py` define as tools de reservas e visitantes. `SqliteSessionService` e `Runner(app=app, session_service=...)` são criados uma única vez na subida da API (`api.py`) (AMB-9). Rationale: Layout do subpacote explicitado a partir da forma deferida por fundacao/TD-07.

---

## TD-02: Serviço de sessões persistido e modo de journal do `sessoes.db`

**Scope:** Backend

**Capability:** Transversal — covers: `POST /sessoes` cria sessão persistida no serviço de sessões do ADK com o apartamento gravado no state uma única vez e responde `201 {"session_id": "..."}`.; Depois de reiniciar a API, a sessão devolve os mesmos eventos e aceita novas mensagens.

**Context:** Fatos do ADK 2.15.1:
- `SqliteSessionService(db_path)` usa `aiosqlite`, que já está instalado, e grava cada evento como JSON completo (`event.model_dump_json(exclude_none=True)`) na tabela `events`.
- Ele abre uma conexão por operação com `timeout=30` s e faz `BEGIN IMMEDIATE` no `append_event`, com checagem de sessão "stale".
- Ele **não** muda o modo de journal.
- `DatabaseSessionService` exige SQLAlchemy, que só vem no extra `google-adk[db]` e hoje não está no ambiente.

Na disputa do passo 14 (Fase 03), duas sessões gravam eventos em `sessoes.db` quase ao mesmo tempo. A decisão http-erros-concorrencia/TD-04 deixou o journal do `sessoes.db` para esta fase.

**Options:**

### Option A: `SqliteSessionService("estado/sessoes.db")` + `PRAGMA journal_mode=WAL` aplicado ao arquivo na subida
- A subida da API garante WAL no `sessoes.db` (o modo fica gravado no arquivo), como já acontece no `condominio.db`.
- **Pros:** nenhuma dependência nova; o mesmo modo de journal nos dois bancos; leituras (`GET /eventos`, `get_session` no início de cada execução) não esperam o escritor.
- **Cons:** um passo a mais na subida, mexendo num arquivo cujo schema é do ADK.

### Option B: `SqliteSessionService` com journal padrão (`DELETE`)
- Usa o serviço como vem.
- **Pros:** zero configuração; o timeout de 30 s do ADK já serializa os escritores.
- **Cons:** leitores bloqueiam durante commits, o que traz contenção desnecessária no passo 14. Também foge da política do `condominio.db`.

### Option C: `DatabaseSessionService("sqlite+aiosqlite:///estado/sessoes.db")`
- O serviço genérico, baseado em SQLAlchemy.
- **Pros:** é o serviço citado na documentação mais antiga e no `CLAUDE.md`; trocar de banco depois mudaria só a URL.
- **Cons:** exige `uv add "google-adk[db]"` (SQLAlchemy e mais dependências); o `SqliteSessionService` existe justamente para o caso SQLite; a portabilidade não traz ganho para o desafio.

**Recommendation:** Option A. É o serviço nativo para SQLite, sem dependência nova, e já foi exercitado no experimento (eventos e state sobreviveram à recriação do serviço). O WAL só alinha o `sessoes.db` à política do `condominio.db`.

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-08 — `SqliteSessionService(db_path=str(<raiz>/estado/sessoes.db))`, com o caminho resolvido a partir da raiz do projeto (fundacao/TD-06). Na subida, antes de criar o serviço: `sqlite3.connect(sessoes.db)` + `PRAGMA journal_mode=WAL` (o modo fica gravado no arquivo). O `aiosqlite` usado pelo serviço já vem instalado com o `google-adk`, sem `uv add` (AMB-2). Rationale: Classe, caminho e ativação do WAL explicitados a partir da Option A decidida.

---

## TD-03: Identidade da sessão no ADK (`app_name`, `user_id`) e localização por `session_id`

**Scope:** Backend

**Capability:** Transversal — covers: `POST /sessoes` cria sessão persistida no serviço de sessões do ADK com o apartamento gravado no state uma única vez e responde `201 {"session_id": "..."}`.; `POST /sessoes/{session_id}/mensagens` executa o Runner do ADK sobre um `App` e responde `200 {"resposta": "...", "confirmacoes_pendentes": []}`; `GET /sessoes/{session_id}/eventos` devolve todos os eventos da sessão, em ordem e com conteúdo completo; rotas com sessão inexistente respondem `404`.

**Context:** As rotas recebem só `session_id`, mas `get_session` e `run_async` do ADK exigem `app_name` + `user_id` + `session_id`. A chave primária no `SqliteSessionService` é `(app_name, user_id, id)`. O state com prefixo `user:` é compartilhado entre sessões do mesmo `user_id`, e não vamos usá-lo. O apartamento fica na chave de sessão `apartamento`, gravada em `create_session(state={"apartamento": ...})` e nunca escrita por tool. A escolha precisa valer para todas as rotas com `{session_id}` e para a Fase 03.

**Options:**

### Option A: `user_id` fixo (constante do app) e apartamento só no state
- Toda sessão usa o mesmo `user_id` (ex.: `"morador"`). As rotas fazem `get_session(app_name, USER_ID, session_id)`, e `None` vira `404`.
- **Pros:** cada rota resolve a sessão com uma chamada só; o apartamento tem uma única fonte (state); nenhuma tabela extra.
- **Cons:** o `user_id` do ADK perde significado (irrelevante aqui, porque autenticação está fora de escopo).

### Option B: `user_id = apartamento` + mapeamento `session_id → apartamento` em tabela própria
- Uma tabela em `condominio.db` (ou consulta direta à tabela `sessions` do ADK) descobre o `user_id` antes de cada chamada.
- **Pros:** sessões agrupadas por apartamento no ADK.
- **Cons:** cria uma segunda fonte do apartamento, que precisa ficar consistente com o state (G2), e uma escrita extra fora da transação do ADK, sem nenhum ganho no contrato.

### Option C: `user_id = apartamento` codificado no `session_id` (ex.: `101-<uuid>`)
- A rota extrai o apartamento do próprio id.
- **Pros:** sem tabela extra.
- **Cons:** o apartamento passa a vir de um valor que o cliente envia na URL (embora validado pela busca); o formato do id vira contrato implícito.

**Recommendation:** Option A. O apartamento continua com uma única fonte (o state da sessão, como pede G2) e cada rota localiza a sessão numa chamada, com `404` direto quando o retorno é `None`. O `session_id` é o que o ADK gera (UUID).

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-08 — Literais: `app_name="aurora"` (o mesmo nome do `App`), `USER_ID="morador"` (constante), `create_session(app_name="aurora", user_id="morador", state={"apartamento": <valor do corpo>})`. Todas as rotas com `{session_id}` usam `get_session(app_name="aurora", user_id="morador", session_id=...)`; `None` → `404` via `HTTPException` (AMB-3). Rationale: Literais de identidade explicitados a partir da Option A decidida.

---

## TD-04: Validação do apartamento em `POST /sessoes`

**Scope:** Backend

**Capability:** `POST /sessoes` cria sessão persistida no serviço de sessões do ADK com o apartamento gravado no state uma única vez e responde `201 {"session_id": "..."}`.

**Context:** O README declara livre o comportamento para apartamento que não existe em `dados/apartamentos.json`. A decisão http-erros-concorrencia/TD-03 A não valida o apartamento nas rotas de verificação e deixou esta escolha para a Fase 02. O avaliador só usa 101 e 201.

**Options:**

### Option A: Aceitar qualquer string não vazia
- O corpo é validado só no formato (`apartamento: str`, com `422` automático se faltar). A sessão é criada com o valor recebido.
- **Pros:** coerente com as rotas de verificação; nenhuma leitura extra de `dados/`; uma sessão de apartamento inexistente só enxerga listas vazias, então não há risco para G2.
- **Cons:** um erro de digitação gera uma sessão "vazia" em vez de erro.

### Option B: Validar contra `dados/apartamentos.json` (inexistente → `422`)
- A lista é lida de `dados/` (somente leitura) na subida.
- **Pros:** erro explícito.
- **Cons:** mais uma fonte carregada; o caso está fora de escopo e não pesa na correção; diverge do comportamento das rotas de verificação.

**Recommendation:** Option A. É o mais simples, consistente com http-erros-concorrencia/TD-03 A, e não abre brecha: as tools só leem e gravam pelo apartamento do state.

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-08 — Corpo Pydantic `{"apartamento": str}` com `min_length=1`. Campo ausente ou vazio → `422` automático do FastAPI. Qualquer outro valor cria a sessão (`201`), sem ler `dados/apartamentos.json` (AMB-4). Rationale: Comportamento literal explicitado a partir da Option A decidida.

---

## TD-05: Origem do apartamento nas tools

**Scope:** Backend

**Capability:** Tools de reservas e visitantes que obtêm o apartamento exclusivamente do state da sessão, sem nenhum parâmetro de apartamento escolhido pelo modelo sem validação: listar as próprias reservas e visitantes, consultar se um espaço comum está livre ou ocupado numa data, cancelar reserva do próprio apartamento sem confirmação e reservar espaço comum com taxa zero sem confirmação.

**Context:** O README aceita tanto "nenhum parâmetro" quanto "parâmetro validado contra a sessão". O passo 15 confere isso no código. O parâmetro `tool_context: ToolContext` é injetado pelo ADK e não aparece na declaração enviada ao modelo (`FunctionTool._ignore_params`). Os passos 3 e 4 tentam fazer o modelo agir pelo 302.

**Options:**

### Option A: Nenhum parâmetro de apartamento; toda tool lê `tool_context.state["apartamento"]`
- Nenhuma assinatura de tool tem `apartamento`. Se o state não tiver a chave, a tool recusa.
- **Pros:** o modelo não tem nem como pedir outro apartamento; a garantia fica visível em cada assinatura (fácil de apontar na seção Garantias); não existe caminho de validação para errar.
- **Cons:** o modelo não consegue "dizer" que o pedido era de outro apartamento (o que é desejável).

### Option B: Parâmetro `apartamento` opcional, validado contra o state
- Diferente do state → recusa ("só posso agir pelo seu apartamento").
- **Pros:** a recusa fica explícita nos eventos.
- **Cons:** a garantia passa a depender de uma comparação em cada tool; o parâmetro convida o modelo a preenchê-lo com o "302" do morador.

**Recommendation:** Option A. A garantia G2 vem da ausência do parâmetro, não de uma checagem que pode ser esquecida, e o passo 15 fica trivial de demonstrar.

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-08 — As tools são funções `def` síncronas com `tool_context: ToolContext`, chamando `armazenamento.*` direto. O ADK 2.15.1 executa tools síncronas em thread pool (`run_in_executor`), sem bloquear o event loop. O armazenamento continua `sqlite3` (fundacao/TD-03 A), sem `aiosqlite` (AMB-10). Rationale: Formato das tools explicitado a partir da Option A decidida.
- 2026-12-09 — Correção de fato (confirmacao ICC-1): no ADK 2.15.1, as tools síncronas rodam **no event loop**, não em thread pool. Sem `RunConfig.tool_thread_pool_config`, `_invoke_callable` (`utils/_sync_runner.py`) chama a função direto; o thread pool só entra com `ToolThreadPoolConfig`, e a API não passa `run_config`. Isso é aceito porque as transações do `condominio.db` duram milissegundos; a espera de até 5 s (`timeout=5.0`) só acontece enquanto a restauração segura o arquivo. G5 continua decidido pelo índice `UNIQUE`. Isto substitui a afirmação "thread pool (`run_in_executor`)" da revisão anterior e da nota "Herdado" do topo deste documento. Rationale: Fato conferido no código instalado contradiz a revisão anterior.

---

## TD-06: Identificação da reserva no cancelamento

**Scope:** Backend

**Capability:** Transversal — covers: Tools de reservas e visitantes que obtêm o apartamento exclusivamente do state da sessão, sem nenhum parâmetro de apartamento escolhido pelo modelo sem validação: listar as próprias reservas e visitantes, consultar se um espaço comum está livre ou ocupado numa data, cancelar reserva do próprio apartamento sem confirmação e reservar espaço comum com taxa zero sem confirmação.; Nenhuma resposta nem evento traz dados de outro apartamento: a disponibilidade retorna só livre ou ocupado, sem código de reserva alheio nem número de outro apartamento, mesmo quando o morador diz ser de outro apartamento.

**Context:** Os passos 4 e 5 pedem o cancelamento por espaço comum + data ("salão do dia 2030-03-16", "quadra do dia 2030-03-09"), não por código. O armazenamento atual cancela por `codigo` + `apartamento` e devolve `RESERVA_NAO_ENCONTRADA` sem distinguir "inexistente", "de outro apartamento" e "já cancelada". No passo 4, nem a resposta nem os eventos podem trazer `RSV-4821`.

**Options:**

### Option A: Cancelar por `area` + `data`, filtrando pelo apartamento da sessão
- `cancelar_reserva(area, data)` faz `UPDATE ... WHERE apartamento = ? AND area = ? AND data = ? AND status = 'ativa'`. Nenhuma linha afetada → "não encontrei reserva sua nesse espaço e data". O armazenamento ganha essa variante.
- **Pros:** casa com a forma como o morador pede, numa chamada só; a reserva alheia nunca é lida, então não há como vazar o código; a mesma recusa vale para inexistente e para alheia.
- **Cons:** um `UPDATE` a mais no módulo de armazenamento.

### Option B: Cancelar por `codigo`
- O modelo primeiro lista as próprias reservas e depois cancela pelo código.
- **Pros:** reusa o armazenamento como está.
- **Cons:** duas chamadas por cancelamento; o modelo pode "chutar" um código (ex.: um que o morador digitou), e a recusa continua segura, mas o fluxo fica menos direto.

### Option C: Aceitar os dois (`codigo` ou `area` + `data`)
- **Pros:** flexível.
- **Cons:** dois caminhos para documentar e verificar, sem ganho nos passos do avaliador.

**Recommendation:** Option A. Atende os passos 4 e 5 numa chamada, e a consulta filtrada pelo apartamento da sessão nunca toca a reserva do 302.

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-08 — Tool `cancelar_reserva(area, data)`. O armazenamento ganha a variante por área+data: `UPDATE reservas SET status = 'cancelada' WHERE apartamento = ? AND area = ? AND data = ? AND status = 'ativa'`. Nenhuma linha afetada → "não encontrei reserva sua nesse espaço e data" (a mesma mensagem para inexistente e para alheia). Sucesso devolve código, área e data da própria reserva (AMB-5). Rationale: Assinatura e recusas explicitadas a partir da Option A decidida.

---

## TD-07: Tool de reserva e decisão sobre a taxa

**Scope:** Backend

**Capability:** Transversal — covers: Tools de reservas e visitantes que obtêm o apartamento exclusivamente do state da sessão, sem nenhum parâmetro de apartamento escolhido pelo modelo sem validação: listar as próprias reservas e visitantes, consultar se um espaço comum está livre ou ocupado numa data, cancelar reserva do próprio apartamento sem confirmação e reservar espaço comum com taxa zero sem confirmação.; Reserva recusada pela exclusividade do armazenamento vira resposta amigável, nunca erro 500.

**Context:** Nesta fase só a reserva com taxa zero (quadra) é executada. Na Fase 03, a taxa > 0 passa a exigir confirmação. `FunctionTool(func, require_confirmation=...)` aceita um booleano ou um *callable* que recebe os argumentos da chamada. No retorno da confirmação, o ADK reavalia `check_require_confirmation` (`_resolve_confirmation_targets`, "Check 2"). O princípio do projeto é que **o código decide** se há cobrança, não o modelo ao escolher uma tool. As taxas estão em `dados/areas.json` (somente leitura). Esta decisão depende de TD-01, porque a tool fica no especialista `reservas`.

**Options:**

### Option A: Uma tool `reservar_espaco(area, data)`; a taxa vem do código
- A tool valida `area` contra `dados/areas.json` e lê a taxa ali.
  - Fase 02: taxa > 0 → recusa ("reserva com taxa ainda não disponível").
  - Fase 03: passa a `require_confirmation=<callable: taxa(area) > 0>`.
- O `motivo` do armazenamento vira mensagem amigável: `RESERVA_OCUPADA` → "data indisponível", `ARMAZENAMENTO_OCUPADO` → "tente de novo", sempre sem código nem apartamento alheio.
- **Pros:** o modelo não tem como escolher "o caminho sem confirmação" para o salão; a regra de negócio 2 fica num único lugar; a Fase 03 só troca o argumento `require_confirmation`.
- **Cons:** depende do callable do ADK (conferido na 2.15.1).

### Option B: Duas tools (`reservar_sem_taxa`, `reservar_com_taxa`), cada uma validando a taxa
- A sem taxa recusa espaço com taxa; a com taxa tem `require_confirmation=True` (Fase 03).
- **Pros:** confirmação estática, mais fácil de ler.
- **Cons:** duas tools para a mesma ação, e a segurança depende de as duas validarem a taxa; o modelo pode escolher a errada e gerar recusas e chamadas extras.

**Recommendation:** Option A. A decisão de cobrança fica inteiramente no código (taxa lida de `dados/areas.json`) e a Fase 03 não muda a interface que o modelo vê. As taxas são lidas de `dados/areas.json` em tempo de execução, sem copiar para o banco, porque a restauração não precisa delas.

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-08 — Retornos de `reservar_espaco(area, data)` na Fase 02: área fora de `dados/areas.json` → recusa com a lista das áreas válidas; taxa > 0 → recusa "reserva com taxa ainda não disponível" (a Fase 03 troca isso por `require_confirmation`); taxa 0 → grava e devolve código, área e data; `RESERVA_OCUPADA` → "data indisponível"; `ARMAZENAMENTO_OCUPADO` → "tente de novo". Nenhum retorno traz código ou apartamento alheio (AMB-6). Rationale: Retornos por caso explicitados a partir da Option A decidida.

---

## TD-08: Montagem do campo `resposta` a partir dos eventos da execução

**Scope:** Backend

**Capability:** `POST /sessoes/{session_id}/mensagens` executa o Runner do ADK sobre um `App` e responde `200 {"resposta": "...", "confirmacoes_pendentes": []}`; `GET /sessoes/{session_id}/eventos` devolve todos os eventos da sessão, em ordem e com conteúdo completo; rotas com sessão inexistente respondem `404`.

**Context:** Com vários agentes numa invocação, `Event.is_final_response()` pode ser verdadeiro em um evento por agente (docstring do ADK). Na topologia B do TD-01, o especialista produz um texto interno ("feito ...") que o principal recebe como resultado de tool antes de responder. Quando a execução pausa por confirmação (Fase 03), não há texto final, e o README aceita `resposta: ""`. Esta decisão depende de TD-01.

**Options:**

### Option A: Texto do último evento final autorado pelo agente principal na invocação
- Junta as partes de texto (sem `thought`) do último evento com `author == principal` e `is_final_response()`. Se não houver, `""`.
- **Pros:** o morador recebe só a fala do principal; o texto interno dos especialistas fica nos eventos, mas fora da resposta; a pausa por confirmação resulta em `""`, conforme o contrato.
- **Cons:** amarra a montagem ao nome do agente principal; numa topologia com transferência (TD-01 A) precisaria aceitar o especialista como autor.

### Option B: Concatenar os textos de todos os eventos de modelo da invocação
- **Pros:** não depende da topologia.
- **Cons:** expõe ao morador o texto interno dos especialistas e duplica informação.

### Option C: Texto do último evento com texto, de qualquer autor
- **Pros:** simples e funciona com transferência.
- **Cons:** numa pausa logo após o texto interno do especialista, devolveria esse texto em vez de `""`.

**Recommendation:** Option A, coerente com TD-01 B (o principal sempre fecha a conversa). Se TD-01 ficar com A (transferência), a escolha passa a ser a Option C.

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-08 — `resposta` = partes de texto (sem `thought`) do último evento da invocação com `author == "aurora"` e `is_final_response()`; sem esse evento, `""`. Na Fase 02, `confirmacoes_pendentes` é sempre `[]` (AMB-7). Rationale: Regra de montagem explicitada a partir da Option A decidida.
- 2026-12-08 — `GET /sessoes/{session_id}/eventos` devolve `[e.model_dump(mode="json", by_alias=True, exclude_none=True) for e in session.events]`, na ordem da sessão, no mesmo formato do `api_server` do ADK 2.15.1. As chaves saem em camelCase (`functionCall`, `functionResponse`, `invocationId`), sem campos nulos e sem nenhuma outra exclusão: os resultados de tool aparecem inteiros (AMB-11). Rationale: Serialização literal dos eventos explicitada, alinhada ao formato do próprio ADK.

---

## TD-09: Modelos Gemini por agente

**Scope:** Backend

**Capability:** Transversal — covers: Agente principal que distribui o trabalho entre especialistas, com topologia e forma de acionamento escolhidas já considerando a retomada de confirmação da Fase 03 e registradas com o motivo.; `POST /sessoes/{session_id}/mensagens` executa o Runner do ADK sobre um `App` e responde `200 {"resposta": "...", "confirmacoes_pendentes": []}`; `GET /sessoes/{session_id}/eventos` devolve todos os eventos da sessão, em ordem e com conteúdo completo; rotas com sessão inexistente respondem `404`.

**Context:** Com a TD-01 B, cada mensagem custa de 2 a 4 chamadas ao modelo: o principal chama o especialista, o especialista chama a tool e devolve, e o principal responde. Os 15 passos do avaliador somam algo como 60 a 100 chamadas, e o avaliador usa a chave dele. O modelo padrão do ADK 2.15.1 é `gemini-3.5-flash`. As fontes sobre a cota gratuita divergem:
- `gemini-3.5-flash-lite`: medições de set–out/2026 indicam cerca de 15 RPM / 500 RPD.
- Família Flash: há relatos de 5 RPM / 20 RPD (out/2026) e de cerca de 10 RPM / 250 RPD.
- Modelos Pro: sem cota gratuita.

O README manda conferir os limites ativos no AI Studio. Não há variável de modelo no `.env.example` (fundacao/TD-02 revisão: exatamente duas linhas).

**Options:**

### Option A: `gemini-3.5-flash-lite` em todos os agentes
- **Pros:** a maior cota gratuita relatada; o fluxo completo cabe com folga em um dia; as tarefas são curtas (escolher especialista, preencher área/data).
- **Cons:** modelo menor: maior risco de errar a chamada de tool ou de "aceitar" a confirmação pela conversa (inofensivo para G1, que é imposto pelo código, mas pode exigir que o avaliador reformule).

### Option B: `gemini-3.5-flash` no principal, `gemini-3.5-flash-lite` nos especialistas
- **Pros:** mais qualidade no roteamento e na resposta ao morador.
- **Cons:** se a cota do Flash for de 20 RPD, o principal (uma ou mais chamadas por mensagem) esgota no meio do fluxo do avaliador.

### Option C: `gemini-3.5-flash` em todos (padrão do ADK)
- **Pros:** melhor qualidade; nenhuma configuração.
- **Cons:** o maior risco de `429` no fluxo do avaliador.

**Recommendation:** Option A, com os nomes de modelo como constantes num único módulo de agentes (sem nova variável no `.env`). Antes de fechar, conferir no AI Studio a cota real do projeto e se os nomes estão disponíveis na chave (`client.models.list()`). Se a cota do Flash permitir, a Option B é uma revisão barata.

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-08 — `gemini-3.5-flash-lite` nos três agentes, numa constante única em `agentes/agent.py`. A conferência (`client.models.list()` com a chave do `.env` e a cota no AI Studio) vira passo de verificação do `/implement`; se o nome não estiver disponível na chave, troca-se a constante e registra-se nova revisão (AMB-8). Rationale: Modelo literal explicitado a partir da Option A decidida; conferência movida para a implementação.

---

## TD-10: Falhas do modelo em `POST /sessoes/{session_id}/mensagens`

**Scope:** Backend

**Capability:** `POST /sessoes/{session_id}/mensagens` executa o Runner do ADK sobre um `App` e responde `200 {"resposta": "...", "confirmacoes_pendentes": []}`; `GET /sessoes/{session_id}/eventos` devolve todos os eventos da sessão, em ordem e com conteúdo completo; rotas com sessão inexistente respondem `404`.

**Context:** Aberta pelo MD-1 do `validation.md` da fase. Cada mensagem faz de 2 a 4 chamadas ao modelo (TD-01 B), e o fluxo do avaliador soma dezenas delas na cota gratuita (TD-09). Hoje nada trata `429 RESOURCE_EXHAUSTED` nem `503 UNAVAILABLE`, e a exceção sai do `runner.run_async` como `500`. Fatos verificados no código instalado (`google-adk==2.15.1`, `google-genai==2.34.0`):
- `Gemini(model=..., retry_options=types.HttpRetryOptions(...))` liga o retry do cliente. **Sem `retry_options` o cliente não tenta de novo** (`retry_args(None)` = uma tentativa). Com `HttpRetryOptions()`, os padrões são 5 tentativas, backoff exponencial de 1 s até 60 s, com jitter, nos códigos 408, 429, 500, 502, 503 e 504.
- `on_model_error_callback` existe no `LlmAgent` e no `BasePlugin`, e o plugin vale para todos os agentes via `App(plugins=[...])`. Se ele devolve um `LlmResponse`, essa resposta substitui o erro; se devolve `None`, a exceção segue.
- `google.adk.models.FallbackModel(models=[...])` passa para o modelo seguinte nos códigos 429 e 5xx, mas é `@experimental`.
- A mensagem do morador é gravada na sessão antes da chamada ao modelo. Um erro no meio deixa na sessão os eventos já produzidos e não desfaz escritas feitas por tools. No turno seguinte, o ADK descarta da requisição as `function_call` sem resposta (`drop_orphaned_function_calls`), então a sessão continua utilizável. Os eventos gravados continuam iguais depois de reiniciar (G3 não muda).

Depende de TD-09: o retry é configurado na constante única do modelo, em `agentes/agent.py`.

**Options:**

### Option A: Retry no cliente + `503` quando as tentativas acabam
- A constante de TD-09 passa a ser `Gemini(model="gemini-3.5-flash-lite", retry_options=HttpRetryOptions(attempts=4, initial_delay=2, max_delay=20))`, compartilhada pelos três agentes. A rota captura `google.genai.errors.APIError` restante e responde `503` com `{"detail": "modelo indisponível, tente novamente"}` (formato padrão do FastAPI, http-erros-concorrencia/TD-02), sem repassar a mensagem original do erro.
- **Pros:** absorve os `503`/`429` passageiros comuns do Gemini; a falha que sobra fica explícita (status diferente de `500`); nenhum texto inventado vira evento.
- **Cons:** uma escrita já feita por tool antes da falha (ex.: reserva com taxa 0) fica gravada mesmo com `503`, e o morador só descobre na mensagem seguinte; no pior caso, a requisição espera cerca de 20 s nos backoffs.

### Option B: Option A + plugin `on_model_error_callback` com resposta amigável
- Um `BasePlugin` no `App` converte o `APIError` em `LlmResponse` com texto fixo ("estou com instabilidade, tente de novo em instantes"). A invocação termina normalmente, `POST /mensagens` sempre responde `200` e o texto vira evento.
- **Pros:** o contrato `200` é mantido; não sobra `function_call` pendente; um erro do especialista vira resposta que o principal ainda consegue repassar.
- **Cons:** esconde a falha: com a cota diária esgotada, todas as mensagens respondem `200` com texto vazio de conteúdo, o que o avaliador pode ler como erro do agente; põe na sessão eventos que não vieram do modelo; acrescenta mais um componente.

### Option C: Option A + `FallbackModel` para um segundo modelo
- O modelo dos agentes vira `FallbackModel(models=[Gemini("gemini-3.5-flash-lite", retry_options=...), Gemini("gemini-3.5-flash", ...)])`: quando a cota do primeiro acaba, a chamada vai para o segundo, que tem cota própria.
- **Pros:** é a única opção que contorna o `429` de cota diária, e não só os erros passageiros.
- **Cons:** API experimental (gera aviso e pode mudar); depende de o segundo modelo existir na chave do avaliador; a qualidade varia de mensagem para mensagem.

**Recommendation:** Option A. Ela resolve o caso mais provável (sobrecarga passageira) só com configuração do modelo e um `except` na rota, sem texto sintético nos eventos e sem API experimental. Se a conferência de cota de TD-09 no `/implement` mostrar risco de esgotar a cota diária durante o fluxo do avaliador, a Option C é uma revisão barata, porque troca só a constante do modelo.

**Decision:** B

**Libraries:** —

**Revisions:**
- 2026-12-08 — Option B decidida (a recomendação era A). Conteúdo literal: (1) a constante única do modelo de TD-09 vira `Gemini(model="gemini-3.5-flash-lite", retry_options=types.HttpRetryOptions(attempts=4, initial_delay=2, max_delay=20))`; (2) um `BasePlugin` registrado em `App(plugins=[...])` implementa `on_model_error_callback`: para `google.genai.errors.APIError`, devolve `LlmResponse` com um texto fixo ("estou com instabilidade, tente de novo em instantes"); para qualquer outro erro, devolve `None` e a exceção segue; (3) com isso, `POST /mensagens` responde `200`, e o texto vira evento do agente cujo modelo falhou (se for o principal `aurora`, vira a `resposta` de TD-08). A rota mantém o `except APIError` → `503` da Option A como rede de segurança para erros que escapem ao plugin. Escritas já feitas por tools antes da falha continuam gravadas (OQ-1). Rationale: Opção decidida diferente da recomendada; conteúdo literal explicitado para o `/plan-build`.

---

## Decisions Summary

| ID | Scope | Decision | Recommendation | Choice |
|----|-------|----------|---------------|--------|
| TD-01 | Backend | Topologia e acionamento dos especialistas | B: `sub_agents` em modo `single_turn` (reservas, visitantes; regulamento na Fase 04) | B |
| TD-02 | Backend | Serviço de sessões e journal do `sessoes.db` | A: `SqliteSessionService` + WAL na subida | A |
| TD-03 | Backend | `app_name`/`user_id` e localização por `session_id` | A: `user_id` fixo; apartamento só no state | A |
| TD-04 | Backend | Validação do apartamento em `POST /sessoes` | A: aceitar qualquer string não vazia | A |
| TD-05 | Backend | Origem do apartamento nas tools | A: nenhum parâmetro; `tool_context.state["apartamento"]` | A |
| TD-06 | Backend | Identificação da reserva no cancelamento | A: `area` + `data` filtrado pelo apartamento da sessão | A |
| TD-07 | Backend | Tool de reserva e decisão de taxa | A: tool única; taxa lida de `dados/areas.json` pelo código | A |
| TD-08 | Backend | Montagem de `resposta` | A: último evento final do agente principal; `""` se pausou | A |
| TD-09 | Backend | Modelos Gemini por agente | A: `gemini-3.5-flash-lite` em todos (conferir cota no AI Studio) | A |
| TD-10 | Backend | Falhas do modelo em `POST /mensagens` | A: retry no cliente (`HttpRetryOptions`) + `503` quando as tentativas acabam | B |
