# sdlc-builder — SDLC framework plugin for Claude Code

**English** | [Tiếng Việt](README.vi.md) | [日本語](README.ja.md)

A plugin that sets up and runs a software development process along 3 independent axes:
**methodology** (Agile / Waterfall / V-Model) × **project type** (greenfield / feature / maintenance / migration) × **stack** (auto-detected).

**Usage guide / training: [USER-GUIDE.md](USER-GUIDE.md)** (to see the process inside a project: `/sdlc-builder:status flow`). For projects that already have code: **[ADOPT-GUIDE.md](ADOPT-GUIDE.md)**.

## Installation

> **You must obtain permission before installing, using, modifying or building on this plugin.** This is not open source software — how to request permission: [LICENSE](LICENSE), section 4.

Requirements: Claude Code, `git`, and Python 3.8+ (with `python3` in PATH) for the hooks. PyYAML is optional.

In Claude Code:

```
/plugin marketplace add AnhTuanHoang/meomeo-builder
/plugin install sdlc-builder@meomeo-builder
```

Or from a terminal — `--scope project` writes to the project's `.claude/settings.json` (recommended, so other projects spend no context on it):

```bash
claude plugin marketplace add AnhTuanHoang/meomeo-builder
claude plugin install sdlc-builder@meomeo-builder --scope project
```

Restart Claude Code, open your project, then run `/sdlc-builder:init`.

`meomeo-builder` is the marketplace (repo) name and `sdlc-builder` is the plugin name — every command has the form `/sdlc-builder:<name>`.

### Team installation

`/sdlc-builder:init` writes the configuration below to the project's `.claude/settings.json`; commit that file so Claude Code prompts members to install the plugin when they open the project. Add it by hand if you don't use `init`:

```json
{
  "extraKnownMarketplaces": {
    "meomeo-builder": {
      "source": { "source": "github", "repo": "AnhTuanHoang/meomeo-builder" }
    }
  },
  "enabledPlugins": {
    "sdlc-builder@meomeo-builder": true
  }
}
```

### Update / uninstall

```bash
claude plugin marketplace update meomeo-builder
claude plugin update sdlc-builder@meomeo-builder      # add --scope project if installed at project scope
claude plugin uninstall sdlc-builder@meomeo-builder   # same as above
```

Restart Claude Code after updating.

## Structure

```
.claude-plugin/
  plugin.json            # plugin manifest
  marketplace.json       # marketplace (install from GitHub)
skills/                  # each skill = 1 directory <name>/SKILL.md
  # commands (invoked by the user as /sdlc-builder:<name>)
  init/                  # directory skeleton, profile, config, state, memory, CLAUDE.md, settings
  plan/  design/ (+ ui.md)  qa/  implement/  test/  review/  release/  status/  pm/  create-flow/  add-command/
  memory/                # SSOT decisions.md / patterns.md (also triggered automatically by keywords)
  # internal (not shown in the menu) — 1 skill; its parts are reference files read on demand
  sdlc-core/             # SKILL.md (core rules) + state.md, gates.md, stack-detect.md, stacks.md,
                         # codebase-analysis.md, traceability.md, doc-writing.md
agents/                  # ✅ 9 subagents — each <name>.md file is 1 agent
hooks/hooks.json         # ✅ shared hooks: baseline lock, read-only agents, secret file blocking, context, health check + self-fix
scripts/                 # ✅ Python hook scripts (standard library only) + test_hooks.py; md2xlsx.py (export, needs openpyxl)
output-styles/           # each <name>.md file is 1 output style
templates/               # ✅ 30 templates: requirements/ design/ test/ review/ release/ iteration/ common/ pm/ — mapping table: skills/sdlc-core/doc-writing.md
flows/                   # ✅ command steps (YAML): init, adopt, plan, design, qa, implement, test, security — schema: flows/README.md; projects override / add in .sdlc/flows/
workflows/               # (reserved) Claude Code Workflow .js scripts — not used yet
methodologies/           # ✅ phases & gates: v-model.yaml, waterfall.yaml, hybrid.yaml, agile.yaml
project-types/           # ✅ phase / criteria overrides per project type: feature, maintenance, migration, mvp (greenfield = no override; mvp = skips design + qa)
```

Note: in `agents/` and `output-styles/`, **every `.md` file is loaded** — do not put a README there.

### Planned contents

| Directory | Contents | Used by |
|---|---|---|
| `skills/` | `plan`, `design`, `qa`, `implement`, `test`, `review`, `release`, `status`, `pm` | invoked by the user as `/sdlc-builder:*` |
| `agents/` | `requirements-analyst` (requirements analysis), `designer`, `qa-engineer` (test design), `implementer` (codes each task in its own context), `tester` (runs tests, records results), `reviewer` (read-only), `release-manager` | the corresponding skill delegates to the agent |
| `hooks/` | `SessionStart`: loads the current phase; `Stop`: reminds you to update state / gates; `PreToolUse`: protects approved (baselined) documents from edits outside their phase | automatic |
| `output-styles/` | `sdlc-docs`: formal documentation style (vi/ja/en), tables, numbered sections; `sdlc-report`: concise progress reports | selected by the user via `/output-style` |
| `templates/` | `requirements/` (SRS, 要件定義書), `design/` (基本設計, 詳細設計, ADR), `test/` (test plan, test case, test report), `release/` (release note, deployment checklist), `review/` (per-phase review checklists) | the skills |
| `workflows/` | `review-parallel`: reviews 1 output from several perspectives in parallel; `implement-batch`: implements several independent tasks in parallel | `review`, `implement` for large work |
| `methodologies/` | Phase list, inputs/outputs of each phase, gates, design↔test pairs (V-Model). Project-defined: `.sdlc/methodologies/<name>.yaml` + `base:` ([gates.md](skills/sdlc-core/gates.md#methodology-của-dự-án)) | every skill, `status` |
| `project-types/` | Skipped / skippable phases and added / replaced criteria per project type — applied on top of the methodology | gates, `review`, `status` |

## Running during development

```bash
claude plugin validate .
python3 scripts/test_hooks.py      # test the hooks
python3 scripts/test_flows.py      # check flows/*.yaml
python3 scripts/test_flows.py --project <project>   # the project's own methodology, flows and commands
python3 scripts/gate_check.py [phase] --root <project>  # deterministic gate of a phase
python3 scripts/trace_check.py check --root <project> # traceability gaps
python3 scripts/junit_report.py run --root <project>     # run the real tests, save results for the gate; `cases`: per test case
python3 scripts/cr_check.py check CR-001 --root <project> # documents / tests / TASKs a CR has not covered yet
python3 scripts/spec_check.py fields|code|files --root <project> # fields match across tables · documents match code · code belongs to a TASK
python3 scripts/rules.py [file] --root <project>      # static pack rules, import boundaries (--deadcode: dead code)
python3 scripts/formal_sync.py check --root <project> # TLA+ models out of sync with the code
python3 scripts/decision.py list --root <project>     # log of decisions Claude made on its own
python3 scripts/impact.py --run --root <project>      # uncommitted changes → callers → covering tests → run
python3 scripts/repro.py <review report> --root <project>  # list repro commands of critical / major findings; add --run <ID> to run one
claude --plugin-dir .
# in Claude Code:
/sdlc-builder:init
```

## Commands

| Command | Phase / purpose |
|---|---|
| `/sdlc-builder:init` | Initialize the project |
| `/sdlc-builder:plan` | Planning + requirements |
| `/sdlc-builder:design [basic\|detail\|ui …]` | Design; `ui` = screens, design tokens, Figma / Penpot (MCP), comparing code with the design |
| `/sdlc-builder:qa [level] [mutants]` | Design test cases and test scripts (example / property / snapshot / fuzz techniques); `mutants` = add cases for surviving mutants |
| `/sdlc-builder:implement [TASK-xxx\|next\|all\|breakdown]` | Code + unit tests, task by task |
| `/sdlc-builder:test [level]` | Run tests, record results, bug reports; mutation / fuzz when enabled in the config |
| `/sdlc-builder:review [phase\|file\|ID]` | Review + gate + baseline approval |
| `/sdlc-builder:release [version]` | Release note, deployment, rollback, retro · `uat`: interim UAT build with a release note · `close <version>`: finalize the version, archive, start a new cycle / change project type |
| `/sdlc-builder:status [flow]` | Progress, warnings, next step; `flow` = diagram of all phases + current position |
| `/sdlc-builder:create-flow <command>` | Customize a command's steps for the project (remove / change / add) → `.sdlc/flows/<command>.yaml` |
| `/sdlc-builder:add-command <name>` | Add a project-specific command (`/<name>`), optionally attached as a methodology phase |
| `/sdlc-builder:memory [record\|search\|merge\|migrate\|sync\|lessons]` | SSOT memory |
| `/sdlc-builder:security [deps\|sast\|secret\|agentic\|dast [URL]]` | Security checks: dependencies (osv-scanner), source (semgrep), secrets (trivy), running app (nuclei), agentic systems (review against OWASP ASI, AIVSS scoring) → report, BUGs, gate |
| `/sdlc-builder:trace [check\|update\|rebuild\|<ID>]` | Traceability matrix: gaps, coverage, the chain of an ID |
| `/sdlc-builder:analyze [overview\|source-tree\|impact <change>]` | Current state of an existing codebase, source tree, impact analysis |
| `/sdlc-builder:adopt [source-tree\|map\|inventory\|reconcile\|security\|gap-plan\|docs\|tests\|baseline] [module]` | One time, after `init`, for existing systems: source tree, per-stack map, reconciling old documents with code, security scan, gap handling plan, `[as-is]` documentation, behavior-preserving tests, baseline |
| `/sdlc-builder:migrate-plan [inventory\|mapping\|strategy\|verify\|cutover]` | Migration plan (`docs/migration/`) |
| `/sdlc-builder:export <file.md\|directory> [--slides html\|pptx] [--template ...]` | Export Markdown → slides (HTML / `.pptx`) for presenting weekly reports, increment reviews, release notes...; or → `.xlsx` using the project's template (`office.template_dir`) (default style if there is none); redraws wireframes / diagrams with Excel cells or hands off to Claude in Excel |
| `/sdlc-builder:pm [schedule\|issue\|risk\|qa\|defect\|report]` | PM: WBS + estimates, issues, risks, customer Q&A, defect list, weekly report (進捗報告書) |

## Test quality

Configured in `.sdlc/config.yaml` → `test:` (template: `skills/init/config.template.yaml`); libraries / commands per stack are in the pack's **Kỹ thuật test** (test techniques) section.

| Key | Default | Effect |
|---|---|---|
| `strategy` | `pyramid` | `trophy`: prioritizes integration / E2E with a real DB; an IT that declares `covers: <file\|directory/\|glob>` → the health check hook counts it as tested |
| `techniques` | `[property, snapshot]` | techniques qa-engineer may choose for the **Kỹ thuật** (technique) column of the test spec |
| `mutation.enabled` | `false` | **opt-in by the user** — mutation step in `/sdlc-builder:test` (unit / integration, changed code); `threshold > 0` → becomes a gate criterion |
| `fuzz.enabled` | `false` | **opt-in by the user** — runs cases whose technique is `fuzz` (parsers, imports, public APIs); crash → BUG + corpus |

### Invariants + TLA+ for complex logic (detailed design)

When a DD (detailed design) contains state machines, overlapping conditions, retries, concurrency or multi-step approval → the designer proposes which modules need a model (`formal.tla.confirm: true` — default — the user approves the list; `false` — the designer decides), then writes the **invariants (INV-xxx) first**, followed by the model `models/<module>.tla` + `.cfg` (+ `.reach.cfg`: states that must be reachable). The `model-check` step of `/sdlc-builder:design detail` runs `scripts/tla_check.py`:

- Runner: `statechart` (pstack — shortest error path for each violated rule, Mermaid diagram; needs Node ≥ 22.18 + `mise`) or `tlc` (`tla2tools.jar` + java) — `config.formal.tla.*`.
- Counterexample → the designer fixes the DD / model (without weakening the invariants) and records it as `CE-n` in the Counterexample table → qa writes a `model` test replaying the error path against the code + a property test for each INV.
- design-detail gate: `result.json` is `ok` and its `sha256` matches the current model.
- Runnable example: [`examples/tla/booking/`](examples/tla/booking/README.md). Full guide: [USER-GUIDE.md](USER-GUIDE.md), section A5b.

E2E harness: if pstack is installed, `/pstack:create-verification-skill` generates a `verify-<app>` skill to list under `skills:` in the project's pack.

## Security

`scripts/security_scan.py` runs the tools you have installed and normalizes their output into one format in `test-design/test-reports/security/`; configured in `.sdlc/config.yaml` → `security:`. You install the tools yourself; if a tool is missing, that category is reported as `missing` and does not count as clean.

| Category | Tool | Notes |
|---|---|---|
| `deps` | osv-scanner v2 | sends package names + versions to osv.dev |
| `sast` | semgrep | downloads rules from semgrep.dev, does not send code |
| `secret` | trivy | skips files ignored by `.gitignore` |
| `dast` | nuclei | only localhost or hosts in `security.dast.allow_hosts`; attack payloads only when `active: true` |

Systems with AI agents → `agentic`: the reviewer looks for exploit paths (prompt injection → tool, memory, MCP...) using the [common checklist](skills/security/agentic.md) + the framework's pack, and scores them with `scripts/aivss.py`. A `maf` pack (Microsoft Agent Framework, Python) is included; for other frameworks → create a project pack / skill.

Gate: open critical / major findings → blocked from the implement phase onward; **release** requires `security.required` (default `[deps, sast]`) to have been scanned against exactly the current code — projects upgrading from 0.1.4 that don't want this yet → set `required: []`.
