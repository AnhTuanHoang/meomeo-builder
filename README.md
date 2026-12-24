# sdlc-builder — SDLC Framework plugin cho Claude Code

Plugin dựng và vận hành quy trình phát triển phần mềm theo 3 trục độc lập:
**methodology** (Agile / Waterfall / V-Model) × **loại dự án** (greenfield / feature / maintenance / migration) × **stack** (tự phát hiện).

**Hướng dẫn sử dụng / training: [USER-GUIDE.md](USER-GUIDE.md)** (xem quy trình trong dự án: `/sdlc-builder:status flow`).

Lộ trình và các việc cần làm: [ROADMAP.md](ROADMAP.md). Lưu ý, giới hạn: [NOTES.md](NOTES.md). Việc cần làm tiếp: [NEXT-STEPS.md](NEXT-STEPS.md).

## Cấu trúc

```
.claude-plugin/
  plugin.json            # manifest plugin
  marketplace.json       # marketplace nội bộ (cài từ GitLab)
skills/                  # mỗi skill = 1 thư mục <tên>/SKILL.md
  # command (người dùng gọi /sdlc-builder:<tên>)
  init/                  # khung thư mục, profile, config, state, memory, CLAUDE.md, settings
  plan/  design/ (+ ui.md)  qa/  implement/  test/  review/  release/  status/  pm/
  memory/                # SSOT decisions.md / patterns.md (cũng tự kích hoạt theo từ khóa)
  # nội bộ (không hiện trong menu) — 1 skill, các phần là file tham chiếu đọc khi cần
  sdlc-core/             # SKILL.md (quy tắc lõi) + state.md, gates.md, stack-detect.md, stacks.md,
                         # codebase-analysis.md, traceability.md, doc-writing.md
agents/                  # ✅ 9 subagent — mỗi file <tên>.md là 1 agent
hooks/hooks.json         # ✅ hook chung: khóa baseline, agent chỉ đọc, chặn file bí mật, context, health check + tự sửa
scripts/                 # ✅ script Python của hook (chỉ thư viện chuẩn) + test_hooks.py; md2xlsx.py (export, cần openpyxl)
output-styles/           # mỗi file <tên>.md là 1 output style
templates/               # ✅ 30 template: requirements/ design/ test/ review/ release/ iteration/ common/ pm/ — bảng ánh xạ: skills/sdlc-core/doc-writing.md
flows/                   # ✅ các bước của command (YAML): init, plan, design, qa, implement, test — schema: flows/README.md
workflows/               # (dự phòng) Workflow script .js của Claude Code — chưa dùng
methodologies/           # ✅ pha & gate: v-model.yaml, waterfall.yaml, hybrid.yaml, agile.yaml
project-types/           # ✅ ghi đè pha / tiêu chí theo loại dự án: feature, maintenance, migration, mvp (greenfield = không ghi đè; mvp = bỏ design + qa)
```

Lưu ý: trong `agents/`, `output-styles/` **mọi file `.md` đều được load** — không đặt README ở đó.

### Dự kiến nội dung

| Thư mục | Nội dung | Dùng bởi |
|---|---|---|
| `skills/` | `plan`, `design`, `qa`, `implement`, `test`, `review`, `release`, `status`, `pm` | người dùng gọi `/sdlc-builder:*` |
| `agents/` | `planner` (phân tích yêu cầu), `designer`, `qa-engineer` (thiết kế test), `implementer` (code từng task, context riêng), `tester` (chạy test, điền kết quả), `reviewer` (chỉ đọc), `release-manager` | skill tương ứng giao việc cho agent |
| `hooks/` | `SessionStart`: nạp pha hiện tại; `Stop`: nhắc cập nhật trạng thái / gate; `PreToolUse`: bảo vệ tài liệu đã được duyệt (baseline) khỏi bị sửa ngoài pha | tự động |
| `output-styles/` | `sdlc-docs`: văn phong tài liệu chính thức (vi/ja/en), bảng biểu, đánh số mục; `sdlc-report`: báo cáo tiến độ ngắn gọn | người dùng chọn qua `/output-style` |
| `templates/` | `requirements/` (SRS, 要件定義書), `design/` (基本設計, 詳細設計, ADR), `test/` (test plan, test case, test report), `release/` (release note, checklist triển khai), `review/` (checklist review theo pha) | các skill |
| `workflows/` | `review-parallel`: review 1 đầu ra theo nhiều góc nhìn song song; `implement-batch`: implement nhiều task độc lập song song | `review`, `implement` khi việc lớn |
| `methodologies/` | Danh sách pha, đầu vào/đầu ra mỗi pha, gate, cặp design↔test (V-Model) | mọi skill, `status` |
| `project-types/` | Pha bỏ / được bỏ, tiêu chí thêm / thay theo loại dự án — áp lên methodology | gate, `review`, `status` |

## Yêu cầu

- Claude Code, Python 3.8+ (lệnh `python3` có trong PATH) cho hook. PyYAML không bắt buộc.

## Chạy thử khi phát triển

```bash
claude plugin validate .
python3 scripts/test_hooks.py      # test hook
python3 scripts/test_flows.py      # kiểm tra flows/*.yaml
claude --plugin-dir .
# trong Claude Code:
/sdlc-builder:init
```

## Cài cho team

```
/plugin marketplace add https://gitlab.sojitz-ti.vn/tuanha/sdlc-framework-builder.git
/plugin install sdlc-builder@sojitz-ti-sdlc
```

## Commands

| Command | Pha / mục đích |
|---|---|
| `/sdlc-builder:init` | Khởi tạo dự án |
| `/sdlc-builder:plan` | Planning + yêu cầu |
| `/sdlc-builder:design [basic\|detail\|ui …]` | Thiết kế; `ui` = màn hình, design token, Figma (MCP), so code với thiết kế |
| `/sdlc-builder:qa [mức]` | Thiết kế test case, test script |
| `/sdlc-builder:implement [TASK-xxx\|next\|all\|breakdown]` | Code + unit test theo task |
| `/sdlc-builder:test [mức]` | Chạy test, điền kết quả, bug report |
| `/sdlc-builder:review [pha\|file\|ID]` | Review + gate + duyệt baseline |
| `/sdlc-builder:release [phiên bản]` | Release note, triển khai, rollback, retro · `uat`: bản UAT trung gian kèm release note · `close <phiên bản>`: chốt version, archive, chu kỳ mới / đổi loại dự án |
| `/sdlc-builder:status [flow]` | Tiến độ, cảnh báo, bước tiếp; `flow` = sơ đồ toàn bộ pha + vị trí hiện tại |
| `/sdlc-builder:memory [record\|search\|merge\|migrate\|sync\|lessons]` | Bộ nhớ SSOT |
| `/sdlc-builder:trace [check\|update\|rebuild\|<ID>]` | Ma trận truy vết: khoảng trống, bao phủ, chuỗi của một ID |
| `/sdlc-builder:analyze [overview\|impact <thay đổi>]` | Hiện trạng codebase có sẵn, phân tích ảnh hưởng |
| `/sdlc-builder:migrate-plan [inventory\|mapping\|strategy\|verify\|cutover]` | Kế hoạch migration (`docs/migration/`) |
| `/sdlc-builder:export <file.md\|thư mục> [--slides html\|pptx] [--template ...]` | Xuất Markdown → slide (HTML / `.pptx`) để trình bày báo cáo tuần, increment review, release note...; hoặc → `.xlsx` theo template dự án (`office.template_dir`) (không có → style mặc định); vẽ lại wireframe / sơ đồ bằng ô Excel hoặc handoff cho Claude in Excel |
| `/sdlc-builder:pm [schedule\|issue\|risk\|qa\|defect\|report]` | PM: WBS + ước lượng, issue, rủi ro, Q&A khách hàng, defect list, báo cáo tuần (進捗報告書) |

Tất cả mới viết xong, **chưa chạy thử trong phiên thật** — xem [NOTES.md](NOTES.md).
