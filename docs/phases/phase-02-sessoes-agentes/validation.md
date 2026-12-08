---
kind: phase
name: phase-02-sessoes-agentes
status: clean
issue_count: 0
sources_mtime:
  docs/phases/phase-02-sessoes-agentes/context.md: "2026-12-08T01:01:23.936115803-03:00"
  docs/decisions/technical-decisions-sessoes-agentes.md: "2026-12-08T00:59:58.883020250-03:00"
issues:
  - id: AMB-1
    status: resolved
    summary: "TD-01 B não descreve literalmente a topologia (classe dos agentes, modo, App)"
    resolved_by: sessoes-agentes/TD-01
  - id: AMB-2
    status: resolved
    summary: "TD-02 não nomeia a classe do serviço de sessões, a URL nem como liga o WAL"
    resolved_by: sessoes-agentes/TD-02
  - id: AMB-3
    status: resolved
    summary: "TD-03 não fixa os valores de app_name e user_id nem a chamada de lookup"
    resolved_by: sessoes-agentes/TD-03
  - id: AMB-4
    status: resolved
    summary: "TD-04 não diz se POST /sessoes valida o apartamento nem o status se inválido"
    resolved_by: sessoes-agentes/TD-04
  - id: AMB-5
    status: resolved
    summary: "TD-06 não diz como a reserva é identificada no cancelamento"
    resolved_by: sessoes-agentes/TD-06
  - id: AMB-6
    status: resolved
    summary: "TD-07 não define o comportamento da tool de reserva para taxa > 0 na Fase 02"
    resolved_by: sessoes-agentes/TD-07
  - id: AMB-7
    status: resolved
    summary: "TD-08 não descreve como `resposta` é montada a partir dos eventos"
    resolved_by: sessoes-agentes/TD-08
  - id: AMB-8
    status: resolved
    summary: "TD-09 não nomeia os modelos e deixa uma conferência de cota antes de fechar"
    resolved_by: sessoes-agentes/TD-09
  - id: AMB-9
    status: resolved
    summary: "Forma do subpacote de agentes (deferida por fundacao/TD-07) não decidida"
    resolved_by: sessoes-agentes/TD-01
  - id: AMB-10
    status: resolved
    summary: "TD-05 não diz se as tools são def ou async def nem como chamam o armazenamento"
    resolved_by: sessoes-agentes/TD-05
  - id: AMB-11
    status: resolved
    summary: "Serialização dos eventos em GET /eventos (formato JSON de cada evento) não fixada"
    resolved_by: sessoes-agentes/TD-08
  - id: MD-1
    status: resolved
    summary: "Falha do Gemini (429/503) em POST /mensagens: sem decisão de retry nem de status"
    resolved_by: sessoes-agentes/TD-10
  - id: OQ-1
    status: resolved
    summary: "TD-10 pending — falhas do modelo em POST /sessoes/{session_id}/mensagens"
    resolved_by: sessoes-agentes/TD-10
advisories: []
---

# phase-02-sessoes-agentes — Validation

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

- **AMB-1** _(resolved_by sessoes-agentes/TD-01, revisão de 2026-12-08)_ — TD-01 B não descreve literalmente a topologia (classe dos agentes, modo, App).
- **AMB-2** _(resolved_by sessoes-agentes/TD-02, revisão de 2026-12-08)_ — TD-02 não nomeia a classe do serviço de sessões, a URL nem como liga o WAL.
- **AMB-3** _(resolved_by sessoes-agentes/TD-03, revisão de 2026-12-08)_ — TD-03 não fixa os valores de app_name e user_id nem a chamada de lookup.
- **AMB-4** _(resolved_by sessoes-agentes/TD-04, revisão de 2026-12-08)_ — TD-04 não diz se POST /sessoes valida o apartamento nem o status se inválido.
- **AMB-5** _(resolved_by sessoes-agentes/TD-06, revisão de 2026-12-08)_ — TD-06 não diz como a reserva é identificada no cancelamento.
- **AMB-6** _(resolved_by sessoes-agentes/TD-07, revisão de 2026-12-08)_ — TD-07 não define o comportamento da tool de reserva para taxa > 0 na Fase 02.
- **AMB-7** _(resolved_by sessoes-agentes/TD-08, revisão de 2026-12-08)_ — TD-08 não descreve como `resposta` é montada a partir dos eventos.
- **AMB-8** _(resolved_by sessoes-agentes/TD-09, revisão de 2026-12-08)_ — TD-09 não nomeia os modelos e deixa uma conferência de cota antes de fechar.
- **AMB-9** _(resolved_by sessoes-agentes/TD-01, revisão de 2026-12-08)_ — Forma do subpacote de agentes (deferida por fundacao/TD-07) não decidida.
- **AMB-10** _(resolved_by sessoes-agentes/TD-05, revisão de 2026-12-08)_ — TD-05 não diz se as tools são def ou async def nem como chamam o armazenamento. _(Na 1ª rodada saiu como MD-1 e foi reclassificado para AMB-10, porque o driver já estava decidido pela herdada fundacao/TD-03 A. O MD-1 abaixo é outro assunto.)_
- **MD-1** _(resolved_by sessoes-agentes/TD-10, criada por `/research 02` em 2026-12-08)_ — Falha do Gemini (429/503) em POST /mensagens: sem decisão de retry nem de status. A TD-10 ainda está pendente: segue como OQ-1.
- **AMB-11** _(resolved_by sessoes-agentes/TD-08, revisão de 2026-12-08)_ — Serialização dos eventos em GET /eventos (formato JSON de cada evento) não fixada. Escolhido o formato do `api_server` do ADK: `model_dump(mode="json", by_alias=True, exclude_none=True)`.
- **OQ-1** _(resolved_by sessoes-agentes/TD-10, Decision B, 2026-12-08)_ — TD-10 pending — falhas do modelo em POST /sessoes/{session_id}/mensagens. Escolhida a Option B: retry no cliente + plugin `on_model_error_callback` com resposta amigável (`200`); `503` só como rede de segurança.
