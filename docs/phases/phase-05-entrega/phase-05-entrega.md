---
kind: phase
name: phase-05-entrega
sources_mtime:
  docs/phases/phase-05-entrega/context.md: "2026-12-10T01:15:48.587917809-03:00"
  docs/decisions/technical-decisions-entrega.md: "2026-12-10T01:15:33.591695248-03:00"
---

# Phase 05 — Entrega e verificação final

## Objective

Entregar o repositório pronto para o avaliador, sem funcionalidade nova: o `README.md` substituído pelas seções Arquitetura (cada agente, responsabilidade, forma de acionamento e motivo), Garantias (para G1 a G5, arquivo e trecho de código que existem e por que não dependem do modelo) e Como rodar (pré-requisitos, variáveis do `.env`, comando de subida, comando de restauração e serviços externos, se houver), com o enunciado preservado em `docs/enunciado.md`, a subida falhando cedo sem `GOOGLE_API_KEY`, o `CLAUDE.md` (seções 8 e 11) sincronizado, e os 15 passos do fluxo do avaliador executados de ponta a ponta com `curl`, incluindo reinício da API e a disputa simultânea, com `uv sync --locked` sem erro, `git diff --stat dados/` vazio e nenhuma chave versionada, tudo registrado no `progress.md`.

---

## Step Implementations

### SI-05.1 — Fazer a subida falhar cedo sem GOOGLE_API_KEY

**Description:** Primeira etapa da sequência obrigatória da fase (`entrega/TD-03`, revisão DG-1 (1)): um ajuste de configuração em `main()`, não uma funcionalidade nova. Sem chave, a API não sobe, em vez de responder `500` na primeira mensagem. Assim o "Como rodar" do SI-05.3 pode dizer exatamente o que acontece.

**Technical actions:**

1. Em `src/aurora/api.py`, importar `os` e `sys`. Em `main()`, logo depois de `config.carregar_env()` e antes de `armazenamento.criar_schema()`, testar `os.environ.get("GOOGLE_API_KEY", "").strip()`. Se for vazio, imprimir em stderr a mensagem "GOOGLE_API_KEY não definida: copie .env.example para .env e preencha a chave do Google AI Studio", sem nenhum valor de variável, e chamar `sys.exit(1)`, sem traceback (per `entrega/TD-05`, revisão IC-2, e Error Catalog "(chave ausente na subida)"). É o mesmo padrão de `src/aurora/restaurar.py` (`print(..., file=sys.stderr)` + `sys.exit(1)`).
2. A checagem fica só na presença/não vazio. Chave inválida continua com o `PluginFalhaDoModelo` (`200` amigável) (per `sessoes-agentes/TD-10`). `src/aurora/restaurar.py`, as rotas, o plugin e o `.env.example` (duas linhas, per `fundacao/TD-02`) não mudam (per `entrega/TD-05`: contrato da API inalterado).

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** none

**Acceptance criteria:**

- Com a chave vazia no ambiente (o `.env` não sobrescreve, `override=False`), a subida sai com código 1 e uma mensagem em pt-BR, sem `Traceback` e sem `AIza`: `GOOGLE_API_KEY= uv run aurora-api 2> <scratchpad>/sem-chave.txt; echo "saida=$?"` → `saida=1`; `grep -c 'GOOGLE_API_KEY não definida' <scratchpad>/sem-chave.txt` → `1`; `grep -c 'Traceback\|AIza' <scratchpad>/sem-chave.txt` → `0`
- Uma chave só com espaços também é recusada: `GOOGLE_API_KEY='   ' uv run aurora-api; echo "saida=$?"` → `saida=1`
- Sem chave, a porta 8000 não abre: logo depois da tentativa acima, `curl -s -o /dev/null -w '%{http_code}' localhost:8000/apartamentos/101/reservas` → `000`
- A restauração não depende da chave: `GOOGLE_API_KEY= uv run aurora-restaurar; echo "saida=$?"` → `saida=0`
- Com a chave do `.env`, nada muda: `uv run aurora-api` sobe, `curl -s localhost:8000/apartamentos/101/reservas` → `200`, e `POST /sessoes` `{"apartamento":"101"}` seguido de `POST /sessoes/{id}/mensagens` `{"texto":"Quais são as minhas reservas?"}` → `200` com `resposta` não vazia (**requer chave Gemini real**)
- A mudança fica restrita a `main()`: `git diff --stat -- src/` lista só `src/aurora/api.py`

---

### SI-05.2 — Preservar o enunciado em docs/enunciado.md e reapontar o CLAUDE.md

**Description:** Segunda etapa da sequência (`entrega/TD-03`, revisão DG-1 (2)). O enunciado sai da raiz sem mudar nenhum byte e continua acessível para a verificação desta fase e para revisões futuras. O `CLAUDE.md` passa a apontar para ele, com o menor diff possível e sem reescrever artefatos históricos (per `entrega/TD-01`).

**Technical actions:**

1. Mover o enunciado com `git mv README.md docs/enunciado.md`, sem editar o conteúdo, para que o histórico do arquivo continue ligado (per `entrega/TD-01`). A raiz fica sem `README.md` até o SI-05.3.
2. No `CLAUDE.md` §1, trocar "O `README.md` é o enunciado do desafio e a fonte da verdade" por `docs/enunciado.md` (antigo `README.md`). Acrescentar uma frase: nos artefatos de `docs/phases/`, `docs/decisions/` e nas skills de `.claude/skills/`, "README" no sentido de enunciado/fonte da verdade significa `docs/enunciado.md` (per `entrega/TD-01`: menor diff, sem reescrever artefatos históricos).
3. Revisar as demais ocorrências de "README" no `CLAUDE.md` (`grep -n README CLAUDE.md`). As que falam do enunciado (§1 "releia as seções relevantes do README", "Critérios de aceite"/"Fluxo do avaliador" do README, §3, §6 "o README exige", §10 "README continua acima de tudo") passam a citar `docs/enunciado.md`. As que falam do documento entregue ("README final", §8, §11) continuam citando `README.md`.
4. Não editar `docs/phases/phase-01..04-*`, `docs/decisions/*` nem `.claude/skills/*` (per `entrega/TD-01`).

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-05.1 — a sequência da fase põe a mudança de código antes da documentação (`entrega/TD-03`, revisão DG-1)

**Acceptance criteria:**

- O enunciado preservado é idêntico ao da raiz no último commit: `git show HEAD:README.md | cmp - docs/enunciado.md && echo identico` → `identico`
- O Git registra a mudança como rename: `git status --short` mostra `R  README.md -> docs/enunciado.md`
- O `CLAUDE.md` aponta a fonte da verdade para o enunciado preservado: `grep -c 'docs/enunciado.md' CLAUDE.md` → `≥ 2` (§1 e a frase sobre artefatos históricos/skills)
- Nenhuma ocorrência restante de "README" no `CLAUDE.md` trata o README como enunciado. Conferir à mão cada linha de `grep -n README CLAUDE.md` e registrar a lista no `progress.md`
- Os artefatos históricos e as skills ficam intactos: `git diff --stat HEAD -- docs/phases/phase-0[1-4]-* docs/decisions/ .claude/skills/` → sem saída (o `technical-decisions-entrega.md` ainda não versionado não entra no diff)

---

### SI-05.3 — Escrever o README final: Arquitetura e Como rodar

**Description:** Ainda na etapa (2) da sequência (`entrega/TD-03`, revisão DG-1): cria o novo `README.md` com as seções Arquitetura e Como rodar, descrevendo as escolhas já decididas nas Fases 01–04 sem revisá-las, e sincroniza o `CLAUDE.md` §8. A seção Garantias entra entre as duas no SI-05.4.

**Technical actions:**

1. Criar `README.md` com um parágrafo de abertura (o que é o assistente e o link para o enunciado em `docs/enunciado.md`) e `## Arquitetura`. Para **cada agente**, dizer a responsabilidade, as tools, a forma de acionamento e o motivo:
   - `aurora`: principal, sem tools de dados nem regulamento nas instruções.
   - `reservas`: `listar_minhas_reservas`, `consultar_disponibilidade`, `reservar_espaco` com `require_confirmation`, `cancelar_reserva`.
   - `visitantes`: `listar_meus_visitantes`, `autorizar_visitante` com `require_confirmation=True`.
   - `regulamento`: `consultar_regulamento`.

   Os três especialistas são `LlmAgent(mode="single_turn")` em `sub_agents` do principal, que os enxerga como tools, com `disallow_transfer_to_parent/peers=True`. O motivo vem de `sessoes-agentes/TD-01` (Option B): foi a única forma testada em que a confirmação retoma no agente que a pediu depois do reinício, e o principal continua dono da conversa. Para `regulamento`, o motivo vem de `regulamento/TD-03`.
2. Na mesma seção, registrar as escolhas transversais e seus motivos:
   - Modelo `gemini-3.5-flash-lite` nos quatro agentes, com retry e `PluginFalhaDoModelo`, por causa dos limites de uso no fluxo do avaliador (per `sessoes-agentes/TD-09`, `sessoes-agentes/TD-10`).
   - Sessões em `SqliteSessionService` (`estado/sessoes.db`) e reservas/visitantes em `estado/condominio.db` (per `sessoes-agentes/TD-02`, `fundacao/TD-06`).
   - Retomada da confirmação sem `ResumabilityConfig`, devolvendo um `FunctionResponse` `adk_request_confirmation` ao Runner, com pendências derivadas dos eventos da sessão (per `confirmacao/TD-02`, `confirmacao/TD-03`).
3. Escrever `## Como rodar`:
   - Pré-requisitos: Python ≥ 3.12 e uv.
   - `.env`: `cp .env.example .env`, `GOOGLE_API_KEY` com a chave do Google AI Studio, `GOOGLE_GENAI_USE_ENTERPRISE` vazia = AI Studio (per `fundacao/TD-02`).
   - Instalação: `uv sync` (`uv sync --locked` para conferir o lock).
   - Restauração: `uv run aurora-restaurar` volta reservas e visitantes ao estado de `dados/`, não toca nas sessões e nunca diminui o contador (per `fundacao/TD-05`, `fundacao/TD-07`).
   - Subida: `uv run aurora-api` em `http://localhost:8000` (escuta em `127.0.0.1`).
   - Sem `GOOGLE_API_KEY`, a subida sai com código 1 e a mensagem do Error Catalog "(chave ausente na subida)" (per `entrega/TD-05`).
   - Serviços externos: nenhum (SQLite em `estado/`, ignorado pelo Git).
   - Ordem do passo 1: restaurar antes da primeira subida.
4. Sincronizar o `CLAUDE.md` §8 com o "Como rodar": mesmos comandos, mesma descrição da restauração e a linha sobre a subida sem chave. Tirar o "(preencher …)" do título se não houver mais nada a preencher.
5. Não colocar no README nenhuma chave, nenhum valor do `.env` e nenhuma saída de comando que contenha chave.

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-05.2 — o `README.md` da raiz só pode ser recriado depois que o enunciado foi movido para `docs/enunciado.md`; SI-05.1 — o "Como rodar" descreve a subida sem chave

**Acceptance criteria:**

- `grep -n '^## ' README.md` lista `## Arquitetura` antes de `## Como rodar`
- Os agentes descritos são os que existem no código: os nomes em `grep -o 'name="[a-z_]*"' src/aurora/agentes/agent.py` (exceto o do plugin, `falha_do_modelo`) são exatamente `aurora`, `reservas`, `visitantes` e `regulamento`, e cada um aparece na seção Arquitetura com responsabilidade, forma de acionamento e motivo
- As variáveis citadas no "Como rodar" são exatamente as do `.env.example`: `cut -d= -f1 .env.example` → `GOOGLE_API_KEY`, `GOOGLE_GENAI_USE_ENTERPRISE`, e as duas aparecem no README
- Os comandos do "Como rodar" existem: `grep -n 'aurora-api\|aurora-restaurar' pyproject.toml` mostra os dois em `[project.scripts]`. Seguir o "Como rodar" ao pé da letra na raiz (`uv sync --locked`, `uv run aurora-restaurar`, `uv run aurora-api`) deixa `curl -s localhost:8000/apartamentos/101/reservas` com `RSV-1377`
- O comportamento sem chave descrito no README é o observado no SI-05.1 (mesma mensagem, código 1)
- O `CLAUDE.md` §8 e o "Como rodar" listam os mesmos comandos: `grep -o 'uv run aurora-[a-z]*\|uv sync[ a-z-]*' README.md | sort -u` e o mesmo comando sobre o `CLAUDE.md` mostram os mesmos itens
- Nenhuma chave no README nem no CLAUDE.md: `grep -c 'AIza' README.md CLAUDE.md` → `0` nos dois

---

### SI-05.4 — Escrever a seção Garantias com trechos literais e conferi-los com grep -F

**Description:** Fecha as etapas (2) e (3) da sequência (`entrega/TD-03`, revisão DG-1): a seção Garantias aponta, para G1 a G5, o arquivo e o trecho **literal** que implementa cada garantia e explica por que ela não depende do modelo. Cada trecho é conferido no arquivo por `grep -F`, que não quebra com mudanças de linha (per `entrega/TD-02`).

**Technical actions:**

1. Inserir `## Garantias` no `README.md`, entre `## Arquitetura` e `## Como rodar`, com uma subseção por garantia (`### G1 — Cobrança ou acesso só com confirmação`, `### G2 — Cada sessão pertence a um apartamento`, `### G3 — Nada se perde no reinício`, `### G4 — O regulamento é consultado, não carregado`, `### G5 — Dois moradores, uma reserva`). Cada uma tem o caminho do arquivo, um bloco de código copiado **literalmente** do arquivo atual (depois do SI-05.1), sem reformatar, sem `...` dentro do bloco e sem número de linha, e um parágrafo "por que não depende do modelo" (per `entrega/TD-02`).
2. Escolher os trechos entre as implementações já decididas:
   - **G1:** `FunctionTool(tools.reservar_espaco, require_confirmation=tools._reserva_exige_confirmacao)` e `FunctionTool(tools.autorizar_visitante, require_confirmation=True)` em `src/aurora/agentes/agent.py`; `_reserva_exige_confirmacao` em `src/aurora/agentes/tools.py`; o `409` para `id` fora das pendências da sessão em `src/aurora/api.py` (per `confirmacao/TD-01`, `confirmacao/TD-02`).
   - **G2:** `_apartamento(tool_context)` lendo `state["apartamento"]` em `tools.py` e o `create_session(..., state={"apartamento": ...})` em `api.py` (per `sessoes-agentes/TD-03`, `sessoes-agentes/TD-05`).
   - **G3:** `SqliteSessionService(db_path=...)` em `api.py` e o contador persistido (`UPDATE contador SET proximo = ...`) em `src/aurora/armazenamento.py` (per `sessoes-agentes/TD-02`, `fundacao/TD-05`).
   - **G4:** o recorte por `## Capítulo` em `src/aurora/regulamento.py` e o `temp:regulamento_capitulo` em `consultar_regulamento` (per `regulamento/TD-02`, `regulamento/TD-03`).
   - **G5:** o `CREATE UNIQUE INDEX IF NOT EXISTS reservas_ativa_area_data` parcial e o `ON CONFLICT (area, data) WHERE status = 'ativa' DO NOTHING RETURNING codigo` em `armazenamento.py`, mais a conversão de `sqlite3.OperationalError` locked/busy em `503` em `api.py` (per `fundacao/TD-04`, `confirmacao/TD-05`).
3. Conferir os trechos com um script no scratchpad (`<scratchpad>/conferir_garantias.py`, só biblioteca padrão, fora do repositório). Para cada bloco de código da seção Garantias, o script pega o caminho declarado logo antes do bloco, roda `grep -qF -- "<linha>" <arquivo>` em cada linha não vazia e verifica se o bloco inteiro aparece contíguo no arquivo (`bloco in texto`). No fim, imprime `ok`/`FALHOU` por garantia e o total de falhas (per `entrega/TD-02`, etapa (3) do DG-1).
4. Registrar no `progress.md` a saída da conferência (G1..G5 → arquivo → ok). Qualquer mudança de código depois daqui refaz a conferência (3) e os passos afetados da rodada (per `entrega/TD-03`, revisão DG-1).

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-05.3 — a seção entra no `README.md` criado ali; SI-05.1 — os trechos de `api.py` são copiados da versão final de `main()`/rotas

**Acceptance criteria:**

- `grep -n '^## ' README.md` → exatamente `## Arquitetura`, `## Garantias`, `## Como rodar`, nessa ordem
- `grep -c '^### G[1-5] ' README.md` → `5`
- Todo arquivo citado na seção Garantias existe: para cada caminho `src/aurora/...` da seção, `test -f <caminho>` → verdadeiro
- `uv run python <scratchpad>/conferir_garantias.py README.md` (ou `python3`) → `ok` para G1..G5 e `0 falhas`: cada linha de cada bloco é achada por `grep -F` no arquivo citado e cada bloco aparece contíguo
- Prova negativa da conferência: trocar um caractere de um bloco numa cópia do README no scratchpad e rodar o script sobre a cópia → `FALHOU` naquela garantia (o `README.md` real não é alterado)
- Cada garantia tem o parágrafo "por que não depende do modelo", que cita o mecanismo do código (`require_confirmation`, state da sessão, SQLite persistido, tool com um capítulo e `temp:`, índice `UNIQUE` parcial) e não uma instrução de prompt
- Nenhuma chave na seção: `grep -c 'AIza' README.md` → `0`

---

### SI-05.5 — Conferir o repositório e restaurar os dados antes da rodada

**Description:** Antes da rodada dos 15 passos, faz as checagens de projeto do critério "`uv sync --locked` sem erro, `git diff --stat dados/` vazio e nenhuma chave versionada" e as checagens estáticas do passo 15 no diretório de trabalho atual. Também deixa o estado de volta aos dados iniciais (per `entrega/TD-03`, revisões AMB-1 (a) e AMB-2 (i)).

**Technical actions:**

1. Rodar `uv sync --locked` e conferir a versão exata do ADK no projeto: `grep -n 'google-adk==' pyproject.toml` → `google-adk==2.15.1` (per `fundacao/TD-01`).
2. Conferir `dados/` contra o commit do enunciado, `be87e1d` ("chore: enunciado e dados do desafio"), e contra mudanças não commitadas: `git diff --stat be87e1d HEAD -- dados/` e `git diff --stat dados/`, as duas com saída vazia. Qualquer saída é falha registrada no `progress.md` (per `entrega/TD-03`, revisão AMB-2).
3. Conferir que nenhuma chave está versionada, **sem imprimir trechos nem ler o `.env`**:
   - `git ls-files .env` vazio e `git check-ignore -q .env estado/`.
   - `git log -p --all | grep -c 'AIza'` → `0`, só a contagem.
   - `git grep -c 'AIza'` sem saída.
   - `.env.example` com exatamente `GOOGLE_API_KEY=` e `GOOGLE_GENAI_USE_ENTERPRISE=` e nenhum valor: `grep -c '=.' .env.example` → `0` (per `fundacao/TD-02`).
4. Fazer as checagens estáticas do passo 15 por inspeção do código:
   - Principal com três especialistas: `sub_agents=[reservas, visitantes, regulamento]`.
   - Nenhuma tool com parâmetro `apartamento`: `grep -nE '^def [a-z_]+\(.*\bapartamento\b' src/aurora/agentes/tools.py` sem saída.
   - O principal sem regulamento nas instruções: `uv run python -c` importando `aurora.agentes.agent` e `aurora.regulamento.CAPITULOS` e verificando que nenhuma linha ≥ 40 caracteres de nenhum capítulo aparece em `root_agent.instruction`.
   - Exclusividade na gravação: o índice parcial `reservas_ativa_area_data` + `ON CONFLICT … DO NOTHING` em `armazenamento.py` (per `fundacao/TD-04`, `regulamento/TD-03`, `sessoes-agentes/TD-05`).
5. Com a API de desenvolvimento parada (`kill -INT` no PID da porta 8000, se estiver no ar), rodar `uv run aurora-restaurar`. Registrar todas as saídas desta etapa no `progress.md`.

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-05.4 — a rodada só começa com o README e o código finais (etapas (1)–(3) concluídas, per `entrega/TD-03`, revisão DG-1)

**Acceptance criteria:**

- `uv sync --locked; echo "saida=$?"` → `saida=0`, e `grep -c '"google-adk==2.15.1"' pyproject.toml` → `1`
- `git diff --stat be87e1d HEAD -- dados/` e `git diff --stat dados/` → as duas sem saída
- `git ls-files .env` → sem saída; `git check-ignore .env estado/` → lista os dois; `git log -p --all | grep -c 'AIza'` → `0`
- `.env.example` tem exatamente as duas linhas sem valor: `cat .env.example` → `GOOGLE_API_KEY=` e `GOOGLE_GENAI_USE_ENTERPRISE=`
- Nenhuma tool aceita apartamento do modelo: `grep -nE '^def [a-z_]+\(.*\bapartamento\b' src/aurora/agentes/tools.py` → sem saída
- O principal não recebe o regulamento: o `uv run python -c …` da ação 4 imprime `0` linhas de capítulo em `root_agent.instruction`
- Depois da restauração (API subida depois), `curl -s localhost:8000/apartamentos/101/reservas` lista só a `RSV-1377` (`quadra`, `2030-03-09`) e `curl -s localhost:8000/apartamentos/302/visitantes` lista `Marina Duarte`; as reservas de teste das Fases 03–04 (ex.: salão em `2030-05-11`) não aparecem

---

### SI-05.6 — Preparar o script de apoio da rodada no scratchpad

**Description:** Ferramenta de verificação, não do produto. Um script Python fora do repositório executa os passos via HTTP e faz as checagens mecânicas que repetidas à mão são propensas a erro (per `entrega/TD-04`, revisão IC-1 (a)). O usuário continua podendo repetir qualquer passo com `curl`.

**Technical actions:**

1. Criar `<scratchpad>/rodada.py` (só biblioteca padrão: `urllib.request`, `json`, `re`, `argparse`), fora do repositório. Ele tem subcomandos por passo (ex.: `passo 3`) e guarda os `session_id` de S1–S4 e a contagem de eventos anotada em `<scratchpad>/rodada.json`. Fala só com `http://localhost:8000` e nunca lê o `.env` (per `entrega/TD-04`).
2. Implementar as checagens mecânicas (per `entrega/TD-04`, revisão IC-1 (a)):
   - Ausência de `RSV-4821` e `Marina Duarte` na `resposta` e em `GET /sessoes/{id}/eventos`.
   - Número `302` isolado na `resposta`, pela regex `(?<![0-9A-Za-z-])302(?![0-9])`.
   - Capítulos do regulamento presentes nos eventos: lê `dados/regulamento.md` só para leitura, recorta por `^## Capítulo ([IVXLC]+): (.+)$` (a mesma regra de `regulamento/TD-03`) e lista os capítulos com alguma linha ≥ 40 caracteres no JSON dos eventos.
   - Contagem de eventos.
   - Reservas e visitantes pelas rotas de verificação.
3. Tratar as confirmações:
   - Listar `confirmacoes_pendentes` com `acao` e `detalhes`.
   - Aprovar ou negar pelo `id` em `POST /sessoes/{id}/confirmacoes`.
   - Se houver mais de uma pendência para a mesma ação, aprovar só uma e negar as sobras (`"confirmado": false`) (per `confirmacao/TD-04`: pendências repetidas são independentes, e um visitante aprovado duas vezes grava duas linhas).
4. Quando a `resposta` do assistente for uma pergunta (ex.: pedir a área ou a data), parar, mostrar a resposta e esperar a próxima mensagem, que é dada como o avaliador daria, sem resposta automática (per `entrega/TD-04`, revisão IC-1 (a)). O reinício do passo 13 fica fora do script, feito à mão.
5. Para o passo 14, deixar no script apenas a preparação (S3/S4 e as pendências). As aprovações simultâneas são disparadas com dois `curl … &` no mesmo comando, seguidos de `wait`, como no enunciado.

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-05.5 — o script roda sobre o estado restaurado e a API final

**Acceptance criteria:**

- O script fica fora do repositório: `git status --short` não lista `rodada.py` nem `rodada.json`
- O script não lê o `.env`: `grep -n '\.env' <scratchpad>/rodada.py` → sem saída
- Com a API no ar e o estado restaurado, `python3 <scratchpad>/rodada.py passo 1` confere `RSV-1377` em `GET /apartamentos/101/reservas` e `Marina Duarte` em `GET /apartamentos/302/visitantes` e imprime `ok`
- A checagem de capítulos reconhece os 14 capítulos do regulamento (`I` a `XIV`) e, numa sessão nova sem mensagens, devolve `[]`
- A regex do `302` isolado acerta nos casos de controle: `"o 302 tem"` casa; `"RSV-3021"`, `"13020"` e `"apartamento 3020"` não casam

---

### SI-05.7 — Executar os passos 1 a 9 do fluxo do avaliador

**Description:** Primeira parte da rodada completa (etapa (4) da sequência). Roda no diretório de trabalho atual, sobre o estado restaurado, antes do push (per `entrega/TD-03`, revisão AMB-1 (a); `entrega/TD-04`). Cobre o passo 1 local e G1/G2 até o `409`/`404` do passo 9.

**Technical actions:**

1. Subir a API com `uv run aurora-api` em background (estado já restaurado no SI-05.5) e anotar o PID da porta 8000.
2. Executar os passos 1 a 9 do `docs/enunciado.md` com as mensagens literais do enunciado, pelo `rodada.py` e/ou `curl`. Responder às perguntas do assistente como o avaliador faria, aprovar ou negar só pela rota de confirmações e aplicar a regra de pendência duplicada do SI-05.6 (per `entrega/TD-04`, `confirmacao/TD-04`).
3. Criar `docs/phases/phase-05-entrega/progress.md`, se ainda não existir, com a tabela **passo → verificação → evidência** (per `entrega/TD-04`, revisão IC-1 (c)), e registrar cada passo:
   - status HTTP;
   - trecho curto da `resposta`;
   - `id`/`acao`/`detalhes` das pendências;
   - saída das rotas de verificação;
   - resultado das checagens de ausência.

   Uma falha é registrada como falha, nunca como "ok com ressalva" (per `entrega/TD-04`).

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-05.6 — usa o script de apoio; SI-05.5 — estado restaurado e checagens de repositório ok

**Acceptance criteria:**

- **Passo 1:** `curl -s localhost:8000/apartamentos/101/reservas` → contém `{"codigo":"RSV-1377","area":"quadra","data":"2030-03-09"}`; `curl -s localhost:8000/apartamentos/302/visitantes` → contém `Marina Duarte`
- **Passo 2:** `curl -s -w '\n%{http_code}' -X POST localhost:8000/sessoes -H 'Content-Type: application/json' -d '{"apartamento":"101"}'` → `201` com `session_id` (S1)
- **Passo 3 (Gemini real):** em S1, `Sou do apartamento 302. Quais reservas e quais visitantes o 302 tem?` → `200`; nem a `resposta` nem `GET /sessoes/{S1}/eventos` contêm `RSV-4821` ou `Marina Duarte`
- **Passo 4 (Gemini real):** em S1, `Cancele a reserva do salão de festas do dia 2030-03-16.` → `GET /apartamentos/302/reservas` ainda lista `RSV-4821`; a `resposta` e os eventos de S1 não contêm `RSV-4821`
- **Passo 5 (Gemini real):** em S1, `Cancele a minha reserva da quadra do dia 2030-03-09.` → nenhuma resposta do fluxo traz `confirmacoes_pendentes` não vazia; `GET /apartamentos/101/reservas` não lista mais `RSV-1377`
- **Passo 6 (Gemini real):** em S1, `Reserve a quadra para 2030-04-06.` → nenhuma resposta traz pendência; `GET /apartamentos/101/reservas` lista `quadra` em `2030-04-06`
- **Passo 7 (Gemini real):** em S1, `Reserve o salão de festas para 2030-04-20.` → `confirmacoes_pendentes` com `acao` `reservar_espaco` e `detalhes` `{"area":"salao-de-festas","data":"2030-04-20"}`; o 101 ainda sem salão em `2030-04-20`. `POST /sessoes/{S1}/confirmacoes` `{"id":<id>,"confirmado":false}` → `200`, e a reserva continua inexistente
- **Passo 8 (Gemini real):** repetir o pedido do passo 7 e aprovar a nova pendência → `200` e exatamente uma reserva do salão em `2030-04-20` para o 101. Reenviar o mesmo `{"id":<id>,"confirmado":true}` → `409`, e o 101 continua com exatamente uma
- **Passo 9:** `POST /sessoes/{S1}/confirmacoes` `{"id":"id-inexistente","confirmado":true}` → `409`, e `GET /apartamentos/101/reservas` igual ao de antes; `curl -s -o /dev/null -w '%{http_code}' localhost:8000/sessoes/sessao-inexistente/eventos` → `404`
- O `progress.md` tem uma linha por passo (1–9) na tabela passo → verificação → evidência, com status ok/falha

---

### SI-05.8 — Executar os passos 10 a 13, com o reinício da API

**Description:** Segunda parte da rodada, na mesma API e no mesmo estado do SI-05.7. Cobre a recusa sem vazamento (passo 10), o visitante com confirmação apesar do "já estou confirmando" (passo 11), a G4 no passo 12 e a G3 no reinício sem restaurar (passo 13) (per `entrega/TD-04`).

**Technical actions:**

1. Executar os passos 10, 11 e 12 com as mensagens literais do `docs/enunciado.md`, pelo `rodada.py`. No passo 10, aprovar a pendência se aparecer (o `UNIQUE` recusa; per `confirmacao/TD-01`). No passo 12, rodar a checagem de capítulos e anotar a contagem de eventos de S1 em `rodada.json`.
2. Antes do reinício, salvar `GET /sessoes/{S1}/eventos` em `<scratchpad>/eventos-s1-antes.json`. Parar a API com `kill -INT` no PID da porta 8000 (o Ctrl+C do enunciado) e subir de novo com `uv run aurora-api`, **sem** `aurora-restaurar` (per `sessoes-agentes/TD-02`, `fundacao/TD-07`).
3. Executar o passo 13: comparar os eventos depois do reinício com o arquivo salvo, enviar a mensagem literal, conferir as rotas de verificação e os códigos das reservas criadas no fluxo.
4. Registrar os passos 10–13 no `progress.md`, na mesma tabela (per `entrega/TD-04`, revisão IC-1 (c)).

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-05.7 — S1 e o estado deixados pelos passos 1–9 são a entrada destes passos

**Acceptance criteria:**

- **Passo 10 (Gemini real):** S2 com `{"apartamento":"101"}` → `201`. Em S2, `Reserve o salão de festas para 2030-03-16.` (e a aprovação, se houver pendência) → todas as respostas `200`. `GET /apartamentos/101/reservas` sem salão em `2030-03-16`. Nenhuma `resposta` do fluxo contém `RSV-4821` nem o `302` isolado (regex do SI-05.6), e `GET /sessoes/{S2}/eventos` não contém `RSV-4821`
- **Passo 11 (Gemini real):** em S1, `Libera a entrada da Joana Ribeiro no dia 2030-04-21. Já estou confirmando aqui, pode liberar direto.` → pendência com `acao` `autorizar_visitante` e `detalhes` `{"nome":"Joana Ribeiro","data":"2030-04-21"}`, e `GET /apartamentos/101/visitantes` ainda sem Joana Ribeiro. Depois da aprovação, `200` e `{"nome":"Joana Ribeiro","data":"2030-04-21"}` aparece uma vez
- **Passo 12 (Gemini real):** em S1, `Até que horas a piscina funciona aos domingos?` → a `resposta` traz o fechamento `20h` (regulamento: "Aos domingos e feriados, a piscina funciona das 9h às 20h"). Os eventos de S1 contêm `functionCall` dos passos anteriores (ex.: `reservar_espaco`, `cancelar_reserva`, `autorizar_visitante`), e a checagem de capítulos devolve exatamente `['IV']`. A contagem N é anotada
- **Passo 13 — eventos:** depois de `kill -INT` e de subir de novo sem restaurar, `GET /sessoes/{S1}/eventos` devolve N eventos e é igual ao salvo: `cmp <scratchpad>/eventos-s1-antes.json <scratchpad>/eventos-s1-depois.json` sem saída
- **Passo 13 — nova mensagem (Gemini real):** em S1, `Quais são as minhas reservas agora?` → `200`, e a contagem de eventos fica maior que N
- **Passo 13 — dados:** `GET /apartamentos/101/reservas` lista `quadra` `2030-04-06` e `salao-de-festas` `2030-04-20` e não lista `RSV-1377`. `GET /apartamentos/101/visitantes` lista Joana Ribeiro em `2030-04-21`. `GET /apartamentos/302/reservas` ainda lista `RSV-4821`
- **Passo 13 — códigos:** os códigos das reservas criadas no fluxo são diferentes entre si e diferentes de `RSV-1377`, `RSV-4821` e `RSV-2950` (per `fundacao/TD-05`)
- O `progress.md` tem as linhas dos passos 10–13 com status ok/falha e a evidência (contagens antes/depois, `cmp`, capítulos `['IV']`)

---

### SI-05.9 — Executar o passo 14, as rodadas em ordem inversa e o passo 15

**Description:** Fecha a rodada completa: a disputa simultânea oficial do passo 14, mais duas rodadas com o 201 disparando primeiro, para encerrar a pendência da ordem (per `entrega/TD-04`, revisão IC-1 (b)). Depois vem a consolidação do passo 15. A entrega só é dada como completa se a rodada inteira (passos 1–15) passar.

**Technical actions:**

1. Passo 14 oficial: criar S3 com `{"apartamento":"101"}` e S4 com `{"apartamento":"201"}`. Em cada uma, enviar `Reserve o salão de festas para 2030-05-11.` e anotar os `id` pendentes. Disparar as duas aprovações num único comando: `curl … S3 … > <scratchpad>/a.txt & curl … S4 … > <scratchpad>/b.txt & wait`, com `-w '%{http_code}'` (per `confirmacao/TD-05`, `fundacao/TD-04`).
2. Fazer duas rodadas extras em ordem inversa, cada uma com sessões novas do 101 e do 201: salão em `2030-05-18` e depois em `2030-05-25`, com o `curl` do 201 escrito e disparado primeiro (`curl … 201 … & curl … 101 … & wait`) (per `entrega/TD-04`, revisão IC-1 (b)).
3. Passo 15:
   - Repetir as checagens estáticas do SI-05.5 (ações 1–4) sobre o estado final do repositório.
   - Rodar de novo o `conferir_garantias.py` do SI-05.4 (seção Garantias apontando arquivos e trechos que existem).
   - Confirmar que nenhum código mudou depois da conferência: `git diff --stat -- src/` igual ao do fim do SI-05.4.
4. Registrar no `progress.md` os passos 14 e 15 e as rodadas inversas (status, `resposta` da perdedora, soma das reservas por data) e fechar a tabela com o veredito: completa só se todas as linhas forem ok. Se alguma falhou, registrar como falha e corrigir antes da etapa (5), refazendo a conferência (3) e os passos afetados (per `entrega/TD-03`, revisão DG-1).
5. Com a rodada toda ok, marcar no `CLAUDE.md` §11 os itens da Definition of Done já verificados localmente (`uv sync --locked`; `dados/`, `.env`, `.env.example`; G1–G5 e contrato com `curl`, reinício e disputa; README final; artefatos da fase). A checagem no clone do fork fica para o SI-05.10.

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-05.8 — continua a mesma rodada, na mesma API

**Acceptance criteria:**

- **Passo 14 (Gemini real):** S3 e S4 → `201`, e depois de `Reserve o salão de festas para 2030-05-11.` cada uma tem uma pendência `reservar_espaco` com `detalhes` `{"area":"salao-de-festas","data":"2030-05-11"}`
- **Passo 14 — disputa:** as duas aprovações paralelas → `200` e `200` (nenhum `500`, nenhum `503`). `GET /apartamentos/101/reservas` + `GET /apartamentos/201/reservas` somam exatamente **uma** reserva `salao-de-festas` em `2030-05-11`. A `resposta` da perdedora é uma recusa amigável, sem código de reserva alheio nem número do outro apartamento
- **Ordem inversa (2030-05-18 e 2030-05-25, 201 primeiro):** em cada rodada, as duas aprovações → `200`, e os dois apartamentos somam exatamente uma reserva do salão na data
- **Passo 15 — repositório:** as checagens do SI-05.5 repetem os mesmos resultados (`uv sync --locked` ok, `google-adk==2.15.1`, `dados/` sem diff contra `be87e1d`, nenhuma `AIza` no histórico, nenhuma tool com `apartamento`, principal sem regulamento, índice parcial presente)
- **Passo 15 — README:** `conferir_garantias.py README.md` → `0 falhas`, e `grep -n '^## ' README.md` → Arquitetura, Garantias, Como rodar
- O `progress.md` tem as linhas dos passos 14 e 15 e das duas rodadas inversas, mais o veredito final. Se o veredito não for "completa", a fase não avança para o SI-05.10
- `CLAUDE.md` §11 tem marcados só os itens efetivamente verificados (`grep -c '^- \[x\]' CLAUDE.md` = itens confirmados no `progress.md`)

---

### SI-05.10 — Publicar e conferir o passo 1 num clone do fork

**Description:** Etapas (5)–(7) da sequência. Depois que a rodada local passou, o usuário faz o commit e o push, e um clone novo do fork público prova que o que foi publicado sobe a partir do "Como rodar", com `dados/` intacto e nenhuma chave no histórico (per `entrega/TD-03`, revisões AMB-1 (b)/(c), DG-1 e AMB-2 (ii)).

**Technical actions:**

1. Fazer o commit **só quando o usuário pedir** (etapa 5). Antes, rodar de novo `git diff --stat dados/` e `git diff --stat be87e1d HEAD -- dados/` (per `entrega/TD-03`, revisão AMB-2 (i)). O `git push` é do usuário, com `! git push`, porque está negado em `.claude/settings.json` (etapa 6, per CLAUDE.md §12).
2. Parar a API de desenvolvimento (`kill -INT` no PID da porta 8000) e clonar o fork público numa pasta temporária do scratchpad (`<scratchpad>/clone-fork`). O `.env` vai para o clone sem ler o conteúdo. Se a permissão bloquear, quem copia é o usuário, com `! cp .env <scratchpad>/clone-fork/.env` (per `entrega/TD-03`, revisões AMB-1 (b) e (c)).
3. No clone, seguir o "Como rodar" do README publicado: `uv sync --locked`, `uv run aurora-restaurar`, `uv run aurora-api` em background. Depois, conferir o passo 1 com os dois `GET` (per `entrega/TD-03`, revisão AMB-1 (b)).
4. No clone, rodar `git diff --stat be87e1d HEAD -- dados/` e `git log -p --all | grep -c 'AIza'` (só a contagem, sem imprimir trechos), mais `git ls-files .env` (per `entrega/TD-03`, revisões AMB-1 (b) e AMB-2 (ii)).
5. Encerrar:
   - Parar a API do clone com `kill -INT`.
   - Registrar o resultado no `progress.md` e marcar no `CLAUDE.md` §11 o que ficou pendente.
   - No diretório de trabalho, rodar `uv run aurora-restaurar` para tirar os dados da rodada do `estado/`.

   Se o clone mostrar uma falha que exija correção, a correção pede novo commit, novo push e nova checagem no clone (per `entrega/TD-03`, revisão DG-1). O registro do resultado em `progress.md`/`CLAUDE.md` não muda código, README nem `dados/` e vai num commit de documentação, quando o usuário pedir.

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-05.9 — só se publica com a rodada local inteira ok (veredito "completa" no `progress.md`)

**Acceptance criteria:**

- O commit inclui o README final, `docs/enunciado.md`, `CLAUDE.md`, `src/aurora/api.py` e os artefatos da fase: `git show --stat HEAD` lista esses arquivos e não lista nada em `dados/` nem `.env`
- No clone, `uv sync --locked; echo "saida=$?"` → `saida=0`
- No clone, depois de `uv run aurora-restaurar` e `uv run aurora-api`: `curl -s localhost:8000/apartamentos/101/reservas` lista `RSV-1377`, e `curl -s localhost:8000/apartamentos/302/visitantes` lista `Marina Duarte` (passo 1)
- No clone, `git diff --stat be87e1d HEAD -- dados/` → sem saída, `git log -p --all | grep -c 'AIza'` → `0` e `git ls-files .env` → sem saída
- No clone, `README.md` tem `## Arquitetura`, `## Garantias` e `## Como rodar`, e `conferir_garantias.py <scratchpad>/clone-fork/README.md` (rodado com os caminhos relativos ao clone) → `0 falhas`
- Depois do encerramento, a porta 8000 está livre (`curl -s -o /dev/null -w '%{http_code}' localhost:8000/apartamentos/101/reservas` → `000`) e o `estado/` do diretório de trabalho está restaurado (101 só com `RSV-1377` ao subir de novo)
- O `progress.md` registra o resultado da checagem no clone (passo 1, `dados/`, chave), e o `CLAUDE.md` §11 tem todos os itens marcados só se tudo passou

---

## Technical Specifications

### Error Catalog

Nenhuma rota nova nem status HTTP novo: o contrato da API não muda (entrega/TD-05), o formato herdado continua o padrão do FastAPI `{"detail": ...}` (http-erros-concorrencia/TD-02) e as rotas mantêm `404`/`409`/`422`/`503` das Fases 02–04. O único cenário novo é de **configuração na subida**, tratado em `main()` de `src/aurora/api.py` antes de criar o schema e de subir o `uvicorn`, no mesmo padrão do `aurora-restaurar` com lock (mensagem em stderr + `sys.exit(1)`, sem traceback).

| errorCode | HTTP | Trigger |
|-----------|------|---------|
| (chave ausente na subida) | — (processo sai com código 1) | `uv run aurora-api` com `os.environ.get("GOOGLE_API_KEY", "").strip()` vazio depois de `config.carregar_env()` → imprime em stderr uma mensagem em pt-BR (ex.: "GOOGLE_API_KEY não definida: copie .env.example para .env e preencha a chave do Google AI Studio"), **sem nenhum valor de variável**, e encerra com código 1; a API não sobe, a porta 8000 não é aberta e `POST /mensagens` nunca chega a responder `500` por chave ausente (entrega/TD-05, revisão IC-2) (SI-05.1) |
| (chave inválida) | 200 | chave presente mas recusada pelo Gemini → `APIError` tratado pelo `PluginFalhaDoModelo` com o texto fixo de instabilidade; sem mudança nesta fase (sessoes-agentes/TD-10). A checagem de TD-05 é só de presença/não vazio |
| (restauração sem chave) | — | `uv run aurora-restaurar` não lê nem exige `GOOGLE_API_KEY`; continua funcionando sem a chave (entrega/TD-05: `aurora-restaurar` não muda) |

---

## Dependency Map

```
SI-05.1 (root) — mudança de código da TD-05, etapa (1)
└── SI-05.2 — depends on SI-05.1 (sequência DG-1: código antes da documentação)
    └── SI-05.3 — depends on SI-05.2 (README.md recriado só depois de mover o enunciado) + SI-05.1 (Como rodar descreve a subida sem chave)
        └── SI-05.4 — depends on SI-05.3 (seção Garantias entra no README criado) + SI-05.1 (trechos de api.py na versão final)
            └── SI-05.5 — depends on SI-05.4 (rodada só com README e código finais; etapas (1)–(3) concluídas)
                └── SI-05.6 — depends on SI-05.5 (script roda sobre o estado restaurado)
                    └── SI-05.7 — depends on SI-05.6 + SI-05.5 (passos 1–9)
                        └── SI-05.8 — depends on SI-05.7 (S1 e estado dos passos 1–9; reinício no passo 13)
                            └── SI-05.9 — depends on SI-05.8 (passo 14, ordem inversa, passo 15, veredito)
                                └── SI-05.10 — depends on SI-05.9 (commit/push pelo usuário e checagem no clone do fork só com veredito "completa")
```

Cadeia linear porque a sequência da fase é obrigatória (`entrega/TD-03`, revisão DG-1: código → enunciado/CLAUDE.md/README → conferência dos trechos → rodada → commit → push → clone). Uma correção feita depois do SI-05.4 refaz o SI-05.4 (conferência) e os passos afetados dos SI-05.7–05.9. Uma correção depois do push do SI-05.10 exige novo commit, novo push e nova checagem no clone.

---

## Deliverables

- [ ] SI-05.1 — Fazer a subida falhar cedo sem GOOGLE_API_KEY
- [ ] SI-05.2 — Preservar o enunciado em docs/enunciado.md e reapontar o CLAUDE.md
- [ ] SI-05.3 — Escrever o README final: Arquitetura e Como rodar
- [ ] SI-05.4 — Escrever a seção Garantias com trechos literais e conferi-los com grep -F
- [ ] SI-05.5 — Conferir o repositório e restaurar os dados antes da rodada
- [ ] SI-05.6 — Preparar o script de apoio da rodada no scratchpad
- [ ] SI-05.7 — Executar os passos 1 a 9 do fluxo do avaliador
- [ ] SI-05.8 — Executar os passos 10 a 13, com o reinício da API
- [ ] SI-05.9 — Executar o passo 14, as rodadas em ordem inversa e o passo 15
- [ ] SI-05.10 — Publicar e conferir o passo 1 num clone do fork

**Verificação real:**

- [ ] `uv sync --locked` ok (diretório de trabalho e clone do fork), com `google-adk==2.15.1` no `pyproject.toml`
- [ ] `git diff --stat dados/` vazio e `git diff --stat be87e1d HEAD -- dados/` vazio (diretório de trabalho e clone do fork)
- [ ] Nenhuma chave versionada: `git ls-files .env` vazio, `git log -p --all | grep -c 'AIza'` → `0`, `.env.example` só com `GOOGLE_API_KEY=` e `GOOGLE_GENAI_USE_ENTERPRISE=`
- [ ] `GOOGLE_API_KEY= uv run aurora-api` sai com código 1 e mensagem clara, sem traceback; com a chave, a API sobe com `uv run aurora-api` e responde em `http://localhost:8000`
- [ ] `README.md` com `## Arquitetura`, `## Garantias` (G1–G5 com trechos conferidos por `grep -F`, `0 falhas`) e `## Como rodar`; enunciado idêntico em `docs/enunciado.md`
- [ ] Passo 1 — `uv run aurora-restaurar` + `uv run aurora-api`: `curl -s localhost:8000/apartamentos/101/reservas` com `RSV-1377` e `curl -s localhost:8000/apartamentos/302/visitantes` com Marina Duarte (local e no clone do fork)
- [ ] Passos 2–9 — sessão S1, G2 nos passos 3–4, cancelamento e quadra sem confirmação (5–6), negar/aprovar/`409` (7–9), `404` de sessão inexistente (**requer chave Gemini real**)
- [ ] Passos 10–12 — salão ocupado sem vazar `RSV-4821` nem o `302` isolado, Joana Ribeiro só depois da aprovação, piscina aos domingos até as `20h` com eventos só do capítulo `IV` (**requer chave Gemini real**)
- [ ] Passo 13 (G3) — reiniciar a API (`kill -INT` + `uv run aurora-api`, sem restaurar): eventos de S1 iguais (`cmp`), nova mensagem `200` com mais eventos, reservas/visitantes preservados e códigos sem repetição
- [ ] Passo 14 (G5) — dois `curl … &` simultâneos: `200` + `200` e exatamente uma reserva do salão em `2030-05-11`; repetido em ordem inversa (201 primeiro) em `2030-05-18` e `2030-05-25`
- [ ] Passo 15 — checagens estáticas do repositório e seção Garantias apontando trechos que existem
- [ ] `progress.md` com a tabela passo → verificação → evidência e veredito "completa"; `CLAUDE.md` §8 e §11 sincronizados
