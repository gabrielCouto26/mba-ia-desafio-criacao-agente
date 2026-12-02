# Plan Pipeline — Stage 4: Build → Phase C (Append-mode)

This file is loaded by `.claude/skills/plan-build/SKILL.md` after Gate 10 dispatches Append-mode (Rerun semantics case 5: fully-completed artifact, no sentinelas, no `--rebuild` flag). Read SKILL.md for preflight gates, dispatcher rules, hard rules (including the **append-mode-specific Hard rules** under the same heading), output contract, and rerun semantics — they apply to every phase.

Append-mode propagates **deltas** — Revisions blocks and supersede markers added to decisions docs since the last build — into the existing plan artifact without renumbering or destroying executed SIs.

Append-mode reads `progress.md` (to classify each delta against per-SI status) and may write to it (C6 adds rows for newly-appended SIs). The schema is owned by `.claude/skills/implement/SKILL.md` § "Progress file → Format" — `/implement` is the **initial writer** (creates `progress.md` on first SI executed). `/plan-build` Phase C is a documented secondary writer, restricted to appending new-SI rows in C6. Per-SI `Status:` is `completed | pending` (the file-level `Status:` field that takes `in_progress | completed` is NOT a per-SI value). If `/implement` ever changes that schema, the parsing logic in C2 / C6 below must be updated to match.

## When append-mode runs

| Plan file | progress.md | Mode | Comportamento |
|---|---|---|---|
| existe | existe | append (auto) | Phase C — fluxo abaixo |
| existe | ausente | append (auto) | **Aborta**: `"progress.md ausente para {scope}. Plan está construído mas /implement nunca rodou (progress.md is created by /implement on first SI). Rode /implement {scope} primeiro, ou passe --rebuild para reconstruir o plan do zero."` |
| ausente | ausente | full (auto) | Phases A+B (caso 1). `progress.md` será criado por `/implement` na primeira execução do plano gerado — não por `/plan-build`. |
| ausente | existe | (degenerate) | **Aborta**: `"progress.md presente sem plan file correspondente em {scope}. Estado inesperado — verifique manualmente; mova/delete progress.md ou recupere o plan file antes de rodar."` |

## C1. Delta detection via `sources_mtime`

Read the plan file's frontmatter `sources_mtime` block. For each `<path>: <ISO-8601 timestamp>` entry that points to a `docs/decisions/technical-decisions-*.md` file:

1. Run `stat -c '%y' <path>` to get current mtime.
2. If current mtime > recorded mtime → file edited since last build; mark as **dirty source**.

For each dirty source:

3. Bounded `Read` of the file. Locate every `**Revisions:**` block (per `research/SKILL.md` § "Revisions block") and every `<!-- status: superseded-by: {ref} -->` marker.
4. Filter Revisions entries by date: keep only those with `YYYY-MM-DD >= last-build-date` (where last-build-date is parsed from the recorded `sources_mtime` ISO-8601 value's date component). Using `>=` (inclusive) rather than `>` ensures Revisions made on the same calendar day as the last build are NOT silently skipped. The file-level mtime gate at step 1–2 above (`current mtime > recorded mtime`) is the canonical replay guard — if no decisions doc has been touched since the last append, the dirty-source loop is empty and no Revisions are re-processed, so `>=` here is safe.
5. Filter supersede markers: keep only those whose target TD is referenced in the plan file (otherwise the marker is irrelevant to this scope).

Each filtered entry becomes a **delta event** with fields:
- `td_ref` — `{slug}/TD-NN` of the affected TD.
- `kind` — `revision` | `supersede`.
- `payload` — the revision one-liner OR the `superseded-by` ref.

If the resulting delta event list is empty, abort with: `"No deltas detected in dirty sources since last build. Plan is up-to-date. (To force a rebuild anyway, pass --rebuild.)"`.

## C2. Delta classification per event

- `Grep -n '<parameter-or-keyword>' {target_path}` where the parameter is extracted from the Revisions one-liner's prose. Heuristic priority (first non-empty wins): (1) explicit path fragments containing `/` — these can reference **any subproject** in scope (e.g., `dados/regulamento.md`, `app/tools/reservas.py`); (2) backticked code tokens (e.g., `` `DatabaseSessionService` ``, `` `google-adk` ``); (3) numeric thresholds with units (e.g., `64MiB`, `30s`, `12 rounds`); (4) bare lib/identifier names matching the TD's `**Libraries:**` line (e.g., `aiosqlite`, `fastapi`). When the one-liner contains multiple tokens of the same priority, extract the **longest** concrete token. The C3 diff preview is the user-facing safety net for misextraction — they cancel the affected delta if the grep target is wrong.

For each match, look up the SI containing the matched line (find the nearest `^### SI-` header above the match line). Cross-reference the SI's status in `progress.md` (per-SI Status is `completed | pending` per `implement/SKILL.md` § "Format" — there is no per-SI `in_progress` value):

| SI status | Action |
|---|---|
| `completed` | Append a new SI at the end of the plan with prose like `### SI-N.M (amendment of SI-X.Y) — <delta one-liner>`. The amendment SI documents the retroactive change in code that was already shipped. Numbering: continue from the highest existing SI number. |
| `pending` | Edit cirúrgica in-place: replace the matched parameter in the SI's prose with the Revision's new value. The SI's structure is preserved; only the affected token changes. |

The file-level `Status:` field in `progress.md` (which CAN be `in_progress | completed`) is NOT inspected by append-mode — append acts on per-SI Status only. If a user runs `/plan-build` while `/implement` is mid-loop on a `pending` SI (the SI hasn't flipped to `completed` yet), the SI is still classified as `pending` here and append plans an edit cirúrgica. The C3 diff preview is the safety net: the user sees the proposed SI rewrite and cancels if it would collide with in-flight code work.

For events that did NOT match any SI (the parameter isn't cited in any existing SI), classify as **new behavior**: append a new SI describing the work introduced by the Revision (`### SI-N.M — <delta-derived title>`).

For supersede events: mark the affected SI(s) with an annotation `> SUPERSEDED — see SI-N.M (covers the new TD <new-ref>)` and append a new SI implementing the substitute TD's path. The original SI's prose is preserved but flagged.

## C3. Diff preview before apply

Before any Edit, dispatch a single `AskUserQuestion` summarizing all proposed changes:

```
Append-mode detectou {N} deltas. Mudanças propostas:

  1. SI-X.Y (pending) — Edit cirúrgica: trocar `<old>` por `<new>` na linha NN.
  2. SI-Z.W (completed) — Append SI-13 (amendment of SI-Z.W) — <one-liner>.
  3. (novo comportamento) — Append SI-14 — <delta-derived title>.

[Aplicar todos] [Aplicar selecionados] [Cancelar tudo]
```

The `AskUserQuestion` is single-select with 3 options. `[Aplicar selecionados]` triggers a follow-up multi-select where the user can opt-in per change. `[Cancelar tudo]` aborts without writing.

## C4. Apply edits

For each accepted change, Edit the plan file:

- **Edit cirúrgica:** standard `Edit` call with `old_string` / `new_string`. The match is bounded to the SI's line range from C2.
- **Append amendment SI:** `Edit` to insert a new `### SI-N.M ...` block at the end of `## Step Implementations` (locate via `Grep -n '^## ' {target_path}` to find the next `## ` header after the SIs section, then insert before it).
- **Annotate superseded SI:** `Edit` to insert the `> SUPERSEDED — see SI-N.M ...` blockquote right below the affected `### SI-X.Y:` heading.

## C5. Refresh `sources_mtime`

After all Edits applied, refresh `sources_mtime` entries in the plan file's frontmatter for each dirty source processed: `stat -c '%y' <path>` → write ISO-8601 timestamp. This prevents the same deltas from re-firing on the next `/plan-build` invocation.

## C6. Update `progress.md` for newly-appended SIs

Any SI appended in C4 (amendment or new behavior) needs a corresponding row in `progress.md` with `Status: pending`. Use the existing format observed in `docs/tasks/task-X/progress.md`:

```
### SI-N.M — <title>
- **Status:** pending
- **Tests:** —
- **Observations:** Appended by /plan-build append-mode on YYYY-MM-DD; tracks delta from <slug>/TD-NN Revision YYYY-MM-DD.
```

## C7. Output summary

Emit the literal Phase C7 success block from SKILL.md § "Output contract" → "Successful completion (Phase B7 or Phase C7)", populated with:
- Each delta event processed and the action taken (Edit cirúrgica / Append amendment / Append new behavior / Annotate superseded).
- Lines/SI numbers affected.
- The "Next:" line — only mention `/implement <new-SI>` when amendment or new-behavior SIs were created.
