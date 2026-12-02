---
kind: phase
name: phase-01-fundacao
sources_mtime:
  docs/phases/phase-01-fundacao/context.md: "2026-12-02T15:05:43.501110595-03:00"
  docs/phases/phase-01-fundacao/library-refs.md: "2026-12-02T15:05:06.137827836-03:00"
  docs/decisions/technical-decisions-fundacao.md: "2026-12-02T15:04:17.747716219-03:00"
  docs/decisions/technical-decisions-http-erros-concorrencia.md: "2026-12-02T15:04:17.809601380-03:00"
---

# Phase 01 — Fundação: projeto, armazenamento e rotas de verificação

## Objective

Entregar a base sem modelo do Residencial Aurora: projeto Python ≥ 3.12 gerenciado por uv com `google-adk` fixado em versão exata, `.env.example` só com nomes de variáveis, armazenamento SQLite persistente fora de `dados/` em que a unicidade de reserva ativa por área e data é imposta no instante da gravação (violação vira recusa tratável, nunca `500`) e o código de reserva sai de um contador persistido que nunca repete, comando de restauração que volta reservas e visitantes ao estado de `dados/` sem alterá-los, e API FastAPI em `http://localhost:8000` com `GET /apartamentos/{apto}/reservas` e `GET /apartamentos/{apto}/visitantes` lendo o armazenamento direto, com os comandos de subida e restauração registrados.

---

## Step Implementations

### SI-01.1 — Inicializar o projeto uv e a configuração

**Description:** Cria o projeto Python empacotado com o ADK fixado em versão exata, as dependências HTTP, os entry points de subida e restauração, os arquivos de ambiente e o módulo de configuração com os caminhos fixos; é a base que todos os outros SIs usam.

**Technical actions:**

1. Rodar `uv init --package --name aurora` na raiz (sem sobrescrever `README.md`; conferir com `git diff --stat README.md`), ajustar `requires-python = ">=3.12"` no `pyproject.toml` e manter o `.python-version` gerado; remover o `main()` de exemplo de `src/aurora/__init__.py` e a entrada `aurora` padrão de `[project.scripts]` (per `fundacao/TD-01`, `fundacao/TD-07`)
2. `uv add "google-adk==2.15.1"` (o `pyproject.toml` deve ficar com `==2.15.1`) e `uv add fastapi uvicorn python-dotenv` (limite inferior `>=`; versão exata só no `uv.lock`) (per `fundacao/TD-01`, `http-erros-concorrencia/TD-01`)
3. Declarar em `[project.scripts]`: `aurora-api = "aurora.api:main"` e `aurora-restaurar = "aurora.restaurar:main"` (per `fundacao/TD-07`)
4. Criar `.env.example` com exatamente duas linhas, sem valores: `GOOGLE_API_KEY=` e `GOOGLE_GENAI_USE_ENTERPRISE=`; acrescentar `estado/` ao `.gitignore` (cobre `condominio.db`, `sessoes.db` e os `-wal`/`-shm`), mantendo `.env` ignorado (per `fundacao/TD-02`, `fundacao/TD-06`)
5. Criar `src/aurora/config.py` — `RAIZ` (raiz do projeto resolvida a partir de `__file__`, não do cwd), `DADOS_DIR = RAIZ / "dados"`, `ESTADO_DIR = RAIZ / "estado"`, `CONDOMINIO_DB = ESTADO_DIR / "condominio.db"`, `SESSOES_DB = ESTADO_DIR / "sessoes.db"` e `carregar_env()` que chama `load_dotenv(RAIZ / ".env")` (`override=False`; ausência do `.env` não é erro) (per `fundacao/TD-02`, `fundacao/TD-06`)

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** none

**Acceptance criteria:**

- `uv sync --locked` termina com código 0 e `grep -n 'google-adk==2.15.1' pyproject.toml` encontra a linha; `grep -n 'requires-python = ">=3.12"' pyproject.toml` também
- `uv run python -c "import importlib.metadata as m; print(m.version('google-adk'))"` imprime `2.15.1`, e `uv run python -c "import google.adk, fastapi, uvicorn, dotenv"` termina sem erro
- `cat .env.example` mostra exatamente `GOOGLE_API_KEY=` e `GOOGLE_GENAI_USE_ENTERPRISE=`, sem valores; `git check-ignore -q .env && git check-ignore -q estado/condominio.db && echo ok` imprime `ok`
- Rodado de outro diretório, `(cd src && uv run python -c "from aurora import config; print(config.CONDOMINIO_DB, config.SESSOES_DB)")` imprime os caminhos absolutos `…/estado/condominio.db` e `…/estado/sessoes.db` da raiz do repositório
- `git diff --stat README.md dados/` vazio (o `uv init` não mexeu no enunciado nem nos dados)

---

### SI-01.2 — Infra: criar o schema e a conexão do armazenamento

**Description:** Cria em `src/aurora/armazenamento.py` a conexão com o SQLite do condomínio, a transação de escrita que ordena os escritores e o schema idempotente (tabelas `reservas`, `visitantes`, `contador` e índice parcial), com o contador semeado a partir de `dados/`. É a infraestrutura de que as operações e a restauração dependem.

**Technical actions:**

1. Criar `conectar()` em `src/aurora/armazenamento.py` — `sqlite3.connect(config.CONDOMINIO_DB, timeout=5.0, isolation_level=None)` com `row_factory = sqlite3.Row`, criando `config.ESTADO_DIR` se faltar (per `fundacao/TD-03`, `http-erros-concorrencia/TD-04`)
2. Criar o gerenciador de contexto `transacao_escrita()` — `BEGIN IMMEDIATE`, `COMMIT` no sucesso, `ROLLBACK` em exceção; um `sqlite3.OperationalError` de lock (`database is locked`/`busy`) vira a exceção de domínio `ArmazenamentoOcupado`, que as operações convertem na recusa `ARMAZENAMENTO_OCUPADO` (per `http-erros-concorrencia/TD-04`)
3. Criar `criar_schema()` — `PRAGMA journal_mode=WAL` e o DDL do Data Model: tabelas `reservas` (`codigo` PK, `apartamento`, `area`, `data`, `status` com `CHECK (status IN ('ativa', 'cancelada'))` e default `'ativa'`), `visitantes` (`id INTEGER PRIMARY KEY`, `apartamento`, `nome`, `data`) e `contador` (`id` com `CHECK (id = 1)`, `proximo`), mais `CREATE UNIQUE INDEX IF NOT EXISTS reservas_ativa_area_data ON reservas(area, data) WHERE status = 'ativa'`; tudo com `IF NOT EXISTS` (per `fundacao/TD-04`, `fundacao/TD-07`)
4. Criar `proximo_codigo_dos_dados()` — lê `dados/reservas.json` (somente leitura), extrai o número de cada `codigo` `RSV-{n}` e devolve `max + 1` (hoje `4822`); `criar_schema()` semeia com `INSERT OR IGNORE INTO contador (id, proximo) VALUES (1, ?)` (per `fundacao/TD-05`)

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-01.1 — usa `config.CONDOMINIO_DB`/`config.DADOS_DIR` e o projeto uv

**Acceptance criteria:**

- `uv run python -c "from aurora.armazenamento import criar_schema; criar_schema(); criar_schema()"` termina sem erro e cria `estado/condominio.db` (idempotente: a segunda chamada não falha nem duplica nada)
- Consulta `uv run python -c "import sqlite3; c=sqlite3.connect('estado/condominio.db'); print(c.execute('PRAGMA journal_mode').fetchone(), c.execute(\"SELECT sql FROM sqlite_master WHERE name='reservas_ativa_area_data'\").fetchone())"` mostra `('wal',)` e o índice `UNIQUE … ON reservas(area, data) WHERE status = 'ativa'`
- Persistência: `SELECT proximo FROM contador` devolve `4822` depois da primeira criação do schema e continua `4822` depois de rodar `criar_schema()` de novo (a semeadura não sobrescreve)
- Persistência: inserir à mão duas linhas `status='ativa'` com a mesma `area`/`data` numa conexão de teste levanta `sqlite3.IntegrityError` (o índice parcial existe); com a primeira marcada `'cancelada'`, a segunda entra (o índice vale só para ativas) — tudo num `BEGIN` encerrado com `ROLLBACK`, sem deixar linhas de teste
- `git diff --stat dados/` vazio

---

### SI-01.3 — Implementar as operações de reservas e visitantes

**Description:** Implementa no módulo `armazenamento` as gravações e leituras que as tools da Fase 02 e as rotas de verificação vão usar, com a exclusividade de reserva ativa decidida pelo índice parcial no instante da gravação e o código emitido pelo contador na mesma transação, devolvendo recusas tratáveis em vez de exceções.

**Technical actions:**

1. Criar o resultado tratável `ResultadoReserva` (`ok: bool`, `codigo: str | None`, `motivo: str | None`, com `motivo` em `RESERVA_OCUPADA`, `ARMAZENAMENTO_OCUPADO`, `RESERVA_NAO_ENCONTRADA`) — sem código nem apartamento de outra reserva (per `fundacao/TD-04`, `http-erros-concorrencia/TD-04`)
2. Criar `criar_reserva(apartamento, area, data)` — em `transacao_escrita()`: `UPDATE contador SET proximo = proximo + 1 WHERE id = 1 RETURNING proximo - 1` → `f"RSV-{n}"`; `INSERT INTO reservas (codigo, apartamento, area, data) VALUES (?, ?, ?, ?) ON CONFLICT (area, data) WHERE status = 'ativa' DO NOTHING RETURNING codigo`; sem linha → `ROLLBACK` e `RESERVA_OCUPADA`; `ArmazenamentoOcupado` → `ARMAZENAMENTO_OCUPADO`; nenhuma conferência prévia da agenda (per `fundacao/TD-04`, `fundacao/TD-05`, `http-erros-concorrencia/TD-04`)
3. Criar `cancelar_reserva(apartamento, codigo)` — `UPDATE reservas SET status = 'cancelada' WHERE codigo = ? AND apartamento = ? AND status = 'ativa'` em `transacao_escrita()`; `rowcount = 0` → `RESERVA_NAO_ENCONTRADA` (per `fundacao/TD-04`)
4. Criar `autorizar_visitante(apartamento, nome, data)` — `INSERT INTO visitantes (apartamento, nome, data) VALUES (?, ?, ?)` em `transacao_escrita()`, com `ArmazenamentoOcupado` → recusa `ARMAZENAMENTO_OCUPADO` (per `fundacao/TD-03`, `http-erros-concorrencia/TD-04`)
5. Criar as leituras `listar_reservas_ativas(apartamento)` (`SELECT codigo, area, data … WHERE apartamento = ? AND status = 'ativa' ORDER BY data, codigo`), `area_ocupada(area, data) -> bool` (só livre/ocupada, sem código nem apartamento) e `listar_visitantes(apartamento)` (`SELECT nome, data … ORDER BY data, id`), devolvendo `list[dict]` já no formato do contrato (per `fundacao/TD-04`, `fundacao/TD-03`)

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-01.2 — usa `conectar()`, `transacao_escrita()` e o schema com índice parcial e contador

**Acceptance criteria:**

- `criar_reserva('101', 'quadra', '2031-01-05')` — devolve `ok=True` com `codigo` `RSV-{n}` (n ≥ 4822); a segunda chamada para `'201', 'quadra', '2031-01-05'` devolve `ok=False, motivo='RESERVA_OCUPADA'`, sem `codigo` e sem o apartamento `101` no resultado — `uv run python -c "from aurora.armazenamento import *; print(criar_reserva('101','quadra','2031-01-05')); print(criar_reserva('201','quadra','2031-01-05'))"`
- Disputa simultânea: dois processos `uv run python -c "…criar_reserva('101'/'201','salao-de-festas','2031-02-01')…" &` disparados juntos terminam ambos sem exceção, um com `ok=True` e outro com `RESERVA_OCUPADA`, e `SELECT count(*) FROM reservas WHERE area='salao-de-festas' AND data='2031-02-01' AND status='ativa'` devolve `1`
- `cancelar_reserva('201', <codigo do 101>)` devolve `RESERVA_NAO_ENCONTRADA` e a reserva continua ativa; `cancelar_reserva('101', <codigo>)` devolve `ok=True`, e um segundo cancelamento do mesmo código devolve `RESERVA_NAO_ENCONTRADA`
- Código nunca repete: depois de cancelar a reserva de `quadra`/`2031-01-05`, `criar_reserva('101', 'quadra', '2031-01-05')` volta a dar `ok=True` com um `codigo` diferente de todos os já emitidos (o anterior continua na tabela como `cancelada`)
- Lock esgotado: com outro processo segurando `BEGIN IMMEDIATE` em `estado/condominio.db` por mais de 5 s, `criar_reserva(...)` devolve `ok=False, motivo='ARMAZENAMENTO_OCUPADO'` (sem traceback) e nada é gravado
- `autorizar_visitante('101', 'Teste Visitante', '2031-01-06')` grava, e `listar_visitantes('101')` passa a incluir `{'nome': 'Teste Visitante', 'data': '2031-01-06'}`; `listar_reservas_ativas('101')` traz só `codigo`, `area`, `data` e nunca reservas `cancelada`; `area_ocupada('quadra', '2031-01-05')` devolve `True`/`False` conforme a agenda
- Os dados de teste deste SI são descartados ao rodar a restauração do SI-01.4 (`uv run aurora-restaurar`)

---

### SI-01.4 — Implementar o comando de restauração

**Description:** Cria `uv run aurora-restaurar`, que volta reservas e visitantes de `estado/condominio.db` ao estado de `dados/` numa única transação, sem escrever em `dados/`, sem tocar nas sessões e sem nunca diminuir o contador de códigos.

**Technical actions:**

1. Criar `src/aurora/restaurar.py` com `main()` — chama `armazenamento.criar_schema()` (o passo 1 do avaliador restaura antes da primeira subida, num clone limpo sem `estado/`) e depois `armazenamento.restaurar_dados_iniciais()` (per `fundacao/TD-07`)
2. Criar `restaurar_dados_iniciais()` em `src/aurora/armazenamento.py` — numa única `transacao_escrita()`: `DELETE FROM reservas`, `DELETE FROM visitantes`, `INSERT` de cada item de `dados/reservas.json` (`codigo`, `apartamento`, `area`, `data`, `status = 'ativa'`) e de cada item de `dados/visitantes.json` (`apartamento`, `nome`, `data`), lendo os JSON só para leitura (per `fundacao/TD-06`)
3. Na mesma transação, `UPDATE contador SET proximo = max(proximo, ?) WHERE id = 1` com `proximo_codigo_dos_dados()` — nunca zera nem diminui (per `fundacao/TD-05`)
4. Não abrir nem remover `estado/sessoes.db` (as conversas sobrevivem à restauração) e imprimir um resumo curto (quantidade de reservas e visitantes carregados); lock esgotado (`ArmazenamentoOcupado`) sai com mensagem clara e código ≠ 0, sem traceback (per `fundacao/TD-06`, `http-erros-concorrencia/TD-04`)

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-01.3 — os critérios de aceite sujam o estado com `criar_reserva`/`cancelar_reserva`/`autorizar_visitante` antes de restaurar (o código usa só o schema e o contador do SI-01.2)

**Acceptance criteria:**

- `uv run aurora-restaurar` termina com código 0 e, em seguida, `SELECT codigo, apartamento, area, data, status FROM reservas ORDER BY codigo` lista exatamente `RSV-1377`/`101`/`quadra`/`2030-03-09`, `RSV-2950`/`201`/`churrasqueira`/`2030-03-23` e `RSV-4821`/`302`/`salao-de-festas`/`2030-03-16`, todas `ativa`, e `visitantes` tem exatamente Marina Duarte (`302`, `2030-03-16`) e Paulo Nogueira (`201`, `2030-03-23`)
- Restaurar desfaz mudanças: depois de `cancelar_reserva('101', 'RSV-1377')`, `criar_reserva('102', 'quadra', '2031-03-01')` e `autorizar_visitante('101', 'Teste', '2031-03-02')`, rodar `uv run aurora-restaurar` volta ao estado do critério anterior (RSV-1377 ativa, sem a reserva nem o visitante de teste)
- Contador não volta: anotar `SELECT proximo FROM contador` antes da restauração (> 4822 depois de criar reservas no SI-01.3); depois de `uv run aurora-restaurar` o valor é igual ao anotado, e o próximo `criar_reserva` emite código diferente de `RSV-1377`, `RSV-4821`, `RSV-2950` e de todos os emitidos antes da restauração
- Clone limpo: com `estado/` ausente (renomear para `estado.bak` antes do teste, sem apagar), `uv run aurora-restaurar` cria `estado/condominio.db` com o schema e os dados iniciais e `contador.proximo = 4822`
- `git diff --stat dados/` vazio depois de restaurar

---

### SI-01.5 — Expor as rotas de verificação e o comando de subida

**Description:** Cria o app FastAPI com `GET /apartamentos/{apto}/reservas` e `GET /apartamentos/{apto}/visitantes` lendo o armazenamento direto, sem modelo, e o comando `uv run aurora-api` em `127.0.0.1:8000`, que garante o schema sem semear dados; registra os comandos de subida e restauração no `CLAUDE.md`.

**Technical actions:**

1. Criar `src/aurora/api.py` com `app = FastAPI(...)` e os modelos de resposta `Reserva(BaseModel)` (`codigo: str`, `area: str`, `data: str`) e `Visitante(BaseModel)` (`nome: str`, `data: str`) (per `http-erros-concorrencia/TD-01`)
2. Declarar com `def` `GET /apartamentos/{apto}/reservas` (`response_model=list[Reserva]`, chama `armazenamento.listar_reservas_ativas(apto)`) e `GET /apartamentos/{apto}/visitantes` (`response_model=list[Visitante]`, chama `armazenamento.listar_visitantes(apto)`); apartamento inexistente → `200 []`; nenhum handler de erro customizado (per `fundacao/TD-03`, `http-erros-concorrencia/TD-02`, `http-erros-concorrencia/TD-03`)
3. Criar `main()` em `src/aurora/api.py` — `config.carregar_env()`, `armazenamento.criar_schema()` (sem semear reservas nem visitantes) e `uvicorn.run(app, host="127.0.0.1", port=8000)`, sem tratar `KeyboardInterrupt` à mão (per `fundacao/TD-07`, `http-erros-concorrencia/TD-01`)
4. Preencher a seção 8 do `CLAUDE.md`: subir a API = `uv run aurora-api`; restaurar = `uv run aurora-restaurar`; serviços externos = nenhum (SQLite em `estado/`) (per `fundacao/TD-07`)

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** SI-01.3 — as rotas usam `listar_reservas_ativas`/`listar_visitantes`; SI-01.4 — os critérios partem do estado restaurado

**Acceptance criteria:**

- Passo 1 do avaliador: depois de `uv run aurora-restaurar` e `uv run aurora-api`, `curl -s localhost:8000/apartamentos/101/reservas` retorna `200` com exatamente `[{"codigo":"RSV-1377","area":"quadra","data":"2030-03-09"}]` e `curl -s localhost:8000/apartamentos/302/visitantes` retorna `200` com exatamente `[{"nome":"Marina Duarte","data":"2030-03-16"}]`
- `GET /apartamentos/999/reservas` e `GET /apartamentos/999/visitantes` retornam `200` com `[]` — `curl -s -w ' %{http_code}' localhost:8000/apartamentos/999/reservas`
- Só ativas e só os campos do contrato: depois de `cancelar_reserva('101', 'RSV-1377')` e `criar_reserva('101', 'quadra', '2031-04-06')` (via `uv run python -c …` com a API no ar), `curl -s localhost:8000/apartamentos/101/reservas` lista só a nova reserva, com as chaves `codigo`, `area`, `data` e sem `status` nem `apartamento`
- G3 dos dados: parar a API com Ctrl+C (encerra sem traceback) e subir de novo com `uv run aurora-api`, sem restaurar — `curl -s localhost:8000/apartamentos/101/reservas` devolve a mesma lista de antes do reinício (a subida não semeia nem apaga), e o próximo `criar_reserva` emite um código ainda não usado
- A API escuta em `http://localhost:8000` (`curl -s -o /dev/null -w '%{http_code}' localhost:8000/apartamentos/101/reservas` → `200`) e a seção 8 do `CLAUDE.md` traz `uv run aurora-api` e `uv run aurora-restaurar`

---

## Technical Specifications

### Data Model

Banco SQLite do condomínio em `estado/condominio.db` (caminho fixo, resolvido a partir da raiz do projeto, sem variável de ambiente; `fundacao/TD-06`), acessado pelo módulo `src/aurora/armazenamento.py` com `sqlite3` da biblioteca padrão (`fundacao/TD-03`). O `estado/sessoes.db` é só reservado nesta fase (o serviço de sessões é da Fase 02). `dados/*.json` é somente leitura: lido pela restauração (e pela criação do schema, para semear o contador), nunca escrito. Áreas e apartamentos continuam vindo de `dados/areas.json` e `dados/apartamentos.json` e não viram tabelas nesta fase.

**Conexão (`http-erros-concorrencia/TD-04`):** uma conexão por operação, `sqlite3.connect(caminho, timeout=5.0, isolation_level=None)` (transações explícitas); `PRAGMA journal_mode=WAL` aplicado na criação do schema (persistente no arquivo); toda escrita roda em `BEGIN IMMEDIATE … COMMIT` (rollback em exceção). `sqlite3.OperationalError` de lock esgotado (`database is locked`) numa escrita vira recusa de domínio, nunca exceção para a rota.

**Schema idempotente (`fundacao/TD-07`):** `CREATE TABLE IF NOT EXISTS` / `CREATE UNIQUE INDEX IF NOT EXISTS` / `INSERT OR IGNORE` do contador, chamado tanto pela subida (`aurora-api`) quanto pela restauração (`aurora-restaurar`). A subida cria o schema mas **não** semeia reservas nem visitantes (G3).

#### reservas

| Field | Type | Constraints |
|-------|------|-------------|
| codigo | TEXT | PK, not null — formato `RSV-{n}` (ex.: `RSV-1377`); gerado pelo sistema via `contador`, nunca pelo modelo |
| apartamento | TEXT | not null — número do apartamento (`"101"`) |
| area | TEXT | not null — `id` da área de `dados/areas.json` (`salao-de-festas`, `churrasqueira`, `quadra`) |
| data | TEXT | not null — AAAA-MM-DD |
| status | TEXT | not null, default `'ativa'`, `CHECK (status IN ('ativa', 'cancelada'))` |

**Relations:** nenhuma FK; `apartamento` e `area` referenciam `dados/apartamentos.json` e `dados/areas.json` por valor.
**Indexes:** PK/`UNIQUE` em `codigo` (rejeita repetir o código de reserva cancelada; `fundacao/TD-04`); `CREATE UNIQUE INDEX IF NOT EXISTS reservas_ativa_area_data ON reservas(area, data) WHERE status = 'ativa'` (exclusividade de G5 no instante da gravação; `fundacao/TD-04`); índice simples em `apartamento` (opcional).
**Gravação (`fundacao/TD-04`):** dentro de `BEGIN IMMEDIATE`, o código é obtido do `contador` e a reserva é inserida com `INSERT INTO reservas (codigo, apartamento, area, data) VALUES (?, ?, ?, ?) ON CONFLICT (area, data) WHERE status = 'ativa' DO NOTHING RETURNING codigo`. Zero linhas retornadas = área ocupada → `ROLLBACK` (contador não avança) e recusa `RESERVA_OCUPADA`; uma linha = `COMMIT` e sucesso com o código. Nenhuma conferência prévia da agenda é usada como garantia.
**Cancelamento (`fundacao/TD-04`):** `UPDATE reservas SET status = 'cancelada' WHERE codigo = ? AND apartamento = ? AND status = 'ativa'` — a linha fica (o `codigo` continua ocupando o `UNIQUE`); `rowcount = 0` = recusa `RESERVA_NAO_ENCONTRADA` (não existe, é de outro apartamento ou já cancelada, sem distinguir os casos).
**Leitura para a rota de verificação:** `SELECT codigo, area, data FROM reservas WHERE apartamento = ? AND status = 'ativa' ORDER BY data, codigo` — só reservas ativas, só os três campos do contrato.
**Agenda (para a Fase 02, G2):** consulta de disponibilidade devolve só livre/ocupada (`SELECT 1 FROM reservas WHERE area = ? AND data = ? AND status = 'ativa'`), nunca código nem apartamento.

#### visitantes

| Field | Type | Constraints |
|-------|------|-------------|
| id | INTEGER | PK, autoincrement do SQLite (`INTEGER PRIMARY KEY`) |
| apartamento | TEXT | not null |
| nome | TEXT | not null |
| data | TEXT | not null — AAAA-MM-DD |

**Relations:** nenhuma FK; `apartamento` referencia `dados/apartamentos.json` por valor.
**Indexes:** índice simples em `apartamento` (opcional). Sem unicidade: o README não restringe autorizações repetidas.
**Gravação:** `INSERT INTO visitantes (apartamento, nome, data) VALUES (?, ?, ?)` em `BEGIN IMMEDIATE` (a confirmação que libera essa gravação é da Fase 03).
**Leitura para a rota de verificação:** `SELECT nome, data FROM visitantes WHERE apartamento = ? ORDER BY data, id`.

#### contador

| Field | Type | Constraints |
|-------|------|-------------|
| id | INTEGER | PK, `CHECK (id = 1)` — linha única |
| proximo | INTEGER | not null — próximo número de código de reserva a emitir |

**Relations:** nenhuma.
**Indexes:** só a PK.
**Semeadura (criação do schema):** `INSERT OR IGNORE INTO contador (id, proximo) VALUES (1, ?)` com `maior número de código em dados/reservas.json + 1` (hoje `4822`, a partir de `RSV-4821`), para que nem a primeira subida sem restauração emita um código dos dados iniciais.
**Emissão (`fundacao/TD-05`):** na mesma transação `BEGIN IMMEDIATE` da gravação da reserva: `UPDATE contador SET proximo = proximo + 1 WHERE id = 1 RETURNING proximo - 1` → código `f"RSV-{n}"`. O contador é persistido no arquivo, então não reinicia com a API (G3).
**Restauração (`fundacao/TD-05`):** `UPDATE contador SET proximo = max(proximo, ?) WHERE id = 1` com `maior número de código em dados/reservas.json + 1`; nunca zera nem diminui.

#### Restauração (`aurora-restaurar`; `fundacao/TD-06`, `fundacao/TD-07`)

Uma única transação `BEGIN IMMEDIATE` sobre `estado/condominio.db`, depois de garantir o schema: `DELETE FROM reservas`; `DELETE FROM visitantes`; `INSERT` de cada item de `dados/reservas.json` com `status = 'ativa'`; `INSERT` de cada item de `dados/visitantes.json`; atualização do `contador` acima; `COMMIT`. Não toca em `estado/sessoes.db` (as conversas sobrevivem à restauração) nem escreve em `dados/`. Cria `estado/` se não existir.

### API Contracts

App FastAPI em `src/aurora/api.py` (`app = FastAPI(...)`), servido por `uv run aurora-api` → `uvicorn.run(app, host="127.0.0.1", port=8000)` (`fundacao/TD-07`, `http-erros-concorrencia/TD-01`). Rotas declaradas com `def` (threadpool, combina com o `sqlite3` síncrono; `fundacao/TD-03`). As rotas de verificação leem `estado/condominio.db` direto pelo módulo `armazenamento`, sem passar pelo modelo. Erros no formato padrão do FastAPI (`http-erros-concorrencia/TD-02`, ver Error Catalog). As rotas de sessão (`/sessoes…`) são da Fase 02 em diante.

#### GET /apartamentos/{apto}/reservas (SI-01.5)

**Request path parameters:**
- apto: string, required — número do apartamento (ex.: `101`), comparado por igualdade de texto

**Response 200:** lista JSON (`response_model=list[Reserva]`, com `Reserva(BaseModel)` de campos `codigo: str`, `area: str`, `data: str`), só reservas com `status = 'ativa'` do apartamento, ordenadas por `data`, `codigo`. Nenhum campo extra (`status`, `apartamento`) sai na resposta.
- codigo: string — ex.: `RSV-1377`
- area: string — `id` da área, ex.: `quadra`
- data: string — AAAA-MM-DD, ex.: `2030-03-09`

Exemplo (dados iniciais): `GET /apartamentos/101/reservas` → `200 [{"codigo": "RSV-1377", "area": "quadra", "data": "2030-03-09"}]`.

**Error responses:**
- Apartamento inexistente em `dados/apartamentos.json` (ou sem reservas ativas): **não é erro** — `200 []` (`http-erros-concorrencia/TD-03`).
- Nenhum erro de domínio: rota só de leitura.

---

#### GET /apartamentos/{apto}/visitantes (SI-01.5)

**Request path parameters:**
- apto: string, required — número do apartamento (ex.: `302`), comparado por igualdade de texto

**Response 200:** lista JSON (`response_model=list[Visitante]`, com `Visitante(BaseModel)` de campos `nome: str`, `data: str`), todos os visitantes autorizados do apartamento, ordenados por `data`, `id`. Nenhum campo extra (`id`, `apartamento`) sai na resposta.
- nome: string — ex.: `Marina Duarte`
- data: string — AAAA-MM-DD, ex.: `2030-03-16`

Exemplo (dados iniciais): `GET /apartamentos/302/visitantes` → `200 [{"nome": "Marina Duarte", "data": "2030-03-16"}]`.

**Error responses:**
- Apartamento inexistente em `dados/apartamentos.json` (ou sem visitantes): **não é erro** — `200 []` (`http-erros-concorrencia/TD-03`).
- Nenhum erro de domínio: rota só de leitura.

### Error Catalog

**Formato das respostas de erro HTTP (`http-erros-concorrencia/TD-02`, estabelecido nesta fase e herdado pelas seguintes):** o padrão do FastAPI, sem handler customizado. `HTTPException(status_code=..., detail="...")` → corpo `{"detail": "..."}`; corpo ou parâmetro inválido → `422` com `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`. Os status exigidos pelo contrato (`404` de sessão inexistente, `409` de confirmação não pendente) usam esse mesmo formato a partir das Fases 02/03.

**Recusas de domínio do armazenamento:** não são exceções HTTP. O módulo `armazenamento` devolve um resultado tratável (ex.: `ResultadoReserva(ok=False, motivo="RESERVA_OCUPADA")`) que, a partir da Fase 02, a tool transforma em resposta amigável com `200`. Nenhuma delas carrega código nem apartamento de outra reserva (G2).

| errorCode | HTTP | Trigger |
|-----------|------|---------|
| RESERVA_OCUPADA | — (recusa de domínio; `200` na conversa a partir da Fase 02) | `INSERT … ON CONFLICT (area, data) WHERE status = 'ativa' DO NOTHING RETURNING codigo` não retorna linha: já existe reserva ativa para a área na data, inclusive quando a outra gravação venceu a disputa simultânea (G5; `fundacao/TD-04`) |
| ARMAZENAMENTO_OCUPADO | — (recusa de domínio; `200` na conversa a partir da Fase 02) | `sqlite3.OperationalError` de lock esgotado (`timeout=5.0`) ao abrir `BEGIN IMMEDIATE` ou gravar: a escrita é desfeita e vira recusa "tente novamente", nunca `500` (`http-erros-concorrencia/TD-04`) |
| RESERVA_NAO_ENCONTRADA | — (recusa de domínio; `200` na conversa a partir da Fase 02) | `UPDATE … SET status = 'cancelada' WHERE codigo = ? AND apartamento = ? AND status = 'ativa'` com `rowcount = 0`: código inexistente, de outro apartamento ou já cancelado, sem revelar qual dos casos (G2; `fundacao/TD-04`) |
| validation error | 422 | Corpo ou parâmetro fora do schema Pydantic (padrão do FastAPI; nas rotas de verificação, `apto` é `str` e não gera `422` na prática) |

---

## Dependency Map

```
SI-01.1 (root)
└── SI-01.2 — depends on SI-01.1 (config com os caminhos e projeto uv antes do schema)
    └── SI-01.3 — depends on SI-01.2 (conexão, transação de escrita, índice parcial e contador antes das operações)
        ├── SI-01.4 — depends on SI-01.3 (critérios sujam o estado com as operações antes de restaurar)
        │   └── SI-01.5 — depends on SI-01.4 (critérios partem do estado restaurado)
        └── SI-01.5 — depends on SI-01.3 (rotas usam listar_reservas_ativas/listar_visitantes)
```

---

## Deliverables

- [ ] SI-01.1 — Inicializar o projeto uv e a configuração
- [ ] SI-01.2 — Infra: criar o schema e a conexão do armazenamento
- [ ] SI-01.3 — Implementar as operações de reservas e visitantes
- [ ] SI-01.4 — Implementar o comando de restauração
- [ ] SI-01.5 — Expor as rotas de verificação e o comando de subida

**Verificação real:**

- [ ] `uv sync --locked` ok, com `google-adk==2.15.1` no `pyproject.toml` (passo 15)
- [ ] `git diff --stat dados/` vazio; `git status --porcelain` não lista `.env` nem `estado/`; `.env.example` só com `GOOGLE_API_KEY=` e `GOOGLE_GENAI_USE_ENTERPRISE=` (passos 1 e 15)
- [ ] Clone limpo: depois de commitar a fase, `git clone` do repositório para o scratchpad, `uv sync --locked`, `uv run aurora-restaurar` e `uv run aurora-api` no clone sobem sem erro (o clone não usa a chave Gemini nesta fase)
- [ ] API sobe com `uv run aurora-api` e responde em `http://localhost:8000`
- [ ] Passo 1 do avaliador: `curl -s localhost:8000/apartamentos/101/reservas` lista a `RSV-1377` e `curl -s localhost:8000/apartamentos/302/visitantes` lista Marina Duarte
- [ ] G3 (dados e contador): reiniciar a API (Ctrl+C + `uv run aurora-api`, sem restaurar) mantém as reservas e os visitantes gravados antes e não repete código de reserva, inclusive de reserva cancelada e dos dados iniciais (`RSV-1377`, `RSV-4821`, `RSV-2950`)
- [ ] G5 (base no armazenamento): dois processos chamando `criar_reserva` para a mesma área e data ao mesmo tempo (`… & …`) terminam sem exceção e deixam exatamente 1 reserva ativa; a disputa completa pelas rotas de confirmação (passo 14) é das fases seguintes
- [ ] `uv run aurora-restaurar` volta reservas e visitantes ao estado de `dados/` sem alterar `dados/` e sem diminuir o contador
- [ ] Seção 8 do `CLAUDE.md` atualizada com `uv run aurora-api` e `uv run aurora-restaurar`
