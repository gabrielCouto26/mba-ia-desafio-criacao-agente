---
scope_type: ad-hoc
related_phases: [1]
status: pending
date: 2026-12-02
scope_description: "Decisões complementares da Fase 01: dependências diretas da pilha HTTP, formato das respostas de erro, rotas de verificação com apartamento inexistente e política de concorrência do SQLite (passo 14 sem erro 500)."
---

# Technical Decisions — Pilha HTTP, respostas de erro e concorrência do SQLite (Fase 01)

_Subprojects in scope:_

- `.` (raiz do repositório) — único subprojeto, papel backend. Recebe as dependências HTTP no `pyproject.toml`, o formato de erro das rotas FastAPI e a política de conexão do módulo de armazenamento.

_Origem:_ fecha as pendências `MD-1`, `MD-2` e `MD-3` de `docs/phases/phase-01-fundacao/validation.md`. Também dá material ao `IC-1` (dependências não declaradas).

_Herdado de `technical-decisions-fundacao.md` (não reaberto aqui):_

- **fundacao/TD-03 A**: `sqlite3` da biblioteca padrão, **uma conexão curta por operação**, `autocommit=True` com `BEGIN IMMEDIATE` explícito nas escritas e `busy_timeout`. Consequência: uma conexão nunca passa de uma thread para outra, então `check_same_thread` fica no padrão e não é uma escolha.
- **fundacao/TD-04 A**: índice único parcial + `INSERT ... ON CONFLICT DO NOTHING RETURNING`. Data ocupada vira recusa de domínio, não `IntegrityError`.
- **fundacao/TD-05 A**: `UPDATE contador ... RETURNING` na **mesma transação** do `INSERT` da reserva.
- **fundacao/TD-06 A**: `condominio.db` e `sessoes.db` em arquivos separados, numa pasta de estado ignorada pelo Git.
- **fundacao/TD-07 A**: `uv run aurora-api` chama `uvicorn.run` com a porta 8000 fixada no código. O servidor ASGI (uvicorn) e a forma de fixar a porta já estão decididos.

_Descartado como TD (resolvido por idioma do framework):_ rotas de verificação `def` ou `async def`. A documentação do FastAPI manda declarar com `def` a rota que chama biblioteca bloqueante sem `await` (é o caso do `sqlite3`), e o FastAPI a executa num threadpool (fastapi.tiangolo.com/async). Rotas e tools `async` das Fases 02/03 chamam o mesmo repositório síncrono via threadpool/`asyncio.to_thread`, e trocar para `aiosqlite` já está previsto em fundacao/TD-03. O efeito disso na concorrência (escritas vindas de threads diferentes) entra no contexto do TD-04.

_Fontes consultadas (2026-12-02):_ metadados do PyPI de `google-adk` 2.15.1 (dependências: `fastapi>=0.133,<1`, `uvicorn>=0.34,<1`, `python-dotenv>=1,<2`, `starlette>=1.3.1,<2`, `aiosqlite>=0.21`) e versões atuais (`fastapi` 0.165.0, `uvicorn` 0.55.0, `python-dotenv` 1.2.4). Context7 `/websites/fastapi_tiangolo` (handling-errors, async) e `/websites/sqlite_docs` (wal, isolation, rescode, busy_timeout). Teste local com Python 3.15.2 / SQLite 3.54.1: `sqlite3.connect()` já define `busy_timeout` = 5000 ms (`timeout=2.5` → 2500). Com WAL, uma leitura roda enquanto outra conexão segura `BEGIN IMMEDIATE`. Um segundo `BEGIN IMMEDIATE` levanta `sqlite3.OperationalError: database is locked` (`SQLITE_BUSY`) quando o timeout esgota.

---

## TD-01: Declaração das dependências diretas da pilha HTTP (`fastapi`, `uvicorn`, `python-dotenv`)

**Scope:** Repo-wide

**Capability:** Transversal — covers: Projeto Python ≥ 3.12 gerenciado por uv, com `google-adk` fixado em versão exata da série 2 (≥ 2.2.0), `pyproject.toml` e `uv.lock` versionados, e `uv sync` instalando sem erro em clone limpo.; API FastAPI em `http://localhost:8000` com `GET /apartamentos/{apto}/reservas` (só reservas ativas) e `GET /apartamentos/{apto}/visitantes`, no formato exato do contrato do README e lendo o armazenamento direto, sem passar pelo modelo.

**Context:** O código importa `fastapi`, `uvicorn` (fundacao/TD-07 A) e `python-dotenv` (fundacao/TD-02), e os três já chegam como dependências do `google-adk` 2.15.1. A questão é se o `pyproject.toml` os declara e com que limite de versão. O README só exige versão exata para o ADK. fundacao/TD-01 prevê um possível recuo para 2.9.1, que traz ranges próprios dessas libs. Depende de fundacao/TD-01.

**Options:**

### Option A: Declarar como dependências diretas, com limite inferior (`uv add fastapi uvicorn python-dotenv`)
- O `pyproject.toml` lista as três com `>=` (o padrão do `uv add`), e o `uv.lock` fixa as versões exatas resolvidas junto com os ranges do ADK.
- **Pros:** todo import do código vem de dependência declarada; trocar a versão do ADK não remove nem troca nada em silêncio; `uv sync --locked` continua reprodutível.
- **Cons:** dois limites por lib (o nosso e o do ADK), que o resolvedor concilia; três linhas a mais no `pyproject.toml`.

### Option B: Não declarar; usar as dependências transitivas do ADK
- O `pyproject.toml` lista só `google-adk==2.15.1`.
- **Pros:** `pyproject.toml` mínimo; impossível conflitar com os ranges do ADK.
- **Cons:** o código importa pacotes que não declarou; um recuo ou avanço do ADK pode mudar a versão do FastAPI/uvicorn sem aparecer no diff do `pyproject.toml`; quem lê o projeto não vê a pilha HTTP.

### Option C: Declarar com versão exata (`fastapi==0.165.0`, `uvicorn==0.55.0`, `python-dotenv==1.2.4`)
- Mesmo tratamento dado ao ADK.
- **Pros:** o `pyproject.toml` mostra exatamente o que roda.
- **Cons:** redundante com o `uv.lock`; qualquer mudança do ADK que estreite um range quebra a resolução e exige editar à mão; atualizar vira tarefa manual.

**Recommendation:** Option A. Deixa a pilha HTTP explícita e o `python-dotenv` declarado (fecha a parte de dependência do `IC-1`), enquanto o `uv.lock` já garante a reprodutibilidade exigida no clone limpo. Versão exata fica reservada ao ADK, como pede o README.

**Decision:** A

**Libraries:** fastapi, uvicorn, python-dotenv

**Revisions:**
- 2026-12-02 — `Libraries` preenchido com `fastapi, uvicorn, python-dotenv` (limite inferior no `pyproject.toml`, versão exata só no `uv.lock`) para gerar o `library-refs.md` da fase (IC-1). Rationale: Libs decididas pela TD, mas não registradas no campo Libraries.

---

## TD-02: Formato das respostas de erro HTTP

**Scope:** Backend

**Capability:** API FastAPI em `http://localhost:8000` com `GET /apartamentos/{apto}/reservas` (só reservas ativas) e `GET /apartamentos/{apto}/visitantes`, no formato exato do contrato do README e lendo o armazenamento direto, sem passar pelo modelo.

**Context:** O contrato do README fixa os códigos (`404` para sessão inexistente, `409` para confirmação não pendente) e diz que todas as rotas devolvem JSON, mas não define o corpo de erro. Corpo inválido gera `422` automático do FastAPI. A Fase 01 é a primeira com HTTP, então o formato fica valendo para as Fases 02 e 03. Independente do formato, recusas de domínio (data ocupada, sistema ocupado) não são erros HTTP: chegam como resposta normal (fundacao/TD-04, TD-04 abaixo).

**Options:**

### Option A: Padrão do FastAPI (`HTTPException` → `{"detail": "..."}`)
- `raise HTTPException(404, detail="sessão não encontrada")` e `409` análogo, com mensagem em pt-BR; `422` com o corpo padrão (`{"detail": [ {loc, msg, type} ]}`); nenhum handler customizado.
- **Pros:** zero código extra; formato documentado e conhecido; sempre JSON, como exige o contrato.
- **Cons:** `detail` é string no 404/409 e lista no 422; as mensagens do 422 vêm em inglês.

### Option B: Envelope próprio (`{"erro": {"codigo": "...", "mensagem": "..."}}`)
- Handlers para `HTTPException` e `RequestValidationError` convertem tudo para um formato único em pt-BR.
- **Pros:** formato uniforme e legível para o avaliador; códigos de erro estáveis.
- **Cons:** mais código e mais superfície para errar; o contrato não pede; a correção automática só olha o status.

**Recommendation:** Option A. O contrato corrigido automaticamente olha os status, e o padrão do FastAPI entrega JSON sem nenhum código a manter, o que combina com um projeto didático.

**Decision:** A

---

## TD-03: Rotas de verificação com apartamento inexistente

**Scope:** Backend

**Capability:** API FastAPI em `http://localhost:8000` com `GET /apartamentos/{apto}/reservas` (só reservas ativas) e `GET /apartamentos/{apto}/visitantes`, no formato exato do contrato do README e lendo o armazenamento direto, sem passar pelo modelo.

**Context:** O README deixa livre o comportamento para apartamento fora de `dados/apartamentos.json`, tanto nas rotas de verificação quanto na criação da sessão. A escolha decide se o armazenamento precisa conhecer a lista de apartamentos (tabela própria carregada pela restauração, ou leitura de `dados/apartamentos.json`). Depende de TD-02 se a escolha for `404`.

**Options:**

### Option A: `200 []` sem validar o apartamento
- A rota filtra reservas/visitantes pelo `{apto}` e devolve a lista, vazia quando não há nada.
- **Pros:** consulta direta, sem fonte extra; a resposta tem sempre o formato do contrato (lista); nenhuma tabela de apartamentos nesta fase.
- **Cons:** um número digitado errado é indistinguível de um apartamento sem reservas.

### Option B: `404` para apartamento que não existe
- O apartamento é validado contra a lista de `dados/apartamentos.json` (lida na subida ou carregada numa tabela `apartamentos` pela restauração); inexistente → `404` no formato do TD-02.
- **Pros:** erro explícito; a mesma validação pode ser reaproveitada em `POST /sessoes` na Fase 02.
- **Cons:** mais uma fonte de verdade a carregar e manter; o avaliador não verifica esse caso, então o ganho não conta na correção.

**Recommendation:** Option A. É o comportamento mais simples que cumpre o contrato, e o README declara o caso fora de escopo. Validar apartamento na criação da sessão continua sendo uma escolha livre da Fase 02.

**Decision:** A

---

## TD-04: Política de concorrência do SQLite (modo de journal, espera e esgotamento do lock)

**Scope:** Backend

**Capability:** Transversal — covers: Armazenamento persistente fora de `dados/` para reservas, visitantes e contador de códigos, em que a unicidade de reserva ativa por espaço comum e data é imposta pelo próprio armazenamento no instante da gravação (constraint ou índice parcial e gravação atômica), e a violação chega ao código como recusa tratável, nunca como erro 500.; Comando de restauração documentado que volta reservas e visitantes ao estado de `dados/` sem alterar esses arquivos.

**Context:** O SQLite aceita um escritor por vez. Se `BEGIN IMMEDIATE` tem sucesso, nada mais na transação falha com `SQLITE_BUSY`, mas o próprio `BEGIN IMMEDIATE` pode falhar quando o `busy_timeout` esgota (sqlite.org/isolation, rescode). O `sqlite3` do Python levanta `OperationalError: database is locked`, que sem tratamento vira `500`. Disputam o lock de `condominio.db`: as rotas `def` em threads do pool, as tools das Fases 02/03 (duas aprovações simultâneas no passo 14) e a restauração, que roda em outro processo. As transações duram milissegundos, então o timeout padrão de 5 s praticamente nunca esgota, mas a capacidade proíbe `500` mesmo assim. Já herdado: conexão por operação, `BEGIN IMMEDIATE` nas escritas e contador na mesma transação (fundacao/TD-03, TD-05). Falta decidir o modo de journal, o timeout e o que acontece quando ele esgota. Depende de fundacao/TD-03, TD-04, TD-05 e TD-06.

**Options:**

### Option A: WAL + `timeout` explícito + esgotamento vira recusa de domínio
- O schema roda `PRAGMA journal_mode=WAL` (persistente no arquivo); toda conexão abre com `timeout=5.0`; toda escrita, incluindo a restauração, é uma transação curta em `BEGIN IMMEDIATE`. O repositório captura `OperationalError` de lock e devolve uma recusa de domínio ("sistema ocupado, tente de novo"), nunca a exceção crua.
- **Pros:** leituras (rotas de verificação, consulta de disponibilidade) nunca esperam o escritor, nem durante a restauração; escritores fazem fila até 5 s; não sobra caminho até `500`.
- **Cons:** arquivos `-wal`/`-shm` ao lado do banco (já na pasta ignorada pelo Git); WAL só funciona em disco local; as tools tratam um terceiro desfecho (ocupado), além de sucesso e data ocupada.

### Option B: Journal padrão (`DELETE`) + o mesmo `timeout` e tratamento
- Igual à Option A, sem mudar o modo de journal.
- **Pros:** um só arquivo de banco; modelo mental mais simples; mesma garantia de G5 (o índice parcial decide a disputa, o timeout ordena os escritores).
- **Cons:** durante o commit o escritor bloqueia leitores, e as leituras também passam a depender do busy handler; nada grave neste volume, mas é contenção desnecessária no passo 14 e na restauração com a API no ar.

### Option C: Lock global no processo (`threading.Lock`) em volta das escritas + padrões do SQLite
- O código serializa as escritas da API antes de chegar ao SQLite.
- **Pros:** dentro da API não há disputa de lock no SQLite.
- **Cons:** não cobre a restauração, que roda em outro processo; vira disciplina de código (todo caminho de escrita precisa lembrar do lock), justamente o que fundacao/TD-04 evitou; tools `async` precisariam de outro mecanismo.

**Recommendation:** Option A. A garantia de G5 continua no índice parcial, e WAL + timeout + `BEGIN IMMEDIATE` só ordenam os escritores. Transformar o esgotamento do lock em recusa de domínio fecha o último caminho até `500` exigido pela capacidade. A Option B é equivalente em garantia, e a diferença é só a contenção de leitura. O modo de journal do `sessoes.db` (ADK) é da Fase 02.

**Decision:** A

---

## Decisions Summary

| ID | Scope | Decision | Recommendation | Choice |
|----|-------|----------|---------------|--------|
| TD-01 | Repo-wide | Dependências diretas da pilha HTTP | A: `fastapi`, `uvicorn`, `python-dotenv` declarados com `>=`; versões exatas no `uv.lock` | _[pending]_ |
| TD-02 | Backend | Formato das respostas de erro HTTP | A: padrão do FastAPI (`{"detail": "..."}`, 422 padrão) | _[pending]_ |
| TD-03 | Backend | Rotas de verificação com apartamento inexistente | A: `200 []` sem validar | _[pending]_ |
| TD-04 | Backend | Concorrência do SQLite | A: WAL + `timeout=5.0` + `BEGIN IMMEDIATE`; lock esgotado vira recusa de domínio | _[pending]_ |
