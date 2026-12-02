---
scope_type: phase
related_phases: [1]
status: pending
date: 2026-12-01
scope_description: "Fundação da Fase 01: versão do ADK, variáveis do .env, armazenamento SQLite com exclusividade de reserva na gravação, contador de códigos, restauração, layout de pacotes e comandos de subida/restauração."
---

# Technical Decisions — Fundação: projeto, armazenamento e rotas de verificação

_Subprojects in scope:_

- `.` (raiz do repositório) — único subprojeto, papel backend (API + agentes). Ainda não existe `pyproject.toml`: tudo nesta fase nasce do zero. Não há frontend no projeto.

_Fontes consultadas (2026-12-01):_ PyPI (`google-adk` 2.0.0 → 2.15.1, `google-genai`); código-fonte dos wheels `google-adk` 2.2.0, 2.9.1 e 2.15.1 e `google-genai` 2.34.0 (`utils/env_utils.py`, `cli/cli_create.py`, `_api_client.py`, `sessions/sqlite_session_service.py`); Context7 `websites/deepwiki_google_adk-python`, `/astral-sh/uv` e `/websites/sqlite_docs` (partialindex, lang_transaction, isolation, lang_upsert, autoinc). O comportamento do índice único parcial com `ON CONFLICT DO NOTHING RETURNING` foi conferido localmente com SQLite 3.54.1 (Python 3.15.2).

---

## TD-01: Versão exata do `google-adk`

**Scope:** Repo-wide

**Capability:** Projeto Python ≥ 3.12 gerenciado por uv, com `google-adk` fixado em versão exata da série 2 (≥ 2.2.0), `pyproject.toml` e `uv.lock` versionados, e `uv sync` instalando sem erro em clone limpo.

**Context:** O README exige a série 2, versão ≥ 2.2.0 e fixada exatamente. Ele também avisa que, entre 2.2.0 e 2.9.1, mudou para qual agente o Runner devolve a resposta de confirmação (G1, Fases 02/03). A versão escolhida aqui condiciona TD-02 (nome da flag de backend) e as fases seguintes. Releases 2.x no PyPI: 2.2.0 (2026-06-04) até 2.15.1 (2026-11-25). Todas exigem Python ≥ 3.10 e trazem `aiosqlite`, `fastapi` e `uvicorn` como dependências diretas. `SqliteSessionService` existe em 2.2.0, 2.9.1 e 2.15.1. `DatabaseSessionService` exige o extra `[db]` (SQLAlchemy). A fixação usa `uv add "google-adk==X.Y.Z"` ou `--bounds exact`, que grava `==` no `pyproject.toml` (Context7 `/astral-sh/uv`).

**Options:**

### Option A: 2.2.0 (versão do curso)
- Mesma versão das aulas: exemplos do curso funcionam sem adaptação.
- **Pros:** alinhamento total com o material; citada como testada no README.
- **Cons:** seis meses de correções a menos; a documentação atual (deepwiki/Context7) descreve o `main`, o que gera descompasso doc × código; ainda usa a flag antiga `GOOGLE_GENAI_USE_VERTEXAI` (ver TD-02).

### Option B: 2.9.1 (testada pelos autores do desafio)
- Versão intermediária que o README cita como testada com confirmação e sessão SQLite.
- **Pros:** evidência explícita de que a confirmação funciona com sessão persistida em SQLite; já usa `GOOGLE_GENAI_USE_ENTERPRISE`.
- **Cons:** não é a mais recente; ainda há divergência com a documentação atual.

### Option C: 2.15.1 (mais recente estável)
- Última versão publicada no momento da pesquisa.
- **Pros:** mais próxima da documentação que o Context7 serve; inclui todas as correções de retomada/confirmação; flag `GOOGLE_GENAI_USE_ENTERPRISE`.
- **Cons:** não foi citada nos testes do README; a retomada de confirmação ainda precisa ser validada na Fase 02/03 (vale para qualquer versão, segundo o README).

**Recommendation:** Option C (2.15.1). A validação da confirmação com sessão persistida já é obrigatória na Fase 02 para qualquer versão, e a 2.15.1 é a que bate com a documentação do Context7 que o `CLAUDE.md` manda consultar. Se a validação da Fase 02 falhar nela, recuar para 2.9.1 (a versão que o README cita como testada) é uma revisão barata. Python: `requires-python = ">=3.12"` e `.python-version` fixado pelo `uv init`. Há wheels cp313 e cp315 das dependências nativas (`pydantic-core`, `grpcio`), então a versão de Python não bloqueia.

**Decision:** C

**Libraries:** google-adk==2.15.1

**Revisions:**
- 2026-12-02 — `Libraries` preenchido com `google-adk==2.15.1` para gerar o `library-refs.md` da fase (IC-1). Rationale: Lib decidida pela TD, mas não registrada no campo Libraries.

---

## TD-02: Variáveis do `.env.example` e seleção de backend (AI Studio × Vertex)

**Scope:** Repo-wide

**Capability:** `.env.example` versionado só com os nomes das variáveis necessárias (chave do Google AI Studio e seleção de backend conferida no ADK instalado); `.env` e o arquivo de banco fora do Git.

**Context:** A flag de backend mudou de nome. No código instalado:
- `google-genai` 2.34.0 (`_api_client.py`) lê primeiro `GOOGLE_GENAI_USE_ENTERPRISE` e depois `GOOGLE_GENAI_USE_VERTEXAI`; só `"true"`/`"1"` ativam Vertex.
- O ADK 2.9.1 e o 2.15.1 (`utils/env_utils.is_enterprise_mode_enabled`) preferem `GOOGLE_GENAI_USE_ENTERPRISE` e emitem aviso de depreciação para `GOOGLE_GENAI_USE_VERTEXAI`. O ADK 2.2.0 ainda não conhece `ENTERPRISE`.
- `adk create` (2.15.1, `cli_create.py`) gera `GOOGLE_GENAI_USE_ENTERPRISE=0` + `GOOGLE_API_KEY` para AI Studio.

O README exige `.env.example` com os nomes e sem valores. A variável vazia vira `False` nas duas bibliotecas, ou seja, AI Studio. A lista de chaves é um contrato entre `.env.example`, README e o código que carrega o `.env`. Depende de TD-01.

**Options:**

### Option A: `GOOGLE_API_KEY` + `GOOGLE_GENAI_USE_ENTERPRISE` (vazia)
- O avaliador copia o arquivo, preenche só a chave; a flag vazia seleciona AI Studio explicitamente.
- **Pros:** nome atual nas versões 2.9.1+; deixa a escolha de backend visível; neutraliza um `GOOGLE_GENAI_USE_VERTEXAI` herdado do shell, porque `ENTERPRISE` tem precedência.
- **Cons:** no ADK 2.2.0 não teria efeito do lado do ADK (só do genai).

### Option B: só `GOOGLE_API_KEY`
- Sem flag, o genai usa AI Studio por padrão.
- **Pros:** mínimo possível.
- **Cons:** não cumpre a "seleção de backend" pedida na capacidade; fica vulnerável a uma flag Vertex já exportada no ambiente.

### Option C: `GOOGLE_API_KEY` + `GOOGLE_GENAI_USE_VERTEXAI` (vazia)
- Nome legado.
- **Pros:** funciona também no 2.2.0.
- **Cons:** depreciado no ADK 2.9.1+ (gera aviso a cada execução).

**Recommendation:** Option A, se TD-01 ficar em 2.9.1 ou 2.15.1; Option C só se TD-01 ficar em 2.2.0. O `.env` é carregado pelo próprio app com `python-dotenv` (já dependência do ADK), porque o carregamento automático do `adk web` não vale para a nossa API.

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-02 — `.env.example` tem exatamente duas linhas, sem valores: `GOOGLE_API_KEY=` e `GOOGLE_GENAI_USE_ENTERPRISE=` (vazia = AI Studio). Nenhuma variável de caminho de banco: os caminhos são fixos no código (ver TD-06) (AMB-1). Rationale: Lista literal explicitada a partir da Option A decidida.

---

## TD-03: Motor de armazenamento e camada de acesso aos dados do condomínio

**Scope:** Backend

**Capability:** Armazenamento persistente fora de `dados/` para reservas, visitantes e contador de códigos, em que a unicidade de reserva ativa por espaço comum e data é imposta pelo próprio armazenamento no instante da gravação (constraint ou índice parcial e gravação atômica), e a violação chega ao código como recusa tratável, nunca como erro 500.

**Context:** O `project-plan` propõe SQLite, com confirmação nesta pesquisa. A escolha afeta as rotas de verificação (Fase 01), as tools das Fases 02/03 e o comando de restauração. O SQLite admite um escritor por vez por arquivo. `BEGIN IMMEDIATE` pega o lock de escrita no início e, se tiver sucesso, nada na transação falha com `SQLITE_BUSY` depois. `busy_timeout` faz a conexão esperar o lock em vez de falhar na hora (sqlite.org/lang_transaction, rescode).

**Options:**

### Option A: SQLite com `sqlite3` da biblioteca padrão
- Arquivo `.db` fora de `dados/`, uma conexão curta por operação, `autocommit=True` (Python ≥ 3.12) com `BEGIN IMMEDIATE` explícito nas escritas e `PRAGMA busy_timeout`.
- **Pros:** zero dependência nova; sem serviço externo; SQL explícito e didático; o índice parcial e o upsert são nativos.
- **Cons:** API síncrona: em código async (tools/rotas) precisa de `def` (thread pool do FastAPI) ou `asyncio.to_thread`.

### Option B: SQLite com `aiosqlite`
- Mesmo banco, com driver assíncrono (já vem com o ADK, que o usa no `SqliteSessionService`).
- **Pros:** encaixa direto em tools e rotas `async`; mesma semântica SQL da Option A.
- **Cons:** é um wrapper de thread sobre `sqlite3`, com um pouco mais de cerimônia (context managers async) e sem ganho de garantia.

### Option C: PostgreSQL em container (`asyncpg`/`psycopg`)
- Banco servidor com índice único parcial e transações MVCC.
- **Pros:** concorrência real de escritores.
- **Cons:** exige serviço externo, comando extra no README e Docker no clone limpo; é exagero para o volume do desafio.

**Recommendation:** Option A. Ela atende G3 e G5 sem dependência nem serviço externo, e a exclusividade fica com o índice do SQLite, não com o driver. A Option B é equivalente em garantia e vale a pena se a Fase 02 decidir que as tools serão `async`: trocar `sqlite3` por `aiosqlite` não muda schema nem SQL.

**Decision:** A

---

## TD-04: Modelo de cancelamento e exclusividade da reserva na gravação

**Scope:** Backend

**Capability:** Transversal — covers: Armazenamento persistente fora de `dados/` para reservas, visitantes e contador de códigos, em que a unicidade de reserva ativa por espaço comum e data é imposta pelo próprio armazenamento no instante da gravação (constraint ou índice parcial e gravação atômica), e a violação chega ao código como recusa tratável, nunca como erro 500.; API FastAPI em `http://localhost:8000` com `GET /apartamentos/{apto}/reservas` (só reservas ativas) e `GET /apartamentos/{apto}/visitantes`, no formato exato do contrato do README e lendo o armazenamento direto, sem passar pelo modelo.

**Context:** G5 exige que a exclusividade valha no instante da gravação, sem depender de conferência prévia. A regra de negócio 5 exige que códigos nunca se repitam, inclusive de reserva cancelada. A rota de verificação lista só reservas ativas. Fatos verificados:
- O SQLite aceita `UNIQUE` em índice parcial ("enforcing uniqueness across some subset of the rows", sqlite.org/partialindex).
- O upsert `ON CONFLICT` dispara também para índices únicos.
- Teste local: `INSERT ... ON CONFLICT DO NOTHING RETURNING codigo` devolve lista vazia no conflito, e um `INSERT` simples levanta `sqlite3.IntegrityError: UNIQUE constraint failed`. Depois do cancelamento lógico, a mesma área/data aceita nova reserva.

Depende de TD-03.

**Options:**

### Option A: Cancelamento lógico + índice único parcial
- `reservas` com `cancelada_em` (ou `status`), `UNIQUE(codigo)` sobre todas as linhas e `CREATE UNIQUE INDEX ... ON reservas(area, data) WHERE cancelada_em IS NULL`. A gravação usa `INSERT ... ON CONFLICT DO NOTHING RETURNING`: resultado vazio vira recusa de domínio.
- **Pros:** o próprio banco impõe as duas regras (data ocupada e código único, inclusive de canceladas); recusa sem exceção; a rota filtra `cancelada_em IS NULL`.
- **Cons:** toda consulta de reservas ativas precisa do filtro.

### Option B: Cancelamento físico (`DELETE`) + `UNIQUE(area, data)` completo
- Cancelar apaga a linha; uma constraint simples garante a exclusividade.
- **Pros:** schema mínimo; sem filtro de ativas.
- **Cons:** o código cancelado some do banco, e a unicidade de códigos passa a depender só do contador (TD-05), sem rede de segurança no armazenamento.

### Option C: Conferir e inserir dentro de `BEGIN IMMEDIATE`, sem constraint
- A transação de escrita serializa os escritores; dentro dela, `SELECT` da agenda e `INSERT`.
- **Pros:** também serializa no instante da escrita.
- **Cons:** a garantia depende de todo caminho de escrita lembrar do `IMMEDIATE`; o próprio armazenamento não impõe nada, e a correção do passo 15 pede constraint/índice.

**Recommendation:** Option A. É a única em que o SQLite rejeita sozinho tanto a reserva duplicada (índice parcial) quanto o código repetido de reserva cancelada (`UNIQUE(codigo)`), sem depender de disciplina do código. `ON CONFLICT DO NOTHING RETURNING` transforma a disputa do passo 14 numa recusa normal (`200` + mensagem), sem `IntegrityError` chegando como `500`.

**Decision:** A

---

## TD-05: Geração do código de reserva e comportamento do contador na restauração

**Scope:** Backend

**Capability:** Transversal — covers: Código de reserva gerado pelo sistema a partir de contador persistido, que não reinicia com a API e nunca repete o código de outra reserva, inclusive cancelada ou dos dados iniciais (`RSV-1377`, `RSV-4821`, `RSV-2950`).; Comando de restauração documentado que volta reservas e visitantes ao estado de `dados/` sem alterar esses arquivos.

**Context:** Questão em aberto da Fase 01. Os códigos iniciais não são sequenciais (1377, 4821, 2950). A restauração apaga as reservas criadas no fluxo, inclusive as canceladas, e reinsere as de `dados/`. Se o contador voltar junto, códigos já emitidos antes da restauração podem reaparecer. O `AUTOINCREMENT` do SQLite garante que um rowid nunca se repete na mesma tabela enquanto ela não for removida com `DROP` (`sqlite_sequence`), e rowids de transações desfeitas podem ser reutilizados (sqlite.org/autoinc). Depende de TD-04.

**Options:**

### Option A: Tabela `contador` monotônica, nunca zerada pela restauração
- Uma linha com o próximo número; a reserva faz `UPDATE contador SET valor = valor + 1 RETURNING valor` na mesma transação do `INSERT` (rollback em conflito não consome número). A restauração só garante `valor > max(número dos códigos de dados/)` e nunca o diminui. Formato `RSV-NNNN` a partir de 4822.
- **Pros:** regra explícita e legível; sobrevive a reinício e restauração; `UNIQUE(codigo)` (TD-04) serve de rede de segurança.
- **Cons:** uma tabela a mais e uma regra a mais no comando de restauração.

### Option B: Código derivado de `INTEGER PRIMARY KEY AUTOINCREMENT`
- `codigo = f"RSV-{id + deslocamento}"`; `sqlite_sequence` garante id inédito.
- **Pros:** sem tabela de contador própria.
- **Cons:** frágil: uma restauração com `DROP TABLE` zera a sequência; as linhas iniciais também consomem ids; o deslocamento precisa evitar 1377/4821/2950. O comportamento fica implícito.

### Option C: Código aleatório + `UNIQUE(codigo)` com nova tentativa
- Ex.: `RSV-` + 6 caracteres aleatórios; colisão → gera outro.
- **Pros:** sem estado de contador.
- **Cons:** não atende o "contador persistido" da capacidade; depois da restauração, um código emitido antes pode voltar (probabilidade baixa, mas não zero) porque as linhas foram apagadas.

**Recommendation:** Option A. É a única que deixa a regra "nunca repetir, nem depois de restaurar" explícita e verificável no passo 13. A restauração atualiza o contador para `max(contador, maior código de dados/ + 1)` e nunca o zera.

**Decision:** A

---

## TD-06: Escopo da restauração (apagar ou não as sessões) e separação dos arquivos de banco

**Scope:** Backend

**Capability:** Comando de restauração documentado que volta reservas e visitantes ao estado de `dados/` sem alterar esses arquivos.

**Context:** Questão em aberto da Fase 01. O README deixa livre se a restauração também apaga as sessões. O avaliador restaura só no passo 1, antes de criar sessões, e o passo 13 reinicia sem restaurar. As sessões do ADK (Fase 02) ficam em tabelas próprias (`sessions`, `events`, `app_states`, `user_states` no `SqliteSessionService`). O SQLite aceita um escritor por arquivo: no passo 14, as duas aprovações gravam eventos de sessão e reservas quase ao mesmo tempo. Depende de TD-03 e TD-05.

**Options:**

### Option A: Restaurar só reservas e visitantes; sessões intactas, em arquivo separado
- `condominio.db` (reservas, visitantes, contador) e `sessoes.db` (ADK, Fase 02) em uma pasta de estado ignorada pelo Git. A restauração só toca `condominio.db`.
- **Pros:** faz exatamente o que o README pede; não destrói conversas; arquivos separados evitam que escritas de eventos e de reservas disputem o mesmo lock.
- **Cons:** sessões antigas podem citar reservas que a restauração removeu (inofensivo: uma aprovação pendente antiga continua sujeita ao índice único).

### Option B: Restaurar também apaga todas as sessões
- O comando zera as tabelas ou o arquivo de sessões.
- **Pros:** estado totalmente limpo para uma nova rodada do avaliador.
- **Cons:** destrutivo por padrão; se a API estiver no ar, a sessão em memória do processo diverge do banco.

### Option C: Option A + opção explícita para limpar sessões
- Padrão como A; `--limpar-sessoes` (ou equivalente) também apaga as sessões.
- **Pros:** conveniência no desenvolvimento sem mudar o padrão.
- **Cons:** mais uma opção para documentar e manter; o avaliador não precisa dela.

**Recommendation:** Option A. Ela cumpre o README ao pé da letra, não destrói conversas e separa os arquivos, reduzindo a contenção de lock na disputa do passo 14. Nota para a Fase 02: a URL do serviço de sessões aponta para o arquivo de sessões, não para o do condomínio.

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-02 — Pasta de estado = `estado/` na raiz do repositório, com `estado/condominio.db` e `estado/sessoes.db`. O caminho é fixo no código e resolvido a partir da raiz do projeto (não do diretório corrente), sem variável de ambiente. O `.gitignore` ganha `estado/`, o que cobre também os arquivos `-wal`/`-shm` do modo WAL (AMB-3). Rationale: Caminhos e entradas do .gitignore explicitados a partir da Option A decidida.

---

## TD-07: Layout de pacotes e comandos de subida e restauração

**Scope:** Repo-wide

**Capability:** Transversal — covers: Comando de subida documentado (`uv run ...`).; Comando de restauração documentado que volta reservas e visitantes ao estado de `dados/` sem alterar esses arquivos.; Projeto Python ≥ 3.12 gerenciado por uv, com `google-adk` fixado em versão exata da série 2 (≥ 2.2.0), `pyproject.toml` e `uv.lock` versionados, e `uv sync` instalando sem erro em clone limpo.

**Context:** Questão em aberto da Fase 01. O layout define os comandos que entram no README, na seção 8 do `CLAUDE.md` e no fluxo do avaliador (passos 1 e 13: Ctrl+C e subir "com o mesmo comando"). O uv aceita `[project.scripts]` executado por `uv run <nome>` (Context7 `/astral-sh/uv`), o que exige projeto empacotável (`uv init --package`, com build backend). As Fases 02–04 vão acrescentar agentes, tools e o regulamento ao mesmo pacote. O `CLAUDE.md` recomenda o `adk web` para depurar, e ele espera uma pasta de agente com `root_agent`.

**Options:**

### Option A: Pacote em `src/aurora/` + `[project.scripts]`
- `uv init --package`; `aurora-api` (chama `uvicorn.run` na porta 8000) e `aurora-restaurar`. Comandos: `uv run aurora-api` e `uv run aurora-restaurar`.
- **Pros:** comandos curtos e estáveis (o avaliador não digita host/porta/módulo); reorganizar módulos não quebra o README; o src layout evita importar código fora do pacote instalado.
- **Cons:** precisa de build backend no `pyproject.toml`; host e porta ficam no código, não visíveis no comando.

### Option B: Pacote plano `app/` sem build (`uv init --app`)
- Comandos: `uv run uvicorn app.main:app --port 8000` e `uv run python -m app.restaurar`.
- **Pros:** sem build backend; porta visível no comando; idiomático em FastAPI.
- **Cons:** comandos longos e acoplados ao caminho do módulo; mudar o módulo exige atualizar README e `CLAUDE.md`.

**Recommendation:** Option A. Comandos curtos reduzem erro de digitação do avaliador nos passos 1 e 13, e o README fica imune a refatorações. Para manter o `adk web` utilizável, os agentes da Fase 02 ficam num subpacote com `root_agent` (a forma exata é da Fase 02). A subida cria o schema se ele faltar (idempotente), mas não semeia os dados: isso é papel do comando de restauração, para que reiniciar nunca desfaça reservas (G3).

**Decision:** A

**Libraries:** —

**Revisions:**
- 2026-12-02 — Comandos literais: `uv run aurora-api` (`uvicorn.run(..., host="127.0.0.1", port=8000)`) e `uv run aurora-restaurar`. Tanto a subida quanto a restauração criam o schema de forma idempotente, porque no passo 1 do avaliador a restauração roda antes da primeira subida, num clone limpo. Árvore inicial: `src/aurora/{config,armazenamento,api,restaurar}.py`, com os agentes num subpacote a partir da Fase 02 (AMB-2). Rationale: Host, módulos e criação do schema explicitados a partir da Option A decidida.

---

## Decisions Summary

| ID | Scope | Decision | Recommendation | Choice |
|----|-------|----------|---------------|--------|
| TD-01 | Repo-wide | Versão exata do `google-adk` | C: 2.15.1 (recuar para 2.9.1 se a Fase 02 reprovar) | _[pending]_ |
| TD-02 | Repo-wide | Variáveis do `.env.example` e flag de backend | A: `GOOGLE_API_KEY` + `GOOGLE_GENAI_USE_ENTERPRISE` vazia | _[pending]_ |
| TD-03 | Backend | Motor de armazenamento e acesso | A: SQLite + `sqlite3` stdlib (B `aiosqlite` equivalente) | _[pending]_ |
| TD-04 | Backend | Cancelamento e exclusividade na gravação | A: cancelamento lógico + `UNIQUE` parcial + `ON CONFLICT DO NOTHING RETURNING` | _[pending]_ |
| TD-05 | Backend | Código de reserva e contador na restauração | A: tabela `contador` monotônica, nunca zerada | _[pending]_ |
| TD-06 | Backend | Escopo da restauração e arquivos de banco | A: só reservas/visitantes; sessões em arquivo separado | _[pending]_ |
| TD-07 | Repo-wide | Layout de pacotes e comandos | A: `src/aurora/` + `uv run aurora-api` / `uv run aurora-restaurar` | _[pending]_ |
