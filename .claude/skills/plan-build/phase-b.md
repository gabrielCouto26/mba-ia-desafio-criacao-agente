# Plan Pipeline — Stage 4: Build → Phase B (SIs + Dependency Map + Deliverables)

This file is loaded by `.claude/skills/plan-build/SKILL.md` after Gate 10 dispatches a resume (case 2: both required sentinelas present), OR after Phase A's A5 pause when the user picks "Continue now". Read SKILL.md for preflight gates, dispatcher rules, hard rules, output contract, and rerun semantics — they apply to every phase.

Phase B runs in two scenarios with **different B1 cost profiles**:

- **Same-session continuation** — user picked "Continue now" in A5. `context.md` was fully read at A1 in the same conversation, and each Tech Spec subsection was emitted as an `Edit` `new_string` argument during A4 → both are present in the message log. **B1 is a no-op**; the model proceeds directly to B2 with the inherited working memory.
- **New-session resume** — Gate 10 detected the sentinelas; the model entered Phase B fresh with no Phase A working memory. **B1(a) and B1(b) are both mandatory.**

## B1. Load Phase B inputs (only on new-session resume)

Skip this entire step in same-session continuation. On new-session resume, run both sub-reads:

(a) **`{target_dir}/context.md`** — single full read. Loads `## Decisions Detail` and `## Inherited Decisions Detail` (B4's TD lookups), the scope sections (`## Capability Coverage` + capability bullets in phase mode; `## Scope` prose in task mode — B2's decomposition), the `**Affected subprojects:**` field within `## Scope` (B6's Deliverables command parameterization), and `## Testing Requirements` (per-subproject test command hints for B6).

(b) **`## Technical Specifications` from `{target_path}`** — bounded read of the section Phase A wrote. Locate via `Grep -n '^## Technical Specifications$\|^## Dependency Map$' {target_path}` to get the start and end line numbers (Dep Map heading always sits immediately after Tech Specs, even when its body is still the sentinela). `Read` the line range between them. This loads the materialized Data Model entities, API Contracts endpoints + request/response shapes, Authorization Matrix rows, Error Catalog `errorCode`s, and Events/Messages payloads.

The Tech Specs from (b) are the **canonical concrete surface** for B2 and B4 — A's normalization of raw TDs into final field names, route shapes, error codes, and auth rules. B does not re-derive that translation.

If `## Technical Specifications` does not exist in the artifact (Phase A skipped it because no subsection applied — rare foundations-only case), skip (b).

**On-demand re-read fallback (defensive).** If during B2/B4/B6 the model finds itself unable to recall content that should be in working memory (e.g., a `## Decisions Detail` entry for a cited TD ref is not retrievable; a Tech Spec subsection field needed for an SI Technical action is unclear), the model re-reads on demand from the same source it would have used in B1 (full context.md read; bounded Tech Specs read). This is the recovery path for the rare case where same-session continuation experienced context-window compaction over a long A→B run. Re-reads are not the default — they fire only when needed.

## B2. Decompose scope into Step Implementations (in memory)

Using the scope in context.md (phase mode: `## Capability Coverage` + capability bullets; task mode: `## Scope` prose), the **Tech Specs available to Phase B** (from B1(b) on new-session resume, or from the message log on same-session continuation — see SKILL.md § "Hard rules" → "Phase B Technical actions must align with Phase A Tech Specs") — Data Model entities and API Contracts endpoints that define the concrete implementation surface SIs must collectively cover — and the rules in this file's "Template: SI block" section and the "Overflow policy" section, draft the list of SIs as a plain list of titles and brief descriptions **in memory** (not in a file). One SI = one cohesive unit of work. Apply the size heuristics:

- Maximum 5 technical actions per SI.
- Separate infrastructure (install, configure) from behavior (implement, test).
- Prefer more smaller SIs over fewer larger ones.

Number SIs as follows:

- **Phase mode:** `SI-NN.1, SI-NN.2, ...` where `NN` is the phase number (dot-prefixed).
- **Task mode:** `SI-1, SI-2, ...` (no prefix — tasks have no external cross-reference by number).

SI order is dependency order (roots first, dependents later). A no-op "Foundations" SI may appear first when the scope only carries inherited TDs that need no new file touches.

**Numbering convention:**

| ID shape | Origin | Example |
|----------|--------|---------|
| `SI-NN.X` | Integer SI — default decomposition | `SI-03.5` |
| `SI-NN.X.k` (k ≥ 1) | Auto-split (Decisão #34) | `SI-03.2.1` (Infra), `SI-03.2.2` (behavior) |

Projeto sem frontend: não há SIs de tela (`Xa`/`Xb`), drift audit (`.X.0`) nem bootstrap de componentes (`.0.k`).

## B2.5. Library-refs coverage check (current-scope TDs only)

After the SI list is drafted in memory, for each SI identify which TDs it cites and from each cited **current-scope TD** gather the `**Libraries:**` value from the corresponding `### {slug}/TD-XX` entry in `## Decisions Detail` (already in memory from whichever of A1 or B1 ran). Inherited TDs (looked up in `## Inherited Decisions Detail`) do NOT contribute to the coverage set — their libraries, if any, are referenced as prose in Technical actions without a library-refs.md lookup.

Build the set of all current-scope libraries cited by any SI.

**Phase mode note:** `## Decisions Detail` is always non-empty (a phase always has ≥1 TD via its capabilities). The coverage check runs whenever at least one current-scope TD carries libraries.

**Task mode note:** `## Decisions Detail` may be empty (task-sem-research — task was created without a prior `/research` call, and no MD-N surfaced any pending decision). In that case there are zero current-scope libraries to cover; **skip the coverage check entirely** regardless of `library_refs_required`. The grep against `library-refs.md` is never issued.

**If the set is empty** (guaranteed when `library_refs_required` is `false`, always true in task-sem-research, possible elsewhere when no SI cites a current-scope lib), skip the coverage check entirely and proceed to B3 — do not grep `library-refs.md`.

Otherwise, `Grep -n '^### ' {target_dir}/library-refs.md` to list every cached library heading. If any cited current-scope library has no matching `### {lib-name}` heading in library-refs.md, return:

`"FAILED at step-1-coverage. Written so far: scaffold + Technical Specifications. Error: {SI-id} cites library <Y> which is not in library-refs.md. Next: run /plan-resolve <arg> to backfill the library cache before retrying the build."`

The partial artifact (scaffold + Tech Specs + sentinelas) is left in place — Gate 10 on the next run will resume from B1 once the cache is fixed.

## B3. Detect overflow + apply auto-split (in memory)

For every SI drafted in B2, run **overflow detection** before any Edit. Two caps checked per SI:

- Technical actions ≤5 (hard rule).
- Acceptance criteria ≤10.

```
For each drafted SI (in memory):
  count = {technical_actions, acs}
  if any exceeds cap:
    trigger auto-split logic (layer-specific) — see "Overflow policy" below
```

If an SI cannot be split per the layer-specific heuristics, emit the **FAILED fallback** message documented in "Overflow policy". The scaffold remains; rerun overwrites only after user narrows the scope.

## B4. Append SIs one at a time (no lookback) — replace SIs sentinela

**Invariant — one SI per `Edit`; never bundle.** Even in same-session continuation where the message log carries all SI bodies, dispatch one `Edit` per SI. Per-SI iteration is the only mechanism that forces anchor re-evaluation on each step; bundling N SIs into a single `Edit` hides anchor drift until N-1 SIs are already in the wrong place. "Append SIs one at a time" in this heading is a hard rule, not a stylistic preference. Token-saving via batched Edits is explicitly NOT a justification — the cost of recovering from a misplaced batch (file rewrite via Python, manual section move) dwarfs the savings.

For the **first** SI, `Edit` the SIs sentinela block:

- `old_string`:
  ```
  ## Step Implementations
  
  <!-- SIs will be written in Phase B -->
  
  ---
  ```
- `new_string`:
  ```
  ## Step Implementations
  
  ### {first-SI-id} — {title}
  
  ... (SI body per "Template: SI block")
  
  ---
  ```

  `{first-SI-id}` is the id of the first SI in the in-memory list (normally `SI-NN.1`; `SI-1` in task mode).

For each subsequent SI, the bare `---\n` at the end of the previous SI is **not unique** in the file (the same separator appears between every SI and between every top-level section). The Edit must use a longer `old_string` that anchors on what comes after the previous SI. Two equivalent shapes:

- **Anchor on the next section-boundary marker** — heading or sentinel, depending on scaffold variant (works while no other SI sits between the previous SI and the next section). The scaffold variant is determined statically by Phase A — read it from working memory; do not Grep at runtime to choose between the two forms below.
  - **Standard scaffold** (Tech Specs rendered — i.e., at least one Tech Specs subsection applied):
    - `old_string`: `---\n\n## Technical Specifications`
    - `new_string`: `---\n\n### SI-NN.{next} — {title}\n\n... (SI body)\n\n---\n\n## Technical Specifications`
  - **Tech-Specs-skipped variant** (no Tech Specs subsection applied — `## Technical Specifications` was omitted entirely from the scaffold per `phase-a.md` § A3; `<!-- phase-a-complete -->` sits adjacent to the SIs section as the next-top-level marker):
    - `old_string`: `---\n\n<!-- phase-a-complete -->`
    - `new_string`: `---\n\n### SI-NN.{next} — {title}\n\n... (SI body)\n\n---\n\n<!-- phase-a-complete -->`
- **Anchor on the previous SI's last line + trailing rule** (works any time):
  - `old_string`: `{last line of previous SI's Acceptance criteria}\n\n---`
  - `new_string`: `{last line of previous SI}\n\n---\n\n### SI-NN.{next} — {title}\n\n... (SI body)\n\n---`

Either shape keeps the file valid and preserves SI ordering. Pick whichever produces a unique `old_string` match without re-reading the file.

**DO NOT anchor on `<!-- phase-a-complete -->` (or any sentinel injected by A4.5 / A4.6 — e.g., `<!-- ccr-pending -->` from A4.5, `<!-- {rule-id}-pending -->` from A4.5, `<!-- phase-a-complete -->` from A4.6) IN THE STANDARD SCAFFOLD (Tech Specs rendered).** This is a doc-time scaffold-variant condition determined by A3 / A4 outcome, NOT a runtime grep target — read the variant from working memory carried over from Phase A. In the standard scaffold, those sentinels sit BETWEEN the end of `## Technical Specifications` (after its last subsection's content) and `## Dependency Map` — anchoring on them inserts SIs into the wrong section (outside `## Step Implementations`, between Tech Specs and Dep Map).

**Exception — Tech-Specs-skipped variant** (no Tech Specs subsection applied → `## Technical Specifications` is omitted entirely from the scaffold per `phase-a.md` § A3). In that variant, `<!-- phase-a-complete -->` is the *only* marker between the SIs section's closing `---` and `## Dependency Map`, so it IS the legitimate next-top-level anchor. Use `---\n\n<!-- phase-a-complete -->` as the second-shape anchor in that variant (per the two-form `old_string` / `new_string` split shown above). Note: A4.5 sentinels (`<!-- ccr-pending -->`, `<!-- {rule-id}-pending -->`) are unreachable from B4 by construction — Gate 10 case 3 routes any plan with those sentinels back through fresh Phase A1, so B4 never sees them; their inclusion in the DO-NOT list is for completeness, not for an active failure path. Phase C is unaffected (Phase C input has zero sentinels by Gate 10 case 5; C4 uses Grep-based locator, not literal anchors).

These are the only sentinels that survive into the Phase B resume state; the scaffold's other comment placeholders (`<!-- Tech Specs subsections will be appended below in Phase A -->`, `<!-- Dep Map will be written in Phase B -->`, `<!-- Deliverables will be written in Phase B -->`) are either consumed earlier (by A4(c)) or live in sections below `## Dependency Map` and are out of plausible reach for B4. The valid anchors for subsequent SIs are exactly:

- `---\n\n## Technical Specifications` (when Tech Specs were rendered), OR
- `---\n\n<!-- phase-a-complete -->` (when Tech Specs were skipped — the sentinel sits adjacent to SIs in that variant, see Exception above), OR
- the previous SI's last AC line + trailing `---`.

Nothing else. Even though the post-A4.6 sentinel is unique in the file and feels like a clean anchor in the standard scaffold, its **position there** makes it semantically wrong: the sentinel marks the end of Phase A as a whole; the boundary of `## Step Implementations` in the standard scaffold is `## Technical Specifications`. Confusing the two in the standard scaffold lands every SI from the second SI onward in the wrong section, undetectable until manual inspection. The sentinel is only a correct anchor in the rare Tech-Specs-skipped variant.

For each SI:

1. **Identify the TDs cited by this SI.** The coverage table in context.md says which TDs support which capability; pick the subset that governs this SI.

2. **Look up cited TDs.** For each TD ref cited by this SI, search for its `### {ref}` entry in this order:
   a. `## Decisions Detail` (current-scope TDs — phase-scope + ad-hoc tied to NN in phase mode, or the task's own TDs in task mode).
   b. `## Inherited Decisions Detail` (inherited TDs — prior phases in phase mode, or latest completed phase + correlated docs in task mode).
   Take the first match. Extract `**Recommendation:**` prose and `**Libraries:**` value from the matched entry. Both sections are already in memory from whichever of A1 or B1 ran — no file reads needed. If the ref is found in neither section, return `FAILED at step-3-si-{N}. Written so far: {list of SIs already appended, or "scaffold + Technical Specifications"}. Error: {SI-id} cites TD <ref> which is not present in context.md's `## Decisions Detail` nor `## Inherited Decisions Detail`. Next: regenerate context.md via /plan-context with the missing entries, then retry the build.`

3. **Consult library-refs.md** for any library cited by this SI **from a current-scope TD** (i.e., the ref matched in section `## Decisions Detail` in item 2 above). Bounded grep `^### {lib-name}` → Read the bounded range. Libraries from inherited TDs (ref matched in `## Inherited Decisions Detail`) do NOT require library-refs lookup — their Recommendation prose from that section is sufficient to write correct Technical actions. Coverage for current-scope libs is already guaranteed by B2.5, so a missing `### {lib-name}` here is a bug (B2.5 was bypassed or library-refs.md was mutated mid-run). If it happens, return `FAILED at step-3-si-{N}. Written so far: {list}. Error: library <Y> cited by {SI-id} but missing from library-refs.md. Next: rerun /plan-build <arg> after fixing library-refs.md.`

   **Sibling slice library-refs aggregation (slicing only).** When the current slice declares `depends_on_slices: [<sibling-slug>, ...]` AND the SI cites a library present in a sibling's `library-refs.md` (bounded grep `^### {lib-name}` against each existing sibling path recorded in Gate 7), consult the sibling entry too. Merge rule on collision: **current slice wins** (current slice's `library-refs.md` overrides sibling entry verbatim). Rationale: a sibling's library cache is treated as inherited context — the current slice may have locally refreshed / pinned a different version via `/plan-resolve`. Sibling entries supply libraries the current slice never cached locally (e.g., inherited TD cites a lib that the current slice never redecided).

4. **Draft the SI block** in memory (Description, Technical actions citing TDs inline as `` `auth/TD-03` `` or `(per auth/TD-05)`, `**Tests:**` in the empty form (see "Template: SI block"), Dependencies, Acceptance criteria with the `curl` steps that verify them). **Concrete details must align with the Tech Specs available to Phase B** (from B1(b) on new-session resume, or from the message log on same-session continuation — see SKILL.md § "Hard rules"): entity-touching SIs reference Data Model field names + constraints verbatim; controller/route SIs reference API Contracts request/response shapes verbatim; auth-touching SIs match Authorization Matrix rows; exception handlers cite Error Catalog `errorCode`s exactly. Do not re-derive these from the raw TD prose — Phase A's normalization is the source of truth here.

5. **Apply the Acceptance Criteria validation checklist** (below) before committing — refine each AC to be observable, specific, scoped, non-redundant, behavioral-not-implementation, and distinct from Technical actions and Tests.

6. **Edit the file** to append this SI per the Edit protocol above.

7. **Do not re-read the file between SIs.** Move to the next SI directly. To reference prior SIs (for Dependency Map cross-refs in B5 or in a later SI's `Dependencies:` line), grep their headers only: `Grep -n '^### SI-' {target_path}`.

## B5. Build Dependency Map — replace Dep Map sentinela

`Grep -n '^### SI-' {target_path}` to list SI headers in order. Build the ASCII tree from the `Dependencies:` line of each SI (parse via a targeted `Grep -n '^\*\*Dependencies:\*\*' {target_path}` if needed — one grep across the file; the `**` markdown bold markers must be regex-escaped as `\*\*`, since `*` is otherwise a regex quantifier).

`Edit` the Dep Map sentinela block:

- `old_string`:
  ```
  ## Dependency Map
  
  <!-- Dep Map will be written in Phase B -->
  
  ---
  ```
- `new_string`: per "Template: Dependency Map" below.

## B6. Build Deliverables — replace Deliverables sentinela

Generate the Deliverables flat checklist with two blocks, in order:

1. **SI checklist** — one line per SI (including auto-split dotted sub where present).
2. **Verificação real** — checks de projeto (`uv sync --locked`, `git diff --stat dados/`, API no ar) e os passos de `curl` do "Fluxo do avaliador" do README que esta fase/task cobre (incluindo reinício da API e disputa simultânea quando aplicável).

See "Template: Deliverables" below for the exact shape and the parameterized command lines.

`Edit` the Deliverables sentinela block per the same Edit protocol.

## B7. Emit completion message

Emit the literal `Successful completion (Phase B7)` block from SKILL.md § "Output contract". No prose preamble. No closing summary.

---

## Acceptance Criteria — validation checklist

Before finalizing each SI in B4, verify each AC passes:

1. **Observable?** Verifiable by calling an endpoint with `curl` or querying the SQLite / session events — without reading source.
2. **Specific?** Names HTTP method, path, status code, error code, or observable outcome.
3. **Scoped?** Belongs to exactly this SI.
4. **Non-redundant?** Not covered by another AC in this or a different SI.
5. **Behavioral, not implementation?** Describes what the system does — not how.
6. **Distinct from Technical actions?** Implementation choices stay in Technical actions.
7. **Verificável por curl?** Each AC carries (or clearly implies) the `curl`/command that proves it.

Use the template formulas:

- **HTTP endpoint behavior**: `[METHOD] [/path] with [input] returns [status] with [body or error code]`
- **Persistence behavior**: `[operation] — [expected persistence outcome or constraint violation]`
- **Side-effect behavior**: `[trigger] causes [observable effect] containing [key payload]`
- **Security behavior**: `[probing action] returns [response that reveals nothing]`

Aim for 3-7 ACs per SI; cap at 10 — split the SI otherwise (see "Overflow policy").

---

## Template: SI block

Output path: `{target_path}`. Phase mode → `docs/phases/phase-NN-{slug}/phase-NN-{slug}.md`. Task mode → `docs/tasks/task-{slug}/task-{slug}.md`. Template shape is identical across modes.

Follow the shape below literally — Portuguese prose, English identifiers, per-TD traceability via backtick refs, horizontal rules between SIs.

````markdown
### SI-NN.X — {Verbo} {Substantivo}

**Description:** Uma frase — o que este SI entrega e por que pertence aqui.

**Technical actions:**

1. Criar `{pacote}/{modulo}.py` — `{o que faz}` (per `{slug}/TD-XX`)
2. Registrar `{router/tool}` em `{app/agente}` — import + wiring

**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_

**Dependencies:** none _(ou: SI-NN.1 — razão)_

**Acceptance criteria:**

- `POST /path` com `{payload válido}` retorna `201` com `{campos-chave}` — `curl -s -X POST localhost:8000/path -H 'Content-Type: application/json' -d '{...}'`
- `POST /path` com `{id inexistente}` retorna `404` — `curl -s -o /dev/null -w '%{http_code}' ...`

---
````

**Tests (regra do projeto):** testes automatizados estão fora de escopo (README). Todo SI usa exatamente `**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_` — nunca uma tabela de arquivos de teste. A verificação acontece nos Acceptance criteria, que trazem o comando `curl` (ou checagem equivalente: `uv run ...`, `git diff --stat dados/`, consulta ao SQLite) que o `/implement` executa e registra no `progress.md`. ACs que dependem de chamada real ao Gemini dizem isso explicitamente.

---

## Overflow policy (Decisão #34) — detection + auto-split + FAILED fallback

B3 runs overflow detection for every SI **before** any Edit. Caps checked per SI: Technical actions ≤5 (hard rule), Acceptance criteria ≤10.

### Auto-split heuristics per layer

#### Progressive heuristics (try in order; first match wins)

Auto-split uses **dotted sub-numbering**:

1. **Infrastructure vs behavior** (extends the existing infra-vs-behavior rule):
   - Actions with install/configure/migration/seed keywords → extract into new SI with prefix `Infra:` and dotted sub `.1`.
   - Actions with implement/logic/handler keywords → stay in main SI with dotted sub `.2`.
   - Example: `SI-03.2 (7 actions)` → `SI-03.2.1: Infra: uv add + schema SQLite + script de restauração` (3 actions) + `SI-03.2.2: Repositório + tool + rota` (4 actions).

2. **Artifact type** (if (1) did not resolve or resulted in new SI still overflowing):
   - Split per layer: `SI-NN.Y.1 = schema/armazenamento + repositório`, `SI-NN.Y.2 = tools do agente + modelos Pydantic`, `SI-NN.Y.3 = rotas FastAPI + tratamento de erros`.
   - Dependencies serial: `SI-NN.Y.2` depends on `SI-NN.Y.1`; `SI-NN.Y.3` depends on `SI-NN.Y.2`.

3. **Functional boundary** (if (1) and (2) did not resolve):
   - Split the capability bullet into narrower use-cases (e.g., "user auth" → ["user signup", "user login", "password recovery"]). Each sub-use-case becomes its own SI with dotted sub-numbering.
   - Requires the bullet to be naturally splittable. If bullet is single-concept atomic, (3) fails.

### FAILED fallback — when all layer-specific heuristics fail

```
FAILED at step-1-decompose. Written so far: scaffold + Technical Specifications. Error: SI-{original-id} would require {N} Technical actions (or {P} ACs — first exceeded cap reported), but no natural boundary found for auto-split (concerns are tightly coupled — {reason inferred from heuristic trials}). Next: narrow the scope by editing {project-plan.md capability bullet | task scope prose} to decompose into 2-3 narrower bullets, then rerun /plan-build <arg>. Alternatively, create a TD via /research with Scope: Backend or Repo-wide documenting the coupling that prevents split (documents the exception explicitly — TD becomes auditable).
```

`{reason inferred from heuristic trials}` examples:
- `"no infrastructure-vs-behavior separation, no artifact-type separation, and capability bullet is single-concept atomic"`

### Transparency marker

Auto-split SIs carry header (dotted sub-numbering):

```markdown
### SI-NN.Y.1 — {title} (auto-split from SI-NN.Y by /plan-build)

_Auto-split rationale: original SI would have {N} Technical actions; split per "{heuristic name — e.g., infrastructure vs behavior}"._
```

**ACs overflow** — same pass: ≤10 ACs per SI → distribute ACs matching their SI scope across the split SIs.

Both caps share the same detection pass + auto-split trigger. Phase B emits SI Edits only after all SIs pass detection.

---

## Template: Dependency Map

````markdown
## Dependency Map

SI-NN.1 (root)
└── SI-NN.2 — depends on SI-NN.1 (entity must exist before service)
    └── SI-NN.3 — depends on SI-NN.2 (service must exist before controller)
SI-NN.4 (root, independent)
````

---

## Template: Deliverables

````markdown
## Deliverables

- [ ] SI-NN.1 — {title}
- [ ] SI-NN.2 — {title}
- [ ] ...

**Verificação real:**

- [ ] `uv sync --locked` ok
- [ ] `git diff --stat dados/` vazio
- [ ] API sobe com `{comando de subida}` e responde em `http://localhost:8000`
- [ ] {passo N do "Fluxo do avaliador" do README coberto por esta fase} — `curl ...`
- [ ] {G3 quando aplicável} Reiniciar a API (Ctrl+C + subir de novo, sem restaurar): eventos iguais e novas mensagens funcionam
````

Placeholder resolution at emit time:

- `{comando de subida}` vem do `CLAUDE.md` raiz (§ Comandos) / `pyproject.toml`; se ainda estiver "a definir", use o comando que este plano cria.
- Os passos de `curl` vêm do README (seções "Critérios de aceite" e "Fluxo do avaliador"); inclua só os que esta fase/task já consegue exercitar. Se um passo depender de chave Gemini real, diga isso na linha.
