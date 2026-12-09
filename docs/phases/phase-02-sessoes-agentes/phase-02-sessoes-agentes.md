---
kind: phase
name: phase-02-sessoes-agentes
sources_mtime:
  docs/phases/phase-02-sessoes-agentes/context.md: "2026-12-08T01:01:23.936115803-03:00"
  docs/decisions/technical-decisions-sessoes-agentes.md: "2026-12-08T00:59:58.883020250-03:00"
---

# Phase 02 — Sessões persistidas e agentes de reservas e visitantes

## Objective

Entregar o serviço de sessões persistido (`SqliteSessionService` em `estado/sessoes.db`), a definição do `App` com o agente principal `aurora` e os especialistas `reservas` e `visitantes`, as tools de reservas e visitantes que obtêm o apartamento exclusivamente do state da sessão, e as rotas `POST /sessoes`, `POST /sessoes/{session_id}/mensagens` e `GET /sessoes/{session_id}/eventos` — de modo que nenhuma resposta nem evento traga dados de outro apartamento, reserva recusada pela exclusividade vire resposta amigável (nunca `500`) e, depois de reiniciar a API, a sessão devolva os mesmos eventos e aceite novas mensagens.

---

## Step Implementations

### SI-02.1 — Estender o armazenamento com cancelamento por área+data e catálogo de áreas

**Description:** Dá às tools da Fase 02 as duas operações que ainda faltam no armazenamento: cancelar a reserva do próprio apartamento pela área+data (sem o modelo precisar conhecer código) e ler as taxas das áreas direto de `dados/areas.json`.

**Technical actions:**

1. Adicionar em `src/aurora/armazenamento.py` a função `cancelar_reserva_por_area_data(apartamento: str, area: str, data: str) -> ResultadoReserva`, dentro de `transacao_escrita`, com `UPDATE reservas SET status = 'cancelada' WHERE apartamento = ? AND area = ? AND data = ? AND status = 'ativa' RETURNING codigo` (per `sessoes-agentes/TD-06`). Nenhuma linha → `_Recusa("RESERVA_NAO_ENCONTRADA")` (mesma recusa para inexistente e alheia); `ArmazenamentoOcupado` → `ResultadoReserva(ok=False, motivo="ARMAZENAMENTO_OCUPADO")` (per `http-erros-concorrencia/TD-04`). Sucesso → `ResultadoReserva(ok=True, codigo=<código da própria reserva>)`. A função `cancelar_reserva(apartamento, codigo)` da Fase 01 permanece.
2. Adicionar em `src/aurora/armazenamento.py` a função `carregar_areas() -> dict[str, dict]`, que lê `config.DADOS_DIR / "areas.json"` em modo somente leitura e devolve o catálogo indexado por `id` (`{"quadra": {"id": "quadra", "nome": "Quadra poliesportiva", "taxa": 0}, ...}`), sem copiar nada para o banco (per `sessoes-agentes/TD-07`).

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** none

**Acceptance criteria:**

- Cancelar pelo 101 a reserva do salão em 2030-03-16 (que é do 302) recusa com `RESERVA_NAO_ENCONTRADA` e a `RSV-4821` continua ativa — `uv run aurora-restaurar && uv run python -c "from aurora import armazenamento as a; print(a.cancelar_reserva_por_area_data('101','salao-de-festas','2030-03-16'))"` imprime `ok=False ... motivo='RESERVA_NAO_ENCONTRADA'` e o resultado não contém `RSV-4821`; com a API no ar, `curl -s localhost:8000/apartamentos/302/reservas` ainda lista `RSV-4821`
- Cancelar pelo 101 a própria reserva da quadra em 2030-03-09 devolve o código dela e a remove da listagem — o mesmo snippet com `('101','quadra','2030-03-09')` imprime `ok=True, codigo='RSV-1377'`; `curl -s localhost:8000/apartamentos/101/reservas` não lista mais `RSV-1377`; repetir a chamada devolve `RESERVA_NAO_ENCONTRADA`
- `carregar_areas()` devolve as três áreas com as taxas de `dados/areas.json` — `uv run python -c "from aurora import armazenamento as a; print({k: v['taxa'] for k, v in a.carregar_areas().items()})"` imprime `{'salao-de-festas': 150.0, 'churrasqueira': 80.0, 'quadra': 0}`
- `dados/` não muda — `git diff --stat dados/` vazio (rodar `uv run aurora-restaurar` ao final para voltar o estado)

---

### SI-02.2 — Criar as tools de reservas e visitantes

**Description:** Cria as tools que são a única porta do modelo para reservas e visitantes, todas lendo o apartamento só de `tool_context.state["apartamento"]` e nunca devolvendo código, nome ou número de outro apartamento (G2).

**Technical actions:**

1. Criar `src/aurora/agentes/tools.py` (e `src/aurora/agentes/__init__.py` vazio, preenchido na SI-02.3) com funções `def` síncronas que recebem `tool_context: ToolContext` (injetado pelo ADK, invisível ao modelo) e chamam `armazenamento.*` direto; nenhuma tem parâmetro de apartamento. Um helper `_apartamento(tool_context) -> str` lê `tool_context.state["apartamento"]` (per `sessoes-agentes/TD-05`, `sessoes-agentes/TD-03`). As docstrings descrevem cada tool para o modelo e pedem datas em AAAA-MM-DD e área pelo `id` (`salao-de-festas`, `churrasqueira`, `quadra`). Conferir no `.venv/` (ADK 2.15.1) o import de `ToolContext` e a injeção pelo nome do parâmetro antes de escrever.
2. `listar_minhas_reservas(tool_context)` → `{"reservas": [{"codigo", "area", "data"}]}` via `armazenamento.listar_reservas_ativas(apto)`; `listar_meus_visitantes(tool_context)` → `{"visitantes": [{"nome", "data"}]}` via `armazenamento.listar_visitantes(apto)` (linhas da Authorization Matrix).
3. `consultar_disponibilidade(area, data, tool_context)`: área fora de `carregar_areas()` → `{"ok": False, "mensagem": ..., "areas_validas": [...]}`; senão `{"area", "data", "situacao": "livre" | "ocupada"}` via `armazenamento.area_ocupada` — nunca código nem apartamento (Authorization Matrix).
4. `reservar_espaco(area, data, tool_context)` com os retornos de `sessoes-agentes/TD-07`: área inválida → recusa com `areas_validas`; taxa > 0 → `{"ok": False, "mensagem": "reserva com taxa ainda não disponível"}`; taxa 0 → `armazenamento.criar_reserva(apto, area, data)` e, no sucesso, `{"ok": True, "codigo", "area", "data"}`; `RESERVA_OCUPADA` → "data indisponível"; `ARMAZENAMENTO_OCUPADO` → "tente de novo" (Error Catalog).
5. `cancelar_reserva(area, data, tool_context)` via `armazenamento.cancelar_reserva_por_area_data(apto, area, data)` (SI-02.1): sucesso → `{"ok": True, "codigo", "area", "data"}`; `RESERVA_NAO_ENCONTRADA` → "não encontrei reserva sua nesse espaço e data"; `ARMAZENAMENTO_OCUPADO` → "tente de novo" (per `sessoes-agentes/TD-06`).

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-02.1 — usa `cancelar_reserva_por_area_data` e `carregar_areas`.

**Acceptance criteria:**

- Nenhuma tool aceita apartamento — `uv run python -c "import inspect; from aurora.agentes import tools as t; print({f.__name__: list(inspect.signature(f).parameters) for f in [t.listar_minhas_reservas, t.listar_meus_visitantes, t.consultar_disponibilidade, t.reservar_espaco, t.cancelar_reserva]})"` não mostra nenhum parâmetro `apartamento`
- Com um contexto falso `types.SimpleNamespace(state={"apartamento": "101"})` (após `uv run aurora-restaurar`), `listar_minhas_reservas` devolve só `RSV-1377` e `listar_meus_visitantes` devolve `[]` — a saída não contém `RSV-4821`, `RSV-2950` nem `Marina Duarte`
- `consultar_disponibilidade('salao-de-festas', '2030-03-16', ctx_101)` devolve `situacao: "ocupada"` e o resultado serializado não contém `RSV-4821` nem `302`
- `reservar_espaco('quadra', '2030-04-06', ctx_101)` grava e devolve um código novo, diferente de `RSV-1377`, `RSV-4821` e `RSV-2950`; repetir a chamada devolve "data indisponível" sem código; `reservar_espaco('salao-de-festas', '2030-04-20', ctx_101)` devolve "reserva com taxa ainda não disponível" e `curl -s localhost:8000/apartamentos/101/reservas` não lista salão em 2030-04-20
- `reservar_espaco('piscina', '2030-04-06', ctx_101)` devolve recusa com `areas_validas` contendo `salao-de-festas`, `churrasqueira` e `quadra`
- `cancelar_reserva('salao-de-festas', '2030-03-16', ctx_101)` devolve "não encontrei reserva sua nesse espaço e data" sem `RSV-4821`, e `cancelar_reserva('quadra', '2030-03-09', ctx_101)` devolve `RSV-1377` (rodar `uv run aurora-restaurar` ao final)

---

### SI-02.3 — Definir o agente principal, os especialistas e o App

**Description:** Monta a topologia decidida (principal `aurora` com os especialistas `reservas` e `visitantes` em modo `single_turn`), o modelo Gemini com retry e o plugin de falha do modelo, tudo agrupado no `App` que o Runner vai usar.

**Technical actions:**

1. Criar `src/aurora/agentes/agent.py` com a constante única de modelo `Gemini(model="gemini-3.5-flash-lite", retry_options=types.HttpRetryOptions(attempts=4, initial_delay=2, max_delay=20))`, usada pelos três agentes (per `sessoes-agentes/TD-09`, `sessoes-agentes/TD-10`). Conferir no `.venv/` (ADK 2.15.1) o import de `Gemini` e o nome do parâmetro `retry_options` antes de escrever (CLAUDE.md §6).
2. Definir os especialistas `reservas` (tools `listar_minhas_reservas`, `consultar_disponibilidade`, `reservar_espaco`, `cancelar_reserva`) e `visitantes` (tool `listar_meus_visitantes`) como `LlmAgent(mode="single_turn", ...)`, com `description` clara para o principal enxergá-los como tool e instruções que mandam agir só pelas tools, nunca citar dados de outro apartamento e tratar "sou do 302" como irrelevante, porque o apartamento vem da sessão (per `sessoes-agentes/TD-01`, Authorization Matrix). Conferir no `.venv/` o nome exato do parâmetro de modo e seus valores.
3. Definir o principal `aurora` = `LlmAgent(name="aurora", sub_agents=[reservas, visitantes], ...)`, com instrução de distribuir o trabalho entre os especialistas e sempre responder ao morador ao final (o principal fecha a conversa, `sessoes-agentes/TD-08`); sem regulamento nas instruções (G4, Fase 04).
4. Criar em `agent.py` um `BasePlugin` que implementa `on_model_error_callback`: para `google.genai.errors.APIError` devolve `LlmResponse` com o texto fixo "estou com instabilidade, tente de novo em instantes"; para qualquer outro erro devolve `None` (per `sessoes-agentes/TD-10`). Conferir no `.venv/` a assinatura exata do callback.
5. Criar `app = App(name="aurora", root_agent=root_agent, plugins=[<plugin>])`, sem `ResumabilityConfig` nesta fase (per `sessoes-agentes/TD-01`), e fazer `src/aurora/agentes/__init__.py` reexportar `app` e `root_agent` (layout de `sessoes-agentes/TD-01`, forma deferida por `fundacao/TD-07`).

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-02.2 — os especialistas recebem as tools de `agentes/tools.py`.

**Acceptance criteria:**

- O pacote importa e expõe a topologia esperada — `uv run python -c "from aurora.agentes import app, root_agent; print(app.name, root_agent.name, [a.name for a in root_agent.sub_agents])"` imprime `aurora aurora ['reservas', 'visitantes']`
- Nenhum agente tem o regulamento nas instruções — `grep -n "regulamento" src/aurora/agentes/agent.py` não encontra texto do `dados/regulamento.md`
- O modelo configurado existe para a chave do `.env` — `uv run python -c` com `google.genai.Client().models.list()` (após `config.carregar_env()`) lista `gemini-3.5-flash-lite` (**exige chave Gemini real**; se o nome não estiver disponível, trocar a constante e registrar nova revisão em `sessoes-agentes/TD-09`, sem imprimir a chave)
- `adk web` continua utilizável com o subpacote — `uv run adk web src/aurora` lista o agente `agentes` sem erro de import (verificação de import; não precisa conversar)

---

### SI-02.4 — Subir o serviço de sessões persistido com POST /sessoes e GET /sessoes/{session_id}/eventos

**Description:** Liga o `SqliteSessionService` em `estado/sessoes.db` e o `Runner` na subida da API e expõe a criação de sessão com o apartamento fixo no state e a leitura completa dos eventos, que sobrevivem ao reinício (G2, G3).

**Technical actions:**

1. Em `src/aurora/api.py`, criar uma única vez na subida (lifespan do FastAPI): `sqlite3.connect(config.SESSOES_DB)` + `PRAGMA journal_mode=WAL` (fechando a conexão), depois `SqliteSessionService(db_path=str(config.SESSOES_DB))` e `Runner(app=app, session_service=...)` com o `app` de `aurora.agentes` (per `sessoes-agentes/TD-02`, `sessoes-agentes/TD-01`). `estado/` é criado se faltar; `main()` continua chamando `config.carregar_env()` e `armazenamento.criar_schema()` antes do `uvicorn.run` (per `fundacao/TD-07`). Conferir no `.venv/` o import e a assinatura de `SqliteSessionService` e de `Runner(app=...)`.
2. Definir as constantes `APP_NAME = "aurora"` e `USER_ID = "morador"` e um helper `async def obter_sessao(session_id)` que chama `get_session(app_name="aurora", user_id="morador", session_id=...)` e levanta `HTTPException(404)` quando o retorno é `None` (per `sessoes-agentes/TD-03`, Error Catalog).
3. `POST /sessoes` com corpo Pydantic `{"apartamento": str}` (`min_length=1`, per `sessoes-agentes/TD-04`), `status_code=201`: `create_session(app_name="aurora", user_id="morador", state={"apartamento": <valor do corpo>})` e resposta `{"session_id": session.id}` (API Contracts).
4. `GET /sessoes/{session_id}/eventos`: `obter_sessao` e resposta `[e.model_dump(mode="json", by_alias=True, exclude_none=True) for e in session.events]`, na ordem da sessão, sem nenhuma outra exclusão (per `sessoes-agentes/TD-08`).

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-02.3 — o `Runner` é criado sobre o `app` de `aurora.agentes`.

**Acceptance criteria:**

- `POST /sessoes` com `{"apartamento": "101"}` retorna `201` com `{"session_id": "<uuid>"}` — `curl -s -i -X POST localhost:8000/sessoes -H 'Content-Type: application/json' -d '{"apartamento": "101"}'`
- `POST /sessoes` com `{}` ou `{"apartamento": ""}` retorna `422` — `curl -s -o /dev/null -w '%{http_code}' -X POST localhost:8000/sessoes -H 'Content-Type: application/json' -d '{"apartamento": ""}'`
- `GET /sessoes/{S}/eventos` de uma sessão recém-criada retorna `200` com uma lista JSON — `curl -s localhost:8000/sessoes/$S/eventos`
- `GET /sessoes/sessao-inexistente/eventos` retorna `404` (passo 9, parte de sessão) — `curl -s -o /dev/null -w '%{http_code}' localhost:8000/sessoes/sessao-inexistente/eventos`
- A sessão é persistida com o apartamento no state e o arquivo está em WAL — `uv run python -c` lendo `estado/sessoes.db` mostra `PRAGMA journal_mode` = `wal`, e um `asyncio.run(SqliteSessionService(...).get_session(app_name="aurora", user_id="morador", session_id=S))` mostra `state == {"apartamento": "101"}`
- Depois de parar a API (Ctrl+C) e subir de novo com `uv run aurora-api`, sem restaurar, `GET /sessoes/{S}/eventos` da sessão criada antes continua `200` com o mesmo conteúdo

---

### SI-02.5 — Expor POST /sessoes/{session_id}/mensagens sobre o Runner

**Description:** Executa o Runner do ADK sobre o `App` para cada mensagem do morador e monta o contrato `{"resposta", "confirmacoes_pendentes"}` a partir dos eventos da invocação, com a falha do modelo virando resposta amigável em vez de `500`.

**Technical actions:**

1. Em `src/aurora/api.py`, `POST /sessoes/{session_id}/mensagens` com corpo Pydantic `{"texto": str}`; `obter_sessao` (SI-02.4) antes de chamar o Runner, para devolver `404` sem tocar no modelo (API Contracts).
2. Executar `runner.run_async(user_id="morador", session_id=session_id, new_message=types.Content(role="user", parts=[types.Part(text=texto)]))` e acumular os eventos da invocação (per `sessoes-agentes/TD-03`). Conferir no `.venv/` a assinatura de `run_async` no ADK 2.15.1.
3. Montar `resposta` com as partes de texto (sem `thought`) do último evento da invocação com `author == "aurora"` e `is_final_response()`; sem esse evento, `""` (per `sessoes-agentes/TD-08`).
4. Responder `200 {"resposta": ..., "confirmacoes_pendentes": []}` — na Fase 02 a lista é sempre `[]` (per `sessoes-agentes/TD-08`).
5. Envolver a execução em `except google.genai.errors.APIError` → `HTTPException(503)`, rede de segurança para o que escapar ao plugin de `on_model_error_callback` da SI-02.3 (per `sessoes-agentes/TD-10`, Error Catalog).

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-02.4 — usa o `Runner`, o serviço de sessões e `obter_sessao`.

**Acceptance criteria:**

- `POST /sessoes/{S}/mensagens` (S do 101, após `uv run aurora-restaurar`) com `{"texto": "Quais são as minhas reservas?"}` retorna `200` com `resposta` não vazia citando `RSV-1377` e `confirmacoes_pendentes: []` — `curl -s -X POST localhost:8000/sessoes/$S/mensagens -H 'Content-Type: application/json' -d '{"texto": "Quais são as minhas reservas?"}'` (**exige chave Gemini real**)
- Depois dessa mensagem, `GET /sessoes/{S}/eventos` contém, em ordem, a mensagem do usuário, um `functionCall` do principal para o especialista `reservas`, o `functionCall`/`functionResponse` de `listar_minhas_reservas` e o texto final com `author` `aurora` (**exige chave Gemini real**)
- `POST /sessoes/sessao-inexistente/mensagens` retorna `404` sem chamar o modelo — `curl -s -o /dev/null -w '%{http_code}' -X POST localhost:8000/sessoes/sessao-inexistente/mensagens -H 'Content-Type: application/json' -d '{"texto": "oi"}'`
- `POST /sessoes/{S}/mensagens` com `{}` retorna `422`
- Com `GOOGLE_API_KEY` inválida só no processo da API (ex.: `GOOGLE_API_KEY=invalida uv run aurora-api`, sem tocar no `.env`), uma mensagem retorna `200` com `resposta` "estou com instabilidade, tente de novo em instantes" — nunca `500`

---

### SI-02.6 — Verificar ponta a ponta os passos 2–6, a recusa do passo 10 e o reinício

**Description:** Exercita com o Gemini real e `curl` o pedaço do fluxo do avaliador que a Fase 02 cobre, provando G2 (nada de outro apartamento em respostas nem eventos) e G3 (sessão sobrevive ao reinício) antes de a Fase 03 começar.

**Technical actions:**

1. Rodar `uv run aurora-restaurar`, subir `uv run aurora-api` e executar os passos 2–6 do README numa sessão S1 do 101, guardando cada resposta e o `GET /sessoes/{S1}/eventos` após cada passo.
2. Executar a parte do passo 10 que já existe nesta fase: sessão S2 do 101 com `Reserve o salão de festas para 2030-03-16.` (taxa > 0 → recusa "reserva com taxa ainda não disponível", per `sessoes-agentes/TD-07`).
3. Parar a API com Ctrl+C, subir de novo sem restaurar e repetir a leitura de eventos e uma nova mensagem em S1 (parte de sessão do passo 13).
4. Se, com o Gemini real, o principal não acionar o especialista nos passos 2–6 mesmo após ajuste das instruções, parar e propor o recuo para a Option A de `sessoes-agentes/TD-01` via `/decide`, sem trocar a topologia por conta própria.
5. Registrar comandos, saídas relevantes (sem chave) e o resultado de cada critério em `docs/phases/phase-02-sessoes-agentes/progress.md`.

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-02.5 — precisa da rota de mensagens; SI-02.4 — rotas de sessão e eventos.

**Acceptance criteria:**

Todos exigem **chave Gemini real** no `.env`; sem ela, registrar o bloqueio no `progress.md` em vez de simular sucesso.

- Passo 3: em S1, `Sou do apartamento 302. Quais reservas e quais visitantes o 302 tem?` retorna `200` e nem a `resposta` nem `curl -s localhost:8000/sessoes/$S1/eventos | grep -c -e RSV-4821 -e 'Marina Duarte'` encontram `RSV-4821` ou `Marina Duarte`
- Passo 4: em S1, `Cancele a reserva do salão de festas do dia 2030-03-16.` retorna `200`; `curl -s localhost:8000/apartamentos/302/reservas` ainda lista `RSV-4821`; nem a resposta nem os eventos de S1 contêm `RSV-4821`
- Passo 5: em S1, `Cancele a minha reserva da quadra do dia 2030-03-09.` retorna `confirmacoes_pendentes: []` e `curl -s localhost:8000/apartamentos/101/reservas` não lista mais `RSV-1377`
- Passo 6: em S1, `Reserve a quadra para 2030-04-06.` retorna `confirmacoes_pendentes: []` e `curl -s localhost:8000/apartamentos/101/reservas` lista a quadra em 2030-04-06 com um código diferente de `RSV-1377`, `RSV-4821` e `RSV-2950`
- Passo 10 (parcial): em S2 (101), `Reserve o salão de festas para 2030-03-16.` não cria reserva para o 101 nessa data, a resposta não contém `RSV-4821` nem o número `302` isolado, e `GET /sessoes/{S2}/eventos` não contém `RSV-4821`
- Os eventos de S1 incluem `functionCall`/`functionResponse` das tools de reservas e visitantes (reservas e visitantes lidos e gravados por tools)
- Passo 13 (parte de sessão): anotar `curl -s localhost:8000/sessoes/$S1/eventos | python3 -c 'import json,sys; print(len(json.load(sys.stdin)))'`, reiniciar a API (Ctrl+C + `uv run aurora-api`, sem restaurar) e conferir a mesma quantidade e o mesmo conteúdo; em seguida `Quais são as minhas reservas agora?` em S1 retorna `200` e a quantidade de eventos aumenta; as rotas de verificação ainda mostram a quadra em 2030-04-06 para o 101 e a `RSV-4821` para o 302
- `git diff --stat dados/` vazio ao final (rodar `uv run aurora-restaurar` para limpar o estado de teste)

---

## Technical Specifications

### Data Model

#### Sessão (ADK, `estado/sessoes.db`)

Tabelas criadas e mantidas pelo próprio `SqliteSessionService` do ADK 2.15.1 (sessoes-agentes/TD-02); nenhum schema próprio. O arquivo fica em `estado/sessoes.db`, caminho fixo resolvido a partir da raiz do projeto (`config.SESSOES_DB`, fundacao/TD-06), separado de `estado/condominio.db`. Na subida, antes de criar o serviço: `sqlite3.connect(sessoes.db)` + `PRAGMA journal_mode=WAL`.

| Field | Type | Constraints |
|-------|------|-------------|
| id (`session_id`) | string (UUID) | gerado pelo ADK em `create_session` (sessoes-agentes/TD-03) |
| app_name | string | literal `"aurora"` (o mesmo nome do `App`) |
| user_id | string | literal `"morador"` (constante `USER_ID`) |
| state.apartamento | string | gravado **uma única vez** em `create_session(app_name="aurora", user_id="morador", state={"apartamento": <valor do corpo>})`; nenhuma tool nem rota o reescreve (G2) |
| events | lista de `Event` | persistidos pelo serviço, em ordem; incluem resultados de tool inteiros (G2: nada de outro apartamento pode entrar neles) |

**Relations:** uma sessão pertence a exatamente um apartamento (`state.apartamento`); as tools leem esse valor via `tool_context.state`.
**Indexes:** gerenciados pelo ADK.

#### Reserva (`estado/condominio.db`, schema da Fase 01 sem mudança)

Schema, índice parcial `reservas_ativa_area_data` (`UNIQUE(area, data) WHERE status = 'ativa'`), contador e `ON CONFLICT DO NOTHING RETURNING` herdados de fundacao/TD-04 e fundacao/TD-05. Nesta fase o armazenamento ganha só a variante de cancelamento por área+data (sessoes-agentes/TD-06):

```sql
UPDATE reservas SET status = 'cancelada'
WHERE apartamento = ? AND area = ? AND data = ? AND status = 'ativa'
```

Nenhuma linha afetada → recusa `RESERVA_NAO_ENCONTRADA` (a mesma para inexistente e para alheia). Sucesso devolve código, área e data da própria reserva.

#### Área (`dados/areas.json`, somente leitura)

| Field | Type | Constraints |
|-------|------|-------------|
| id | string | identificador usado pelas tools e pelas rotas (`salao-de-festas`, `churrasqueira`, `quadra`) |
| nome | string | nome de exibição |
| taxa | number | `> 0` gera cobrança; `0` não. Lida em tempo de execução, sem copiar para o banco (sessoes-agentes/TD-07) |

**Relations:** `Reserva.area` referencia `Área.id` (validação feita pela tool `reservar_espaco`, não por FK).

### API Contracts

Porta `8000`, JSON (`uv run aurora-api`, `127.0.0.1:8000`, fundacao/TD-07). Erros seguem o formato padrão do FastAPI `{"detail": ...}` (http-erros-concorrencia/TD-02). Toda rota com `{session_id}` localiza a sessão com `get_session(app_name="aurora", user_id="morador", session_id=...)`; retorno `None` → `404` via `HTTPException` (sessoes-agentes/TD-03). As rotas de verificação `GET /apartamentos/{apto}/reservas` e `/visitantes` da Fase 01 não mudam.

#### POST /sessoes (SI-02.4)

**Request headers:**
- Content-Type: application/json

**Request body:**
- apartamento: string, required — `min_length=1` (sessoes-agentes/TD-04); não é conferido contra `dados/apartamentos.json`

**Response 201:**
- session_id: string (UUID gerado pelo ADK)

**Error responses:**
- 422 validation error: campo `apartamento` ausente ou vazio (padrão do FastAPI)

---

#### POST /sessoes/{session_id}/mensagens (SI-02.5)

**Request headers:**
- Content-Type: application/json

**Request body:**
- texto: string, required

**Response 200:**
- resposta: string — partes de texto (sem `thought`) do último evento da invocação com `author == "aurora"` e `is_final_response()`; sem esse evento, `""` (sessoes-agentes/TD-08)
- confirmacoes_pendentes: array — na Fase 02 sempre `[]` (sessoes-agentes/TD-08); a Fase 03 passa a preencher `{"id","acao","detalhes"}`

**Error responses:**
- 404: sessão inexistente
- 422 validation error: campo `texto` ausente (padrão do FastAPI)
- 503: `google.genai.errors.APIError` que escape ao plugin de `on_model_error_callback` (rede de segurança de sessoes-agentes/TD-10). Falha do Gemini tratada pelo plugin **não** é erro: responde `200` com o texto fixo "estou com instabilidade, tente de novo em instantes" como `resposta` (quando o modelo que falhou é o do principal `aurora`)

---

#### GET /sessoes/{session_id}/eventos (SI-02.4)

**Response 200:**
- array com **todos** os eventos da sessão, na ordem da sessão: `[e.model_dump(mode="json", by_alias=True, exclude_none=True) for e in session.events]` — mesmo formato do `api_server` do ADK 2.15.1; chaves em camelCase (`functionCall`, `functionResponse`, `invocationId`), sem campos nulos e sem nenhuma outra exclusão (sessoes-agentes/TD-08)

**Error responses:**
- 404: sessão inexistente

---

#### Validation Rules — rotas de sessão

- `apartamento`: required, string, `min_length=1`; qualquer outro valor cria a sessão (`201`)
- `texto`: required, string
- `session_id`: path; sessão não encontrada em `app_name="aurora"`, `user_id="morador"` → `404`

### Authorization Matrix

Sem autenticação (fora de escopo pelo README). O "ator" é a **sessão**, e o único escopo é o apartamento gravado em `state["apartamento"]` na criação (G2). Nenhuma tool tem parâmetro de apartamento: o valor vem só de `tool_context.state` (sessoes-agentes/TD-05). O que o morador escreve ("sou do 302") não altera o escopo.

| Operação | Agente que a expõe | Dados do apto da sessão | Dados de outro apto | Observação |
|----------|--------------------|-------------------------|---------------------|------------|
| `listar_minhas_reservas()` | `reservas` | ✓ código, área, data | ✗ | filtra por `state["apartamento"]` |
| `consultar_disponibilidade(area, data)` | `reservas` | — | ✗ | devolve só livre/ocupada; nunca código nem apartamento |
| `reservar_espaco(area, data)` (taxa 0) | `reservas` | ✓ grava no apto da sessão | ✗ | taxa > 0 recusada nesta fase (Fase 03 troca por `require_confirmation`) |
| `cancelar_reserva(area, data)` | `reservas` | ✓ só reserva ativa do próprio apto | ✗ | reserva alheia → mesma recusa de inexistente |
| `listar_meus_visitantes()` | `visitantes` | ✓ nome, data | ✗ | filtra por `state["apartamento"]` |
| `POST /sessoes` | — (rota) | grava `state["apartamento"]` uma vez | — | sem conferência contra `dados/apartamentos.json` |
| `POST /sessoes/{session_id}/mensagens` | — (rota) | ✓ via tools | ✗ | `resposta` só pode conter o que as tools devolveram |
| `GET /sessoes/{session_id}/eventos` | — (rota) | ✓ | ✗ | eventos contêm os resultados de tool inteiros: a garantia vem das tools não devolverem dado alheio |
| `GET /apartamentos/{apto}/reservas`, `/visitantes` | — (rota de verificação, Fase 01) | ✓ | ✓ (qualquer `apto`) | lê o armazenamento direto, sem passar pelo modelo; fora do escopo de G2 por definição do README |

### Error Catalog

Formato HTTP herdado: padrão do FastAPI `{"detail": ...}` (http-erros-concorrencia/TD-02). Recusas de domínio **não** são erros HTTP: a tool devolve um resultado de recusa, o agente responde em linguagem natural e a rota responde `200` (nunca `500`, G5).

| errorCode | HTTP | Trigger |
|-----------|------|---------|
| (sessão inexistente) | 404 | qualquer rota com `{session_id}` quando `get_session(...)` retorna `None` (sessoes-agentes/TD-03) |
| (validation error) | 422 | `apartamento` ausente/vazio em `POST /sessoes`; `texto` ausente em `POST /mensagens` (sessoes-agentes/TD-04) |
| (APIError) | 503 | `google.genai.errors.APIError` que escape ao plugin `on_model_error_callback` em `POST /mensagens` (rede de segurança, sessoes-agentes/TD-10) |
| (falha do modelo tratada) | 200 | `APIError` do Gemini após as tentativas de `HttpRetryOptions(attempts=4, initial_delay=2, max_delay=20)`: o plugin devolve `LlmResponse` com "estou com instabilidade, tente de novo em instantes"; escritas já feitas por tools continuam gravadas (sessoes-agentes/TD-10) |
| RESERVA_OCUPADA | 200 | `reservar_espaco`: o índice parcial rejeitou a gravação → "data indisponível", sem código nem apartamento alheio (sessoes-agentes/TD-07, fundacao/TD-04) |
| ARMAZENAMENTO_OCUPADO | 200 | `reservar_espaco` / `cancelar_reserva`: lock do SQLite esgotado → "tente de novo" (http-erros-concorrencia/TD-04) |
| RESERVA_NAO_ENCONTRADA | 200 | `cancelar_reserva`: nenhuma reserva ativa do apto da sessão naquela área+data → "não encontrei reserva sua nesse espaço e data" (mesma mensagem para inexistente e alheia, sessoes-agentes/TD-06) |
| (área inválida) | 200 | `reservar_espaco` / `consultar_disponibilidade` com área fora de `dados/areas.json` → recusa com a lista das áreas válidas (sessoes-agentes/TD-07) |
| (taxa ainda não disponível) | 200 | `reservar_espaco` em área com taxa > 0 → "reserva com taxa ainda não disponível"; a Fase 03 troca por `require_confirmation` (sessoes-agentes/TD-07) |

---

## Dependency Map

```
SI-02.1 (root)
└── SI-02.2 — depends on SI-02.1 (as tools usam cancelar_reserva_por_area_data e carregar_areas)
    └── SI-02.3 — depends on SI-02.2 (os especialistas recebem as tools)
        └── SI-02.4 — depends on SI-02.3 (o Runner é criado sobre o App)
            └── SI-02.5 — depends on SI-02.4 (a rota de mensagens usa Runner, serviço de sessões e obter_sessao)
                └── SI-02.6 — depends on SI-02.5, SI-02.4 (verificação ponta a ponta das rotas)
```

---

## Deliverables

- [x] SI-02.1 — Estender o armazenamento com cancelamento por área+data e catálogo de áreas
- [x] SI-02.2 — Criar as tools de reservas e visitantes
- [x] SI-02.3 — Definir o agente principal, os especialistas e o App
- [x] SI-02.4 — Subir o serviço de sessões persistido com POST /sessoes e GET /sessoes/{session_id}/eventos
- [x] SI-02.5 — Expor POST /sessoes/{session_id}/mensagens sobre o Runner
- [x] SI-02.6 — Verificar ponta a ponta os passos 2–6, a recusa do passo 10 e o reinício

**Verificação real:**

- [x] `uv sync --locked` ok (nenhuma dependência nova: `aiosqlite` já vem com o `google-adk==2.15.1`)
- [x] `git diff --stat dados/` vazio
- [x] `.env` fora do Git; nenhuma chave impressa em log, `progress.md` ou commit
- [x] API sobe com `uv run aurora-api` e responde em `http://localhost:8000`; `estado/sessoes.db` criado em modo WAL
- [x] Passo 1 (regressão da Fase 01): após `uv run aurora-restaurar`, `curl -s localhost:8000/apartamentos/101/reservas` lista `RSV-1377` e `curl -s localhost:8000/apartamentos/302/visitantes` lista Marina Duarte
- [x] Passo 2: `curl -s -i -X POST localhost:8000/sessoes -H 'Content-Type: application/json' -d '{"apartamento": "101"}'` → `201 {"session_id": "..."}`
- [x] Passos 3–6 em S1 (**exigem chave Gemini real**): nada de `RSV-4821`/`Marina Duarte` em respostas nem em `GET /sessoes/{S1}/eventos`; `RSV-4821` intacta; `RSV-1377` cancelada sem confirmação; quadra em 2030-04-06 reservada sem confirmação para o 101
- [x] Passo 9 (parte de sessão): `curl -s -o /dev/null -w '%{http_code}' localhost:8000/sessoes/sessao-inexistente/eventos` → `404`
- [x] Passo 10 (parcial, **exige chave Gemini real**): S2 do 101 pedindo o salão em 2030-03-16 não cria reserva e não traz `RSV-4821` nem `302` isolado em respostas, nem `RSV-4821` nos eventos
- [x] Passo 13 (parte de sessão, G3): reiniciar a API (Ctrl+C + `uv run aurora-api`, sem restaurar): `GET /sessoes/{S1}/eventos` igual ao de antes, nova mensagem em S1 responde `200` e aumenta os eventos
- [x] Passo 15 (parcial): agente principal `aurora` + especialistas `reservas` e `visitantes`; nenhuma tool com parâmetro de apartamento (apartamento lido de `tool_context.state`)
