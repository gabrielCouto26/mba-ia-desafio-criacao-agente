---
kind: phase
name: phase-04-regulamento
sources_mtime:
  docs/project-plan.md: "2026-12-01T23:26:38.539827116-03:00"
  docs/decisions/technical-decisions-regulamento.md: "2026-12-09T18:14:01.042339312-03:00"
  docs/phases/phase-01-fundacao/context.md: "2026-12-02T15:05:43.501110595-03:00"
  docs/phases/phase-02-sessoes-agentes/context.md: "2026-12-08T01:01:23.936115803-03:00"
  docs/phases/phase-03-confirmacao/context.md: "2026-12-09T02:18:05.690999148-03:00"
---

# phase-04-regulamento — Context

## Scope

**Phase name:** Regulamento consultado sob demanda

**Capabilities** (literal, `docs/project-plan.md`):

- Tool de busca sobre `dados/regulamento.md` que devolve apenas o trecho relevante (capítulo ou artigo), nunca o documento inteiro nem trechos de capítulos de outros assuntos.
- Especialista de regulamento que usa essa tool; o agente principal não recebe o regulamento nas instruções.
- A resposta sobre o horário de funcionamento da piscina aos domingos traz o horário exato de fechamento que consta no regulamento.
- Nenhum evento da sessão contém trechos de capítulos do regulamento que tratam de outros assuntos.

**Out of scope:** alterar `dados/regulamento.md`; aplicar regras do regulamento (antecedência, horários, capacidade) às reservas.

**Deliverables:** índice/busca do regulamento, especialista de regulamento integrado à topologia da Fase 02.

**Affected subprojects:**

- `.` (backend) — "**Subprojetos:** `.` (backend)."

**Deferred subprojects:** _None._

**Sequencing notes:** "especialista de regulamento integrado à topologia da Fase 02" (from Entregáveis). Coverage line: "**Cobertura:** G4; passo 12 e a verificação de instruções do agente principal no passo 15."

**Neighbors (for boundary detection only):**

- **Phase 03:** Ações que geram cobrança ou liberam acesso ficam pendentes pelo mecanismo de confirmação de tools do ADK e só executam pela rota de confirmações, inclusive depois de reiniciar a API e com aprovações simultâneas.
- **Phase 05:** README final e execução completa do fluxo do avaliador em clone limpo.

## Decisions Index

| Ref | Source | Scope | Topic | Status | Decision | Libraries |
|-----|--------|-------|-------|--------|----------|-----------|
| regulamento/TD-01 | phase | Backend | Unidade de recorte devolvida pela tool | decided | A | — |
| regulamento/TD-02 | phase | Backend | Como a tool escolhe o trecho | decided | A | — |
|     └─ Last revision: 2026-12-09 — Um capítulo por invocação, garantido no código (AMB-4): | | | | | | |
| regulamento/TD-03 | phase | Backend | Onde o regulamento é carregado e indexado | decided | A | — |
|     └─ Last revision: 2026-12-09 — Especialista e roteamento (AMB-2): | | | | | | |

_Source files:_

- regulamento — `docs/decisions/technical-decisions-regulamento.md` (scope_type: phase, related_phases: [4])

## Capability Coverage

| Capability (from project-plan.md) | Covered by |
|-----------------------------------|------------|
| Tool de busca sobre `dados/regulamento.md` que devolve apenas o trecho relevante (capítulo ou artigo), nunca o documento inteiro nem trechos de capítulos de outros assuntos. | regulamento/TD-01, regulamento/TD-02 |
| Especialista de regulamento que usa essa tool; o agente principal não recebe o regulamento nas instruções. | regulamento/TD-03 |
| A resposta sobre o horário de funcionamento da piscina aos domingos traz o horário exato de fechamento que consta no regulamento. | regulamento/TD-02 |
| Nenhum evento da sessão contém trechos de capítulos do regulamento que tratam de outros assuntos. | regulamento/TD-02 |

## Decisions Detail

### regulamento/TD-01

**Recommendation:** a granularidade "capítulo" é o próprio limite de assunto que a G4 verifica ("capítulos que tratam de outros assuntos"), garante a ausência de vazamento sem heurística, e o custo de 2 a 5 KB por consulta não pesa no orçamento do Gemini.
**Libraries:** —

### regulamento/TD-02

**Recommendation:** com 14 capítulos de títulos claros ("Capítulo IV: Piscina"), a escolha pelo modelo sobre um sumário é mais precisa que qualquer pontuação por palavra, mantém "um capítulo por chamada" no código (a garantia de não misturar mora na tool, não no prompt) e não gasta cota extra. A instrução do especialista pede uma única consulta por assunto da pergunta.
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

### regulamento/TD-03

**Recommendation:** o regulamento é somente leitura e imutável. Indexar em memória a partir de `dados/` é o caminho mais simples, e nenhum texto dele aparece em `agent.py` além dos títulos do sumário no especialista.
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

### confirmacao/TD-01

**Recommendation:** É a única em que nada que grava roda antes da aprovação por construção do ADK, sem leitura prévia nem ramo nosso no caminho crítico. O custo é uma confirmação a mais no passo 10, que o próprio README prevê ("Se aparecer confirmação pendente, aprova"), e a recusa continua vindo do `UNIQUE` sem vazar dado alheio. O callable precisa aceitar `tool_context` (achado do experimento).
**Libraries:** —

**Revisions:**
- 2026-12-09 — Literais (AMB-1):
  - (a) `reservar_espaco` entra no especialista `reservas` como `FunctionTool(reservar_espaco, require_confirmation=_reserva_exige_confirmacao)`, com `def _reserva_exige_confirmacao(area: str, data: str, tool_context: ToolContext) -> bool`, que devolve `taxa(area) > 0` lendo a taxa de `dados/areas.json` pelo código.
  - (b) O callable devolve `False` para taxa 0 e para área inválida. Nesses casos o corpo roda na hora: grava a reserva sem taxa ou recusa a área inválida. Cancelar continua sem confirmação.
  - (c) Nova tool `autorizar_visitante(nome: str, data: str, tool_context: ToolContext) -> dict` no especialista `visitantes`, como `FunctionTool(autorizar_visitante, require_confirmation=True)` (sempre pede confirmação). Chama `armazenamento.autorizar_visitante(_apartamento(tool_context), nome, data)` e devolve `{"ok": True, "nome": nome, "data": data}` ou `{"ok": False, "mensagem": <recusa amigável>}` (`ARMAZENAMENTO_OCUPADO` → mesma mensagem de sistema ocupado), sem dado de outro apartamento. Nenhum parâmetro `apartamento`.
  - (d) `reservar_espaco` perde o placeholder "reserva com taxa ainda não disponível" e mantém os retornos atuais, depois da aprovação ou na hora (taxa 0): `{"ok": True, "codigo", "area", "data"}`; `RESERVA_OCUPADA` → `{"ok": False, "mensagem": "data indisponível"}`; `ARMAZENAMENTO_OCUPADO` → mensagem de sistema ocupado. Rationale: Literais explicitados a partir da Option A decidida.

### confirmacao/TD-02

**Recommendation:** A sessão persistida já é a fonte da verdade do mecanismo do ADK; derivar dela a lista e a validação do `409` mantém API e Runner sempre de acordo, inclusive depois do reinício, sem segundo armazenamento.
**Libraries:** —

**Revisions:**
- 2026-12-09 — Literais (AMB-2):
  - (a) O `id` exposto na API é o id do function call `adk_request_confirmation` (`adk-<uuid>`), não o do call original da tool.
  - (b) Reconstrução, a partir de `get_session(...).events` em ordem: cada `function_call` com `name == "adk_request_confirmation"` é candidata; sai da lista se algum evento da sessão tiver `function_response` com o mesmo `id` (autor `user`). Candidata sem resposta = pendente; `id` respondido ou ausente da sessão → `409`, sem chamar o Runner.
  - (c) `acao` = `originalFunctionCall.name`, sem tradução (`"reservar_espaco"` ou `"autorizar_visitante"`). `detalhes` = `originalFunctionCall.args` filtrado para `{"area", "data"}` ou `{"nome", "data"}`. Rationale: Literais explicitados a partir da Option A decidida.

### confirmacao/TD-03

**Recommendation:** O comportamento exigido (retomar no especialista, executar uma vez, negar sem gravar, inclusive depois do reinício) já acontece sem resumability, e ela só traria a semântica "at-least-once" sobre uma tool que grava sem `UNIQUE`.
**Libraries:** —

**Revisions:**
- 2026-12-09 — Chamada literal (AMB-3): `runner.run_async(user_id="morador", session_id=<session_id>, new_message=types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(id=<id>, name="adk_request_confirmation", response={"confirmed": <confirmado>}))]))`, sem `invocation_id` (o ADK o infere da `FunctionResponse`, validado no experimento com reinício). Rationale: Literais explicitados a partir da Option A decidida.
- 2026-12-09 — Regra de `resposta` nas rotas de mensagens e de confirmações (AMB-4), substituindo a de sessoes-agentes/TD-08 para as duas: texto do último evento final (`is_final_response()`) com texto de autor `aurora` na invocação; se não houver, texto do último evento final com texto de qualquer agente da invocação (cobre a retomada que começa no especialista e a recusa amigável da perdedora no passo 14); se nenhum, `""`. Rationale: A retomada começa no especialista e não há garantia de evento final de `aurora`.

### confirmacao/TD-04

**Recommendation:** Cumpre o contrato ao pé da letra, não acrescenta regra e foi verificada (a aprovação tardia executa uma vez; o `UNIQUE` segura duplicatas). A Option B é uma revisão barata se, com o Gemini real, pendências repetidas depois de uma negação poluírem a lista no fluxo do avaliador.
**Libraries:** —

**Revisions:**
- 2026-12-09 — Comportamento literal (AMB-5): uma pendência não respondida continua em `confirmacoes_pendentes` e pode ser aprovada ou negada em qualquer momento, mesmo depois de novas mensagens e de reinícios. Se o modelo pedir de novo a mesma ação, surge outra pendência com outro `id`: as duas são listadas e independentes (a reserva duplicada é barrada pelo `UNIQUE`; um visitante aprovado duas vezes grava duas linhas, o que é aceito). A instrução dos especialistas ganha a frase "não repita o pedido de uma ação que já está pendente ou que foi negada, a menos que o morador peça de novo". Isso é só UX: G1 continua no `require_confirmation`. Rationale: Literais explicitados a partir da Option A decidida, com instrução de UX.

### confirmacao/TD-05

**Recommendation:** A disputa continua decidida pelo índice herdado, e o único acréscimo fecha o último caminho até `500` com a mesma política já adotada para o `condominio.db`. A Option C pagaria latência e serialização por uma garantia que o índice já dá. A verificação real fica para o `/implement`: passo 14 com dois `curl ... &`, repetido algumas vezes, conferindo `200` nas duas respostas, soma de exatamente uma reserva e `resposta` amigável na perdedora.
**Libraries:** —

**Revisions:**
- 2026-12-09 — Literais (AMB-6):
  - (a) Captura `sqlite3.OperationalError` cuja mensagem contém `"locked"` ou `"busy"`. Os demais `OperationalError` sobem.
  - (b) Responde `HTTPException(status_code=503, detail="Sistema ocupado, tente de novo em instantes")` (formato de http-erros-concorrencia/TD-02).
  - (c) O `try` envolve o loop `async for` de `runner.run_async` em `POST /sessoes/{session_id}/mensagens` e `POST /sessoes/{session_id}/confirmacoes`, ao lado do `except errors.APIError` que já existe. O `get_session` de validação/listagem fica fora (leitura em WAL não espera lock).
  - (d) Nenhuma serialização é acrescentada: nem lock global, nem por sessão. Rationale: Literais explicitados a partir da Option B decidida.

## Inherited Conventions

_No conventions inherited — phase-01-fundacao, phase-02-sessoes-agentes and phase-03-confirmacao define no `Conventions to Match`._

## Testing Requirements

### `.` (backend)

_No testing guide available — layer requirements deferred to implementation._ (Testes automatizados fora de escopo pelo README; verificação real via `curl`, registrada no `progress.md`.)
