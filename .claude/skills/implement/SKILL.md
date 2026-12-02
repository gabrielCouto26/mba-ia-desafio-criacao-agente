---
name: implement
description: "Execute a phase or task implementation plan step by step, respecting dependencies, running the relevant tests after each SI, and only advancing when tests pass. Use whenever the user asks to implement, execute, build, or deliver a planned phase or task — including variations like 'implement phase X', 'execute phase-02', 'build the auth phase', 'implement task <slug>', 'run the task plan', 'implement the SIs', or any request to turn a plan document (docs/phases/phase-NN-{slug}/phase-NN-{slug}.md or docs/tasks/task-{slug}/task-{slug}.md) into working code."
disable-model-invocation: true
---

# Implement

Execute a plan (phase or task) SI by SI. Each SI is only considered done when its implementation exists **and** its Acceptance criteria were verified for real (curl / comandos, registrado no `progress.md`). Move to the next SI only after the current one is complete.

This skill is the execution counterpart of `plan-pipeline`. The plan document is the contract — this skill does not make technical decisions, it follows them.

## Inputs

`/implement <NN | slug> [continuous]`

The user either points to a plan document directly (e.g., `docs/phases/phase-02-auth/phase-02-auth.md` or `docs/tasks/task-parallel-db-tests/task-parallel-db-tests.md`) or refers to it by number/slug (e.g., "implement phase 02", "run the auth phase", "implement task parallel-db-tests"). Resolve the path before proceeding:

**Mode detection:**

- **Integer arg** → phase mode. Resolve to `docs/phases/phase-NN-{slug}/phase-NN-{slug}.md` (glob `docs/phases/phase-NN-*/phase-NN-*.md`).
- **String arg** → task mode by default. Resolve to `docs/tasks/task-{slug}/task-{slug}.md`. **Phase-slice shortcut (optional, slug-primary):** if no task plan matches, also glob `docs/phases/phase-*-{slug}/phase-*-{slug}.md` — a single match resolves to phase mode on that slice. This aligns with the `plan-pipeline` slicing model without requiring users to remember the phase number.

**Fallback:** if mode detection is ambiguous or an explicit path is given, glob both directories; if multiple match, ask the user which one.

**Multi-match in phase mode is the expected slicing path, not an edge case.** Per the `plan-pipeline` slicing model, a single phase `NN` may have multiple phase-scope slice docs (e.g., `phase-02-agente` + `phase-02-api`). When `/implement 2` globs `docs/phases/phase-02-*/phase-02-*.md` and returns ≥2 matches, the "ask the user which one" fallback above IS the slicing resolution — not a degenerate case. Prefer calling it out by slice slug in the disambiguation prompt (e.g., `"Phase 2 has multiple slices: agente, api. Which one?"`) so users can re-invoke directly via the slug-primary path (`/implement api`).

- If no file matches, stop and tell the user — they likely need to run `plan-pipeline` first.

The user may also request **continuous mode** at the start of the session with phrases like "execute tudo", "don't pause between SIs", "run all at once", "autopilot". The default mode pauses between SIs for confirmation.

## Context — read before implementing

The plan document can be large (many SIs + extensive Technical Specifications). Do **not** load it in full — seek by section on demand. This keeps the context window small throughout the long execution.

1. **Index the plan document (Preflight only, done once):**
   - `Grep -n "^## " <plan-doc>` → positions of all top-level sections (`## Objective`, `## Step Implementations`, `## Technical Specifications`, `## Dependency Map`, `## Deliverables`). Keep this map.
   - `Read` from line 1 with `limit = (line of "## Step Implementations") − 1` → captures the header, Objective, and any pre-SI notes, regardless of how long they are. This gives the agent enough context to describe the plan to the user.
   - `Grep -n "^### SI-" <plan-doc>` → all SI headings with line numbers in order. Keep this map in working memory for the rest of the session.
   - Read the **Dependency Map** and **Deliverables** sections in full (both are required — Preflight's Plan sanity check guarantees their presence). Upper bound for each section is the next `##` line in the top-level map, or end-of-file if it's the last section (typically Deliverables — read until the end of the file).
   - If the plan has an **Error Catalog** or **Authorization Matrix** subsection inside Technical Specifications, read each in full too (each typically <100 lines). Many SIs cross-reference these, so reading once is cheaper than seeking per SI. Locate them with `Grep -n "^### Error Catalog" <plan-doc>` and `Grep -n "^### Authorization Matrix" <plan-doc>`. For the upper bound of each subsection, run `Grep -n "^##+ " <plan-doc>` and take the first line number greater than the subsection's start. If no such line exists (the subsection is the last heading in the document), read to end-of-file. Same pattern used for per-SI Tech Spec seeks below.
   - **Do not** read Step Implementations in bulk. Each SI is read on demand in step 1 of the per-SI loop.
   - **Do not** read the rest of Technical Specifications (Data Model, API Contracts, Events/Messages) in bulk. Seek per SI as needed.
2. **Testing guide skill** — for each target subproject, use the Skill tool to load `testing-guide-{subproject}` if present. It documents what to test (and what to skip) at each layer (Unit, Integration, E2E), gotchas, and best practices per artifact for that subproject. The Tests section of each SI tells you **which** files to create; the testing guide tells you **what** each test at each layer should cover and the best practices per artifact.

## Progress file — persistence across sessions

A progress file tracks which SIs are completed, their test results, and out-of-scope observations. It is the source of truth for resuming a phase or task across sessions and for generating the final completion report.

- **Location:** sibling of the plan document inside the plan folder — e.g., `docs/phases/phase-02-auth/phase-02-auth.md` → `docs/phases/phase-02-auth/progress.md`, or `docs/tasks/task-parallel-db-tests/task-parallel-db-tests.md` → `docs/tasks/task-parallel-db-tests/progress.md`. The filename has no prefix (the folder already scopes it).
- **Created:** during "Set up the SI task list" (fresh start) or read during Preflight (resume).
- **Updated:** at step 6 of the per-SI loop, after each SI completes.

### Header — dual-read, write-new-format-only-for-new-files

- **Read (regex-tolerant):** match `^# .* — Progress` — accepts both the legacy `# Phase NN — <name> — Progress` and the new `# {name} — Progress`. The header itself carries no semantic information used during the run; `implement` parses `Status:` and `SI-*` entries, not the header.
- **Write (new files only):** `# {name} — Progress`, where `{name}` is `phase-02-auth` or `task-parallel-db-tests`.
- **Never reshape the header of an existing `progress.md`.** Legacy files stay with their legacy header forever.

- **Format:**

```markdown
# {name} — Progress

**Status:** in_progress | completed
**SIs:** X/Y completed

### {SI-id} — <name>
- **Status:** completed | pending
- **Tests:** <result or "no tests">
- **Observations:** {inline `none` if no notes; otherwise newline + flat bullet list, one logical note per bullet — free-form prose per bullet, no required tags}
```

**Observations format — hybrid intelligent (forward-only):**

- Empty case → inline `none` (plain, no italic).
- Non-empty case → newline + ≥1 bullet, one bullet per logical note. Single-note SIs still use 1 bullet (consistency over inline-when-trivial); multi-note SIs use N bullets, one per logical observation. Bullets are flat free-form prose; no enum, no required topic tags. The user MAY voluntarily start a bullet with **bold** (e.g., `- **Tooling:** installed Vitest …`) for skimmability, but it is not enforced.
- **Forward-only migration:** existing progress.md files written under the prior single-line-prose convention are NOT rewritten. The new format applies only to entries `/implement` writes from this rule onward; mixed-format files (legacy entries in prose + new entries bulleted) are tolerated. The `Status:` line is unchanged either way, so the resume parser is unaffected.

Examples:

```markdown
### SI-NN.X — <name>
- **Status:** completed
- **Tests:** 8 passing
- **Observations:** none
```

```markdown
### SI-NN.Y — <name>
- **Status:** completed
- **Tests:** 12 passing
- **Observations:**
  - Plano citava `InMemorySessionService`; usado `DatabaseSessionService` conforme TD decidida (G3).
  - Created `.env` local a partir do `.env.example` (sem imprimir a chave); `.env` continua fora do Git.
```

**SI labels:**

- **Phase mode:** `SI-NN.X` (dot-prefixed with phase number) — matches the phase doc.
- **Task mode:** `SI-N` (no prefix) — tasks have no external cross-reference by number.

Each SI gets one section. Only `Status`, `Tests`, and `Observations` are updated — the structure is created once and entries are filled in as SIs complete.

## Preflight — run before touching code

Check these before starting implementation. Stop and surface any issue to the user rather than guessing:

- **Branch check**: `git status` and `git branch --show-current`. Neste projeto trabalhar direto na `main` é aceito (CLAUDE.md § 9). Pare e pergunte apenas se houver mudanças não commitadas que não pertencem a este plano (ex.: arquivos fora do escopo do SI) ou alterações em `dados/`.
- **Subproject readiness**: the target subproject exists and its dependencies are installed (the readiness check is stack-specific: `node_modules/` for Node, `.venv/` or installed `pyproject.toml` deps for Python, `vendor/` for Go modules vendoring, etc.). If not, ask the user to set it up first.
- **Plan sanity**: the plan document has the expected structure (Step Implementations, Dependency Map, and Deliverables are all required). If the document looks malformed or incomplete, stop and report.
- **Resume check**: look for `progress.md` in the plan folder (sibling of the plan document — `docs/phases/phase-NN-{slug}/` in phase mode, `docs/tasks/task-{slug}/` in task mode). If found, read it to determine which SIs are already completed. Inform the user: "Encontrado progress file com X/Y SIs completos. Retomando a partir de {resume-SI-id}." (phase mode: `SI-NN.Z`, task mode: `SI-Z`). If the progress file is malformed or inconsistent with the plan document, stop and report.
## Execution order

Implement SIs in the order defined by the **Dependency Map** in the plan document. If the Dependency Map contradicts any SI's `Dependencies:` field, the `Dependencies:` field is authoritative — derive the order from those fields using a topological sort and stop to report the inconsistency to the user. An SI can only start once all its dependencies are complete (ACs verified).

Never skip ahead. Never implement two SIs in parallel in the same run. The guarantee "previous SI is complete (ACs verified) before the next starts" is the core value this skill provides; violating it defeats the purpose.

## Set up the SI task list — before entering the per-SI loop

Before implementing the first SI, you **MUST** create a persistent task list that contains **one task per SI** in the plan, in the order they will be executed. Use the `TaskCreate` tool (one call per SI).

- Task subject format:
  - **Phase mode:** `SI-NN.X — <SI name>` (e.g., `SI-02.1 — HTTP Infrastructure Foundations`).
  - **Task mode:** `SI-N — <SI name>` (e.g., `SI-1 — Parallel DB Harness`).
  Match the SI labels used by the plan document (see "SI labels" under the Progress file section).
- Task description: a one-line summary of what the SI delivers.
- Task activeForm: what you will be doing while the SI is in progress (e.g., `Implementing HTTP infrastructure`).
- All tasks start as `pending`.

This list is the visible plan the user can see before any code is written. It mirrors the plan document's SI sequence and serves as the execution contract for the session.

**Fresh start** (no progress file found): after creating the task list, create the progress file with all SIs as `pending`.

**Resume** (progress file found): after creating the task list, immediately mark already-completed SIs' tasks as `completed` (based on the progress file). The per-SI loop will skip completed SIs and start from the first `pending` one. If all SIs are already completed but the progress file's `Status` is still `in_progress`, skip the per-SI loop and proceed directly to final verification.

During the per-SI loop:
- Flip the current SI's task to `in_progress` when you start step 1 (Plan the SI).
- Flip it to `completed` at the beginning of step 6, **before** emitting the per-SI completion report and the "Seguir para {next-SI-id}?" question (phase mode: `SI-NN.X+1`, task mode: `SI-N+1`). The `TaskUpdate` and progress file update are the last tool calls allowed before the mandatory STOP in default mode (in continuous mode, the per-SI completion report is emitted, then the next SI's `TaskUpdate → in_progress` follows).
- Never skip tasks, never batch updates — one SI's status is changed at a time.

Do **not** merge multiple SIs into one task. Do **not** add ad-hoc tasks for individual technical actions — those live in the per-SI working memory (step 1), not in the persistent task list.

## The per-SI loop

For each **pending** SI (completed SIs from a previous session are skipped), execute these steps in order. Do not batch them; each step's output informs the next.

### 1. Plan the SI

**Read only this SI's section, not the whole plan doc.** Use the SI-line-number map captured during Preflight:

- `Read(offset=SI_start_line, limit=next_SI_start_line − SI_start_line)` — reads exactly this SI's Description, Technical actions, Tests, Dependencies, Acceptance criteria. For the last SI, the upper bound is the next `## ` heading after the SI — use the top-level-section map (from the Preflight `Grep -n "^## "`) to find it. This is whichever of `## Technical Specifications`, `## Dependency Map`, or `## Deliverables` comes first after Step Implementations (not every plan has Technical Specifications).

**Seek Tech Spec references only when this SI mentions them.**

- **Entities or endpoints** — if the SI's Technical actions or Tests reference a specific entity or endpoint:
  - `Grep -n "^#### <EntityName>"` or `Grep -n "^#### METHOD /path"` on the plan doc → get the offset. When seeking inside `### API Contracts`, skip any `#### Validation Rules` heading (it is not an endpoint).
  - `Grep -n "^##+ "` on the plan doc → list of every heading at level 2 or deeper; pick the first line number greater than the offset from the previous step as the upper bound. If no such line exists (the subsection is the last heading in the document), read to end-of-file. (The Grep tool uses ripgrep/Rust regex — `{3,4}`-style BRE quantifiers do not work here; `##+ ` means "two or more `#` followed by space", which matches any section boundary.)
  - `Read(offset, limit)` → read only that entity/endpoint subsection.
- **Events** — if the SI's Technical actions or Tests reference events, read the entire `### Events/Messages` section: `Grep -n "^### Events/Messages"` to get the offset, then apply the same upper-bound rule above to find the limit.

Do not read all of Data Model or all of API Contracts — seek only what this SI consumes. Error Catalog and Authorization Matrix were already read during Preflight and live in working memory.

**Seek library references only when this SI mentions a specific library.** The plan folder may contain a `library-refs.md` file (sibling of the plan document) grouping library examples under `## {library-name}` headings. If the SI's Technical actions or Dependencies reference a library that has an entry there:
- `Grep -n "^## {library}" library-refs.md` → get the offset.
- `Grep -n "^## " library-refs.md` → pick the first line number greater than the offset as the upper bound (or end-of-file if it's the last heading).
- `Read(offset, limit)` → read only that library's section.

Never read `library-refs.md` in full. A phase typically has 3–5 library entries; any single SI consumes 1–2 of them. Memoize per session — if an earlier SI already read the `@nestjs/jwt` section, a later SI does not re-read it.

Load relevant best-practices skills matching the artifacts this SI builds (e.g., consulte a doc do ADK via Context7 / código em `.venv/` antes de usar qualquer API do ADK — CLAUDE.md § 6) — load only what this SI needs, not all available skills. Keep a short internal checklist for this SI: one item per technical action; additionally, when the SI has a Tests section, one item per test file plus a "run tests" item. This is working memory to keep the SI on track — not a formal deliverable.

### 2. Implement the technical actions

Work through the technical actions in order. Stay within scope — only touch files required by **this** SI. If you notice unrelated issues (dead code, formatting, refactoring opportunities), note them for the user but do not act on them.

When the SI introduces new dependencies, install them with `uv add` using the exact versions listed in the SI's technical actions (nunca `pip install`/`uv pip install`; o ADK fica fixado com `==`).

Follow the target subproject's conventions. When you need to discover naming/style/structure patterns of the subproject (e.g., "how are services organized", "what's the module structure convention"), delegate the exploration to a subagent via the `Agent` tool with `subagent_type: Explore`. The subagent reads the neighbor files in its own context and returns a concise summary, keeping the full file contents out of your main session. Only read a specific neighbor file directly when you need to modify it or mirror it closely — not when you're just learning conventions. The "mirror closely" case still follows the **Targeted Reads** preference below: read only the sections you are actually mirroring, not the whole file.

Scope note: `Explore` is for **project-specific** conventions (file naming, folder layout, local helpers, repository idioms) that the loaded best-practices skills (e.g., `nestjs-best-practices`, `typeorm`) do **not** cover. If the convention you need is already documented by a loaded skill, use that — don't spawn Explore redundantly.

**Explore response contract** — when invoking `Explore`, specify the response format explicitly in the prompt, requesting the minimum sufficient detail. Default templates:
- Learning a convention → prose description + 1–2 short examples (5–10 lines each), **not the full file**.
- Understanding a neighboring class or API → **signatures only** (class/method names, parameter types, return types) — never the bodies.
- Discovering folder layout → a path tree, no file contents.

Never phrase the prompt as "show me the file" — phrase it as "summarize the pattern / list the signatures / describe the convention". If the summary reveals you actually need the contents of a specific file, do a **targeted Read of just that one file** (using `offset` + `limit` centered on the relevant section, per the Targeted Reads rule below) — or a full-file Read only when you genuinely need to rewrite most of it. Don't pay the cost of having Explore return many full files upfront.

**Subagent inheritance caveat** — like any subagent (see the full rationale in step 4's test-subagent contract), `Explore` does **not** inherit Claude Code's system prompt: CLAUDE.md files and `.claude/rules/*` are invisible to it. For pattern discovery from source files this is usually fine — the code itself is the authoritative source. But if the convention you're asking about is documented **only** in a CLAUDE.md or a rule file (not observable from code), include a pointer to that file in the invocation prompt so `Explore` can Read it.

**Targeted Reads** — when you Read a subproject file directly (either after Explore or in any other context), prefer `offset` + `limit` over whole-file reads. Examples:
- To inspect a class's shape → read the first ~30 lines.
- To read a specific method → use `Grep -n "methodName"` to locate the line, then Read with `offset` centered on it and a small `limit` (e.g., 40 lines).
- To check imports/exports → read only the first ~20 lines.
- To mirror an existing test file → read imports + setup block (top ~20 lines) + one representative `describe` block (next ~40 lines via `Grep -n "^  describe\\|^describe"` + `Read` with offset). The remaining `describe` blocks typically repeat the same pattern; pull more only if you need a specific edge case.

Full-file Reads are warranted only when you are rewriting most of the file or genuinely need to see cross-cutting structure. A Read of a 500-line file that you only wanted 30 lines of is 470 lines of wasted context for every subsequent turn.

### 3. Verify the acceptance criteria (verificação real)

Testes automatizados estão fora de escopo (README). Os SIs deste projeto trazem `**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_`, e a prova de que o SI está pronto vem dos **Acceptance criteria**, que já trazem o `curl` (ou comando equivalente) a executar.

Para cada AC deste SI:

- Suba a API quando o AC precisar dela (comando de subida do `CLAUDE.md` / plano, em background) e espere ela responder em `http://localhost:8000`.
- Rode o `curl`/comando do AC e compare status + corpo com o esperado. Para G3 (reinício), derrube **apenas o processo da API que você subiu** e suba de novo sem restaurar; para G5 (disputa), dispare os dois `curl ... &` em paralelo.
- Se o AC depende de chamada real ao Gemini e `GOOGLE_API_KEY` não está configurada, marque o AC como **não verificado (sem chave)** e avise o usuário. Nunca simule sucesso.
- Ao terminar, encerre os processos da API que você subiu.

Registre no `progress.md`: `Tests:` → `curl: X/Y ACs ok` (ou `X/Y ok, Z não verificados — sem chave`), e nas `Observations` os comandos relevantes e qualquer desvio. Um AC falhando entra no fix loop do passo 5 (máx. 3 tentativas), re-executando os mesmos `curl`.

**Plano legado com tabela de Tests:** se o SI tiver uma tabela `| Artifact | Layer | Test file |`, crie os arquivos listados (cada teste verifica algo específico do SI, sem placeholders) e rode-os pelo passo 4. Sem tabela, pule o passo 4.
### 4. Run the tests for this SI (somente plano legado com tabela de Tests)

Delegate test execution to a subagent via the `Agent` tool with `subagent_type: general-purpose`. The subagent absorbs the raw output in its own context and returns you a **diagnosis-preserving, noise-stripped** report, keeping verbose test output out of your main session.

Instruct the subagent to:
- **First, read `{target-subproject}/CLAUDE.md`** to learn the subproject's command conventions (containerization, env vars, wrappers, etc.). Subagents receive **only** their invocation prompt plus basic environment details (cwd) — they do **not** inherit Claude Code's system prompt, so neither the root `CLAUDE.md` nor the subproject `CLAUDE.md` is visible to them until explicitly read. Without this Read, the subagent will guess a plausible-looking invocation that may run in the wrong environment (e.g., on the host instead of in the container).
- Run **only** the test files listed in the SI's Tests section — never the full suite.
- **Preserve all diagnostic content verbatim** — test names, failure messages, assertion diffs (actual vs expected), stack frames pointing into subproject code, console output emitted by the test, setup/teardown errors, timeouts, unhandled rejections. When in doubt, include it.
- **Strip only noise** — framework-internal stack frames (e.g., test framework or DI container paths, vendored dependency directories), startup/shutdown banners, coverage tables, and passing-test listings (report these as a single count: "N tests passed").
- **Fallback to raw output** when: (a) the raw output is already small (<2k tokens), or (b) the subagent is uncertain whether something is diagnostic or noise. Over-inclusion is always preferred to under-inclusion.
- For fully passing runs: report "all N tests pass" and nothing else.

**Rule:** if after reading the subagent's report you still cannot diagnose the failure, re-invoke the subagent with explicit instructions to return raw stdout/stderr verbatim. Losing diagnostic fidelity is never an acceptable cost-saving measure — the subagent exists to filter boilerplate, not to abstract failures.

### 5. Handle test failures (up to 3 fix attempts)

If the checks (ACs via curl, or legacy tests) pass on the first run, proceed to step 6 (pause).

If a check fails, enter the **fix loop**: read the failure output, diagnose the root cause, apply a focused fix, re-run the same tests. Do this at most **3 times**. Count attempts deliberately — do not lose count and loop indefinitely.

Fix-loop discipline:
- **Diagnose from the report.** Work from the subagent's noise-stripped report delivered by step 4 — that *is* your view of the error. Do not retry blindly. If the same fix is applied twice, that's a sign the diagnosis is wrong. If the report is insufficient to pinpoint the failure, invoke the subagent again with explicit instructions to return raw stdout/stderr verbatim.
- **Fix the root cause.** Do not weaken tests to make them pass. Do not add skips, `.only`, or `xit`. Do not catch and swallow errors just to hide them.
- **Stay in scope.** If the failure reveals a problem in a previous SI's code, stop — that's a signal to escalate, not to quietly edit a completed SI.
- **No shortcuts.** Never disable hooks or bypass safety checks.
- **Re-run via the same subagent pattern** (see step 4). Each re-run returns a fresh noise-stripped report covering the *current* state. Do not re-read previous reports for context — your diagnosis from the previous iteration already lives in your working memory, and the new report only needs to tell you what is currently failing, not replay the full history. If the new report lacks enough information to understand what changed between attempts, instruct the subagent on the next re-run to return raw output verbatim. Diagnostic clarity trumps token savings.

After 3 unsuccessful fix attempts, **stop**. Report to the user:
- Which SI is stuck.
- The current test failure output (concise).
- Your hypothesis about the root cause.
- What you've tried.

Wait for the user's guidance. Do not proceed to the next SI until the user unblocks you.

### 6. Pause for confirmation — STOP before the next SI

This step is a **hard stop**. After completing an SI you **MUST NOT** begin the next SI without the user's explicit approval (given per-SI in default mode, or upfront when the user requested continuous mode).

- **Default mode (pause — this is the default)**: First, make a `TaskUpdate` call marking the current SI's task as `completed`, then update the progress file (mark the SI as `completed`, record test results and any out-of-scope observations noted during this SI) — these are the final tool calls permitted in this step. Then emit the per-SI completion report (see "Per-SI completion report shape" below) and emit exactly this question as the final line of your message, substituting the **next SI's literal id** (phase mode: `SI-NN.X+1`, task mode: `SI-N+1`): **"Seguir para {next-SI-id}?"**. Then **STOP**. Do not call any further tools. Do not start reading files for the next SI. Do not update the next SI's task to `in_progress`. Wait for the user's reply in a new turn before doing anything else.
- **Continuous mode** (only when the user **explicitly** requested it at the start of the session with phrases like "execute tudo", "autopilot", "don't pause between SIs", or "run all at once"): Still perform the `TaskUpdate → completed` and progress file update, and emit the per-SI completion report (see "Per-SI completion report shape" below), but **skip** the "Seguir para {next-SI-id}?" question and the STOP. Then proceed directly to step 1 of the next SI. If you are unsure whether continuous mode was requested, assume default mode and pause.
- **Last SI of the plan**: Still perform the `TaskUpdate → completed` and progress file update (same as the other modes). The per-SI completion report is folded into the plan-level Completion report (see section below), so skip the per-SI report itself. Then branch by mode:
  - **Default mode (pause — this is the default)**: Emit a short status line ("All N SIs complete. Ready to run the final verification: uv sync --locked, dados/ intacto, fluxo do avaliador via curl.") followed, on a new line, by exactly this question: **"Rodar final verification?"**. Then **STOP**. Do not start any final-verification command until the user replies in a new turn.
  - **Continuous mode** (only when the user explicitly requested it at the start of the session): Skip the pause and go straight to final verification.

Violating this stop is the single most common failure mode of this skill. Treat "Seguir para {next-SI-id}?" as a terminator, not a rhetorical question.

#### Per-SI completion report shape

Canonical lines, in order. Omit any line that does not apply.

- **Header:** `SI-{id} done.` (e.g., `SI-02.3 done.` in phase mode, `SI-3 done.` in task mode).
- **`Created:`** comma-separated list of files created in this SI (relative paths). Omit when none.
- **`Updated:`** comma-separated list of files modified in this SI that were NOT created in this SI. Each entry may carry a one-token annotation in parentheses when relevant. Omit when none.
- **`Tests:`** `curl: X/Y ACs ok` | `curl: X/Y ok, Z não verificados (sem chave)` | `<n> passing` (plano legado) | `no checks`. Always emit.

Examples:

```
SI-01.2 done.
  Created: app/db.py, scripts/restaurar.py
  Updated: pyproject.toml, uv.lock
  Tests: curl: 3/3 ACs ok. Seguir para SI-01.3?

SI-02.4 done.
  Created: app/tools/reservas.py
  Updated: app/agente.py
  Tests: curl: 4/5 ok, 1 não verificado (sem chave). Seguir para SI-02.5?
```
## Final verification — after all SIs are done

Once every SI in the plan has been implemented and verified, run the plan-level checks defined in the plan's **Deliverables** checklist (bloco "Verificação real"). Tipicamente:

1. `uv sync --locked` ok e `git diff --stat dados/` vazio.
2. API sobe com o comando documentado e responde em `http://localhost:8000`.
3. Os passos do "Fluxo do avaliador" do README cobertos por este plano, via `curl` — incluindo reinício da API sem restaurar (G3) e a disputa simultânea com dois `curl ... &` (G5) quando estiverem no escopo.
4. Checagem de eventos (`GET /sessoes/{id}/eventos`) quando o plano tocar G2/G4 (nada de outro apartamento, nada de capítulos de outros assuntos do regulamento).

Verify any additional deliverables listed in the plan (scripts de restauração, `.env.example`, README). These results are presented in the **Completion report** (see section below). Itens que exigem chave Gemini e não puderam rodar são reportados como não verificados — nunca como ok.
If any final check fails, apply the same fix-loop discipline as step 5: up to 3 focused fix attempts total (shared across all failing checks, not 3 per check), re-running the affected checks after each attempt. If still failing after 3 attempts, stop and report to the user.

## Completion report

When the phase is fully done, read the progress file and generate the report:
- Results of each deliverable check (from final verification — the only new information at this point).
- Out-of-scope observations aggregated from the progress file (as a list of follow-ups for the user, not as things to act on). Reproduce each entry verbatim — both legacy single-line prose and the new bullet format are valid per the forward-only migration in § "Progress file"; do not normalize across formats.

Mark the progress file's `Status` as `completed`. Git operations (add, commit, push, PR) are out of scope — the user owns version control.

## Rules

- The plan document is the contract. Do not add SIs, drop SIs, or change SI boundaries mid-execution. If the plan is wrong, stop and ask the user to revise it via `plan-pipeline`.
- Before the first SI, create the SI task list (one `TaskCreate` per SI, in order) so the user sees the full plan. Flip each task's status exactly at the boundaries defined in step 1 (`in_progress`) and step 6 (`completed`).
- Respect dependency order — never implement an SI whose dependencies are not yet complete (ACs verified).
- One SI at a time. No parallel implementation within the same phase run.
- During the loop verify only this SI's ACs (step 3). Save the full evaluator flow for final verification.
- When reading subproject files directly, prefer `offset` + `limit` over whole-file reads; full-file reads only when rewriting most of the file. Delegate convention discovery to an `Explore` subagent with an explicit response-format contract (signatures / prose summary / path tree — never full file dumps). See step 2.
- Never weaken tests to make them pass. Never bypass hooks.
- Stay within the scope of the current SI — note unrelated issues, don't act on them.
- After each SI in default mode, **STOP** and wait for user approval before advancing — per-SI transitions via "Seguir para {next-SI-id}?" (phase mode: `SI-NN.X+1`; task mode: `SI-N+1`), and after the final SI via "Rodar final verification?" before starting the plan-level checks. Continuous mode applies only when the user explicitly requested it at the start of the session, in which case both pauses are skipped.
- Stop and ask when the fix loop exhausts its 3 attempts, when a dependency is missing, or when the plan conflicts with reality.
