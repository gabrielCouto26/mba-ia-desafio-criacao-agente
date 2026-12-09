---
kind: phase
name: phase-04-regulamento
status: clean
issue_count: 0
sources_mtime:
  docs/phases/phase-04-regulamento/context.md: "2026-12-09T18:14:58.230643380-03:00"
  docs/decisions/technical-decisions-regulamento.md: "2026-12-09T18:14:01.042339312-03:00"
issues:
  - id: AMB-1
    status: resolved
    summary: "Contrato da tool de consulta (nome, parâmetro, retorno, id inválido) não fixado"
    resolved_by: regulamento/TD-02
  - id: AMB-2
    status: resolved
    summary: "Literais do especialista regulamento e do roteamento da aurora não fixados"
    resolved_by: regulamento/TD-03
  - id: AMB-3
    status: resolved
    summary: "Regra de recorte dos capítulos no índice (limites, preâmbulo, chave) não fixada"
    resolved_by: regulamento/TD-03
  - id: AMB-4
    status: resolved
    summary: "G4 depende do modelo escolher um único capítulo certo; risco não aceito nem mitigado"
    resolved_by: regulamento/TD-02
advisories: []
---

# phase-04-regulamento — Validation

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

- **AMB-1** _(resolved_by regulamento/TD-02)_ — Contrato da tool de consulta (nome, parâmetro, retorno, id inválido) não fixado. Revisão em TD-02: `consultar_regulamento(capitulo: str)` com romano; retorno `{ok, capitulo, titulo, texto}`; id inválido recusa sem trecho.
- **AMB-2** _(resolved_by regulamento/TD-03)_ — Literais do especialista regulamento e do roteamento da aurora não fixados. Revisão em TD-03: `LlmAgent` `regulamento` `single_turn` em `sub_agents`, mesma constante de modelo, sumário gerado do índice, frase de encaminhamento na `aurora`.
- **AMB-3** _(resolved_by regulamento/TD-03)_ — Regra de recorte dos capítulos no índice (limites, preâmbulo, chave) não fixada. Revisão em TD-03: corte por `## Capítulo <romano>: <título>` até o próximo `## `, preâmbulo descartado, chave romana, leitura na importação de `src/aurora/regulamento.py`.
- **AMB-4** _(resolved_by regulamento/TD-02)_ — G4 depende do modelo escolher um único capítulo certo; risco não aceito nem mitigado. Revisão em TD-02: limite de um capítulo por invocação via `temp:regulamento_capitulo` (alcance do `temp:` com `single_turn` a conferir no `/implement`).
