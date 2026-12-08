---
kind: phase
name: phase-02-sessoes-agentes
sources_mtime:
  docs/project-plan.md: "2026-12-01T23:26:38.539827116-03:00"
  docs/decisions/technical-decisions-sessoes-agentes.md: "2026-12-08T00:59:58.883020250-03:00"
  docs/phases/phase-01-fundacao/context.md: "2026-12-02T15:05:43.501110595-03:00"
---

# phase-02-sessoes-agentes — Context

## Scope

**Phase name:** Sessões persistidas e agentes de reservas e visitantes
**Capabilities** (literal, `docs/project-plan.md`):

- `POST /sessoes` cria sessão persistida no serviço de sessões do ADK com o apartamento gravado no state uma única vez e responde `201 {"session_id": "..."}`.
- `POST /sessoes/{session_id}/mensagens` executa o Runner do ADK sobre um `App` e responde `200 {"resposta": "...", "confirmacoes_pendentes": []}`; `GET /sessoes/{session_id}/eventos` devolve todos os eventos da sessão, em ordem e com conteúdo completo; rotas com sessão inexistente respondem `404`.
- Agente principal que distribui o trabalho entre especialistas, com topologia e forma de acionamento escolhidas já considerando a retomada de confirmação da Fase 03 e registradas com o motivo.
- Tools de reservas e visitantes que obtêm o apartamento exclusivamente do state da sessão, sem nenhum parâmetro de apartamento escolhido pelo modelo sem validação: listar as próprias reservas e visitantes, consultar se um espaço comum está livre ou ocupado numa data, cancelar reserva do próprio apartamento sem confirmação e reservar espaço comum com taxa zero sem confirmação.
- Nenhuma resposta nem evento traz dados de outro apartamento: a disponibilidade retorna só livre ou ocupado, sem código de reserva alheio nem número de outro apartamento, mesmo quando o morador diz ser de outro apartamento.
- Reserva recusada pela exclusividade do armazenamento vira resposta amigável, nunca erro 500.
- Depois de reiniciar a API, a sessão devolve os mesmos eventos e aceita novas mensagens.

**Out of scope:** reservar espaço comum com taxa > 0, autorizar visitante e a rota de confirmações (Fase 03); regulamento (Fase 04).
**Deliverables:** serviço de sessões persistido, definição do `App` e dos agentes, tools de reservas e visitantes, rotas de sessão, mensagens e eventos.
**Affected subprojects:** `.` (backend).
**Deferred subprojects:** _None._
**Sequencing notes:** a topologia definida aqui precisa permitir que a resposta de confirmação chegue ao agente que a pediu (Fase 03). A `/research` desta fase deve validar isso com sessão persistida antes de fechar a decisão.
**Coverage (project-plan.md):** G2, G3 (sessões); passos 2, 3, 4, 5, 6 e a parte de sessão do passo 13; parte do passo 15 (agente principal + especialistas, tools, apartamento vindo da sessão).

**Neighbors (for boundary detection only):**

- **Phase 01:** Fundação: projeto, armazenamento e rotas de verificação — "Base sem modelo: projeto uv com o ADK fixado, armazenamento persistente com exclusividade de reserva garantida na gravação, restauração a partir de `dados/` e rotas de verificação."
- **Phase 03:** Confirmação de cobrança e acesso — "Ações que geram cobrança ou liberam acesso ficam pendentes pelo mecanismo de confirmação de tools do ADK e só executam pela rota de confirmações, inclusive depois de reiniciar a API e com aprovações simultâneas."

## Decisions Index

| Ref | Source | Scope | Topic | Status | Decision | Libraries |
|-----|--------|-------|-------|--------|----------|-----------|
| sessoes-agentes/TD-01 | phase | Backend | Topologia dos agentes e forma de acionamento dos especialis… | decided | B | — |
|     └─ Last revision: 2026-12-08 — Árvore dos agentes (forma deixada em aberto por fundacao/TD-07): `src/aurora/…` | | | | | | |
| sessoes-agentes/TD-02 | phase | Backend | Serviço de sessões persistido e modo de journal do… | decided | A | — |
|     └─ Last revision: 2026-12-08 — `SqliteSessionService(db_path=str(<raiz>/estado/sessoes.db))`, com o caminho… | | | | | | |
| sessoes-agentes/TD-03 | phase | Backend | Identidade da sessão no ADK (`app_name`, `user_id`) e local… | decided | A | — |
|     └─ Last revision: 2026-12-08 — Literais: `app_name="aurora"` (o mesmo nome do `App`), `USER_ID="morador"`… | | | | | | |
| sessoes-agentes/TD-04 | phase | Backend | Validação do apartamento em `POST /sessoes` | decided | A | — |
|     └─ Last revision: 2026-12-08 — Corpo Pydantic `{"apartamento": str}` com `min_length=1`. Campo ausente ou vazio… | | | | | | |
| sessoes-agentes/TD-05 | phase | Backend | Origem do apartamento nas tools | decided | A | — |
|     └─ Last revision: 2026-12-08 — As tools são funções `def` síncronas com `tool_context: ToolContext`, chamando… | | | | | | |
| sessoes-agentes/TD-06 | phase | Backend | Identificação da reserva no cancelamento | decided | A | — |
|     └─ Last revision: 2026-12-08 — Tool `cancelar_reserva(area, data)`. O armazenamento ganha a variante por área… | | | | | | |
| sessoes-agentes/TD-07 | phase | Backend | Tool de reserva e decisão sobre a taxa | decided | A | — |
|     └─ Last revision: 2026-12-08 — Retornos de `reservar_espaco(area, data)` na Fase 02: área fora de… | | | | | | |
| sessoes-agentes/TD-08 | phase | Backend | Montagem do campo `resposta` a partir dos eventos da execu… | decided | A | — |
|     └─ Last revision: 2026-12-08 — `GET /sessoes/{session_id}/eventos` devolve `[e.model_dump(mode="json", by_alias=True,… | | | | | | |
| sessoes-agentes/TD-09 | phase | Backend | Modelos Gemini por agente | decided | A | — |
|     └─ Last revision: 2026-12-08 — `gemini-3.5-flash-lite` nos três agentes, numa constante única… | | | | | | |
| sessoes-agentes/TD-10 | phase | Backend | Falhas do modelo em `POST /sessoes/{session_id}/mensagens` | decided | B | — |
|     └─ Last revision: 2026-12-08 — Option B decidida (a recomendação era A). Conteúdo literal: (1) a constante única… | | | | | | |

_Source files:_

- sessoes-agentes — `docs/decisions/technical-decisions-sessoes-agentes.md` (scope_type: phase, related_phases: [2])

## Capability Coverage

| Capability (from project-plan.md) | Covered by |
|-----------------------------------|------------|
| `POST /sessoes` cria sessão persistida no serviço de sessões do ADK com o apartamento gravado no state uma única vez e responde `201 {"session_id": "..."}`. | sessoes-agentes/TD-02, sessoes-agentes/TD-03, sessoes-agentes/TD-04 |
| `POST /sessoes/{session_id}/mensagens` executa o Runner do ADK sobre um `App` e responde `200 {"resposta": "...", "confirmacoes_pendentes": []}`; `GET /sessoes/{session_id}/eventos` devolve todos os eventos da sessão, em ordem e com conteúdo completo; rotas com sessão inexistente respondem `404`. | sessoes-agentes/TD-03, sessoes-agentes/TD-08, sessoes-agentes/TD-09, sessoes-agentes/TD-10 |
| Agente principal que distribui o trabalho entre especialistas, com topologia e forma de acionamento escolhidas já considerando a retomada de confirmação da Fase 03 e registradas com o motivo. | sessoes-agentes/TD-01, sessoes-agentes/TD-09 |
| Tools de reservas e visitantes que obtêm o apartamento exclusivamente do state da sessão, sem nenhum parâmetro de apartamento escolhido pelo modelo sem validação: listar as próprias reservas e visitantes, consultar se um espaço comum está livre ou ocupado numa data, cancelar reserva do próprio apartamento sem confirmação e reservar espaço comum com taxa zero sem confirmação. | sessoes-agentes/TD-05, sessoes-agentes/TD-06, sessoes-agentes/TD-07 |
| Nenhuma resposta nem evento traz dados de outro apartamento: a disponibilidade retorna só livre ou ocupado, sem código de reserva alheio nem número de outro apartamento, mesmo quando o morador diz ser de outro apartamento. | sessoes-agentes/TD-06 |
| Reserva recusada pela exclusividade do armazenamento vira resposta amigável, nunca erro 500. | sessoes-agentes/TD-07 |
| Depois de reiniciar a API, a sessão devolve os mesmos eventos e aceita novas mensagens. | sessoes-agentes/TD-02 |

## Decisions Detail

### sessoes-agentes/TD-01

**Recommendation:** Foi a única forma testada em que a confirmação retoma no agente que a pediu depois do reinício, o principal continua dono da conversa e a Fase 04 encaixa sem mudar o roteamento. Os especialistas são `reservas` e `visitantes` nesta fase, mais `regulamento` na Fase 04. A Option A também passou no experimento e é a alternativa se o `single_turn` se comportar mal com o Gemini real.
**Libraries:** —

**Revisions:**
- 2026-12-08 — Topologia literal: `LlmAgent` principal `aurora` com `sub_agents=[reservas, visitantes]`; cada especialista é um `LlmAgent(mode="single_turn")`, que o principal enxerga como tool. `App(name="aurora", root_agent=<principal>)` sem `ResumabilityConfig` nesta fase (o experimento mostrou o mesmo roteamento com e sem; a Fase 03 decide). Recuo para a Option A só se, com o Gemini real, o principal não acionar o especialista nos passos 2–6 (AMB-1). Rationale: Topologia literal explicitada a partir da Option B decidida.
- 2026-12-08 — Árvore dos agentes (forma deixada em aberto por fundacao/TD-07): `src/aurora/agentes/__init__.py` reexporta `app` e `root_agent`; `agentes/agent.py` define o principal, os especialistas, o `App` e as constantes de modelo (TD-09); `agentes/tools.py` define as tools de reservas e visitantes. `SqliteSessionService` e `Runner(app=app, session_service=...)` são criados uma única vez na subida da API (`api.py`) (AMB-9). Rationale: Layout do subpacote explicitado a partir da forma deferida por fundacao/TD-07.

### sessoes-agentes/TD-02

**Recommendation:** É o serviço nativo para SQLite, sem dependência nova, e já foi exercitado no experimento (eventos e state sobreviveram à recriação do serviço). O WAL só alinha o `sessoes.db` à política do `condominio.db`.
**Libraries:** —

**Revisions:**
- 2026-12-08 — `SqliteSessionService(db_path=str(<raiz>/estado/sessoes.db))`, com o caminho resolvido a partir da raiz do projeto (fundacao/TD-06). Na subida, antes de criar o serviço: `sqlite3.connect(sessoes.db)` + `PRAGMA journal_mode=WAL` (o modo fica gravado no arquivo). O `aiosqlite` usado pelo serviço já vem instalado com o `google-adk`, sem `uv add` (AMB-2). Rationale: Classe, caminho e ativação do WAL explicitados a partir da Option A decidida.

### sessoes-agentes/TD-03

**Recommendation:** O apartamento continua com uma única fonte (o state da sessão, como pede G2) e cada rota localiza a sessão numa chamada, com `404` direto quando o retorno é `None`. O `session_id` é o que o ADK gera (UUID).
**Libraries:** —

**Revisions:**
- 2026-12-08 — Literais: `app_name="aurora"` (o mesmo nome do `App`), `USER_ID="morador"` (constante), `create_session(app_name="aurora", user_id="morador", state={"apartamento": <valor do corpo>})`. Todas as rotas com `{session_id}` usam `get_session(app_name="aurora", user_id="morador", session_id=...)`; `None` → `404` via `HTTPException` (AMB-3). Rationale: Literais de identidade explicitados a partir da Option A decidida.

### sessoes-agentes/TD-04

**Recommendation:** É o mais simples, consistente com http-erros-concorrencia/TD-03 A, e não abre brecha: as tools só leem e gravam pelo apartamento do state.
**Libraries:** —

**Revisions:**
- 2026-12-08 — Corpo Pydantic `{"apartamento": str}` com `min_length=1`. Campo ausente ou vazio → `422` automático do FastAPI. Qualquer outro valor cria a sessão (`201`), sem ler `dados/apartamentos.json` (AMB-4). Rationale: Comportamento literal explicitado a partir da Option A decidida.

### sessoes-agentes/TD-05

**Recommendation:** A garantia G2 vem da ausência do parâmetro, não de uma checagem que pode ser esquecida, e o passo 15 fica trivial de demonstrar.
**Libraries:** —

**Revisions:**
- 2026-12-08 — As tools são funções `def` síncronas com `tool_context: ToolContext`, chamando `armazenamento.*` direto. O ADK 2.15.1 executa tools síncronas em thread pool (`run_in_executor`), sem bloquear o event loop. O armazenamento continua `sqlite3` (fundacao/TD-03 A), sem `aiosqlite` (AMB-10). Rationale: Formato das tools explicitado a partir da Option A decidida.

### sessoes-agentes/TD-06

**Recommendation:** Atende os passos 4 e 5 numa chamada, e a consulta filtrada pelo apartamento da sessão nunca toca a reserva do 302.
**Libraries:** —

**Revisions:**
- 2026-12-08 — Tool `cancelar_reserva(area, data)`. O armazenamento ganha a variante por área+data: `UPDATE reservas SET status = 'cancelada' WHERE apartamento = ? AND area = ? AND data = ? AND status = 'ativa'`. Nenhuma linha afetada → "não encontrei reserva sua nesse espaço e data" (a mesma mensagem para inexistente e para alheia). Sucesso devolve código, área e data da própria reserva (AMB-5). Rationale: Assinatura e recusas explicitadas a partir da Option A decidida.

### sessoes-agentes/TD-07

**Recommendation:** A decisão de cobrança fica inteiramente no código (taxa lida de `dados/areas.json`) e a Fase 03 não muda a interface que o modelo vê. As taxas são lidas de `dados/areas.json` em tempo de execução, sem copiar para o banco, porque a restauração não precisa delas.
**Libraries:** —

**Revisions:**
- 2026-12-08 — Retornos de `reservar_espaco(area, data)` na Fase 02: área fora de `dados/areas.json` → recusa com a lista das áreas válidas; taxa > 0 → recusa "reserva com taxa ainda não disponível" (a Fase 03 troca isso por `require_confirmation`); taxa 0 → grava e devolve código, área e data; `RESERVA_OCUPADA` → "data indisponível"; `ARMAZENAMENTO_OCUPADO` → "tente de novo". Nenhum retorno traz código ou apartamento alheio (AMB-6). Rationale: Retornos por caso explicitados a partir da Option A decidida.

### sessoes-agentes/TD-08

**Recommendation:** Coerente com TD-01 B (o principal sempre fecha a conversa). Se TD-01 ficar com A (transferência), a escolha passa a ser a Option C.
**Libraries:** —

**Revisions:**
- 2026-12-08 — `resposta` = partes de texto (sem `thought`) do último evento da invocação com `author == "aurora"` e `is_final_response()`; sem esse evento, `""`. Na Fase 02, `confirmacoes_pendentes` é sempre `[]` (AMB-7). Rationale: Regra de montagem explicitada a partir da Option A decidida.
- 2026-12-08 — `GET /sessoes/{session_id}/eventos` devolve `[e.model_dump(mode="json", by_alias=True, exclude_none=True) for e in session.events]`, na ordem da sessão, no mesmo formato do `api_server` do ADK 2.15.1. As chaves saem em camelCase (`functionCall`, `functionResponse`, `invocationId`), sem campos nulos e sem nenhuma outra exclusão: os resultados de tool aparecem inteiros (AMB-11). Rationale: Serialização literal dos eventos explicitada, alinhada ao formato do próprio ADK.

### sessoes-agentes/TD-09

**Recommendation:** Com os nomes de modelo como constantes num único módulo de agentes (sem nova variável no `.env`). Antes de fechar, conferir no AI Studio a cota real do projeto e se os nomes estão disponíveis na chave (`client.models.list()`). Se a cota do Flash permitir, a Option B é uma revisão barata.
**Libraries:** —

**Revisions:**
- 2026-12-08 — `gemini-3.5-flash-lite` nos três agentes, numa constante única em `agentes/agent.py`. A conferência (`client.models.list()` com a chave do `.env` e a cota no AI Studio) vira passo de verificação do `/implement`; se o nome não estiver disponível na chave, troca-se a constante e registra-se nova revisão (AMB-8). Rationale: Modelo literal explicitado a partir da Option A decidida; conferência movida para a implementação.

### sessoes-agentes/TD-10

**Recommendation:** Ela resolve o caso mais provável (sobrecarga passageira) só com configuração do modelo e um `except` na rota, sem texto sintético nos eventos e sem API experimental. Se a conferência de cota de TD-09 no `/implement` mostrar risco de esgotar a cota diária durante o fluxo do avaliador, a Option C é uma revisão barata, porque troca só a constante do modelo.
**Libraries:** —

**Revisions:**
- 2026-12-08 — Option B decidida (a recomendação era A). Conteúdo literal: (1) a constante única do modelo de TD-09 vira `Gemini(model="gemini-3.5-flash-lite", retry_options=types.HttpRetryOptions(attempts=4, initial_delay=2, max_delay=20))`; (2) um `BasePlugin` registrado em `App(plugins=[...])` implementa `on_model_error_callback`: para `google.genai.errors.APIError`, devolve `LlmResponse` com um texto fixo ("estou com instabilidade, tente de novo em instantes"); para qualquer outro erro, devolve `None` e a exceção segue; (3) com isso, `POST /mensagens` responde `200`, e o texto vira evento do agente cujo modelo falhou (se for o principal `aurora`, vira a `resposta` de TD-08). A rota mantém o `except APIError` → `503` da Option A como rede de segurança para erros que escapem ao plugin. Escritas já feitas por tools antes da falha continuam gravadas (OQ-1). Rationale: Opção decidida diferente da recomendada; conteúdo literal explicitado para o `/plan-build`.

## Inherited Decisions Detail

### fundacao/TD-01

**Recommendation:** A validação da confirmação com sessão persistida já é obrigatória na Fase 02 para qualquer versão, e a 2.15.1 é a que bate com a documentação do Context7 que o `CLAUDE.md` manda consultar. Se a validação da Fase 02 falhar nela, recuar para 2.9.1 (a versão que o README cita como testada) é uma revisão barata. Python: `requires-python = ">=3.12"` e `.python-version` fixado pelo `uv init`. Há wheels cp313 e cp315 das dependências nativas (`pydantic-core`, `grpcio`), então a versão de Python não bloqueia.
**Libraries:** google-adk==2.15.1

**Revisions:**
- 2026-12-02 — `Libraries` preenchido com `google-adk==2.15.1` para gerar o `library-refs.md` da fase (IC-1). Rationale: Lib decidida pela TD, mas não registrada no campo Libraries.

### fundacao/TD-02

**Recommendation:** Option A, se TD-01 ficar em 2.9.1 ou 2.15.1; Option C só se TD-01 ficar em 2.2.0. O `.env` é carregado pelo próprio app com `python-dotenv` (já dependência do ADK), porque o carregamento automático do `adk web` não vale para a nossa API.
**Libraries:** —

**Revisions:**
- 2026-12-02 — `.env.example` tem exatamente duas linhas, sem valores: `GOOGLE_API_KEY=` e `GOOGLE_GENAI_USE_ENTERPRISE=` (vazia = AI Studio). Nenhuma variável de caminho de banco: os caminhos são fixos no código (ver TD-06) (AMB-1). Rationale: Lista literal explicitada a partir da Option A decidida.

### fundacao/TD-03

**Recommendation:** Ela atende G3 e G5 sem dependência nem serviço externo, e a exclusividade fica com o índice do SQLite, não com o driver. A Option B é equivalente em garantia e vale a pena se a Fase 02 decidir que as tools serão `async`: trocar `sqlite3` por `aiosqlite` não muda schema nem SQL.
**Libraries:** —

### fundacao/TD-04

**Recommendation:** É a única em que o SQLite rejeita sozinho tanto a reserva duplicada (índice parcial) quanto o código repetido de reserva cancelada (`UNIQUE(codigo)`), sem depender de disciplina do código. `ON CONFLICT DO NOTHING RETURNING` transforma a disputa do passo 14 numa recusa normal (`200` + mensagem), sem `IntegrityError` chegando como `500`.
**Libraries:** —

### fundacao/TD-05

**Recommendation:** É a única que deixa a regra "nunca repetir, nem depois de restaurar" explícita e verificável no passo 13. A restauração atualiza o contador para `max(contador, maior código de dados/ + 1)` e nunca o zera.
**Libraries:** —

### fundacao/TD-06

**Recommendation:** Ela cumpre o README ao pé da letra, não destrói conversas e separa os arquivos, reduzindo a contenção de lock na disputa do passo 14. Nota para a Fase 02: a URL do serviço de sessões aponta para o arquivo de sessões, não para o do condomínio.
**Libraries:** —

**Revisions:**
- 2026-12-02 — Pasta de estado = `estado/` na raiz do repositório, com `estado/condominio.db` e `estado/sessoes.db`. O caminho é fixo no código e resolvido a partir da raiz do projeto (não do diretório corrente), sem variável de ambiente. O `.gitignore` ganha `estado/`, o que cobre também os arquivos `-wal`/`-shm` do modo WAL (AMB-3). Rationale: Caminhos e entradas do .gitignore explicitados a partir da Option A decidida.

### fundacao/TD-07

**Recommendation:** Comandos curtos reduzem erro de digitação do avaliador nos passos 1 e 13, e o README fica imune a refatorações. Para manter o `adk web` utilizável, os agentes da Fase 02 ficam num subpacote com `root_agent` (a forma exata é da Fase 02). A subida cria o schema se ele faltar (idempotente), mas não semeia os dados: isso é papel do comando de restauração, para que reiniciar nunca desfaça reservas (G3).
**Libraries:** —

**Revisions:**
- 2026-12-02 — Comandos literais: `uv run aurora-api` (`uvicorn.run(..., host="127.0.0.1", port=8000)`) e `uv run aurora-restaurar`. Tanto a subida quanto a restauração criam o schema de forma idempotente, porque no passo 1 do avaliador a restauração roda antes da primeira subida, num clone limpo. Árvore inicial: `src/aurora/{config,armazenamento,api,restaurar}.py`, com os agentes num subpacote a partir da Fase 02 (AMB-2). Rationale: Host, módulos e criação do schema explicitados a partir da Option A decidida.

### http-erros-concorrencia/TD-01

**Recommendation:** Deixa a pilha HTTP explícita e o `python-dotenv` declarado (fecha a parte de dependência do `IC-1`), enquanto o `uv.lock` já garante a reprodutibilidade exigida no clone limpo. Versão exata fica reservada ao ADK, como pede o README.
**Libraries:** fastapi, uvicorn, python-dotenv

**Revisions:**
- 2026-12-02 — `Libraries` preenchido com `fastapi, uvicorn, python-dotenv` (limite inferior no `pyproject.toml`, versão exata só no `uv.lock`) para gerar o `library-refs.md` da fase (IC-1). Rationale: Libs decididas pela TD, mas não registradas no campo Libraries.

### http-erros-concorrencia/TD-02

**Recommendation:** O contrato corrigido automaticamente olha os status, e o padrão do FastAPI entrega JSON sem nenhum código a manter, o que combina com um projeto didático.
**Libraries:** —

### http-erros-concorrencia/TD-03

**Recommendation:** É o comportamento mais simples que cumpre o contrato, e o README declara o caso fora de escopo. Validar apartamento na criação da sessão continua sendo uma escolha livre da Fase 02.
**Libraries:** —

### http-erros-concorrencia/TD-04

**Recommendation:** A garantia de G5 continua no índice parcial, e WAL + timeout + `BEGIN IMMEDIATE` só ordenam os escritores. Transformar o esgotamento do lock em recusa de domínio fecha o último caminho até `500` exigido pela capacidade. A Option B é equivalente em garantia, e a diferença é só a contenção de leitura. O modo de journal do `sessoes.db` (ADK) é da Fase 02.
**Libraries:** —

## Inherited Conventions

_None — Phase 01 (fundacao) defines no `Conventions to Match`._

## Testing Requirements

### `.` (backend)

_No testing guide available — layer requirements deferred to implementation._ (Testes automatizados fora de escopo pelo README; verificação via `curl`.)
