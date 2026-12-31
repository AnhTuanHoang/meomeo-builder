# User guide — sdlc-builder

**English** | [Tiếng Việt](USER-GUIDE.vi.md) | [日本語](USER-GUIDE.ja.md)

Training material for plugin users. Part A is for everyone (PM, BA, Dev, QA) — understanding the process. Part B is for those who run the commands day to day.

> The **source of truth** for phase order and exit criteria is `methodologies/<methodology>.yaml`, with `project-types/<project type>.yaml` applied on top. This document restates them for readability; inside a project, view the process **that applies to your project** with `/sdlc-builder:status flow`.
> When you change the YAML → update this document.

---

# Part A — Process

## A1. What the plugin does

`sdlc-builder` takes a project through the SDLC phases (requirements → design → test design → code → test → release). Each phase has a **command** for Claude to do the work, **output documents** based on templates, and a **gate** (conditions) to pass before the next phase.

Methodologies: **Waterfall** (A3), **Hybrid waterfall** (A4), **V-Model** (A4b), **Agile** (A4c). Waterfall and Hybrid are the most complete; V-Model and Agile do not declare their own exit criteria yet (see the note in each section).

## A2. The rhythm of every phase — the most important thing

Every phase follows **the same rhythm**:

```
① Run the phase's command      →  Claude creates / updates documents, code, tests
   ↳ automatic: health check (code: build/lint/unit test · documents: structure, IDs, Q&A) — on failure Claude fixes it itself, up to 3 times
② Answer questions (if any)    →  docs/questions/
③ Review (gate) RUNS BY ITSELF at the end of the command → the reviewer scores each exit criterion + looks for defects
   (questions still open → it stops and waits; once answered, you run /sdlc-builder:review <phase>)
④ Review fails → Claude fixes and re-reviews, up to 3 rounds; only if it still fails does it ask you
⑤ The approver confirms        →  phase DONE, documents locked (baseline, .sdlc/locks.json), on to the next phase

At the end of each command, Claude prints a **result report**: counts of ✅ pass / ❌ fail / ⏭ skipped per step and per kind of check (health check, exit criteria, test cases, review), an explanation of each failure (cause, what was fixed automatically, who needs to do what) and the reason for each skip.

Implement phase: each TASK goes through  code → unit test (self-fix ≤3) → code review (self-fix ≤3) → done.
```

```mermaid
stateDiagram-v2
  [*] --> not_started
  not_started --> in_progress: run command
  in_progress --> in_review: outputs exist
  in_review --> in_progress: review fails → fix
  in_review --> approved: review passes + approver confirms
  approved --> in_progress: change request approved
  approved --> [*]
```

**A phase is DONE only when:** outputs are complete · every exit criterion is met (or waived with a reason) · no critical / major defects remain · none of the phase's questions are `open` · someone has approved it (default `gates.approval: human`).

## A3. Waterfall

```mermaid
flowchart TD
  init([init]) --> plan[plan<br/>Requirements + plan]
  plan --> db[design basic<br/>Basic design + screens]
  db --> dd[design detail<br/>Detailed design]
  dd --> qa[qa<br/>Test plan + test cases for all levels]
  qa --> impl[implement<br/>Code + unit test]
  impl --> ut[test unit] --> it[test integration] --> st[test system] --> at[test acceptance]
  at --> rel[release]
  classDef r fill:#eef,stroke:#669
  class plan,db,dd,qa,impl,ut,it,st,at,rel r
```
*Each box: the command runs its own review at the end → approval. To rerun a review manually: `/sdlc-builder:review <phase>`.*

| # | Phase | Command | Done by (agent) | Main outputs | Approved by |
|---|---|---|---|---|---|
| 0 | Initialization | `/sdlc-builder:init` | — | Directory skeleton, `.sdlc/`, `CLAUDE.md`, `.claude/settings.json` | — |
| 1 | Requirements | `/sdlc-builder:plan` | requirements-analyst | `docs/01-requirements/srs.md`, `project-plan.md`, `docs/questions/` | BA / customer |
| 2 | Basic design | `/sdlc-builder:design basic` | designer (+ the UI part in the main session) | `docs/02-basic-design/`: basic-design, db-design, api-spec, message-list, permission-matrix, screens/ | Architect / customer |
| 3 | Detailed design | `/sdlc-builder:design detail` | designer | `docs/03-detail-design/<module>.md` | Dev lead |
| 4 | Test design | `/sdlc-builder:qa` | qa-engineer | `test-design/test-plan/`, `test-cases/` (UT, IT, ST, UAT) | QA lead |
| 5 | Coding | `/sdlc-builder:implement` | implementer (1 agent per task) | Code + unit tests, TASKs in state | Dev lead (code review) |
| 6 | Unit test | `/sdlc-builder:test unit` | tester | Results in the test spec, report, BUGs | QA lead |
| 7 | Integration test | `/sdlc-builder:test integration` | tester | as above | QA lead |
| 8 | System test | `/sdlc-builder:test system` | tester | as above | QA lead |
| 9 | UAT | `/sdlc-builder:test acceptance` | tester + customer | as above | Customer |
| 10 | Release | `/sdlc-builder:release` | release-manager | `docs/05-release/<version>/`: release note, checklist, rollback | PM / operations |

## A4. Hybrid waterfall

The beginning and end work like waterfall (once for the whole project); the middle is **rolled out per increment** (one screen / a small group of functions). Increments **overlap**: as soon as a screen's BD is done, its DD + code start, without waiting for the BD of other screens — INC-01 is being coded while INC-02 is in DD and INC-03 is in BD.

```mermaid
flowchart TD
  init([init]) --> plan[plan]
  plan --> db[design basic<br/>Foundation BD]
  db --> qs[qa system<br/>ST + UAT test cases]
  db --> ip[plan increments<br/>Split into INC-01, INC-02...]
  subgraph LOOP [Each increment — INCs run in parallel]
    ds[design screen<br/>Screen BD] --> dd[design detail] --> qu[qa unit<br/>UT + IT] --> impl[implement] --> tu[test unit<br/>UT + IT] --> ir[review increment<br/>demo + approval]
  end
  ip --> ds
  ir -- all INCs approved --> st[test system]
  qs --> st
  st --> at[test acceptance] --> rel[release]
```

| Stage | Phase | Command | Notes |
|---|---|---|---|
| Beginning (once) | Requirements | `/sdlc-builder:plan` | |
| | Foundation basic design | `/sdlc-builder:design basic` | Architecture, common conventions, function + screen lists, base DB — must be stable so increments can proceed independently. No per-screen specifications yet |
| | ST + UAT test cases | `/sdlc-builder:qa system` | Written gradually as each increment's screen BD is approved |
| | Split into increments | `/sdlc-builder:plan increments` | To roll out screen by screen → one screen per INC; foundations and high-risk parts first |
| Middle (each INC, overlapping) | Screen BD | `/sdlc-builder:design screen INC-xx` | SCR and API specifications; new messages / permissions / tables are only **added** to the shared registers |
| | Detailed design | `/sdlc-builder:design detail INC-xx` | Only requires the BD of **that same increment** to be approved |
| | UT + IT test cases | `/sdlc-builder:qa unit INC-xx` | Includes regression for other increments already coded |
| | Coding | `/sdlc-builder:implement` | |
| | Run UT + IT | `/sdlc-builder:test unit INC-xx` | |
| | Increment review | `/sdlc-builder:review increment INC-xx` | Demo to the customer; approve that increment |
| End (once) | System test | `/sdlc-builder:test system` | Opens only when **all** increments are approved |
| | UAT | `/sdlc-builder:test acceptance` | |
| | Release | `/sdlc-builder:release` | |

**Overlap on the timeline** — example with 3 increments, one screen each:

```
               week 1   week 2   week 3   week 4   week 5   week 6
Foundation BD  ████
INC-01 SCR-001          BD ─ DD ─ UT case ─ code ─ test ─ review
INC-02 SCR-002               BD ─ DD ─── UT case ─ code ─ test ─ review
INC-03 SCR-003                     BD ── DD ─ UT case ─ code ─ test ─ review
qa system                    ───── written as each BD is approved ─────
```

- Gates are evaluated **per increment**: the DD of INC-02 only needs the BD of INC-02 to be approved; INC-01 being coded does not block INC-03 from doing its BD. If an increment has dependencies (the *Phụ thuộc* (dependencies) column in the increment-plan) → it waits for the same phase of the increment it depends on.
- **Document locking**: the foundation BD (`basic-design.md`) is locked as soon as it is approved. Approving a phase of an increment → locks only that increment's files (SCR, DD, test spec).
- **Shared registers** (`message-list.md`, `permission-matrix.md`, `db-design.md`, `api-spec.md`) stay open while increments are running: you may only **add** new entries; editing / deleting entries another increment already uses → CR. Once every increment's screen BD is approved → the whole `docs/02-basic-design/` is locked.
- Adding a new function / screen midway = changing the foundation BD → CR, then assign it to an increment (update the increment-plan).
- Without `INC-xx` → the command uses the most recently worked-on increment; with `SCR-xxx` / `REQ-xxx` → it finds the increment containing that ID.

## A4b. V-Model

Like waterfall, but each design level is **paired** with a test level: once a design level is approved, its test cases are written **right away**, in parallel with the next design level down — without waiting for all design to finish before `qa`. The right-hand branch runs tests from the bottom up. Traceability is **mandatory** (`traceability: required`).

```mermaid
flowchart LR
  plan[plan<br/>Requirements] --> db[design basic] --> dd[design detail<br/>+ module design] --> impl[implement]
  impl --> tu[test unit] --> ti[test integration] --> ts[test system] --> ta[test acceptance] --> rel[release]
  plan -.-> qa_a[qa acceptance] -.-> ta
  db -.-> qa_s[qa system] -.-> ts
  dd -.-> qa_i[qa integration] -.-> ti
  dd -.-> qa_u[qa unit] --> impl
  qa_u -.-> tu
```
*Dashed lines: design ↔ test pairs. `implement` needs both `design detail` **and** `qa unit` approved.*

| Left branch (design) | Command | Paired test design | Command | Test run | Test case output |
|---|---|---|---|---|---|
| Requirements | `/sdlc-builder:plan` | Acceptance | `/sdlc-builder:qa acceptance` | `test acceptance` | `test-design/01-acceptance-test/` |
| Basic design | `/sdlc-builder:design basic` | System | `/sdlc-builder:qa system` | `test system` | `test-design/02-system-test/` |
| Detailed + module design | `/sdlc-builder:design detail` | Integration | `/sdlc-builder:qa integration` | `test integration` | `test-design/03-integration-test/` |
| (module, inside the DD) | | Unit | `/sdlc-builder:qa unit` | `test unit` | `test-design/04-unit-test/` |

- Detailed design writes to `docs/03-detail-design/` + `docs/04-module-design/` (module / unit level). Release: `docs/05-release/<version>/`.
- Overall test plan: `/sdlc-builder:qa plan` → `test-design/00-test-plan/`. Test reports live in the same directory as their test level.
- `qa acceptance` can run as soon as `plan` is approved, in parallel with `design basic`; likewise `qa system` in parallel with `design detail`.
- The traceability matrix must have complete pairs: REQ ↔ acceptance, BD ↔ system, DD ↔ integration, module ↔ unit — the reviewer blocks the gate if any are missing.
- **Note**: `v-model.yaml` has no `exit_criteria` yet → the gate only considers outputs, critical / major defects, `open` questions and the approver. To add criteria: add `exit_criteria` to `methodologies/v-model.yaml`, or `exit_criteria.<phase>` (`add` / `replace`) in `project-types/<type>.yaml` (see `skills/sdlc-core/gates.md`).

## A4c. Agile

Iterates by **sprint**. Each sprint goes through all phases in a lightweight form, scoped to the stories selected for the sprint. At the end of a sprint (`release` approved) → `iteration + 1`, all phases return to `not-started`; the previous sprint's documents stay as the baseline.

```mermaid
flowchart LR
  init([init]) --> plan
  subgraph SPRINT [Each sprint — iteration N]
    plan[plan<br/>backlog + sprint plan] --> design[design<br/>lightweight design]
    plan --> qa[qa acceptance<br/>tests from AC]
    design --> impl[implement]
    qa --> impl
    impl --> test[test] --> rel[release<br/>review + retro]
  end
  rel -- iteration + 1 --> plan
```

| Phase | Command | Outputs | Notes |
|---|---|---|---|
| Backlog + sprint plan | `/sdlc-builder:plan` | `docs/backlog/` (epics, user stories + Given/When/Then acceptance criteria), `docs/sprints/sprint-<N>/plan.md` | First sprint: create the backlog; later sprints: add stories, select stories for the sprint |
| Design | `/sdlc-builder:design` | `docs/design/` (UI: `docs/design/screens/`) | Only what the stories need — APIs, data model, diagrams when they really help understanding. No basic / detail split |
| Test design | `/sdlc-builder:qa acceptance` | `test-design/acceptance/`, `test-design/regression/` | Runs **in parallel** with design as soon as plan is approved |
| Coding | `/sdlc-builder:implement` | Code + unit tests | TASKs are split from design + stories |
| Test | `/sdlc-builder:test` | Results, BUGs | A single `test` phase, not split by level |
| Release + sprint review | `/sdlc-builder:release` | `docs/sprints/sprint-<N>/`: release note, checklist, rollback, `retro.md` | Once approved → sprint N+1 |

- Traceability is recommended (not mandatory): the BD/DD columns are merged into `Design`; drop IT/ST if unused.
- Unclear stories → still asked through `docs/questions/`; `open` questions block the sprint's gate.
- **Note**: `agile.yaml` has no `exit_criteria` yet (like V-Model) — there is no dedicated Definition of Done. To use your team's DoD: add `exit_criteria` to `methodologies/agile.yaml`.

## A4d. By project type

The project type **does not change the phase order**, only the content of phases and the gate criteria. Overrides live in `project-types/<type>.yaml` and apply to every methodology. Greenfield has no overrides.

| Type | Skipped / skippable phases | What differs |
|---|---|---|
| `greenfield` | — | Everything from scratch |
| `feature` | — | `plan`: impact-analysis (`docs/features/<name>/`). Design is updated directly in the system's shared documents, recording before / after, consistent with the existing architecture. Test: regression for old functions in the affected area |
| `maintenance` | Skipped: `plan increments`, `review increment` (hybrid). Skippable (asks you): the design phases, `test integration` | `plan` = receive + reproduce the bug (`docs/issues/BUG-xxx.md`). `qa`: the reproduction test must fail before the fix. `implement`: records the root cause |
| `migration` | — | `plan`: inventory of the old system. Design: old → new mapping, migration strategy. Test: old / new comparison, data reconciliation, data migration rehearsal. Release: cutover-plan |

A running system whose old documents are out of date or missing → `/sdlc-builder:adopt` after `init`: choose a depth for each module (`full` / `basic` / `map`, going deep only on parts about to change); where documents and code contradict each other you are asked rather than Claude choosing; gaps / mismatches are collected in `gap-plan.md` for you to prioritize. Items derived from code carry `[as-is]` and don't require a TASK / test until they are changed. Step-by-step guide: [ADOPT-GUIDE.md](ADOPT-GUIDE.md).

If the project already has customer-approved documents → they can be registered as baseline during `init`; changes must then go through a CR.

## A5. Cross-cutting work (not tied to any phase)

| Work | Where | Rules |
|---|---|---|
| **Questions for the customer** | `docs/questions/` (Q-xxx) | Documents only contain `(chờ Q-xxx)` (awaiting Q-xxx). `open` questions **block the gate** of the phase. They can be answered any time → Claude updates the related documents |
| **Changes to approved documents** | `docs/change-requests/CR-xxx.md` | Never edit the baseline directly. Create a CR → impact analysis → approval → update → re-review. A CR can only be closed once every related part has been changed or you confirm it needs no change |
| **Decisions, lessons** | `.sdlc/memory/decisions.md` (DEC), `patterns.md` (PAT) | DEC is only for decisions that change how the plugin / process runs, or extremely large ones; other decisions live in the SRS, the design (general rules → the basic design's common conventions) or ADRs. Claude proposes entries; they are written only if you agree. To look something up: `/sdlc-builder:memory search <keyword>` |
| **Traceability** | `test-design/traceability-matrix.md` | REQ ↔ BD/DD/SCR ↔ test case ↔ TASK ↔ result; updated by Claude automatically |
| **Meeting minutes** | `docs/meeting-notes/` | Decisions → DEC, questions → Q |

## A5b. Test quality and formal verification

Built up in layers, enabled gradually as needed. Configured in `.sdlc/config.yaml`; libraries / commands per stack are in the pack's **Kỹ thuật test** (test techniques) section (python, django, fastapi, odoo, spring-boot, vue3-ts).

**1. Prioritizing integration / E2E** — `test.strategy`

| Value | Meaning |
|---|---|
| `pyramid` (default) | Many unit tests, few integration / E2E tests |
| `trophy` | Mainly integration tests against a real DB / real services (Testcontainers, docker compose); unit tests only for pure logic (calculation, validation). Every IT scenario must have a script |

With `trophy`, controllers / repositories don't need unit tests that mock each layer: put a `covers: <file | directory/ | glob>` comment at the top of the IT file, and the implement-time hook counts those files as tested (ITs don't run inside the hook — they run in `/sdlc-builder:test`).

```python
# tests/integration/test_booking_flow.py
# covers: src/app/booking/, src/repo/booking_repo.py
```

**2. Test techniques** — the **Kỹ thuật** (technique) column in the UT (group A) and IT test specs

| Technique | Use when | Enabled by |
|---|---|---|
| `example` | Default — specific input, specific result | always |
| `property` | Invariant-style rules: total ≥ 0, serialize ↔ parse, running twice = running once, old vs new (migration) | `test.techniques` (on by default) |
| `snapshot` | Structured, stable output: JSON responses, component renders, exported files | `test.techniques` (on by default) |
| `model` | Replays the DD's TLA+ error path (counterexample) against the real code | automatic when the DD has a model |
| `fuzz` | Untrusted input: parsers, file imports, public APIs | `test.fuzz.enabled: true` |

The reviewer catches: tests that don't fail when the behavior breaks (loose asserts, only asserting that a mock was called), snapshot updates when the design hasn't changed, and property tests loosened to make them pass.

**3. Measuring test suite quality** — **off** by default, you enable it yourself

| Feature | Enable | Runs in | Result |
|---|---|---|---|
| Mutation testing | `test.mutation.enabled: true` | `/sdlc-builder:test unit` / `integration`, after all tests pass; changed code only (`scope: changed`) | Mutation score + list of surviving mutants in `test-design/test-reports/mutation-*.md`. A surviving mutant is **not a BUG** → `/sdlc-builder:qa <level> mutants` to add cases. `threshold > 0` → a score below the threshold blocks the gate (keep `0` at first, report only) |
| Fuzzing | `test.fuzz.enabled: true` | `/sdlc-builder:test`, cases whose technique is `fuzz`, at most `fuzz.time_budget` per target | Crash → NG + BUG; the crashing input is saved to the corpus as a regression |

**4. Invariants + TLA+ for complex logic** (detailed design) — `formal.tla.enabled` (on by default, applies only when a DD is complex)

When the processing has state machines, many overlapping conditions, retries / timeouts, concurrent operations, or multi-step approval workflows:

0. **Choose which DDs need a model** — before writing the DDs, the designer proposes model / no model for each module + the reason. `formal.tla.confirm: true` (default) → **you approve the list** (remove / add modules); your decision is final and the reviewer does not question it again. `false` → the designer decides, and the reviewer still checks (a complex module left out → major). Modules without a model → the DD says "Không áp dụng — <reason>" (not applicable), and TLC is not needed.
1. The designer writes the **INV-xxx invariant table first** (plain sentences, from requirements / business rules) — section 8 of the DD.
2. Then writes the model `models/<module>.tla` + `.cfg` (small checking scope: 2–3 elements per set) + `.reach.cfg` (states that must be reachable) + optionally `.view.ts` (diagram in plain sentences).
3. The `model-check` step runs TLC (`scripts/tla_check.py`). On a violation → the **shortest error path**, step by step → the designer fixes the design (invariants must not be weakened) and records it as `CE-n` in the Counterexample table.
4. design-detail gate: the model passes and the results match the current model files.
5. qa-engineer: each `CE-n` → a `model` test replaying the error path against the code; each INV → a stateful property test. `/sdlc-builder:trace check` reports INVs / CEs without tests.

Runner (`formal.tla.runner: auto`): pstack's **statechart** if installed (needs Node ≥ 22.18 + `mise`; installs TLC + Java by itself the first time) — includes a Mermaid state diagram; otherwise **tlc** (`tla2tools.jar` + java, set `formal.tla.tla2tools`). Full example: [`examples/tla/booking/`](examples/tla/booking/README.md).

## A5c. Deterministic checks — machine first, agent second

Whatever a script / tool can decide, **the machine decides** (rerunning gives the same result, no tokens spent); agents (reviewer, prompts) are left with only what needs judgment.

| Work | Tool | When it runs |
|---|---|---|
| Gate conditions (outputs, questions, traceability, TLA+, test scripts, tests passing, mutation) | `scripts/gate_check.py [phase]` | `/sdlc-builder:review` before the reviewer; `status` |
| Traceability (gaps, orphans, dangling IDs, INVs / CEs without tests, matrix) | `scripts/trace_check.py check \| chain <ID> \| rebuild` | `trace`, gate |
| Static rules per stack (existing ruff / eslint rules + the pack's regexes) | `scripts/rules.py [file]` — the pack's **Rule tĩnh** (static rules) section | hook when the implementer finishes (`health_check.code` includes `rules`), `review code` |
| Import boundaries (which layer may import which) | import-linter / dependency-cruiser / ArchUnit — created with `/sdlc-builder:implement conventions` | same as static rules (when a config file exists); ArchUnit runs with the tests |
| Dead code / unused exports | vulture / knip (`rules.py --deadcode`) | `review code`, reports only what relates to changed files |
| TLA+ models | `scripts/tla_check.py` | `design detail` |
| Security: dependencies, source, secrets, running app | `scripts/security_scan.py [deps\|sast\|secret\|dast]` | `security`, `review code`, `test system` (dast, when there is a target), `release` |
| Real test results (JUnit XML) per test case | `scripts/junit_report.py run [<suite>] \| cases` | `review code`, `test`, gate, traceability matrix |
| What a CR has not covered yet (documents, tests, TASKs, old names in code) | `scripts/cr_check.py impact \| open \| check \| ack` | creating / closing a CR, gate |
| A field matches across DB / API / screen / DD / check spec; APIs and tables match the code; code belongs to a TASK | `scripts/spec_check.py fields \| code \| files` | `design`, `implement`, `review`, gate |
| Impact scope of a change (changed symbols → callers → covering tests → run; affected files with no tests) | `scripts/impact.py [--base ref \| --files …] [--run]` | `review code` (runs the tests), `analyze impact` (does not run them) |
| Map of screen → API → handler → table (reads FastAPI and Vue 3 out of the box; other stacks: the project's `stack.commands.system_map`), and where frontend and backend disagree | `scripts/system_map.py [source directory]` | `analyze overview` |
| Whether a review finding is real (the repro command fails while the defect exists, passes once fixed) | `scripts/repro.py <review report>` lists the commands → `--run <ID> [--expect pass]` runs them (a dialog shows the commands for you to approve) | `review code`, after each fix round |

**Code review — findings must be reproducible, impact must be exercised.** `review code` runs `impact.py` on the diff: the tests of everything that calls a changed symbol are actually run; affected files with no tests are handed to the reviewer for close reading. Each `critical` / `major` finding must come with a **repro** — a command (or a test the reviewer writes in the report) that fails while the defect exists. `repro.py` runs them: if it does not fail → the finding is downgraded to a question and does not block the gate. After the fix, the repro becomes a regression test and must pass. To turn it off: `review.require_repro: false`. To add a "break the diff" reviewer (costs more tokens): `review.adversarial.enabled: true`, `models: [opus, sonnet]`.

**Adding rules for your project** — `.sdlc/packs/<pack>.md` (keep the section heading exactly as shown, scripts read it):
```markdown
# python
extends: plugin:python

## Rule tĩnh (+)

| ID | File | Regex | Mức | Thông báo |
|---|---|---|---|---|
| PRJ-NO-PRINT | *.py | `print\(` | major | use the logger |
```
Severity (`Mức`) `critical` / `major` blocks the health check; `minor` only reports. A violation with a legitimate reason → a `sdlc-allow: <ID> <reason>` comment on that line (the reviewer looks at the reason). Recurring lessons (`memory lessons`, test failures of the same kind) → Claude proposes a rule first, and only writes to `patterns.md` when it cannot be expressed as a rule.

## A6. Roles

| Role | Usually runs | Approves |
|---|---|---|
| PM | `init`, `status`, `status flow`, `pm`, `release` | project-plan, `docs/pm/` (WBS, issues, risks, customer Q&A, defect list, weekly report), release |
| BA | `plan`, answering / forwarding questions, `review plan` | srs |
| Architect / Dev lead | `design basic`, `design screen` (hybrid), `design detail`, `review design`, `review code` | design, code |
| Dev | `implement`, `test unit` | — |
| QA | `qa`, `test integration/system/acceptance`, `review qa`, `review test` | test spec, test reports |
| Customer | (via PM/BA) answers Q&A, approves requirements / basic design, UAT | srs, basic design, UAT |

---

# Part B — Using the commands

## B1. Getting started

1. Install the plugin (see [README.md](README.md)); enabling it at **project scope** is recommended so other projects spend no context on it.
2. Open Claude Code in the project repo and run `/sdlc-builder:init`. Claude asks about:
   - Methodology (waterfall / hybrid / ...), project type (greenfield / feature / maintenance / migration).
   - Stack (repo has code → auto-detected; no code yet → asks for the intended stack), design tool (Figma / Penpot?).
   - Whether to commit automatically, who approves gates, test strategy (`pyramid` / `trophy` — see A5b). Mutation and fuzzing are not asked about: off by default, enable them yourself in `.sdlc/config.yaml`.
3. Check the created files: `.sdlc/profile.yaml` (what the project is), `.sdlc/config.yaml` (how the plugin works), `.sdlc/state.yaml` (where you are). Commit `.claude/settings.json` and `.gitattributes` so the whole team shares them. Shared state (`state.yaml`, `history.log`, `locks.json`, `memory/`) is committed; `.sdlc/state/` is personal (current increment, command run log) and is not committed.
4. View the process: `/sdlc-builder:status flow`.

## B1b. Writing requests for Claude — 5 parts

A good request (command arguments, answers to Claude's questions, task descriptions, BUG descriptions) has up to 5 parts, one sentence each:

| Part | Example |
|---|---|
| **Goal** — what is wrong, or what you want | "CSV export has been losing the last row since yesterday's deploy" |
| **Done condition** — can pass / fail | "a 60k-row file exports all 60k rows" — not "works better" or "done in 1 hour" |
| **Evidence you want to see** | "row count before / after", "test output", "p95 before / after" |
| **What is known** | job id, logs, reproduction steps, links, BUG-xxx |
| **Real constraints** | "reproduce before fixing", "no schema changes", "analysis only, don't change code yet" |

Leave out two things: the **how** (let Claude find it; it may come up with something better) and **your hypothesis about the cause** at the start (it pulls the search toward the spot you pointed at). Give the hypothesis after Claude has restated the problem, or label it clearly as "hypothesis".

Example:
```
/sdlc-builder:implement TASK-TUANHA-012
  (bugfix task) goal: users get 2 notifications after a retry · done when: 3 retries → exactly 1 notification,
  reproduction test fails on the old code, passes after the fix · known: BUG-TUANHA-004, log of job 4812 · constraint: don't change the notifications table
```

When splitting tasks (`implement breakdown`), Claude records all 5 parts in each task (`goal`, `done_check`, `evidence`, `known`, `constraints`) and the task type:

| Type | Approach | Evidence checked by machine before the task is `done` |
|---|---|---|
| `feature` | Standard flow | command / test proving the done condition, passing result |
| `bugfix` | Reproduction test **fails on the old code** → root cause (file:line) → fix at the root | repro, fail before, pass after, root cause |
| `perf` | Measure the baseline ≥ 3 times → one change at a time → measure again; keep it when the improvement exceeds the noise | baseline, after, target (numbers), number of measurements; "after" must be better and meet the target |

Choices Claude makes without asking you (options, task order, applying the advisor's opinion…) are recorded in the decision log: view it with `/sdlc-builder:status decisions`.

## B2. Command reference

| Command | What it does | Common arguments |
|---|---|---|
| `/sdlc-builder:init` | Initialize the project | `waterfall` · `hybrid` · `v-model` · `agile` |
| `/sdlc-builder:plan` | Requirements, plan, questions | `<requirements file>` · `increments` (hybrid) |
| (hybrid) | Per-increment phases also accept `INC-xx` or `SCR-xxx` / `REQ-xxx` | e.g. `design screen INC-03` · `design detail SCR-002` · `qa unit INC-01` · `review increment INC-01` |
| `/sdlc-builder:design` | Design; `detail` includes a TLA+ model check step when a DD is complex; `model-sync` when the code has changed relative to the model | `basic` · `screen` (hybrid) · `detail` · `model-sync` · `ui spec` · `ui import <SCR-xxx \| url>` (Figma, Penpot) · `ui mockup SCR-xxx` (draws wireframes in Penpot) · `ui tokens` · `ui check SCR-xxx` |
| `/sdlc-builder:qa` | Test design (example / property / snapshot / model / fuzz techniques) | `system` · `unit` · `integration` · `acceptance` · `<level> mutants` (add cases for surviving mutants) |
| `/sdlc-builder:implement` | Code task by task; define code conventions, describe the source tree (only when called with those arguments) | `breakdown` · `next` · `all` · `TASK-xxx` · `conventions [update]` · `source-tree [update] [<directory>]` |
| `/sdlc-builder:test` | Run tests, record results; mutation / fuzz when enabled in the config | `unit` · `integration` · `system` · `acceptance` |
| `/sdlc-builder:review` | Review + gate | `plan` · `design` (hybrid: `design screen INC-xx` / `design detail INC-xx`) · `qa` · `code` · `test` · `increment` · `release` · `<file>` · `<ID>` |
| `/sdlc-builder:release` | Release note, deployment, rollback; interim UAT build (release note); finalize a version → archive + new cycle (project type can change) | `<version>` · `uat [version]` · `close <version>` |
| `/sdlc-builder:status` | Progress, warnings, next step | `ngắn` (short) · `đầy đủ` (full) · `flow` · `flow <phase>` · `flow <command>` (the steps inside a command) |
| `/sdlc-builder:memory` | Decisions, lessons | `search <keyword>` · `record` · `lessons` · `migrate` |
| `/sdlc-builder:security` | Security checks: scan, triage, create BUGs | (empty = `deps` + `sast` + `secret`, plus `agentic` when the project has agents) · `deps` · `sast` · `secret` · `agentic` · `dast <URL>` |
| `/sdlc-builder:trace` | Traceability matrix | `check` · `update` · `rebuild` · `<ID>` |
| `/sdlc-builder:adopt` | Bring a running system into the process (once, after `init`; module by module, rerun to continue) | `source-tree` · `map` · `inventory` · `reconcile` · `security` · `gap-plan` · `docs` · `tests` · `baseline` · `<module>` |
| `/sdlc-builder:analyze` | Analyze an existing codebase | `overview [<module>]` · `source-tree [update] [<directory>]` · `impact <REQ/BUG/CR>` |
| `/sdlc-builder:migrate-plan` | Migration plan | `inventory` · `mapping` · `strategy` · `verify` · `cutover` |
| `/sdlc-builder:export` | Export Markdown → `.xlsx` or slides (HTML / `.pptx`) | `<file.md \| directory>` · `--slides [html\|pptx]` · `--template` · `--out` |
| `/sdlc-builder:pm` | Project management (PM) | `schedule` · `issue` · `risk [review]` · `qa [pick\|send\|answer]` · `defect` · `report` |

Can't remember the next step? → `/sdlc-builder:status` always shows the **next step**.

## B3. Sample session — waterfall, requirements phase

```
> /sdlc-builder:plan docs/input/customer-requirements.pdf
  Claude: created srs.md (12 REQs), project-plan.md, 5 questions Q-001..Q-005 in docs/questions/
          → asks you: which can be answered now, which go to the customer
> Q-001: yes, the department head approves. Send Q-002, Q-003 to the customer, due 25/10.
  Claude: updated REQ-003 (business decisions live in the SRS, not in DEC)
  ...(the customer answers Q-002, Q-003)...
  Claude: 2 questions still open → not reviewed yet, the plan phase stays at in-review
> Customer's answers — Q-002: at most 200 concurrent users; Q-003: not needed.
> /sdlc-builder:review plan
  Claude: 6 criteria — 5 met, 1 not met (backup requirement missing); 1 major defect
          → self-fix (requirements-analyst adds a backup REQ) → re-review: pass
  Claude: who approves? > A (BA), approved by email on 26/10
  Claude: plan approved, srs.md locked. Next step: /sdlc-builder:design basic
```

## B3b. Sample session — hybrid, rolling out screen by screen

```
> /sdlc-builder:design basic
  Claude: foundation BD — architecture, common conventions, BD-001..BD-006, SCR-001..SCR-004 (list + transition diagram), base DB
  ...review → approval → basic-design.md locked
> /sdlc-builder:plan increments
  Claude: proposes INC-01 (SCR-001 Login), INC-02 (SCR-002 User list, depends on INC-01), INC-03 (SCR-003), INC-04 (SCR-004) → you confirm
> /sdlc-builder:design screen INC-01
  Claude: SCR-001 + login API; adds E0010..E0012 to message-list → review → approval (SCR-001 locked)
> /sdlc-builder:design detail INC-01      ← doesn't wait for the BD of SCR-002..004
> /sdlc-builder:design screen INC-02      ← runs while INC-01 is in DD
  ...
> /sdlc-builder:status
  Claude: INC-01 implement ▶ · INC-02 design-detail 🔍 · INC-03 design-screen ▶ · INC-04 ○
          Next step: implement next (INC-01) · review design detail INC-02 · design screen INC-03
```

## B3c. Sample session — V-Model, design and test design in parallel

```
> /sdlc-builder:plan docs/input/requirements.pdf ...review → plan approved
> /sdlc-builder:qa acceptance                     ← runs in parallel with design basic
> /sdlc-builder:design basic
  ...both approved
> /sdlc-builder:qa system                         ← in parallel with design detail
> /sdlc-builder:design detail
> /sdlc-builder:qa integration
> /sdlc-builder:qa unit                           ← implement waits for this phase + design detail
> /sdlc-builder:implement all
> /sdlc-builder:test unit → test integration → test system → test acceptance
> /sdlc-builder:trace check
  Claude: missing pair DD-004 ↔ IT → test-integration gate not passed
```

## B3d. Sample session — Agile, one sprint

```
> /sdlc-builder:plan docs/input/ideas.md
  Claude: backlog of 3 epics, 14 stories (US-001..US-014, Given/When/Then AC);
          sprint-01/plan.md: goal + 5 stories → you confirm
> /sdlc-builder:design                 ← only for the sprint's 5 stories
> /sdlc-builder:qa acceptance          ← in parallel with design
> /sdlc-builder:implement all
> /sdlc-builder:test
> /sdlc-builder:release 0.1.0
  Claude: docs/sprints/sprint-01/: release note, checklist, rollback; asks 3 retro questions → retro.md
> /sdlc-builder:review release         → approval → iteration = 2, phases return to not-started
> /sdlc-builder:plan                   ← sprint 2: pick the next stories from the backlog
```

## B3e. Sample session — complex DD with a TLA+ model, then testing

```
> /sdlc-builder:design detail DD-005
  Claude: Proposed TLA+ models:
            ✅ DD-005 Room booking approval — 2 people submit at once, approve / reject / cancel interleave
            ⏭ DD-004, DD-006 — CRUD / lookup
          Agree?
> Agree
  Claude: DD-005 → section 8: INV-001 "a room never has two approved
          bookings for the same time slot"; model models/booking.tla (2 people, 1 room, 1 slot)
  Claude: model-check (statechart) — ❌ NoDoubleBooking violated, 4 steps:
          submit (A) → submit (B) → approve A → approve B
          → designer: overlap was only checked on submit; changes DD-005 to recheck inside the transaction on approval, records CE-1
  Claude: model-check again — ✅ all rules hold, all 3 must-reach states are reached
  ...review design → approval
> /sdlc-builder:qa integration
  Claude: IT-007 (model, Refer DD-005 INV-001 CE-1) replays the 4 steps on the real API;
          UT-031 (property, stateful) — random operation sequences, checking INV-001 after each step
> /sdlc-builder:implement next
> /sdlc-builder:test integration
  Claude: 24 OK · 0 NG — mutation (enabled): score 78 %, 6 surviving mutants → /sdlc-builder:qa integration mutants
```

## B4. Frequently asked questions

Messages printed by the plugin's scripts are in Vietnamese; they are quoted verbatim below with a translation.

| Situation | What to do |
|---|---|
| Review keeps failing a criterion that doesn't apply to the project | Tell Claude explicitly "waive criterion X because ..." → recorded in the review report with the approver |
| Need to change an approved document | Tell Claude what needs to change → Claude creates a CR instead of editing directly |
| Gate blocked by an `open` question | Answer it, or set it to `deferred` with an owner + deadline |
| Want to skip a phase (small fix) | Only phases in the project type's `skippable` (e.g. design for maintenance); or ask explicitly → recorded as `gate_override` |
| Don't know where you are | `/sdlc-builder:status` or `status flow` |
| Want to see what Claude decided on its own when you didn't answer | `/sdlc-builder:status decisions` |
| Gate reports `formal-drift` (code covered by a TLA+ model has changed) | `/sdlc-builder:design model-sync`: behavior unchanged → confirm; intentional change → CR + update the model; code contradicts the model → BUG. In the release phase, drift blocks |
| A review finding was downgraded to a "repro did not fail" question | The repro could not prove the defect: check it yourself; if it is a real defect, give Claude a way to reproduce it → re-review |
| A task is returned for lack of evidence (`task-evidence`) | A `bugfix` task needs a reproduction test that fails before / passes after + the root cause; `perf` needs baseline / after / target measurements — Claude may not make them up |
| Implement is stuck | Unit test fails 3 times → Claude asks the advisor → reassigns; still stuck → asks you (log in `.sdlc/state/health-last.json`) |
| Claude says the document is approved and a CR is needed | The baseline lock hook is blocking — this is the correct process: say what needs to change so Claude creates a CR |
| Hybrid: want to do the DD / code of one screen while another screen's BD isn't done | You can — gates are evaluated per increment. Preferably one screen per increment (`plan increments`) |
| Hybrid: a new screen's BD needs to change a message / column another screen already uses | Don't edit directly → CR (adding new entries doesn't need a CR) |
| Want to disable a hook | `.sdlc/config.yaml` → `hooks` section |
| Claude's code doesn't follow the framework (forgets migrations, forgets Odoo access rules...) | Check that `stack.packs` in `.sdlc/profile.yaml` has the right pack (python, django, fastapi, odoo, spring-boot, vue3-ts). Project-specific rules → `/sdlc-builder:implement conventions` (takes precedence over the pack) |
| The project needs different commands / checklists from the plugin's pack, or the framework has no pack | Create `.sdlc/packs/<name>.md` — takes precedence over the plugin's pack; `extends: plugin:<name>` to override only some sections, `## <section> (+)` to append. See `skills/sdlc-core/packs/README.md` |
| Want Claude to use installed coding skills (Vue, Django...) | Put `skills: <skill name>` at the top of the project pack; implementer / reviewer / qa call the skill before working (`config.packs.use_skills`) |
| Want devs / Claude to put files in the right place | `/sdlc-builder:implement source-tree` → `docs/dev/source-tree.md`; the implementer reads it when creating new files |
| The implement hook reports a missing unit test for a controller / repository that already has integration tests | Put `covers: <file \| directory/ \| glob>` at the top of the IT file. To switch the whole project to IT-first → `test.strategy: trophy` |
| Want to know whether the test suite catches defects | Enable `test.mutation.enabled` (needs the tool named in the pack: mutmut / Stryker / PIT). Surviving mutants → `/sdlc-builder:qa <level> mutants` |
| Want to fuzz parsers / public APIs | Enable `test.fuzz.enabled`; qa marks those cases with the `fuzz` technique |
| Don't want to be asked which DDs need TLA+ on every `design detail` | `formal.tla.confirm: false` — the designer decides (still records the reason in the DD, and the reviewer still checks) |
| Approved a DD without a model, then found it is needed | The DD is locked → CR, then rerun `design detail` for that module |
| The model-check step reports `không tìm thấy runner TLA+` (TLA+ runner not found) | Install pstack + `mise` (statechart), or download `tla2tools.jar` and set `formal.tla.tla2tools`. Don't want modeling → `formal.tla.enabled: false` |
| TLC reports a violated rule, but you think the rule no longer matches the business | Don't weaken the rule in the model — confirm with the customer (question Q), change the requirement / DD through a CR, and only then change the INV |
| `unreachable` in the model-check results | The model never reaches that state → the rules pass meaninglessly; fix the model (usually an action condition that is too strict) |
| The state diagram is hard to read (labels are TLA+ values) | Add `models/<module>.view.ts` (`state`, `step`, `title`) — see `examples/tla/booking/booking.view.ts` |
| Want to know whether the current phase meets its gate conditions (no tokens spent) | `python3 <plugin>/scripts/gate_check.py [phase] [--increment INC-xx]` — ❌ found by machine, ⚠️ warning, 👤 criteria judged by the reviewer. `/sdlc-builder:review` runs it automatically before the reviewer |
| The implement hook reports a rule violation (`rules`) but the code is intentional | Add `sdlc-allow: <ID> <reason>` on that line; if the rule is wrong for the project → override the Rule tĩnh section in the project pack (without `(+)` = full replacement) |
| A rule tool is not installed (ruff, eslint, vulture, knip) | `rules.py` reports `[bỏ qua] … công cụ chưa cài` (skipped, tool not installed) and doesn't block; install it as a dev dependency for the rules to take effect |
| Gate reports `security` ❌ | See `test-design/test-reports/security/<category>.md`: fix or dismiss with a reason (`/sdlc-builder:security` section 3), then rescan. `code đã đổi sau lần quét` (code changed since the scan) → just rescan |
| Gate reports `test-report` ❌ / ⚠️ | No report yet or the code has changed → `python3 <plugin>/scripts/junit_report.py run`. `chưa khai stack.commands.test_report` (not declared) → add the command following `skills/sdlc-core/stacks.md`. `không có trong báo cáo` (not in the report) → fix the Refer column (`file::name`) or put the ID in the test name |
| `Chưa gọi implementer: pha cần trước chưa duyệt` (implementer not called: a prerequisite phase is not approved) | Approve the named phase (`/sdlc-builder:review <phase>`). To bypass → ask to record a `gate_override` with a reason and accept in the dialog. To turn off: `hooks.phase_guard: false` |
| Dialog saying the implementer is changing `… (test có sẵn)` (an existing test) | Accept only if the requirement / test specification really changed. If the test fails because of the code → decline, so the agent fixes the code |
| On session start: `Tài liệu đã duyệt bị đổi qua Bash` (approved document changed via Bash) / `Hook lỗi` (hook error) | Look at the `git diff` of the named document: restore it or create a CR. A hook error = a check was skipped, details in `.sdlc/state/runs.log` |
| Gate reports `tiêu chí chấp nhận chưa có test nào ghi ID này` (no test references this acceptance criterion's ID) | Add a test case with `REQ-xxx.n` in the link / Refer column (`/sdlc-builder:qa`). To see which criteria have tests: `trace_check.py chain REQ-xxx` |
| Gate reports `fields` / `code-spec` / `task-files` | `python3 <plugin>/scripts/spec_check.py fields` (or `code`, `files`) for the full list. Fix the side that is wrong; intentional difference → write `[diff: reason]` on that table row (approved documents → through a CR) |
| Can't close a CR / gate reports `change-request` | `python3 <plugin>/scripts/cr_check.py check CR-xxx` lists what remains: change it, or confirm it needs no change with a reason. `chưa có mốc` (no base point) → the CR was opened earlier: `cr_check.py open CR-xxx <item> --base <commit before the change>` |
| The project uses an agentic framework other than Microsoft Agent Framework | Create `.sdlc/packs/<name>.md` with a `## Checklist agentic` section and add it to `stack.packs`; need a custom process → a project skill or `/sdlc-builder:create-flow security`. Template: `skills/security/agentic.md` section 6 |
| Want to turn off static rules in the hook | Remove `rules` from `health_check.code` |
| Traceability matrix is off / after merging branches | `python3 <plugin>/scripts/trace_check.py rebuild` to see the diff → `--write`; `check` for gaps; `chain <ID>` for impact |
| The customer needs Excel | `/sdlc-builder:export <file.md>` → `.xlsx`. Screens / diagrams are redrawn with Excel cells, or `office.drawing: handoff` to have Claude in Excel draw them. The project's Excel templates: put them in `office.template_dir` (default `.sdlc/templates/`, e.g. `design/screen-design.xlsx` + `.map.json`), see `skills/export/map-format.md`. Edit the `.md` and export again; don't edit the Excel file by hand |

## B5. Where to find documents

| Kind | Directory |
|---|---|
| Requirements | `docs/01-requirements/` (agile: `docs/backlog/`) |
| Basic design, screens | `docs/02-basic-design/`, `docs/02-basic-design/screens/` (agile: `docs/design/`) |
| Detailed design | `docs/03-detail-design/` (v-model also `docs/04-module-design/`) |
| Increments (hybrid) | `docs/iterations/` |
| Sprints: plan, release, retro (agile) | `docs/sprints/sprint-<N>/` |
| Release | `docs/05-release/` |
| Test cases by level (v-model) | `test-design/00-test-plan/` … `04-unit-test/` |
| Questions, CRs, ADRs, meeting minutes | `docs/questions/`, `docs/change-requests/`, `docs/adr/`, `docs/meeting-notes/` |
| Test plan, test cases, reports, bugs | `test-design/` |
| **Your unit test results** | `test-design/test-results/<your name>/` — one directory per person, don't edit the shared test spec |
| TLA+ models of DDs, check results | `docs/03-detail-design/models/` (`*.tla`, `*.cfg`, `*.result.json`, `*.report.md`, `*.chart.mmd`) |
| Security scan reports | `test-design/test-reports/security/` |
| Mutation reports | `test-design/test-reports/mutation-<level>-<date>.md` |
| Code conventions, source tree description | `docs/dev/code-conventions.md`, `docs/dev/source-tree.md` |
| State, configuration, reviews, memory | `.sdlc/` |
