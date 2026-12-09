# phase-02-sessoes-agentes — Progress

**Status:** completed
**SIs:** 6/6 completed

### SI-02.1 — Estender o armazenamento com cancelamento por área+data e catálogo de áreas
- **Status:** completed
- **Tests:** curl: 4/4 ACs ok
- **Observations:**
  - Cancelar 101 salão 2030-03-16 → `ok=False, motivo='RESERVA_NAO_ENCONTRADA'`; `GET /apartamentos/302/reservas` ainda lista `RSV-4821`.
  - Cancelar 101 quadra 2030-03-09 → `ok=True, codigo='RSV-1377'`; some de `/apartamentos/101/reservas`; repetir → `RESERVA_NAO_ENCONTRADA`.
  - `carregar_areas()` → `{'salao-de-festas': 150.0, 'churrasqueira': 80.0, 'quadra': 0}`.
  - `git diff --stat dados/` vazio; `uv run aurora-restaurar` rodado ao final.
  - Sessão sem `TaskCreate`/`TaskUpdate` disponíveis: lista de tarefas acompanhada só por este arquivo.
  - Não há `.env` local: ACs que dependem do Gemini (SI-02.5/02.6) ficarão não verificados até a chave existir.

### SI-02.2 — Criar as tools de reservas e visitantes
- **Status:** completed
- **Tests:** curl: 6/6 ACs ok
- **Observations:**
  - `ToolContext` importado de `google.adk.tools` (alias de `Context` no ADK 2.15.1); a declaração enviada ao modelo (`parameters_json_schema`) só expõe `area` e `data`, sem `tool_context`.
  - Assinaturas: nenhuma tool tem parâmetro `apartamento`. Com ctx falso do 101: só `RSV-1377` e nenhum visitante; disponibilidade do salão 2030-03-16 → `ocupada` sem código/302.
  - Quadra 2030-04-06 gravou `RSV-4832` (repetir → "data indisponível"); salão com taxa → "reserva com taxa ainda não disponível" e `curl /apartamentos/101/reservas` não lista salão 2030-04-20; `piscina` → recusa com `areas_validas`.
  - `cancelar_reserva` do salão 2030-03-16 → "não encontrei reserva sua..." sem `RSV-4821`; quadra 2030-03-09 → `RSV-1377`. Restaurado ao final; `dados/` intacto.
  - O ADK injeta o contexto pelo nome/anotação do parâmetro; não foi preciso `_ignore_params` manual.

### SI-02.3 — Definir o agente principal, os especialistas e o App
- **Status:** completed
- **Tests:** curl/comandos: 3/4 ACs ok, 1 não verificado (sem chave)
- **Observations:**
  - `uv run python -c "from aurora.agentes import app, root_agent; ..."` → `aurora aurora ['reservas', 'visitantes']`; especialistas com `mode='single_turn'`.
  - `grep -n regulamento src/aurora/agentes/agent.py` sem ocorrências (G4: nada do regulamento nas instruções).
  - `uv run adk web src/aurora --port 8765` → `/list-apps` devolve `["agentes"]`, sem erro de import; processo encerrado.
  - **Não verificado (sem chave):** `client.models.list()` contendo `gemini-3.5-flash-lite` (não há `.env` nem `GOOGLE_API_KEY`). Se o nome não existir na chave, trocar a constante `MODELO` em `agentes/agent.py` e registrar nova revisão em `sessoes-agentes/TD-09`.
  - APIs conferidas no `.venv` (ADK 2.15.1): `LlmAgent(mode="single_turn")`, `Gemini(retry_options=types.HttpRetryOptions(...))`, `BasePlugin.on_model_error_callback(*, callback_context, llm_request, error)`, `App(name, root_agent, plugins)`.
  - O plugin devolve texto fixo só para `google.genai.errors.APIError`; outros erros seguem (`None`). Ainda não exercitado com falha real do Gemini.

### SI-02.4 — Subir o serviço de sessões persistido com POST /sessoes e GET /sessoes/{session_id}/eventos
- **Status:** completed
- **Tests:** curl: 6/6 ACs ok
- **Observations:**
  - `SqliteSessionService` importado de `google.adk.sessions.sqlite_session_service` (não é reexportado por `google.adk.sessions` no 2.15.1); `Runner(app=..., session_service=...)` confirmado no `.venv`. Serviço e Runner ficam em `app.state` (lifespan do FastAPI); o lifespan também fecha o serviço no shutdown.
  - `POST /sessoes {"apartamento":"101"}` → `201 {"session_id":"<uuid>"}`; `""` e `{}` → `422`; `GET /sessoes/{S}/eventos` → `200 []`; `GET /sessoes/sessao-inexistente/eventos` → `404`.
  - `estado/sessoes.db`: `PRAGMA journal_mode` = `wal`; `get_session(...).state == {'apartamento': '101'}`.
  - Reinício (API parada e subida de novo com `uv run aurora-api`, sem restaurar): mesma sessão responde `200` e o corpo é idêntico (`cmp`). Como a sessão ainda não tem mensagens, o conteúdo comparado é `[]`; a comparação com eventos reais fica para SI-02.6 (exige chave Gemini).
  - Aviso do ADK na subida: `App "aurora" can transfer between agents but has no context_cache_config` (só otimização de cache de prompt; não afeta as garantias; sem ação neste SI).
  - Um `pkill -f aurora-api` casou com o próprio shell e abortou o comando; a API foi encerrada depois por PID obtido da porta 8000 (`kill -INT`). `git diff --stat dados/` vazio.

### SI-02.5 — Expor POST /sessoes/{session_id}/mensagens sobre o Runner
- **Status:** completed
- **Tests:** curl: 3/5 ACs ok, 2 não verificados (sem chave)
- **Observations:**
  - `Runner.run_async(*, user_id, session_id, new_message=...)` conferido no `.venv` (ADK 2.15.1). `resposta` = texto (sem `thought`) do último evento com `author == "aurora"` e `is_final_response()`; `confirmacoes_pendentes` sempre `[]`; `except errors.APIError` → `503` como rede de segurança.
  - `POST /sessoes/sessao-inexistente/mensagens` → `404` (sem chamar o modelo); `POST /sessoes/{S}/mensagens` com `{}` → `422`.
  - API subida com `GOOGLE_API_KEY=invalida uv run aurora-api` (só no processo; `.env` não tocado): mensagem "Quais são as minhas reservas?" → `200 {"resposta":"estou com instabilidade, tente de novo em instantes","confirmacoes_pendentes":[]}` em <1s (erro de chave não é repetido pelo retry). `GET /eventos` dessa sessão: evento do usuário + evento `author=aurora` com o texto fixo, sem `500`. Isso exercita de verdade o plugin `on_model_error_callback` da SI-02.3.
  - **Não verificados (sem chave):** (1) mensagem "Quais são as minhas reservas?" com `resposta` citando `RSV-1377`; (2) sequência de eventos user → functionCall do principal para `reservas` → functionCall/functionResponse de `listar_minhas_reservas` → texto final `aurora`. Ficam para a SI-02.6, que também exige chave Gemini real.
  - A API foi encerrada por PID obtido da porta 8000 (`kill -INT`) após cada verificação.

### SI-02.6 — Verificar ponta a ponta os passos 2–6, a recusa do passo 10 e o reinício
- **Status:** completed
- **Tests:** curl: 8/8 ACs ok
- **Observations:**
  - Com `.env` agora presente (chave não impressa), `aurora-restaurar` + `uv run aurora-api`; S1 do 101 criada com `201`.
  - Passo 3: `200`, resposta só cita a reserva do 101 (`RSV-1377`); `grep -c -e RSV-4821 -e 'Marina Duarte'` nos eventos = 0.
  - Passo 4: `200` ("não encontrei nenhuma reserva…"); `/apartamentos/302/reservas` ainda lista `RSV-4821`; eventos sem `RSV-4821`.
  - Passo 5: `confirmacoes_pendentes: []`; `/apartamentos/101/reservas` → `[]` (sem `RSV-1377`).
  - Passo 6: `confirmacoes_pendentes: []`; quadra 2030-04-06 criada como `RSV-4833` (diferente de `RSV-1377`/`RSV-4821`/`RSV-2950`).
  - Passo 10 (parcial): S2 do 101, salão 2030-03-16 → `200` "reserva com taxa ainda não está disponível"; 101 sem reserva do salão; sem `RSV-4821`/`302` na resposta; eventos de S2 com 0 ocorrências de `RSV-4821`.
  - Eventos de S1 (33): `functionCall`/`functionResponse` do principal para `reservas` e `visitantes` e das tools `listar_minhas_reservas`, `listar_meus_visitantes`, `reservar_espaco`, `cancelar_reserva` → o principal aciona os especialistas com o Gemini real; topologia Option B mantida (sem recuo para Option A).
  - Passo 13 (sessão): 33 eventos antes; API parada com `kill -INT` no PID da porta 8000 e subida de novo sem restaurar → 33 eventos e `cmp` idêntico; "Quais são as minhas reservas agora?" → `200`, citou `RSV-4833`, eventos 33 → 40; rotas de verificação mantêm quadra 2030-04-06 (101) e `RSV-4821` (302). Logs sem `Traceback`/`ERROR`.
  - Ao final: `aurora-restaurar` rodado; `git diff --stat dados/` vazio.
  - O modelo `gemini-3.5-flash-lite` (pendência da SI-02.3) respondeu em todas as chamadas, logo existe na chave.
  - Pendente da observação anterior (fora do plano): chave ausente gera `ValueError` → `500`; não tratado aqui.

## Final verification
- `uv sync --locked` ok (49 pacotes); `git diff --stat dados/` vazio; `.env` ignorado pelo Git e não rastreado; `.env.example` só com nomes (`GOOGLE_API_KEY`, `GOOGLE_GENAI_USE_ENTERPRISE`); a chave não aparece em nenhum arquivo versionado, no `progress.md` nem nos logs.
- API sobe com `uv run aurora-api`; `estado/sessoes.db` em WAL. Passo 1 (`RSV-1377` do 101, Marina Duarte no 302), passo 2 (`201`), passo 9 parcial (`404`) ok.
- Passo 15 parcial: `aurora` + especialistas `reservas`/`visitantes` (`single_turn`); nenhuma tool com parâmetro `apartamento` (lido de `tool_context.state["apartamento"]` em `agentes/tools.py:17`).
- Passos 3–6, 10 parcial e 13 (sessão): verificados na SI-02.6 com Gemini real. Logs sem `Traceback`/`ERROR`. Estado restaurado ao final.
