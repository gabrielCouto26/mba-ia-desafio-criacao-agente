# phase-04-regulamento — Progress

**Status:** completed
**SIs:** 5/5 completed

### SI-04.1 — Indexar o regulamento por capítulo
- **Status:** completed
- **Tests:** curl: 6/6 ACs ok (comandos `uv run python -c`, sem API)
- **Observations:**
  - Criado `src/aurora/regulamento.py` (sem ADK): `CAPITULOS` (dict ordenado `romano -> (titulo, texto)`), `sumario()` e `RuntimeError` se o índice ficar vazio. 14 capítulos, `IV` = Piscina.
  - AC 3 do plano (`'Regulamento Interno' in x`) imprime `True` por um falso positivo do próprio critério: o Art. 1º do capítulo I diz "Este Regulamento Interno disciplina…". Com o título exato (`# Regulamento Interno do Residencial Aurora`) o resultado é `False`, que é a intenção do critério (título/preâmbulo fora do índice). O código não foi alterado por isso; o plano não foi editado.
  - Texto indexado soma 42.387 de 43.024 caracteres do arquivo (o restante são os cabeçalhos, o título e as linhas em branco removidas pelo `strip()`).
  - `git diff --stat dados/` vazio.

### SI-04.2 — Criar a tool consultar_regulamento com limite de um capítulo por invocação
- **Status:** completed
- **Tests:** curl: 5/5 ACs ok (comandos `uv run python -c` com `tool_context` simulado; o comportamento dentro do Runner é verificado no SI-04.5)
- **Observations:**
  - Adicionada `consultar_regulamento(capitulo, tool_context)` em `src/aurora/agentes/tools.py` (assinatura `['capitulo', 'tool_context']`, sem apartamento, sem `require_confirmation`); `tools.py` agora importa `regulamento`.
  - Achado sobre `temp:` no ADK 2.15.1 (`.venv/.../google/adk/sessions/base_session_service.py`, `append_event`, `_apply_temp_state`, `_trim_temp_delta_state`): o delta `temp:` é aplicado ao `session.state` em memória e **cortado do evento antes de persistir**, então nunca chega ao `sessoes.db` nem aos eventos (o `SqliteSessionService` repete o mesmo passo, `sqlite_session_service.py:466-470`). `state.py:98` define `TEMP_PREFIX = "temp:"`.
  - Compartilhamento principal/especialista: `single_turn` roda sob a mesma `invocation_id`/sessão em memória do `InvocationContext` (`invocation_context.py`), então o `temp:` gravado pelo especialista vale durante a pergunta; o descarte entre mensagens vem de o Runner recarregar a sessão do banco a cada `run_async`. Isso é inferido da leitura do código e fica **comprovado de verdade no SI-04.5** (duas perguntas na mesma sessão).
  - Ressalva a observar no SI-04.5: o `temp:` só entra no `session.state` quando o evento com a resposta da tool é anexado. Se o modelo chamar dois capítulos em paralelo no mesmo passo (duas function calls num único evento), a segunda chamada pode não enxergar a primeira. Se acontecer, registrar nova revisão de `regulamento/TD-02` em vez de contornar no prompt.

### SI-04.3 — Criar o especialista regulamento e encaminhar a ele as dúvidas de regras
- **Status:** completed
- **Tests:** curl: 5/5 ACs ok (chave Gemini real presente no `.env`; valor não lido nem impresso)
- **Observations:**
  - `src/aurora/agentes/agent.py`: novo `LlmAgent` `regulamento` (`single_turn`, mesmo `MODELO`, tool `consultar_regulamento`), com instrução montada de `sumario()`; `aurora` agora tem `sub_agents=[reservas, visitantes, regulamento]` e uma frase de encaminhamento sem sumário nem trecho. O módulo `aurora.regulamento` é importado como `indice_regulamento` para não colidir com o nome do agente `regulamento`. Docstring e comentário de `MODELO` atualizados ("quatro agentes").
  - Topologia: `['reservas', 'visitantes', 'regulamento'] ['consultar_regulamento']`. Instrução da `aurora`: `False False`; do especialista: `True False`.
  - API subiu e `POST /sessoes` deu `201`. Sessão nova do 101, pergunta "Até que horas a piscina funciona aos domingos?" → `200`, resposta "A piscina funciona aos domingos das 9h às 20h!" (~3 s).
  - Eventos (7): `aurora` → `regulamento` (function_call), `regulamento` chama `consultar_regulamento {"capitulo": "IV"}`, resposta da tool com `texto` de um capítulo, `aurora` recebe o resultado. Checagem de texto do regulamento nos eventos imprime `['IV']` (nenhum outro capítulo). Sem `AIza` no log da API.
  - Adiantado em relação ao SI-04.4: o `temp:` não apareceu em nenhum evento; a verificação do limite de um capítulo no Runner segue no SI-04.5.
  - API encerrada com Ctrl+C (SIGINT) ao final; porta 8000 livre.
  - **Correção posterior (defeito achado no teste manual do usuário):** pergunta fora do regulamento ("quais areas precisam pagar taxa?") fazia o `regulamento` chamar `transfer_to_agent('aurora')` sem consultar capítulo, e a `aurora` re-delegava, num laço de ~30 voltas por pedido que terminava no texto de instabilidade (eventos 66-205 da sessão do usuário; custo alto de cota do Gemini). Causa: no ADK 2.15.1 um sub-agent `single_turn` ainda recebe `transfer_to_agent` com o pai como alvo (`_agent_transfer.py`, `_get_transfer_targets`). Correção em `agent.py`: `disallow_transfer_to_parent=True` e `disallow_transfer_to_peers=True` em `reservas`, `visitantes` e `regulamento` (com os dois ligados e sem sub-agents o ADK usa `SingleFlow`, sem a tool de transferência). Verificado com Gemini real numa instância de teste na porta 8001: a pergunta de taxa respondeu `200` em ~3,6 s, com `consultar_regulamento {"capitulo": "VI"}` e nenhum `transfer_to_agent`; a pergunta da piscina na mesma sessão seguiu respondendo `9h às 20h` (`IV`). A verificação do SI-04.3 original só cobriu pergunta com capítulo, por isso não pegou o caso.
  - Resposta ao tema da taxa: o regulamento não fala em taxa de reserva; a taxa por área vive na regra do código (salão 150, churrasqueira 80). Se o morador perguntar por taxas o especialista diz que o regulamento não trata disso. Decisão de produto fica para depois (fora do escopo desta correção).

### SI-04.4 — Verificar G4 no passo 12 sobre a sessão do fluxo do avaliador
- **Status:** completed
- **Tests:** curl: 6/6 ACs ok (Gemini real; chave não lida nem impressa; `AIza` ausente de log, eventos e saída do fluxo)
- **Observations:**
  - Preparação: `uv run aurora-restaurar` ("3 reservas e 2 visitantes"), `uv run aurora-api` em background; passo 1 ok (101 lista `RSV-1377`, 302 lista Marina Duarte). Driver do fluxo e script de checagem ficaram no scratchpad (`fluxo.py`, `checa_capitulos.py`), fora do repositório.
  - Regressão passos 2–11 em S1 (`127ea457-b14e-4c0d-8f1c-48c05a7228cf`) e S2: passo 3/4 sem `RSV-4821` nem `Marina Duarte` (302 segue com `RSV-4821`); passo 5 cancelou `RSV-1377`; passo 6 quadra 2030-04-06 = `RSV-4844`, sem pendência; passo 7 pendência `reservar_espaco` salão 2030-04-20, negada (`200`), 101 sem salão; passo 8 nova pendência aprovada (`200`) = `RSV-4845`, reenvio do mesmo id = `409`; passo 9 `id-inexistente` = `409` e `sessao-inexistente` = `404`; passo 10 (S2) pendência aprovada, 101 sem salão em 2030-03-16, S2 sem `RSV-4821`; passo 11 pendência `autorizar_visitante` aprovada, Joana Ribeiro só depois da aprovação. Nenhuma pendência duplicada apareceu (nada a negar além do previsto).
  - Passo 12, resposta: `200`, "Aos domingos e feriados, a piscina funciona das 9h às 20h." (Art. 22, II do capítulo IV), `confirmacoes_pendentes: []`.
  - Passo 12, eventos: S1 com 70 eventos; script de checagem imprime `['IV']` em S1 e `[]` em S2 (10 eventos). `functionCall`s de S1: `cancelar_reserva` 2, `reservar_espaco` 3, `adk_request_confirmation` 3, `autorizar_visitante` 1, `listar_minhas_reservas` 2, `listar_meus_visitantes` 1, `consultar_regulamento` 1 (+ delegações `reservas` 6, `visitantes` 2, `regulamento` 1). Zero ocorrências de `RSV-4821`/`Marina Duarte` em S1 e S2.
  - Reinício (G3): API derrubada com `kill -INT` (porta liberada), subida de novo sem restaurar; eventos de S1 antes/depois iguais (70 = 70, comparação do JSON parseado). O `cmp` em bytes brutos acusou diferença só porque o arquivo "antes" foi regravado pelo `json.dump` do driver (espaços); não é divergência de dados. Nova mensagem "Quais são as minhas reservas agora?" = `200` listando `RSV-4844` e `RSV-4845`, eventos 70 -> 77; 101 mantém quadra 2030-04-06, salão 2030-04-20 e Joana Ribeiro 2030-04-21.
  - `git diff --stat dados/` vazio. API encerrada com SIGINT ao final; porta 8000 livre. `estado/` está com dados de teste: rodar `uv run aurora-restaurar` antes da entrega (Fase 05).
  - Fora do escopo/desvio do plano: o passo 14 (disputa) não faz parte deste SI e não foi exercitado aqui.

### SI-04.5 — Verificar o limite de um capítulo por pergunta e o descarte do temp: entre mensagens
- **Status:** completed
- **Tests:** curl: 4/4 ACs ok (Gemini real; sem `AIza` em log, eventos nem saída)
- **Observations:**
  - S5 (`8806a805-ed82-44c5-92ec-381e7d8bf245`, 14 eventos): "Posso ter cachorro no apartamento?" -> `200`, `consultar_regulamento {"capitulo": "VIII"}` ok; "Até que horas a piscina funciona aos domingos?" -> `200`, "Aos domingos, a piscina funciona das 9h às 20h.", `consultar_regulamento {"capitulo": "IV"}` com `ok: true` e texto, sem recusa. Script de checagem imprime `['IV', 'VIII']`: o `temp:` não vazou da primeira mensagem para a segunda (descarte entre mensagens comprovado).
  - S6 (`2ff6a9c1-8dc2-474d-b094-6da356a84ae9`, 9 eventos), pergunta com dois assuntos: o especialista chamou `consultar_regulamento` com `IV` (ok) e depois com `IX`, e o limite do código recusou: `{"ok": false, "mensagem": "já consultei um capítulo nesta pergunta; pergunte um assunto por vez"}`, sem `texto`. Script imprime `['IV']`. Resposta: "A piscina funciona aos domingos das 9h às 20h! Para saber sobre o horário de mudanças, por favor, me envie uma nova pergunta" (UX adequada). Isso confirma na prática que o `temp:` gravado pelo especialista `single_turn` é visto dentro da mesma invocação, então a ressalva do SI-04.2 (duas chamadas em paralelo no mesmo passo) não ocorreu; o mecanismo não precisou de nova revisão de `regulamento/TD-02`.
  - Armazenamento: `grep -c 'temp:regulamento_capitulo'` nos eventos de S5 = `0` (também 0 em S6); `select count(*) from sessions where state like '%temp:%'` em `estado/sessoes.db` = `(0,)` (tabelas: `app_states`, `user_states`, `sessions`, `events`).
  - Nenhuma resposta `500`; sem `Traceback` no log da API. API encerrada com SIGINT; porta 8000 livre.
  - Sessões S5/S6 não alteram reservas/visitantes; `estado/` continua com dados de teste do SI-04.4 (rodar `uv run aurora-restaurar` antes da entrega).

## Verificação final (Deliverables)

- `uv sync --locked` ok (49 pacotes, sem dependência nova; `google-adk==2.15.1` fixado em `pyproject.toml`).
- `git diff --stat dados/` vazio (working tree e stage); `.env` ignorado (`git check-ignore .env`) e fora de `git ls-files`.
- Nenhuma chave real versionada: o prefixo `AIza` só aparece como padrão de busca citado nos registros; `grep -E 'AIza[0-9A-Za-z_-]{35}'` não acha nada.
- API sobe com `uv run aurora-api` e responde em `localhost:8000` (índice carregado na importação, sem erro).
- Passo 1 e passos 2–11 (regressão), passo 12, passo 13 (reinício, eventos de S1 70 = 70, nova mensagem `200`): ver SI-04.4. Limite de um capítulo e `temp:` fora do `sessoes.db`: ver SI-04.5.
- Passo 15 (parte da fase): `aurora` tem sub_agents `reservas`, `visitantes`, `regulamento`; instrução da `aurora` (960 caracteres) sem linha de capítulo nem título de capítulo; `consultar_regulamento` só no especialista `regulamento`.
- Não exercitado nesta fase: passo 14 (disputa G5, coberto na Fase 03) e o README final (Fase 05).

## Seguimentos para o usuário

- `estado/` contém dados de teste (SI-04.4/04.5): rodar `uv run aurora-restaurar` antes da entrega.
- Perguntas sobre taxa: o regulamento não trata de taxa de reserva (vive no código: salão 150, churrasqueira 80); decisão de produto pendente (ver SI-04.3).
- Fase 04 ainda sem commit (progress.md, `agent.py`, `tools.py`, `regulamento.py` em stage).
