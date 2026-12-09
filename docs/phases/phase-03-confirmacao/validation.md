---
kind: phase
name: phase-03-confirmacao
status: clean
issue_count: 0
sources_mtime:
  docs/phases/phase-03-confirmacao/context.md: "2026-12-09T02:18:05.690999148-03:00"
  docs/decisions/technical-decisions-confirmacao.md: "2026-12-09T02:17:01.591089992-03:00"
issues:
  - id: MD-1
    status: resolved
    summary: "Aprovações simultâneas (G5, passo 14) sem TD atual que as cubra"
    resolved_by: confirmacao/TD-05
  - id: AMB-1
    status: resolved
    summary: "TD-01 sem conteúdo literal: tools, forma do require_confirmation, autorizar_visitante"
    resolved_by: confirmacao/TD-01
  - id: AMB-2
    status: resolved
    summary: "TD-02 sem conteúdo literal: qual id, como reconstruir pendências, acao/detalhes"
    resolved_by: confirmacao/TD-02
  - id: AMB-3
    status: resolved
    summary: "TD-03 sem conteúdo literal: formato da resposta enviada ao Runner"
    resolved_by: confirmacao/TD-03
  - id: AMB-4
    status: resolved
    summary: "Montagem de `resposta` em POST /confirmacoes e recusa amigável da perdedora"
    resolved_by: confirmacao/TD-03
  - id: AMB-5
    status: resolved
    summary: "TD-04 sem conteúdo literal: o que acontece com a pendência na nova mensagem"
    resolved_by: confirmacao/TD-04
  - id: AMB-6
    status: resolved
    summary: "TD-05 sem conteúdo literal: exceção capturada, status/corpo e rotas do 503"
    resolved_by: confirmacao/TD-05
  - id: ICC-1
    status: resolved
    summary: "sessoes-agentes/TD-05 diz tools síncronas em thread pool; ADK roda no event loop"
    resolved_by: sessoes-agentes/TD-05
advisories: []
---

# phase-03-confirmacao — Validation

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

- **MD-1** _(resolved_by confirmacao/TD-05)_ — Aprovações simultâneas (G5, passo 14) sem TD atual que as cubra. O `/research` acrescentou `confirmacao/TD-05` (decidido B), e a capacidade 6 passou a ter cobertura em `## Capability Coverage`.
- **AMB-1** _(resolved_by confirmacao/TD-01)_ — Literais registrados como revisão (Option A mantida): `FunctionTool(reservar_espaco, require_confirmation=_reserva_exige_confirmacao)` com callable `(area, data, tool_context) -> taxa(area) > 0` (False para taxa 0 e área inválida); nova `autorizar_visitante(nome, data, tool_context)` com `require_confirmation=True`; retornos de `reservar_espaco` sem o placeholder.
- **AMB-2** _(resolved_by confirmacao/TD-02)_ — `id` = id do `adk_request_confirmation`; pendente = pedido sem `function_response` com o mesmo id nos eventos da sessão; `acao` = nome da tool (`reservar_espaco`/`autorizar_visitante`); `detalhes` = args filtrados para `{area,data}`/`{nome,data}`.
- **AMB-3** _(resolved_by confirmacao/TD-03)_ — Chamada literal ao Runner: `new_message=Content(role="user", parts=[Part(function_response=FunctionResponse(id, name="adk_request_confirmation", response={"confirmed": bool}))])`, sem `invocation_id`.
- **AMB-4** _(resolved_by confirmacao/TD-03)_ — `resposta` nas duas rotas: último final com texto de `aurora`; senão, último final com texto de qualquer agente da invocação; senão `""`.
- **AMB-5** _(resolved_by confirmacao/TD-04)_ — Pendência continua listada e aprovável até ser respondida; pedidos repetidos geram pendências independentes; instrução de UX nos especialistas para não repetir pedido pendente/negado.
- **AMB-6** _(resolved_by confirmacao/TD-05)_ — `sqlite3.OperationalError` com "locked"/"busy" em volta do `run_async` de `/mensagens` e `/confirmacoes` → `503 {"detail": "Sistema ocupado, tente de novo em instantes"}`; `get_session` fora; sem serialização.
- **ICC-1** _(resolved_by sessoes-agentes/TD-05)_ — Revisão corrige o fato: no ADK 2.15.1 as tools síncronas rodam no event loop (thread pool só com `RunConfig.tool_thread_pool_config`, não usado); aceito porque as transações duram milissegundos.
