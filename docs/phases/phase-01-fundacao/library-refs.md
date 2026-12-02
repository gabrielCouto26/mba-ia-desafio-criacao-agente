---
libs:
  "google-adk":
    version: "==2.15.1"
    context7_id: "websites/deepwiki_google_adk-python"
    fetched_at: "2026-12-02T15:04:45-03:00"
  "fastapi":
    version: ">= (limite inferior do uv add; exata no uv.lock)"
    context7_id: "/websites/fastapi_tiangolo"
    fetched_at: "2026-12-02T15:04:45-03:00"
  "uvicorn":
    version: ">= (limite inferior do uv add; exata no uv.lock)"
    context7_id: "/kludex/uvicorn"
    fetched_at: "2026-12-02T15:04:45-03:00"
  "python-dotenv":
    version: ">= (limite inferior do uv add; exata no uv.lock)"
    context7_id: "/theskumar/python-dotenv"
    fetched_at: "2026-12-02T15:04:45-03:00"
sources_mtime:
  docs/decisions/technical-decisions-fundacao.md: "2026-12-02T15:04:17.747716219-03:00"
  docs/decisions/technical-decisions-http-erros-concorrencia.md: "2026-12-02T15:04:17.809601380-03:00"
---

# Library refs — cache de documentação (Context7)

Trechos destilados para o uso da Fase 01. Antes de codificar, confira nomes e assinaturas no código instalado em `.venv/` (`CLAUDE.md` §6).

### google-adk

Origem: `fundacao/TD-01` (versão), `fundacao/TD-02` (variáveis). Fixação: `uv add "google-adk==2.15.1"` (ou `--bounds exact`), conferindo o `==` no `pyproject.toml`.

- **Variáveis de ambiente (AI Studio):** `GOOGLE_API_KEY` é a chave do Google AI Studio. `GOOGLE_GENAI_USE_ENTERPRISE` escolhe o backend: `"1"` = enterprise/Vertex, `"0"`/vazia = padrão (AI Studio). O `adk create` gera `GOOGLE_GENAI_USE_ENTERPRISE=0` + `GOOGLE_API_KEY` (`src/google/adk/cli/cli_create.py`). `GOOGLE_CLOUD_PROJECT`/`GOOGLE_CLOUD_LOCATION` só valem para Vertex e não entram no `.env.example`.
- **Flag legada:** `GOOGLE_GENAI_USE_VERTEXAI` está depreciada no ADK 2.9.1+ (`utils/env_utils.is_enterprise_mode_enabled` dá preferência a `ENTERPRISE`). O `google-genai` lê `ENTERPRISE` primeiro (conferido na pesquisa da TD-02).
- **Dependências transitivas relevantes:** o 2.15.1 já traz `fastapi`, `uvicorn`, `aiosqlite` e `python-dotenv`. `DatabaseSessionService` exige o extra `[db]` (SQLAlchemy); `SqliteSessionService` existe no 2.15.1 (relevante para `estado/sessoes.db` na Fase 02, não nesta).
- **Carregamento do `.env`:** o `adk web` carrega o `.env` sozinho; a nossa API não. O app chama `python-dotenv` (ver abaixo).

### fastapi

Origem: `http-erros-concorrencia/TD-01` (dependência direta), `http-erros-concorrencia/TD-02` (formato de erro), `http-erros-concorrencia/TD-03`.

- **Lista tipada na resposta:** `@app.get("/apartamentos/{apto}/reservas", response_model=list[Reserva])`, em que `Reserva` é um `BaseModel` com `codigo`, `area` e `data` (`str`, AAAA-MM-DD). O `response_model` filtra a saída para só esses campos, então campos internos (status, apartamento) não vazam. Se o retorno não bater com o modelo, o FastAPI responde `500`: os dados devem sair do armazenamento já no formato.
- **Erro padrão (TD-02 = formato do FastAPI):** `raise HTTPException(status_code=404, detail="...")` gera `{"detail": "..."}`. Corpo ou parâmetro inválido gera `422` com `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`. Nenhum handler customizado.
- **Rotas `def` × `async def`:** rotas `def` rodam no threadpool, o que combina com o `sqlite3` síncrono (`fundacao/TD-03`).

### uvicorn

Origem: `http-erros-concorrencia/TD-01`, `fundacao/TD-07` (`aurora-api`).

- **Subida programática:** `uvicorn.run(app, host="127.0.0.1", port=8000)` (ou a string de import `"aurora.api:app"`). Passar a instância só funciona sem `reload` e sem `workers`, o que é o nosso caso.
- **Ctrl+C (passo 13 do avaliador):** `uvicorn.run` captura `KeyboardInterrupt` e faz um shutdown limpo (`Server.serve` → `shutdown`). O entry point `aurora-api` pode só chamar `uvicorn.run` sem tratar o sinal.

### python-dotenv

Origem: `fundacao/TD-02` (carregar o `.env` no app), `http-erros-concorrencia/TD-01` (dependência direta).

- `load_dotenv(dotenv_path=None, override=False, ...) -> bool`. Com `dotenv_path=None`, ele chama `find_dotenv()`, que procura a partir do diretório do **arquivo que chamou** (não do cwd), subindo até a raiz. Com o pacote em `src/aurora/` instalado em modo editável, isso acha o `.env` da raiz do repositório. Para não depender disso, passe o caminho explícito da raiz do projeto, o mesmo usado para `estado/` e `dados/` (`fundacao/TD-06`).
- `override=False` (padrão): variáveis já exportadas no shell vencem as do `.env`. `GOOGLE_GENAI_USE_ENTERPRISE` vazia no `.env` não sobrescreve uma flag exportada; o README pede só a chave.
- Retorna `False` se nada foi carregado (sem `.env`). Não é erro na Fase 01, que não chama o modelo.

### uv (referência de ferramenta, não é dependência)

- `uv init` (uv ≥ 0.12) já cria o projeto empacotado: `[build-system]` com `uv_build`, código em `src/<nome>/` e uma entrada em `[project.scripts]`. Em versões mais antigas, use `uv init --package`.
- `[project.scripts]`: `aurora-api = "aurora.api:main"` e `aurora-restaurar = "aurora.restaurar:main"`, executados com `uv run aurora-api` / `uv run aurora-restaurar`.
- `uv add fastapi uvicorn python-dotenv` grava limite inferior (`>=`); `uv add "google-adk==2.15.1"` grava o `==`.
