---
kind: phase
name: phase-01-fundacao
status: clean
issue_count: 0
sources_mtime:
  docs/phases/phase-01-fundacao/context.md: "2026-12-02T15:05:43.501110595-03:00"
  docs/decisions/technical-decisions-fundacao.md: "2026-12-02T15:04:17.747716219-03:00"
  docs/decisions/technical-decisions-http-erros-concorrencia.md: "2026-12-02T15:04:17.809601380-03:00"
issues:
  - id: IC-1
    status: resolved
    summary: "Libraries = — em todos os TDs, mas TD-01 fixa google-adk e http/TD-01 declara a pilha HTTP"
    resolved_by: fundacao/TD-01, http-erros-concorrencia/TD-01
  - id: AMB-1
    status: resolved
    summary: "TD-02 não registra os nomes exatos das variáveis do .env.example"
    resolved_by: fundacao/TD-02
  - id: AMB-2
    status: resolved
    summary: "TD-07 não registra layout de pacotes nem os comandos exatos de subida/restauração"
    resolved_by: fundacao/TD-07
  - id: AMB-3
    status: resolved
    summary: "Caminhos dos dois arquivos SQLite (condomínio e sessões) e como são configurados"
    resolved_by: fundacao/TD-06
  - id: MD-1
    status: resolved
    summary: "Sem TD para a pilha HTTP: versão do FastAPI, servidor ASGI e bind na porta 8000"
    resolved_by: http-erros-concorrencia/TD-01
  - id: MD-2
    status: resolved
    summary: "Primeira fase com HTTP sem TD de formato de resposta de erro (404/409/422)"
    resolved_by: http-erros-concorrencia/TD-02
  - id: MD-3
    status: resolved
    summary: "Sem TD de política de conexão/lock do SQLite (busy_timeout, WAL, thread) vs G5"
    resolved_by: http-erros-concorrencia/TD-04
advisories: []
---

# phase-01-fundacao — Validation

## Findings

### Inconsistencies

_None._

### Ambiguities

_None._

### Missing Decisions

_None._

### Dependency Gaps

_None._

### Inherited Constraint Conflicts

_None._

### Unresolved Open Questions

_None._

## Resolved Issues

- **MD-1** _(resolved_by http-erros-concorrencia/TD-01)_ — Sem TD para a pilha HTTP: versão do FastAPI, servidor ASGI e bind na porta 8000. A declaração das dependências diretas (`fastapi`, servidor ASGI, `python-dotenv`) ficou decidida, e versão exata só para o ADK. O bind em `localhost:8000` passou para o AMB-2 (comandos de subida).
- **MD-2** _(resolved_by http-erros-concorrencia/TD-02)_ — Primeira fase com HTTP sem TD de formato de resposta de erro (404/409/422). Ficou decidido o formato padrão do FastAPI. O caso do apartamento inexistente nas rotas de verificação foi decidido em `http-erros-concorrencia/TD-03`.
- **MD-3** _(resolved_by http-erros-concorrencia/TD-04)_ — Sem TD de política de conexão/lock do SQLite (busy_timeout, WAL, thread) vs G5. Ficou decidido WAL + timeout + `BEGIN IMMEDIATE`, com o esgotamento do lock virando recusa de domínio, nunca `500`.
- **IC-1** _(resolved_by fundacao/TD-01, http-erros-concorrencia/TD-01)_ — Libraries = — em todos os TDs, mas TD-01 fixa google-adk e http/TD-01 declara a pilha HTTP. Revisão nas duas TDs: `Libraries` = `google-adk==2.15.1` e `fastapi, uvicorn, python-dotenv`. O `library-refs.md` da fase foi gerado com as docs do Context7.
- **AMB-1** _(resolved_by fundacao/TD-02)_ — TD-02 não registra os nomes exatos das variáveis do .env.example. Revisão: o `.env.example` tem exatamente `GOOGLE_API_KEY=` e `GOOGLE_GENAI_USE_ENTERPRISE=`, sem variável de caminho de banco.
- **AMB-2** _(resolved_by fundacao/TD-07)_ — TD-07 não registra layout de pacotes nem os comandos exatos de subida/restauração. Revisão: `uv run aurora-api` (`127.0.0.1:8000`) e `uv run aurora-restaurar`; as duas criam o schema de forma idempotente; módulos `src/aurora/{config,armazenamento,api,restaurar}.py`.
- **AMB-3** _(resolved_by fundacao/TD-06)_ — Caminhos dos dois arquivos SQLite (condomínio e sessões) e como são configurados. Revisão: `estado/condominio.db` e `estado/sessoes.db`, com caminho fixo e resolvido a partir da raiz do projeto, e `estado/` no `.gitignore`.
