# Adoption guide — bringing an existing project into the process

**English** | [Tiếng Việt](ADOPT-GUIDE.vi.md) | [日本語](ADOPT-GUIDE.ja.md)

For projects that **already have code** (with or without documents and tests) and want to work with sdlc-builder. For a brand-new project, `/sdlc-builder:init` is all you need.

General process and command reference: [USER-GUIDE.md](USER-GUIDE.md).

## Summary

```
/sdlc-builder:init          ← once: directory skeleton, configuration
/sdlc-builder:adopt         ← module by module; can be stopped and resumed
/sdlc-builder:plan …        ← new work, following the normal process
```

- `adopt` does not change product code; it does not edit, delete or move old documents.
- **You don't have to cover the whole system.** Go deep only on modules you are about to change; a map is enough for the rest.
- When documents and code contradict each other → Claude asks, and **you decide** which is right.

## Before you start

- [ ] Code is committed, and a separate branch exists for the adoption work.
- [ ] Old documents are gathered in the repo. Office / PDF files → export to Markdown so Claude can compare them.
- [ ] You know which documents **the customer has approved**.
- [ ] Someone who knows the business is available to answer questions.
- [ ] You know which modules the upcoming work touches — those are the ones to cover in depth.
- [ ] If you want to run old tests: there is a separate test environment that does not point at the real DB.

## Steps

Run `/sdlc-builder:adopt` to go through them in order, or `/sdlc-builder:adopt <step> [<module>]` to run a single step.

| Step | Claude does | You do | Result |
|---|---|---|---|
| 0. `source-tree` | Describes each directory: role, contents, where new code goes | Skim it, correct mistakes | `docs/dev/source-tree.md` |
| 1. `map` | Detects the stack, builds the screen → API → table map | Look at the accuracy check results | `.sdlc/index/system-map.md` |
| 2. `inventory` | Takes inventory of documents, tests and modules; proposes depth | **Decide the depth of each module** | `docs/system-overview/adoption.md` |
| — (runs automatically) | Documents the current state of the whole system | — | `docs/system-overview/` |
| 3. `reconcile` | Compares old documents with the code | **Answer questions** | `docs/system-overview/reconcile/`, `docs/questions/` |
| 3a. `security` | Scans dependencies, source and secrets of the whole system; verifies, creates BUGs | Install missing tools; rotate leaked keys; **decide on false positives** | `test-design/test-reports/security/` |
| 3b. `gap-plan` | Collects gaps and mismatches into a work list, proposes how to handle them | **Decide priority, owner, deadline** | `docs/system-overview/gap-plan.md` |
| 4. `docs` | Writes as-is REQ / BD / DD / SCR, reviews them against the code | **Confirm the content** | Documents in the standard directories |
| 5. `tests` | Assigns IDs to old tests, writes tests preserving current behavior, runs them | Prepare the test environment | `test-design/`, test scripts |
| 6. `baseline` | Registers finalized documents | **Agree to lock them** | `.sdlc/locks.json` |

### Step 1 — map per stack

| Project | Script used |
|---|---|
| FastAPI + Vue 3 (vue-router) | Built into the plugin, no files are created |
| Partial match (e.g. Vue 3 + Spring Boot) | The matching part uses the built-in script; a script is created for the rest |
| Other stacks | Claude writes `.sdlc/scripts/system_map.py` for the project |

The custom script belongs to the project: it is committed with the repo and can be edited. If you change how routes are declared or APIs are called → rerun `/sdlc-builder:adopt map` to check it.

Reading the results:
- Claude must report the number of APIs / screens / tables against an independent count, and the results of opening the code to check a few samples. If this is missing → ask for it before moving on.
- Items under **Chưa rõ** (unclear) are candidates, not confirmed errors. Too many "frontend calls an API that was not found" items (over roughly 10%) → usually the script is reading the code wrong, not the system being wrong.
- This is static analysis: not seeing a link does not mean there is none.

### Step 2 — choosing the depth

| Depth | Choose when | What you get |
|---|---|---|
| `full` | About to be changed / extended, important business logic | Reconciliation, REQ, BD, DD, SCR, full tests |
| `basic` | Still in use, rarely changes | Reconciliation, REQ, BD, tests of the main flows |
| `map` (default) | Stable, no plans to change | General current state only |

A `map` module can be covered in depth later, when a change touches it: edit its depth in `adoption.md`, then run `/sdlc-builder:adopt <module>`.

### Step 3 — answering questions

| Situation | Your answer | What happens next |
|---|---|---|
| Document says A, code does B | The code is right | The as-is document follows the code |
| | The document is right | A BUG is created, fixed later through the maintenance process |
| In the documents, not in the code | Not done yet / dropped / document is wrong | Becomes a new requirement, or is recorded as dropped |
| Don't know yet | Set to `deferred`, with a deadline and an owner | Does not block other work |

Questions that remain `open` block the gate of **every** phase → set questions about modules you haven't reached yet to `deferred`.

### Step 3a — security scan

- Scans `map` modules too: you don't plan to change them, but they are still running.
- Tool not installed → that category is recorded as "not scanned", which does not mean safe. Install it, then rerun `/sdlc-builder:adopt security`.
- Old systems usually produce many findings. You don't have to fix them all right away: put them in `gap-plan.md` with an owner + deadline, then agree to record them in `.sdlc/security-known.json`. The gate then only warns about old issues and still blocks **new** ones.
- Malicious packages and leaked secrets cannot go on this list — they must be dealt with.

### Step 3b — gap handling plan

`adoption.md` tells you how far adoption has progressed; `gap-plan.md` lists where the system is incomplete or mismatched, and stays in use after adoption is finished.

- Claude takes gaps from the map, the inventory, the reconciliation and the security scan, with evidence. You decide priority, owner and deadline.
- Not going to handle a gap → set it to `chấp nhận` (accepted), with the reason and who agreed.
- Modules that have not been reconciled are listed separately: it is not known whether they have gaps.
- Rerun `/sdlc-builder:adopt gap-plan` to update; cells you have filled in are kept.

### Step 4 — the `[as-is]` marker

```markdown
### REQ-001: Log in with email [as-is]
```

- Meaning: the item was derived from running code. Traceability does not require a TASK, design or test for it.
- Keep the marker until the item **is changed**; then remove `[as-is]` so that it is fully checked.
- Do not put it on new requirements.

When confirming, read as a business user: does it match how the system actually works, and is there any sentence where Claude inferred a reason on its own?

### Step 5 — behavior-preserving tests

These tests pin down the **current** behavior so later changes don't break it, so they must pass on the unmodified code. No tests are written for behavior that is a BUG or is awaiting an answer.

## Choosing an approach for your situation

| Project | Recommended |
|---|---|
| About to add features to a few modules | `init` with type `feature` → `full` for touched modules, `map` for the rest |
| Maintenance, bug fixes only | `init` with type `maintenance` → `basic` for bug-prone modules, `map` for the rest |
| Moving to a new stack | `init` with type `migration` → `full` / `basic` for modules to be moved, then `/sdlc-builder:migrate-plan` |
| No documents at all | Step 3 is very short; spend the time on confirmation in step 4 |
| Documents are approved and still correct | Keep the old files as they are, register them as baseline in step 6 |
| Only need to understand the system | `/sdlc-builder:analyze overview`, no need for `adopt` |

Large systems: complete one small module first, look at the document quality and number of questions, then expand.

## Working with several people

- One person runs `init` and steps 0 to 2, commits, then divides up the modules.
- One branch per person, one or a few modules each: `/sdlc-builder:adopt <module>`. Questions and IDs carry their creator's code, so they don't collide.
- `adoption.md` and `gap-plan.md` are shared → edit only your own modules' rows.

## When you are done

- [ ] Every module has a depth; `full` / `basic` modules have every column at `xong` (done) in `adoption.md`.
- [ ] No questions are `open`.
- [ ] Security scans cover `deps`, `sast` and `secret`; no malicious packages or leaked secrets remain.
- [ ] Every gap in `gap-plan.md` has a priority, and either has an owner + deadline or is `chấp nhận`.
- [ ] Behavior-preserving tests pass on the current code.
- [ ] `/sdlc-builder:trace check` reports no orphans / dangling IDs.
- [ ] `.sdlc/` (except `.sdlc/state/`, `.sdlc/index/`), `docs/`, `test-design/`, test scripts and `.claude/settings.json` are committed.

From here on, every change goes through `/sdlc-builder:plan`; locked documents go through a CR.

## Common problems

| Symptom | What to do |
|---|---|
| Reports a missing profile | Run `/sdlc-builder:init` first |
| Stopped halfway | Rerun `/sdlc-builder:adopt`; it continues from `adoption.md` |
| The map shows 0 APIs / screens | Check `paths.source` in `.sdlc/profile.yaml`; if correct → `/sdlc-builder:adopt map` to create a script |
| `system_map của dự án … lỗi` (project system_map error) | The project's script outputs invalid data; the message names the offending item and file → `/sdlc-builder:adopt map` to fix it |
| The gate of new work is blocked by an adoption question | Answer it, or set it to `deferred` with a deadline and an owner |
| The gate of new work is blocked by old security issues | Put them in `gap-plan.md`, settle owner + deadline, then agree to record them as known debt (`/sdlc-builder:adopt gap-plan`) |
| A behavior-preserving test fails | Fix the test or the as-is document to match the code; do not change code in this step |
| Traceability demands a TASK for an old item | `[as-is]` is missing on **the very line** that defines the ID |
