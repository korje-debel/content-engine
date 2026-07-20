# Section library — design

Status: proposed · Owner: Tesfa · Spans: content-engine + tesfa-hq

## The problem

A company re-authors content it already owns. Most documents are the *same
substance re-aimed*: same profile, same problem statement, same team — a
different recipient, a different style, one or two customised paragraphs.
Today the engine regenerates every section from facts on every document, so a
founder gets *new* prose each time instead of *their* prose, re-aimed. The
alternative they resort to is hunting through old files and stitching.

## The model

Three layers, each with a different rate of change.

| Layer | Unit | Example | Changes |
|---|---|---|---|
| **Facts** | atoms | `market.target_customer` = "boutique lodges in East Africa" | rarely |
| **Sections** | canonical prose blocks | "Company Profile", "The Problem", "Acme case study" | occasionally |
| **Documents** | compositions | proposal = [profile, problem, pricing] + audience + style | every send |

A **section** is the reusable unit. It has:

- a **kind** — `profile`, `problem`, `solution`, `team`, `pricing`,
  `case_study`, `custom`. A section keeps its kind across documents.
- a **core** — the canonical body, owned by the company, authored once.
- **instance overrides** — edits made inside one document that never mutate
  the core, plus a deliberate *promote* when an edit is an improvement.

This is the component/instance model (à la design tools) applied to content.

A **document** is always a combination of sections. A **template** (today's
recipe) is a named starting composition. "From a template" and "from scratch"
are the same code path with a different starting manifest.

## Storage

The engine has no database — all state is YAML/Markdown on disk, one atomic
write per file. The library follows the existing per-workspace `recipes/`
precedent.

```
<workspace>/
  engine.yaml
  brain/<domain>.yaml                     # facts (unchanged)
  brand/theme.yaml                        # per-company style (unchanged)
  recipes/<id>.yaml                       # per-company templates (unchanged)
  library/                                # NEW — canonical sections
    <section_id>.md                       # front-matter + canonical body
    <section_id>.history.yaml             # bounded change log (max 10)
    <section_id>.versions/<ts>.md         # prior bodies, pruned to 10
  artifacts/<category>/<recipe>/<instance>/
    document.yaml                         # NEW — composition manifest
    sections/<section_id>.md              # resolved content (existing)
    output/<recipe_id>-v<n>.<ext>         # versioned (fixes a live bug)
```

**`kind` is deliberately not in the path.** The engine already couples
content location to recipe `category` (`engine.py:125`), so editing that
metadata orphans saved sections. The library must not repeat that: `kind`
lives in front-matter, files stay flat, renames are metadata-only.

### Canonical section

```markdown
---
id: company_profile
kind: profile
title: Company Profile
facts: [company.mission, company.vision]   # what it draws on; enables regen + staleness
status: approved                            # draft | approved
updated: 2026-07-18T10:12:00Z
---
<canonical markdown body — no heading, the renderer adds it>
```

### History (bounded, human — not git)

Ten prior versions per section, each with a one-line summary. Enough to answer
"when did our mission change?" and to roll back; deliberately not a diff graph.

```yaml
# library/company_profile.history.yaml
entries:                       # newest first, max 10
  - at: 2026-07-18T10:12:00Z
    action: updated            # created | updated | promoted | restored | regenerated
    summary: "Tightened the mission statement"
    actor: founder             # label supplied by HQ; the engine has no user model
    snapshot: versions/2026-07-18T10-12-00Z.md
```

### Composition manifest

```yaml
title: "Proposal — Acme Lodge"
audience: "Acme Lodge, operations lead"
context: "Follow-up after the site visit"
sections:
  - id: profile
    from: library:company_profile
    mode: linked                # resolves from the core at render time
    forked_from: 2026-07-18T10:12:00Z   # set when mode=overridden
  - id: pricing
    from: local
    mode: local                 # authored for this document only
```

**Modes**

- `linked` — resolved from the core. Core changes flow in.
- `overridden` — this document forked the core. The core is untouched.
  `forked_from` lets the UI offer *"the core changed since you forked — review?"*
- `local` — exists only in this document. On completion the agent **offers to
  keep it** in the library; accepting promotes it (the library only fills with
  things deliberately kept, so it never becomes a junk drawer).

## API

All endpoints take `workspace` and thread it through. `GET /recipes` today
ignores the workspace and so never sees per-company recipes
(`service.py:35`) — every library endpoint must avoid that trap.

### Library

| Method | Route | Purpose |
|---|---|---|
| GET | `/library?workspace=` | list: id, kind, title, updated, excerpt, usage count |
| GET | `/library/section?workspace=&id=` | full body + facts + history |
| POST | `/library/section` | upsert; snapshots prior body, appends history |
| DELETE | `/library/section` | archive (never hard-delete content a doc references) |
| GET | `/library/history?workspace=&id=` | bounded change log |
| POST | `/library/restore` | roll back to a snapshot; itself a history entry |

### Composition

| Method | Route | Purpose |
|---|---|---|
| GET | `/document?workspace=&recipe=&instance=` | manifest + resolved sections |
| POST | `/document` | create/update the manifest |
| POST | `/document/override` | fork a section for this document only |
| POST | `/document/promote` | push an override into the library (new version) |
| POST | `/document/relink` | drop the override, snap back to the core |

### The endpoint that powers the agent

`GET /compose/plan?workspace=&recipe=`

For each section the template wants, returns: `section_id`, `title`, `why`
(the recipe's existing `instruction`), `library_match` (id or null),
`facts_present`, `facts_missing`. One call gives the agent everything it needs
to say *"a proposal usually wants these five — you already have three; tell me
about pricing and I'll write it and keep it."*

Templates stay recipes, gaining an optional per-section `library:` hint.
`parse_recipe` ignores unknown keys (`recipes.py:48`), so this is
backward-compatible with every existing recipe YAML.

## The composition stream

**Speed is the mechanism; the performance is the product.** Reuse must never
make document creation feel like a mail merge. HQ already owns drafting and
streaming (`server/copilot/drafter.ts`), so the engine stays storage and
typesetting while HQ choreographs the experience.

One SSE contract, two content sources:

```
plan          { sections: [{ id, title, why, source }] }
section_start { id, title, source: "library"|"new"|"adapted", note: "you wrote this in June" }
token         { id, text }        # paced replay for library prose; real tokens for new
section_done  { id, kept? }
seams         { }                 # connective tissue pass (below)
assembled     { documentId, versionId }
```

The canvas renders one path and never needs to know the source. Library prose
replays at a natural writing pace so it *reads* as being written; new prose
streams real tokens.

**Provenance is shown, not hidden.** `section_start` carries a note naming
where the content came from. The user gets the alive feeling *and* watches the
library compound ("reused 4×") — which is the actual product value.

**Seam smoothing.** Assembled parts read as assembled parts; the seams are the
tell. Section bodies stay verbatim (the founder's voice), but the intro
framing, transitions, and close are written fresh for this recipient. This is
the one place we deliberately spend an LLM pass on content already owned.

## Bugs fixed along the way

1. **Document versions are fake.** `render` always writes
   `output/<recipe_id>.<ext>` (`engine.py:169`), while HQ stores one
   `document_versions` row per render — every row pointing at that same path.
   Downloading "v1" after v2 renders serves v2's bytes. Fix: versioned output
   filenames. *Live data-integrity bug; fix in phase 1.*
2. **No section read-back.** `POST /section` writes; nothing reads. HQ can
   never fetch a saved section from the engine. Fix: read/list endpoints.
3. **Workspace paths are unconfined.** `workspace` is a client-supplied
   absolute path and `Workspace.load` searches *upward* for `engine.yaml`
   (`workspace.py:49`), so a crafted path escapes its company. Only `/file`
   checks containment. Fix: normalise and confine against a configured root.
4. **`save_section` hard-codes `status="approved"`** (`service.py:95`),
   though the model supports `drafted | approved | skipped`.
5. **`GET /recipes` ignores the workspace** (`service.py:35`), so per-company
   templates are fetchable by id but invisible in the list.

## Phasing

**Phase 1 — library + integrity.** Section store (flat files, front-matter,
bounded history, restore), `/library` CRUD, section read-back, versioned
render filenames, workspace confinement. HQ: the Brain becomes the section
library — list, edit, add, history. Ships value alone: content you own, kept.

**Phase 2 — composition.** Document manifest, linked/override/promote/relink,
`/compose/plan`, recipe `library:` hints, `/recipes` workspace fix. HQ:
templates show coverage against your library; documents assemble by reference.

**Phase 3 — the agentic flow.** The copilot drives composition end to end:
proposes the section list with reasons, interviews for gaps, writes them back
to the library on accept, streams the whole assembly, smooths the seams, and
adapts for the recipient as an override.

## Known constraints

- **No locking anywhere.** Every write is read-modify-write on a whole file
  (`brain.py:88`–`125`). Concurrent writes to the same section race and lose
  data. The library inherits this; a simple per-file lock is worth adding.
- **No auth, by design.** The engine has no ports and is reachable only on the
  internal compose network; HQ's tRPC layer is the sole caller and owns
  authorisation. Never add ports or Traefik labels.
- **No user model.** `actor` is a label HQ supplies; the engine cannot verify
  it.
- **Style is per-company**, not per-document (`brand/theme.yaml`). Per-document
  styling is a new axis the engine has no concept of today — deferred.

## Phase 3 — locked decisions (2026-07-20)

- Entry: "Compose with copilot" affordance + natural chat requests. Template
  cards keep the quiet canvas; future template packs (legal etc.) slot in
  beside the composer.
- Interview hard-capped at 3 questions; audience is always asked up front;
  unanswered gaps draft with [TBD] markers.
- Flowing start — the performance begins when gaps are filled, no confirm.
- Keep-offers at the end, as chips.
- Seams v1 = personalized opening + closing as local sections (inline
  transitions would fork linked sections; deferred).
- Conversation starts in the general thread; session creation navigates to
  the canvas and continues in the session thread (plan card first).
- Pacing: library replay ~90 chars/sec client-side; narration renders on the
  canvas above the active section; the rail shows compact status.
- Quota: one document generation per performance run; library replay free.
