# sdlc-builder — SDLC Framework plugin cho Claude Code

[English](README.md) | **Tiếng Việt** | [日本語](README.ja.md)

Plugin dựng và vận hành quy trình phát triển phần mềm theo 3 trục độc lập:
**methodology** (Agile / Waterfall / V-Model) × **loại dự án** (greenfield / feature / maintenance / migration) × **stack** (tự phát hiện).

**Hướng dẫn sử dụng / training: [USER-GUIDE.vi.md](USER-GUIDE.vi.md)** (xem quy trình trong dự án: `/sdlc-builder:status flow`). Dự án đã có code: **[ADOPT-GUIDE.vi.md](ADOPT-GUIDE.vi.md)**.

## Cài đặt

> **Cần xin phép trước khi cài, sử dụng, sửa đổi hoặc phát triển dựa trên plugin.** Đây không phải phần mềm nguồn mở — cách xin phép: [LICENSE](LICENSE), mục 4.

Yêu cầu: Claude Code, `git`, Python 3.8+ (lệnh `python3` có trong PATH) cho hook. PyYAML không bắt buộc.

Trong Claude Code:

```
/plugin marketplace add AnhTuanHoang/meomeo-builder
/plugin install sdlc-builder@meomeo-builder
```

Hoặc từ terminal — `--scope project` ghi vào `.claude/settings.json` của dự án (nên dùng, dự án khác không tốn context):

```bash
claude plugin marketplace add AnhTuanHoang/meomeo-builder
claude plugin install sdlc-builder@meomeo-builder --scope project
```

Khởi động lại Claude Code, mở dự án rồi chạy `/sdlc-builder:init`.

`meomeo-builder` là tên marketplace (repo), `sdlc-builder` là tên plugin — mọi command có dạng `/sdlc-builder:<tên>`.

### Cài cho team

`/sdlc-builder:init` ghi sẵn cấu hình dưới đây vào `.claude/settings.json` của dự án; commit file này để thành viên mở dự án được Claude Code nhắc cài plugin. Thêm tay nếu không dùng `init`:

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

### Cập nhật / gỡ

```bash
claude plugin marketplace update meomeo-builder
claude plugin update sdlc-builder@meomeo-builder      # thêm --scope project nếu cài ở phạm vi project
claude plugin uninstall sdlc-builder@meomeo-builder   # như trên
```

Khởi động lại Claude Code sau khi cập nhật.

## Cấu trúc

```
.claude-plugin/
  plugin.json            # manifest plugin
  marketplace.json       # marketplace (cài từ GitHub)
skills/                  # mỗi skill = 1 thư mục <tên>/SKILL.md
  # command (người dùng gọi /sdlc-builder:<tên>)
  init/                  # khung thư mục, profile, config, state, memory, CLAUDE.md, settings
  plan/  design/ (+ ui.md)  qa/  implement/  test/  review/  release/  status/  pm/  create-flow/  add-command/
  memory/                # SSOT decisions.md / patterns.md (cũng tự kích hoạt theo từ khóa)
  # nội bộ (không hiện trong menu) — 1 skill, các phần là file tham chiếu đọc khi cần
  sdlc-core/             # SKILL.md (quy tắc lõi) + state.md, gates.md, stack-detect.md, stacks.md,
                         # codebase-analysis.md, traceability.md, doc-writing.md
agents/                  # ✅ 9 subagent — mỗi file <tên>.md là 1 agent
hooks/hooks.json         # ✅ hook chung: khóa baseline, agent chỉ đọc, chặn file bí mật, context, health check + tự sửa
scripts/                 # ✅ script Python của hook (chỉ thư viện chuẩn) + test_hooks.py; md2xlsx.py (export, cần openpyxl)
output-styles/           # mỗi file <tên>.md là 1 output style
templates/               # ✅ 30 template: requirements/ design/ test/ review/ release/ iteration/ common/ pm/ — bảng ánh xạ: skills/sdlc-core/doc-writing.md
flows/                   # ✅ các bước của command (YAML): init, adopt, plan, design, qa, implement, test, security — schema: flows/README.md; dự án ghi đè / thêm ở .sdlc/flows/
workflows/               # (dự phòng) Workflow script .js của Claude Code — chưa dùng
methodologies/           # ✅ pha & gate: v-model.yaml, waterfall.yaml, hybrid.yaml, agile.yaml
project-types/           # ✅ ghi đè pha / tiêu chí theo loại dự án: feature, maintenance, migration, mvp (greenfield = không ghi đè; mvp = bỏ design + qa)
```

Lưu ý: trong `agents/`, `output-styles/` **mọi file `.md` đều được load** — không đặt README ở đó.

### Dự kiến nội dung

| Thư mục | Nội dung | Dùng bởi |
|---|---|---|
| `skills/` | `plan`, `design`, `qa`, `implement`, `test`, `review`, `release`, `status`, `pm` | người dùng gọi `/sdlc-builder:*` |
| `agents/` | `requirements-analyst` (phân tích yêu cầu), `designer`, `qa-engineer` (thiết kế test), `implementer` (code từng task, context riêng), `tester` (chạy test, điền kết quả), `reviewer` (chỉ đọc), `release-manager` | skill tương ứng giao việc cho agent |
| `hooks/` | `SessionStart`: nạp pha hiện tại; `Stop`: nhắc cập nhật trạng thái / gate; `PreToolUse`: bảo vệ tài liệu đã được duyệt (baseline) khỏi bị sửa ngoài pha | tự động |
| `output-styles/` | `sdlc-docs`: văn phong tài liệu chính thức (vi/ja/en), bảng biểu, đánh số mục; `sdlc-report`: báo cáo tiến độ ngắn gọn | người dùng chọn qua `/output-style` |
| `templates/` | `requirements/` (SRS, 要件定義書), `design/` (基本設計, 詳細設計, ADR), `test/` (test plan, test case, test report), `release/` (release note, checklist triển khai), `review/` (checklist review theo pha) | các skill |
| `workflows/` | `review-parallel`: review 1 đầu ra theo nhiều góc nhìn song song; `implement-batch`: implement nhiều task độc lập song song | `review`, `implement` khi việc lớn |
| `methodologies/` | Danh sách pha, đầu vào/đầu ra mỗi pha, gate, cặp design↔test (V-Model). Dự án tự định nghĩa: `.sdlc/methodologies/<tên>.yaml` + `base:` ([gates.md](skills/sdlc-core/gates.md#methodology-của-dự-án)) | mọi skill, `status` |
| `project-types/` | Pha bỏ / được bỏ, tiêu chí thêm / thay theo loại dự án — áp lên methodology | gate, `review`, `status` |

## Chạy thử khi phát triển

```bash
claude plugin validate .
python3 scripts/test_hooks.py      # test hook
python3 scripts/test_flows.py      # kiểm tra flows/*.yaml
python3 scripts/test_flows.py --project <dự án>   # methodology, flow, command riêng của dự án
python3 scripts/gate_check.py [pha] --root <dự án>  # gate tất định của một pha
python3 scripts/trace_check.py check --root <dự án> # khoảng trống truy vết
python3 scripts/junit_report.py run --root <dự án>     # chạy test thật, lưu kết quả cho gate; `cases`: từng test case
python3 scripts/cr_check.py check CR-001 --root <dự án> # CR còn sót tài liệu / test / TASK nào
python3 scripts/spec_check.py fields|code|files --root <dự án> # trường khớp giữa các bảng · tài liệu khớp code · code thuộc TASK
python3 scripts/rules.py [file] --root <dự án>      # rule tĩnh của pack, import boundary (--deadcode: dead code)
python3 scripts/formal_sync.py check --root <dự án> # mô hình TLA+ lệch so với code
python3 scripts/decision.py list --root <dự án>     # nhật ký quyết định Claude tự đưa ra
python3 scripts/impact.py --run --root <dự án>      # thay đổi chưa commit → nơi gọi → test phủ → chạy
python3 scripts/repro.py <báo cáo review> --root <dự án>  # liệt kê lệnh repro của phát hiện critical / major; thêm --run <mã> để chạy
claude --plugin-dir .
# trong Claude Code:
/sdlc-builder:init
```

## Commands

| Command | Pha / mục đích |
|---|---|
| `/sdlc-builder:init` | Khởi tạo dự án |
| `/sdlc-builder:plan` | Planning + yêu cầu |
| `/sdlc-builder:design [basic\|detail\|ui …]` | Thiết kế; `ui` = màn hình, design token, Figma / Penpot (MCP), so code với thiết kế |
| `/sdlc-builder:qa [mức] [mutants]` | Thiết kế test case, test script (kỹ thuật example / property / snapshot / fuzz); `mutants` = bổ sung case cho mutant sống |
| `/sdlc-builder:implement [TASK-xxx\|next\|all\|breakdown]` | Code + unit test theo task |
| `/sdlc-builder:test [mức]` | Chạy test, điền kết quả, bug report; mutation / fuzz khi bật trong config |
| `/sdlc-builder:review [pha\|file\|ID]` | Review + gate + duyệt baseline |
| `/sdlc-builder:release [phiên bản]` | Release note, triển khai, rollback, retro · `uat`: bản UAT trung gian kèm release note · `close <phiên bản>`: chốt version, archive, chu kỳ mới / đổi loại dự án |
| `/sdlc-builder:status [flow]` | Tiến độ, cảnh báo, bước tiếp; `flow` = sơ đồ toàn bộ pha + vị trí hiện tại |
| `/sdlc-builder:create-flow <command>` | Sửa bước của command cho dự án (bỏ / đổi / thêm) → `.sdlc/flows/<command>.yaml` |
| `/sdlc-builder:add-command <tên>` | Thêm command riêng của dự án (`/<tên>`), tùy chọn gắn thành pha của methodology |
| `/sdlc-builder:memory [record\|search\|merge\|migrate\|sync\|lessons]` | Bộ nhớ SSOT |
| `/sdlc-builder:security [deps\|sast\|secret\|agentic\|dast [URL]]` | Kiểm tra bảo mật: dependency (osv-scanner), source (semgrep), secret (trivy), app đang chạy (nuclei), hệ agentic (review theo OWASP ASI, chấm AIVSS) → báo cáo, BUG, gate |
| `/sdlc-builder:trace [check\|update\|rebuild\|<ID>]` | Ma trận truy vết: khoảng trống, bao phủ, chuỗi của một ID |
| `/sdlc-builder:analyze [overview\|source-tree\|impact <thay đổi>]` | Hiện trạng codebase có sẵn, cây source, phân tích ảnh hưởng |
| `/sdlc-builder:adopt [source-tree\|map\|inventory\|reconcile\|security\|gap-plan\|docs\|tests\|baseline] [module]` | Một lần, sau `init`, cho hệ thống đã có: cây source, bản đồ theo stack, đối chiếu tài liệu cũ với code, quét bảo mật, kế hoạch xử lý gap, tài liệu hiện trạng `[as-is]`, test giữ hành vi, baseline |
| `/sdlc-builder:migrate-plan [inventory\|mapping\|strategy\|verify\|cutover]` | Kế hoạch migration (`docs/migration/`) |
| `/sdlc-builder:export <file.md\|thư mục> [--slides html\|pptx] [--template ...]` | Xuất Markdown → slide (HTML / `.pptx`) để trình bày báo cáo tuần, increment review, release note...; hoặc → `.xlsx` theo template dự án (`office.template_dir`) (không có → style mặc định); vẽ lại wireframe / sơ đồ bằng ô Excel hoặc handoff cho Claude in Excel |
| `/sdlc-builder:pm [schedule\|issue\|risk\|qa\|defect\|report]` | PM: WBS + ước lượng, issue, rủi ro, Q&A khách hàng, defect list, báo cáo tuần (進捗報告書) |

## Chất lượng test

Cấu hình trong `.sdlc/config.yaml` → `test:` (mẫu: `skills/init/config.template.yaml`); thư viện / lệnh theo stack ở mục **Kỹ thuật test** của pack.

| Khóa | Mặc định | Tác dụng |
|---|---|---|
| `strategy` | `pyramid` | `trophy`: ưu tiên integration / E2E với DB thật; IT ghi `covers: <file\|thư mục/\|glob>` → hook health check tính là đã có test |
| `techniques` | `[property, snapshot]` | kỹ thuật qa-engineer được chọn cho cột **Kỹ thuật** của test spec |
| `mutation.enabled` | `false` | **người dùng tự bật** — bước mutation trong `/sdlc-builder:test` (unit / integration, code thay đổi); `threshold > 0` → thành tiêu chí gate |
| `fuzz.enabled` | `false` | **người dùng tự bật** — chạy case Kỹ thuật `fuzz` (parser, import, API public), crash → BUG + corpus |

### Bất biến + TLA+ cho logic phức tạp (thiết kế chi tiết)

DD có state machine, điều kiện chồng chéo, retry, đồng thời, duyệt nhiều bước → designer đề xuất module cần mô hình (`formal.tla.confirm: true` — mặc định — người dùng duyệt danh sách; `false` — designer tự quyết), rồi viết **bất biến (INV-xxx) trước**, rồi mô hình `models/<module>.tla` + `.cfg` (+ `.reach.cfg`: trạng thái phải đạt được). Bước `model-check` của `/sdlc-builder:design detail` chạy `scripts/tla_check.py`:

- runner `statechart` (pstack — đường lỗi ngắn nhất cho từng luật vỡ, sơ đồ Mermaid; cần Node ≥ 22.18 + `mise`) hoặc `tlc` (`tla2tools.jar` + java) — `config.formal.tla.*`.
- Counterexample → designer sửa DD / mô hình (không nới bất biến), ghi bảng Counterexample `CE-n` → qa viết test `model` chạy lại đường lỗi trên code + test property cho mỗi INV.
- Gate design-detail: `result.json` `ok` và `sha256` khớp mô hình hiện tại.
- Ví dụ chạy được: [`examples/tla/booking/`](examples/tla/booking/README.md). Hướng dẫn đầy đủ: [USER-GUIDE.vi.md](USER-GUIDE.vi.md) mục A5b.

Harness E2E: nếu đã cài pstack, `/pstack:create-verification-skill` sinh skill `verify-<app>` để ghi vào `skills:` của pack dự án.

## Bảo mật

`scripts/security_scan.py` chạy tool có sẵn, gom về một định dạng ở `test-design/test-reports/security/`; cấu hình ở `.sdlc/config.yaml` → `security:`. Tool tự cài, thiếu tool nào → loại đó báo `missing`, không tính là sạch.

| Loại | Tool | Ghi chú |
|---|---|---|
| `deps` | osv-scanner v2 | gửi tên + phiên bản package tới osv.dev |
| `sast` | semgrep | tải rule từ semgrep.dev, không gửi code |
| `secret` | trivy | bỏ qua file bị `.gitignore` |
| `dast` | nuclei | chỉ localhost hoặc host trong `security.dast.allow_hosts`; payload tấn công chỉ khi `active: true` |

Hệ có AI agent → `agentic`: reviewer tìm đường khai thác (prompt injection → tool, memory, MCP...) theo [checklist chung](skills/security/agentic.md) + pack của framework, chấm điểm bằng `scripts/aivss.py`. Có sẵn pack `maf` (Microsoft Agent Framework, Python); framework khác → tạo pack / skill của dự án.

Gate: còn phát hiện critical / major → chặn từ pha implement; **release** cần `security.required` (mặc định `[deps, sast]`) đã quét trên đúng code hiện tại — dự án nâng cấp từ 0.1.4 chưa muốn áp dụng → đặt `required: []`.
