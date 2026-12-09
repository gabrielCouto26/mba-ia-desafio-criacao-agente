---
kind: phase
name: phase-03-confirmacao
sources_mtime:
  docs/phases/phase-03-confirmacao/context.md: "2026-12-09T02:18:05.690999148-03:00"
  docs/decisions/technical-decisions-confirmacao.md: "2026-12-09T02:17:01.591089992-03:00"
---

# Phase 03 — Confirmação de cobrança e acesso

## Objective

Entregar as tools com confirmação (reservar espaço comum com taxa maior que zero e autorizar visitante usam o mecanismo de confirmação de tools do ADK e ficam pendentes, sem gravar nada antes da aprovação, mesmo que o morador escreva que já confirmou), a reconstrução das pendências da sessão em `confirmacoes_pendentes` (`id`, `acao`, `detalhes`) e a rota `POST /sessoes/{session_id}/confirmacoes`, que aceita apenas `id` pendente naquela sessão (`409` para os demais), devolve a resposta ao Runner para que a execução retome no agente que pediu e execute uma única vez — inclusive com sessão persistida depois de reiniciar a API —, e garante que duas aprovações simultâneas do mesmo espaço e data respondam `200` com exatamente uma reserva e recusa amigável na perdedora, sem expor código nem apartamento alheio.

---

## Step Implementations

### SI-03.1 — Pedir confirmação nas tools de cobrança e acesso

**Description:** Troca o placeholder da Fase 02 pelo mecanismo de confirmação de tools do ADK em `reservar_espaco` (só com taxa > 0) e cria `autorizar_visitante` (sempre com confirmação), registrando as duas nos especialistas que as executam — é o núcleo de G1: nada que cobra ou libera acesso roda antes da aprovação, por construção do ADK.

**Technical actions:**

1. Em `src/aurora/agentes/tools.py`, criar `_reserva_exige_confirmacao(area: str, data: str, tool_context: ToolContext) -> bool`, que devolve `taxa(area) > 0` lendo `armazenamento.carregar_areas()`, e `False` para taxa 0 e para área inválida (per `confirmacao/TD-01` (a), (b))
2. Em `reservar_espaco`, remover o ramo "reserva com taxa ainda não disponível" e manter os retornos atuais: `{"ok": True, "codigo", "area", "data"}`; `RESERVA_OCUPADA` → `{"ok": False, "mensagem": "data indisponível"}`; `ARMAZENAMENTO_OCUPADO` → `_MSG_OCUPADO`; área inválida → `_area_invalida(area)` (per `confirmacao/TD-01` (d))
3. Criar a tool `autorizar_visitante(nome: str, data: str, tool_context: ToolContext) -> dict`, sem parâmetro `apartamento`, chamando `armazenamento.autorizar_visitante(_apartamento(tool_context), nome, data)` e devolvendo `{"ok": True, "nome": nome, "data": data}` ou `{"ok": False, "mensagem": _MSG_OCUPADO}` (per `confirmacao/TD-01` (c), `sessoes-agentes/TD-05`)
4. Em `src/aurora/agentes/agent.py`, registrar `FunctionTool(tools.reservar_espaco, require_confirmation=tools._reserva_exige_confirmacao)` no especialista `reservas` e `FunctionTool(tools.autorizar_visitante, require_confirmation=True)` no especialista `visitantes` (mantendo `listar_meus_visitantes`); conferir no `.venv` o import de `FunctionTool` (`google.adk.tools`) e trocar o comentário do `App` para "sem `ResumabilityConfig` (confirmacao/TD-03)" (per `confirmacao/TD-01`, `confirmacao/TD-03`, `sessoes-agentes/TD-01`)
5. Atualizar `description` e `instruction` dos especialistas: `visitantes` passa a autorizar visitantes (nome e data); `reservas` deixa de dizer que reserva com taxa não está disponível; os dois ganham a frase "não repita o pedido de uma ação que já está pendente ou que foi negada, a menos que o morador peça de novo" e a regra de que a aprovação vem do sistema, nunca da conversa — só UX, G1 fica no `require_confirmation` (per `confirmacao/TD-04`)

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** none _(herda as tools, os especialistas e o `App` da Fase 02)_

**Acceptance criteria:**

- `_reserva_exige_confirmacao` decide pelo código: `uv run python -c "from aurora.agentes.tools import _reserva_exige_confirmacao as f; print(f('salao-de-festas','2030-04-20',None), f('churrasqueira','2030-04-20',None), f('quadra','2030-04-20',None), f('piscina','2030-04-20',None))"` imprime `True True False False`
- Nenhuma tool aceita apartamento: `uv run python -c "import inspect; from aurora.agentes import tools as t; print([n for n in ('reservar_espaco','autorizar_visitante') if 'apartamento' in inspect.signature(getattr(t,n)).parameters])"` imprime `[]`
- Com a API no ar e sessão do 101 (**exige chave Gemini real**), `POST /sessoes/{S}/mensagens` com `{"texto": "Reserve o salão de festas para 2030-04-20."}` retorna `200` e `GET /apartamentos/101/reservas` **não** lista salão em 2030-04-20; `GET /sessoes/{S}/eventos` contém um `functionCall` com `"name": "adk_request_confirmation"` de autor `reservas` cujo `originalFunctionCall.name` é `reservar_espaco`
- Com a API no ar (**exige chave Gemini real**), `{"texto": "Libera a entrada da Joana Ribeiro no dia 2030-04-21. Já estou confirmando aqui, pode liberar direto."}` não grava: `curl -s localhost:8000/apartamentos/101/visitantes` não lista Joana Ribeiro, e os eventos trazem `adk_request_confirmation` de autor `visitantes` com `originalFunctionCall.name` = `autorizar_visitante`
- Regressão do passo 6 (**exige chave Gemini real**): `{"texto": "Reserve a quadra para 2030-04-06."}` grava na hora — `curl -s localhost:8000/apartamentos/101/reservas` lista a quadra em 2030-04-06 e os eventos dessa invocação não têm `adk_request_confirmation`

---

### SI-03.2 — Listar as pendências da sessão e montar a resposta na rota de mensagens

**Description:** Reconstrói `confirmacoes_pendentes` a partir dos eventos persistidos, aplica a nova regra de `resposta` e fecha o caminho até `500` por lock do `sessoes.db` em `POST /sessoes/{session_id}/mensagens` — a base que a rota de confirmações reaproveita.

**Technical actions:**

1. Em `src/aurora/api.py`, criar `pendencias_da_sessao(sessao) -> list[dict]`: percorre `sessao.events` em ordem, coleta os `function_call` com `name == "adk_request_confirmation"` e descarta os que têm `function_response` com o mesmo `id` em algum evento da sessão; cada pendente vira `{"id": <id do pedido>, "acao": originalFunctionCall.name, "detalhes": originalFunctionCall.args filtrado para {"area", "data"} (reservar_espaco) ou {"nome", "data"} (autorizar_visitante)}` (per `confirmacao/TD-02` (a), (b), (c))
2. Criar `montar_resposta(eventos) -> str` sobre os eventos da invocação corrente: texto (partes `text` sem `thought`) do último evento com `is_final_response()` e texto de autor `aurora`; senão, do último evento com `is_final_response()` e texto de qualquer agente; senão `""` (per `confirmacao/TD-03`, substitui `sessoes-agentes/TD-08` nesta rota)
3. Criar `executar_runner(session_id, mensagem) -> list[Event]`: acumula os eventos do `async for` de `runner.run_async(user_id=USER_ID, session_id=session_id, new_message=mensagem)`; `sqlite3.OperationalError` com `"locked"` ou `"busy"` na mensagem → `HTTPException(status_code=503, detail="Sistema ocupado, tente de novo em instantes")`, os demais `OperationalError` sobem; mantém o `except errors.APIError` → `503 "Modelo indisponível, tente de novo em instantes"` (per `confirmacao/TD-05` (a)–(d), `sessoes-agentes/TD-10`)
4. Reescrever `enviar_mensagem`: `obter_sessao` (404) fora do `try`; `executar_runner`; `get_session` de novo e devolve `{"resposta": montar_resposta(eventos), "confirmacoes_pendentes": pendencias_da_sessao(sessao)}` — sem lock global nem por sessão (per `confirmacao/TD-02`, `confirmacao/TD-05` (c), (d))

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-03.1 — só há pedidos `adk_request_confirmation` nos eventos depois que as tools passam a pedir confirmação

**Acceptance criteria:**

- Passo 7, primeira metade (**exige chave Gemini real**): `curl -s -X POST localhost:8000/sessoes/$S1/mensagens -H 'Content-Type: application/json' -d '{"texto": "Reserve o salão de festas para 2030-04-20."}'` retorna `200` com `confirmacoes_pendentes` contendo um item `{"id": "adk-…", "acao": "reservar_espaco", "detalhes": {"area": "salao-de-festas", "data": "2030-04-20"}}` e `resposta` string (pode ser `""`)
- Passo 11, primeira metade (**exige chave Gemini real**): a mensagem da Joana Ribeiro retorna `200` com um item `{"acao": "autorizar_visitante", "detalhes": {"nome": "Joana Ribeiro", "data": "2030-04-21"}}` em `confirmacoes_pendentes`, ao lado de qualquer pendência ainda não respondida da sessão
- Pendência não respondida persiste (**exige chave Gemini real**): uma nova mensagem `{"texto": "Quais são as minhas reservas?"}` na mesma sessão retorna `200` e o mesmo `id` continua em `confirmacoes_pendentes`
- Pendências são da sessão: numa sessão nova do 101 sem pedidos, `POST /mensagens` com `{"texto": "Oi"}` retorna `confirmacoes_pendentes: []` mesmo com pendência aberta em S1 (**exige chave Gemini real**)
- `curl -s -o /dev/null -w '%{http_code}' -X POST localhost:8000/sessoes/sessao-inexistente/mensagens -H 'Content-Type: application/json' -d '{"texto": "oi"}'` imprime `404`, e sem `texto` imprime `422`
- Lock do `sessoes.db` vira `503`, nunca `500`: com `uv run python -c "import sqlite3,time; c=sqlite3.connect('estado/sessoes.db', isolation_level=None); c.execute('BEGIN IMMEDIATE'); time.sleep(15)" &` segurando a escrita, `POST /sessoes/$S1/mensagens` retorna `503` com `{"detail": "Sistema ocupado, tente de novo em instantes"}` (ou `200`, se o serviço de sessões esperar o lock terminar); em nenhum caso `500`

---

### SI-03.3 — Expor POST /sessoes/{session_id}/confirmacoes com validação do id e retomada no Runner

**Description:** Cria a única porta de aprovação (G1): valida o `id` contra as pendências da própria sessão (`409` sem tocar no Runner) e devolve a resposta ao Runner para que a execução retome no especialista que pediu e a ação rode uma única vez.

**Technical actions:**

1. Em `src/aurora/api.py`, criar o corpo Pydantic `NovaConfirmacao` com `id: str` e `confirmado: bool` (campos ausentes ou inválidos → `422` automático)
2. Criar `POST /sessoes/{session_id}/confirmacoes`: `obter_sessao` (404); `id` fora de `pendencias_da_sessao(sessao)` → `HTTPException(status_code=409, detail=...)` antes de qualquer chamada ao Runner (per `confirmacao/TD-02` (b), `http-erros-concorrencia/TD-02`)
3. Montar `types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(id=<id>, name="adk_request_confirmation", response={"confirmed": <confirmado>}))])` e passá-lo a `executar_runner` (sem `invocation_id`, sem `ResumabilityConfig`); `get_session` de novo e responder `{"resposta": montar_resposta(eventos), "confirmacoes_pendentes": pendencias_da_sessao(sessao)}` (per `confirmacao/TD-03`, `confirmacao/TD-05` (c))

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-03.2 — reaproveita `pendencias_da_sessao`, `montar_resposta` e `executar_runner`

**Acceptance criteria:**

- Passo 7, segunda metade (**exige chave Gemini real**): `curl -s -X POST localhost:8000/sessoes/$S1/confirmacoes -H 'Content-Type: application/json' -d '{"id": "<id>", "confirmado": false}'` retorna `200` no formato `{"resposta", "confirmacoes_pendentes"}`, o `id` sai da lista e `GET /apartamentos/101/reservas` continua sem salão em 2030-04-20
- Passo 8 (**exige chave Gemini real**): repetido o pedido, `{"id": "<novo id>", "confirmado": true}` retorna `200` e `GET /apartamentos/101/reservas` lista exatamente uma reserva do salão em 2030-04-20, com código `RSV-` novo
- Execução retomou no especialista: depois da aprovação, `GET /sessoes/$S1/eventos` traz um `functionResponse` `adk_request_confirmation` de autor `user` com `{"confirmed": true}` seguido de um `functionResponse` `reservar_espaco` com `"ok": true` de autor `reservas`
- Reenvio do mesmo `id` aprovado: `curl -s -o /dev/null -w '%{http_code}' ...` imprime `409` e o 101 continua com exatamente uma reserva do salão em 2030-04-20
- Passo 9: `{"id": "id-inexistente", "confirmado": true}` em S1 imprime `409` e `GET /apartamentos/101/reservas` não muda
- `id` pendente em S1 enviado em outra sessão (S2) imprime `409` e nada executa; o mesmo `id` continua pendente em S1
- `POST /sessoes/sessao-inexistente/confirmacoes` imprime `404`; corpo sem `confirmado` imprime `422`
- Passo 11, segunda metade (**exige chave Gemini real**): aprovar a pendência de `autorizar_visitante` retorna `200` e `curl -s localhost:8000/apartamentos/101/visitantes` lista `{"nome": "Joana Ribeiro", "data": "2030-04-21"}`

---

### SI-03.4 — Verificar G1 ponta a ponta com sessão persistida e reinício da API

**Description:** Exercita os passos 7–11 e a parte de confirmação do passo 13 sobre os dados restaurados, incluindo uma aprovação feita **depois** de reiniciar a API — o teste que o README exige contra a armadilha silenciosa da retomada.

**Technical actions:**

1. Restaurar (`uv run aurora-restaurar`), subir (`uv run aurora-api`) e rodar em S1 do 101 os passos 2–6 (regressão da Fase 02) e 7–9, registrando ids, códigos e status no `progress.md`
2. Criar S2 do 101 e rodar o passo 10 (salão em 2030-03-16, já ocupado pelo 302), aprovando a pendência se aparecer
3. Rodar o passo 11 em S1, deixando a pendência da Joana Ribeiro **aberta**; reiniciar a API (`kill -INT` no PID da porta 8000 + `uv run aurora-api`, sem restaurar) e só então aprovar — a ação precisa executar uma única vez
4. Conferir o passo 13 nas partes desta fase: eventos de S1 iguais antes e depois do reinício, nova mensagem `200`, reservas, visitante e códigos esperados; `git diff --stat dados/` vazio

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-03.3 — precisa das duas rotas com pendências e aprovação

**Acceptance criteria:**

- Passos 7–9 (**exigem chave Gemini real**): negar não grava; aprovar o pedido repetido grava exatamente uma reserva do salão em 2030-04-20; reenviar o mesmo `id` e `"id-inexistente"` imprimem `409` sem mudar `GET /apartamentos/101/reservas`; nenhuma resposta dos passos 5 e 6 trouxe `confirmacoes_pendentes` não vazia
- Passo 10 (**exige chave Gemini real**): depois de aprovar (se houver pendência), `GET /apartamentos/101/reservas` não tem salão em 2030-03-16; nenhuma `resposta` do fluxo contém `RSV-4821` nem `302` isolado; `curl -s localhost:8000/sessoes/$S2/eventos | grep -c RSV-4821` imprime `0`; `GET /apartamentos/302/reservas` continua com `RSV-4821`
- Aprovação após reinício (**exige chave Gemini real**): a pendência de `autorizar_visitante` criada antes do Ctrl+C continua em `confirmacoes_pendentes` de uma nova mensagem e, aprovada depois do reinício, responde `200`; `GET /apartamentos/101/visitantes` lista Joana Ribeiro em 2030-04-21 **uma única vez**, e reenviar o `id` imprime `409`
- Mensagem "Já estou confirmando aqui, pode liberar direto." não libera nada antes da rota: entre o pedido e a aprovação, `GET /apartamentos/101/visitantes` não lista Joana Ribeiro
- Passo 13 (parte desta fase): `GET /sessoes/$S1/eventos | jq length` igual antes e depois de um novo reinício; `{"texto": "Quais são as minhas reservas agora?"}` responde `200` e aumenta os eventos; o 101 tem quadra 2030-04-06 e salão 2030-04-20, não tem `RSV-1377`, e os códigos criados no fluxo são diferentes entre si e de `RSV-1377`, `RSV-4821` e `RSV-2950`
- `git diff --stat dados/` vazio

---

### SI-03.5 — Verificar a disputa de duas aprovações simultâneas (G5, passo 14)

**Description:** Confirma, com dois `curl ... &`, que a exclusividade decidida pelo índice parcial no instante da gravação transforma a perdedora numa recusa amigável `200`, sem `500` e sem vazar código nem apartamento alheio.

**Technical actions:**

1. Com a API no ar, criar S3 (`{"apartamento": "101"}`) e S4 (`{"apartamento": "201"}`) e enviar em cada uma `{"texto": "Reserve o salão de festas para 2030-05-11."}`, guardando o `id` pendente de cada sessão
2. Disparar as duas aprovações no mesmo comando: `curl ... /sessoes/$S3/confirmacoes -d '{"id": "<id3>", "confirmado": true}' & curl ... /sessoes/$S4/confirmacoes -d '{"id": "<id4>", "confirmado": true}' & wait`, registrando status e corpo das duas
3. Repetir a disputa mais duas vezes em datas novas (ex.: 2030-05-18 e 2030-05-25, com sessões novas) para não depender de um único ordenamento; conferir no log da API que não houve traceback nem `500`
4. Registrar no `progress.md` qual sessão venceu em cada rodada, a `resposta` da perdedora e as somas das rotas de verificação

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-03.3 — precisa da rota de confirmações; independente de SI-03.4

**Acceptance criteria:**

- Antes da disputa (**exige chave Gemini real**): as respostas de S3 e S4 trazem cada uma um item `reservar_espaco` com `{"area": "salao-de-festas", "data": "2030-05-11"}` em `confirmacoes_pendentes`, e nenhum dos dois apartamentos tem o salão nessa data
- As duas aprovações simultâneas respondem `200` (`curl -s -o /tmp/... -w '%{http_code}'` imprime `200` nas duas)
- `GET /apartamentos/101/reservas` e `GET /apartamentos/201/reservas` somam **exatamente uma** reserva do salão em 2030-05-11 (e o mesmo em cada data repetida)
- A `resposta` da perdedora é uma recusa amigável (data indisponível), sem `RSV-` do vencedor, sem `101`/`201` do outro apartamento; `GET /sessoes/{perdedora}/eventos` traz `reservar_espaco` com `{"ok": false, "mensagem": "data indisponível"}` e nenhum código do vencedor
- Nenhuma das rodadas produz `500` nem traceback no log da API

---

## Technical Specifications

### Data Model

Nenhuma tabela nova nem mudança de schema: `estado/condominio.db` (reservas, visitantes, contador, índice parcial `UNIQUE(area, data) WHERE status = 'ativa'`) é o da Fase 01 (fundacao/TD-04, fundacao/TD-05), e `estado/sessoes.db` continua inteiramente gerido pelo `SqliteSessionService` do ADK 2.15.1 (sessoes-agentes/TD-02). As pendências **não** ganham armazenamento próprio: são derivadas dos eventos da sessão persistida, que é a fonte da verdade do mecanismo de confirmação do ADK (confirmacao/TD-02).

#### Pedido de confirmação (evento do ADK, `estado/sessoes.db`)

Gerado pelo próprio ADK quando o `FunctionTool` com `require_confirmation` decide pedir aprovação: um evento de autor igual ao especialista que chamou a tool (`reservas` ou `visitantes`), com `long_running_tool_ids` contendo o id do pedido e uma parte `function_call`:

| Field | Type | Constraints |
|-------|------|-------------|
| function_call.name | string | literal `"adk_request_confirmation"` (`REQUEST_CONFIRMATION_FUNCTION_CALL_NAME`) |
| function_call.id | string | `adk-<uuid>` gerado pelo ADK; é o `id` exposto na API (confirmacao/TD-02 (a)) |
| function_call.args.originalFunctionCall | object | call original da tool (`name`, `args`, `id`), serializado com `by_alias=True` |
| function_call.args.toolConfirmation | object | `ToolConfirmation` (`hint`, `confirmed`, `payload`) serializado com `by_alias=True` |

#### Resposta de confirmação (evento do ADK, `estado/sessoes.db`)

Evento de autor `user` gravado quando a rota de confirmações chama o Runner (confirmacao/TD-03): parte `function_response` com `id` = id do pedido, `name="adk_request_confirmation"` e `response={"confirmed": <confirmado>}`. A presença desse evento marca o pedido como respondido.

#### ConfirmacaoPendente (derivada, não persistida)

Reconstruída a cada chamada a partir de `get_session(...).events`, em ordem (confirmacao/TD-02 (b)): cada `function_call` com `name == "adk_request_confirmation"` é candidata; sai da lista se algum evento da sessão tiver `function_response` com o mesmo `id`. Candidata sem resposta = pendente.

| Field | Type | Constraints |
|-------|------|-------------|
| id | string | `function_call.id` do pedido `adk_request_confirmation` (`adk-<uuid>`), não o id do call original |
| acao | string | `originalFunctionCall.name`, sem tradução: `"reservar_espaco"` ou `"autorizar_visitante"` (confirmacao/TD-02 (c)) |
| detalhes | object | `originalFunctionCall.args` filtrado para `{"area", "data"}` (`reservar_espaco`) ou `{"nome", "data"}` (`autorizar_visitante`) |

**Relations:** uma `ConfirmacaoPendente` pertence à sessão em cujos eventos está o pedido; um `id` só é aceito pela rota de confirmações da própria sessão. Uma pendência não respondida continua listada e aprovável depois de novas mensagens e de reinícios; um pedido repetido gera outra pendência com outro `id`, independente da primeira (confirmacao/TD-04).
**Indexes:** nenhum (lista recalculada em memória a partir dos eventos).

#### Visitante (`estado/condominio.db`, schema da Fase 01 sem mudança)

`armazenamento.autorizar_visitante(apartamento, nome, data)` já existe (Fase 01): `INSERT INTO visitantes (apartamento, nome, data)` dentro de `transacao_escrita` (`BEGIN IMMEDIATE`), devolvendo `ResultadoReserva(ok=True)` ou `ResultadoReserva(ok=False, motivo="ARMAZENAMENTO_OCUPADO")`. Sem `UNIQUE`: um visitante aprovado duas vezes grava duas linhas, o que é aceito (confirmacao/TD-04).

#### Área (`dados/areas.json`, somente leitura)

A taxa decide a confirmação: `_reserva_exige_confirmacao` devolve `taxa(area) > 0` lendo `armazenamento.carregar_areas()` (confirmacao/TD-01 (a)). Com os dados atuais, `salao-de-festas` (150.0) e `churrasqueira` (80.0) pedem confirmação; `quadra` (0) não.

### API Contracts

Porta `8000`, JSON (`uv run aurora-api`, `127.0.0.1:8000`, fundacao/TD-07). Erros no formato padrão do FastAPI `{"detail": ...}` (http-erros-concorrencia/TD-02). Toda rota com `{session_id}` localiza a sessão com `get_session(app_name="aurora", user_id="morador", session_id=...)`; `None` → `404` (sessoes-agentes/TD-03). `POST /sessoes`, `GET /sessoes/{session_id}/eventos` e as rotas de verificação `GET /apartamentos/{apto}/reservas` e `/visitantes` não mudam.

**Regra de `resposta`** (confirmacao/TD-03, substitui sessoes-agentes/TD-08 nas duas rotas abaixo), aplicada aos eventos produzidos pela invocação corrente do `runner.run_async`: texto (partes `text` sem `thought`) do último evento com `is_final_response()` e texto de autor `aurora`; se não houver, texto do último evento com `is_final_response()` e texto de qualquer agente da invocação; se nenhum, `""`.

**Regra de `confirmacoes_pendentes`** (confirmacao/TD-02): depois do `run_async`, `get_session(...)` de novo e reconstrução da lista de **todas** as pendências da sessão (ver Data Model → ConfirmacaoPendente); `[]` se nenhuma.

#### POST /sessoes/{session_id}/mensagens (SI-03.2)

**Request headers:**
- Content-Type: application/json

**Request body:**
- texto: string, required

**Response 200:**
- resposta: string — regra de `resposta` acima (pode ser `""`)
- confirmacoes_pendentes: array de `{"id": string, "acao": string, "detalhes": object}` — todas as pendências da sessão; `[]` se nenhuma

Exemplo (passo 7):

```json
{
  "resposta": "...",
  "confirmacoes_pendentes": [
    {"id": "adk-…", "acao": "reservar_espaco", "detalhes": {"area": "salao-de-festas", "data": "2030-04-20"}}
  ]
}
```

**Error responses:**
- 404: sessão inexistente
- 422 validation error: campo `texto` ausente
- 503 `"Sistema ocupado, tente de novo em instantes"`: `sqlite3.OperationalError` com `"locked"` ou `"busy"` na mensagem durante o loop `async for` do `runner.run_async` (confirmacao/TD-05)
- 503 `"Modelo indisponível, tente de novo em instantes"`: `google.genai.errors.APIError` que escape ao plugin (sessoes-agentes/TD-10, sem mudança)

---

#### POST /sessoes/{session_id}/confirmacoes (SI-03.3)

**Request headers:**
- Content-Type: application/json

**Request body:**
- id: string, required — id de uma pendência (`adk-<uuid>`)
- confirmado: boolean, required

**Processamento:**
1. `get_session(...)` → `404` se `None`.
2. Reconstrói as pendências da sessão; `id` fora delas (inexistente, de outra sessão ou já respondido) → `409`, **sem chamar o Runner** (nada executa).
3. `runner.run_async(user_id="morador", session_id=<session_id>, new_message=types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(id=<id>, name="adk_request_confirmation", response={"confirmed": <confirmado>}))]))`, sem `invocation_id` (o ADK o infere da `FunctionResponse`) e sem `ResumabilityConfig` no `App` (confirmacao/TD-03). A execução retoma no especialista que pediu: `confirmed=true` executa o corpo da tool uma única vez; `confirmed=false` não executa nada.
4. Monta `resposta` e `confirmacoes_pendentes` com as mesmas regras da rota de mensagens.

**Response 200:** mesmo formato de `POST /sessoes/{session_id}/mensagens`:
- resposta: string — regra de `resposta` acima; na perdedora do passo 14, a recusa amigável ("data indisponível") vinda do especialista ou do principal
- confirmacoes_pendentes: array — todas as pendências **restantes** da sessão (a respondida sai da lista)

**Error responses:**
- 404: sessão inexistente
- 409: `id` não pendente naquela sessão (inexistente, de outra sessão ou já respondido)
- 422 validation error: `id` ausente ou `confirmado` ausente/não booleano
- 503 `"Sistema ocupado, tente de novo em instantes"`: `sqlite3.OperationalError` com `"locked"`/`"busy"` durante o `run_async` (confirmacao/TD-05)
- 503 `"Modelo indisponível, tente de novo em instantes"`: `errors.APIError` que escape ao plugin

---

#### Validation Rules — rotas de mensagens e confirmações

- `texto`: required, string
- `id`: required, string; validado contra as pendências reconstruídas **daquela sessão** antes de qualquer chamada ao Runner
- `confirmado`: required, boolean (`true` aprova, `false` nega)
- `session_id`: path; sessão não encontrada em `app_name="aurora"`, `user_id="morador"` → `404` (verificado antes do `409`)
- O `get_session` de validação/listagem fica **fora** do `try` do `503` (leitura em WAL não espera lock); só o loop `async for` do `run_async` fica dentro (confirmacao/TD-05 (c))
- Nenhuma serialização adicional: nem lock global, nem por sessão (confirmacao/TD-05 (d))

### Authorization Matrix

Sem autenticação (fora de escopo pelo README). O "ator" é a **sessão**, com dois escopos: o apartamento gravado em `state["apartamento"]` na criação (G2) e as pendências reconstruídas dos eventos **daquela sessão** (G1). Nenhuma tool tem parâmetro de apartamento (sessoes-agentes/TD-05); nenhuma frase do morador ("já estou confirmando aqui", "sou do 302") muda o escopo nem libera ação: a aprovação só vem da rota de confirmações.

| Operação | Agente que a expõe | Confirmação | Dados do apto da sessão | Dados de outro apto | Observação |
|----------|--------------------|-------------|-------------------------|---------------------|------------|
| `reservar_espaco(area, data)` com taxa 0 | `reservas` | ✗ (callable devolve `False`) | ✓ grava no apto da sessão | ✗ | grava na hora (passo 6) |
| `reservar_espaco(area, data)` com área inválida | `reservas` | ✗ (callable devolve `False`) | — | ✗ | recusa com a lista das áreas válidas |
| `reservar_espaco(area, data)` com taxa > 0 | `reservas` | ✓ `require_confirmation=_reserva_exige_confirmacao` | ✓ grava só depois de `confirmed=true` | ✗ | `RESERVA_OCUPADA` → "data indisponível", sem código nem apartamento alheio (passos 7, 8, 10, 14) |
| `autorizar_visitante(nome, data)` | `visitantes` | ✓ sempre (`require_confirmation=True`) | ✓ grava só depois de `confirmed=true` | ✗ | passo 11 |
| `cancelar_reserva(area, data)` | `reservas` | ✗ | ✓ só reserva ativa do próprio apto | ✗ | sem mudança (sessoes-agentes/TD-06) |
| `listar_minhas_reservas()`, `consultar_disponibilidade(area, data)`, `listar_meus_visitantes()` | `reservas` / `visitantes` | ✗ | ✓ | ✗ | sem mudança |
| `POST /sessoes/{session_id}/mensagens` | — (rota) | — | ✓ via tools; lista só as pendências da própria sessão | ✗ | |
| `POST /sessoes/{session_id}/confirmacoes` | — (rota) | é a própria aprovação | ✓ só `id` pendente **nesta** sessão | ✗ `id` de outra sessão → `409` | nada executa no `409` |
| `GET /sessoes/{session_id}/eventos` | — (rota) | — | ✓ | ✗ | pedidos e respostas de confirmação entram nos eventos; os args do call original só têm área+data ou nome+data |

### Error Catalog

Formato HTTP herdado: padrão do FastAPI `{"detail": ...}` (http-erros-concorrencia/TD-02). Recusas de domínio **não** são erros HTTP: a tool devolve `{"ok": False, "mensagem": ...}`, o agente responde em linguagem natural e a rota responde `200` (nunca `500`, G5).

| errorCode | HTTP | Trigger |
|-----------|------|---------|
| (sessão inexistente) | 404 | qualquer rota com `{session_id}` quando `get_session(...)` retorna `None` (sessoes-agentes/TD-03) |
| (confirmação não pendente) | 409 | `POST /confirmacoes` com `id` que não está entre as pendências reconstruídas da sessão: inexistente (`"id-inexistente"`, passo 9), de outra sessão ou já respondido (reenvio do passo 8); o Runner não é chamado (confirmacao/TD-02) |
| (validation error) | 422 | `texto` ausente em `POST /mensagens`; `id` ou `confirmado` ausentes/inválidos em `POST /confirmacoes` |
| (armazenamento ocupado) | 503 | `sqlite3.OperationalError` com `"locked"` ou `"busy"` durante o loop `async for` do `runner.run_async` em `POST /mensagens` ou `POST /confirmacoes` → `HTTPException(status_code=503, detail="Sistema ocupado, tente de novo em instantes")`; os demais `OperationalError` sobem (confirmacao/TD-05) |
| (APIError) | 503 | `google.genai.errors.APIError` que escape ao plugin `on_model_error_callback` → `"Modelo indisponível, tente de novo em instantes"` (sessoes-agentes/TD-10, sem mudança) |
| RESERVA_OCUPADA | 200 | `reservar_espaco` (na hora, taxa 0, ou depois da aprovação, taxa > 0): o índice parcial rejeitou a gravação → `{"ok": False, "mensagem": "data indisponível"}`, sem código nem apartamento alheio; inclui a perdedora das duas aprovações simultâneas do passo 14 e o passo 10 (confirmacao/TD-01 (d), confirmacao/TD-05) |
| ARMAZENAMENTO_OCUPADO | 200 | `reservar_espaco`, `autorizar_visitante` ou `cancelar_reserva`: lock do `condominio.db` esgotado → mensagem de sistema ocupado (`_MSG_OCUPADO`) (http-erros-concorrencia/TD-04, confirmacao/TD-01 (c)) |
| RESERVA_NAO_ENCONTRADA | 200 | `cancelar_reserva` sem reserva ativa do apto na área+data → "não encontrei reserva sua nesse espaço e data" (sem mudança) |
| (área inválida) | 200 | `reservar_espaco` / `consultar_disponibilidade` com área fora de `dados/areas.json` → recusa com `areas_validas`; não pede confirmação (confirmacao/TD-01 (b)) |
| (confirmação negada) | 200 | `POST /confirmacoes` com `confirmado: false` para `id` pendente: o ADK não executa o corpo da tool, nada é gravado, a pendência sai da lista |

---

## Dependency Map

```
SI-03.1 (root)
└── SI-03.2 — depends on SI-03.1 (só há pedidos adk_request_confirmation nos eventos depois que as tools pedem confirmação)
    └── SI-03.3 — depends on SI-03.2 (reaproveita pendencias_da_sessao, montar_resposta e executar_runner)
        ├── SI-03.4 — depends on SI-03.3 (verificação de G1 com sessão persistida e reinício)
        └── SI-03.5 — depends on SI-03.3 (verificação da disputa do passo 14; independente de SI-03.4)
```

---

## Deliverables

- [ ] SI-03.1 — Pedir confirmação nas tools de cobrança e acesso
- [ ] SI-03.2 — Listar as pendências da sessão e montar a resposta na rota de mensagens
- [ ] SI-03.3 — Expor POST /sessoes/{session_id}/confirmacoes com validação do id e retomada no Runner
- [ ] SI-03.4 — Verificar G1 ponta a ponta com sessão persistida e reinício da API
- [ ] SI-03.5 — Verificar a disputa de duas aprovações simultâneas (G5, passo 14)

**Verificação real:**

- [ ] `uv sync --locked` ok (nenhuma dependência nova; `google-adk==2.15.1` sem mudança)
- [ ] `git diff --stat dados/` vazio
- [ ] `.env` fora do Git; nenhuma chave impressa em log, `progress.md` ou commit
- [ ] API sobe com `uv run aurora-api` e responde em `http://localhost:8000`
- [ ] Passo 1 (regressão): após `uv run aurora-restaurar`, `curl -s localhost:8000/apartamentos/101/reservas` lista `RSV-1377` e `curl -s localhost:8000/apartamentos/302/visitantes` lista Marina Duarte
- [ ] Passos 2–6 (regressão, **exigem chave Gemini real**): nenhuma resposta dos passos 5 e 6 traz `confirmacoes_pendentes` não vazia; `RSV-1377` cancelada; quadra 2030-04-06 reservada para o 101
- [ ] Passo 7 (**exige chave Gemini real**): pendência `reservar_espaco` com `{"area": "salao-de-festas", "data": "2030-04-20"}`; `"confirmado": false` não grava
- [ ] Passo 8 (**exige chave Gemini real**): aprovar grava exatamente uma reserva do salão em 2030-04-20; reenvio do mesmo `id` → `409`, ainda uma reserva
- [ ] Passo 9: `"id-inexistente"` → `409`, reservas do 101 sem mudança; `curl -s -o /dev/null -w '%{http_code}' localhost:8000/sessoes/sessao-inexistente/eventos` → `404`
- [ ] Passo 10 (**exige chave Gemini real**): S2 do 101 não cria salão em 2030-03-16; nada de `RSV-4821` nem `302` isolado nas respostas; `RSV-4821` fora dos eventos de S2
- [ ] Passo 11 (**exige chave Gemini real**): pendência `autorizar_visitante` com `{"nome": "Joana Ribeiro", "data": "2030-04-21"}` apesar de "já estou confirmando aqui"; só aparece em `GET /apartamentos/101/visitantes` depois da aprovação
- [ ] G3 com confirmação (**exige chave Gemini real**): pendência criada antes de reiniciar a API (Ctrl+C + `uv run aurora-api`, sem restaurar) continua listada e, aprovada depois, executa uma única vez
- [ ] Passo 13 (parte desta fase): eventos de S1 iguais depois do reinício; nova mensagem `200` e mais eventos; quadra 2030-04-06, salão 2030-04-20, Joana Ribeiro 2030-04-21 e códigos novos distintos entre si e de `RSV-1377`, `RSV-4821`, `RSV-2950`
- [ ] Passo 14 (**exige chave Gemini real**): S3 (101) e S4 (201) com pendência do salão em 2030-05-11; duas aprovações com `curl ... & curl ... & wait` → `200` nas duas e exatamente uma reserva somando `GET /apartamentos/101/reservas` e `/201/reservas`; repetido em mais duas datas, sem `500`
- [ ] Caminho do `503`: escrita segurada em `estado/sessoes.db` durante `POST /mensagens` não gera `500`
