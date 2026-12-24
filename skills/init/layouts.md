# Khung thư mục theo methodology × loại dự án × stack

Layout cuối = **Chung** + **Methodology** + **Loại dự án** + **Source-code**. Tên thư mục dùng tiếng Anh, đánh số để giữ thứ tự phase; nội dung README theo `docs_lang`.

## Chung (mọi dự án)

```
docs/
  questions/               # câu hỏi Q-xxx của mọi pha, mỗi người một file <MÃ>.md — định dạng: skills/sdlc-core/questions.md
  adr/                     # Architecture Decision Records
  meeting-notes/
  change-requests/         # CR-xxx
  pm/                      # /sdlc-builder:pm — wbs.md, issue-log.md, risk-register.md, client-qa.md, defect-list.md, reports/
  dev/                     # tài liệu sống cho dev: code-conventions.md, source-tree.md (/sdlc-builder:implement conventions | source-tree)
test-design/
  bugs/                    # BUG-xxx
  test-results/            # kết quả UT theo cá nhân: test-results/<tester>/ (không điền test spec chung)
.sdlc/                     # trạng thái của plugin (profile, config, state)
  memory/
    decisions.md           # SSOT quyết định — định dạng: skills/memory/formats.md
    patterns.md            # pattern, bài học kinh nghiệm
```

## Theo methodology

### agile

```
docs/
  backlog/                 # epic, user story + acceptance criteria
  sprints/                 # sprint plan, review, retro (sprint-01/, sprint-02/...)
  design/                  # thiết kế nhẹ: kiến trúc, API, DB
test-design/
  acceptance/              # test theo acceptance criteria của từng story
  regression/
```

### waterfall

```
docs/
  01-requirements/         # SRS, use case, yêu cầu phi chức năng
  02-basic-design/         # thiết kế cơ bản (基本設計): kiến trúc, màn hình, DB, API
  03-detail-design/        # thiết kế chi tiết (詳細設計): module, class, xử lý
  05-release/              # release note, hướng dẫn triển khai, bàn giao
test-design/
  test-plan/
  test-cases/
  test-reports/
```

### hybrid

Như **waterfall**, thêm:

```
docs/
  iterations/              # increment-plan.md + INC-01/, INC-02/... (phạm vi, review/demo, kết quả)
```

### v-model

Mỗi phase thiết kế ghép cặp với một mức test (cùng số thứ tự ở hai bên):

```
docs/
  01-requirements/         ↔ test-design/01-acceptance-test/
  02-basic-design/         ↔ test-design/02-system-test/
  03-detail-design/        ↔ test-design/03-integration-test/
  04-module-design/        ↔ test-design/04-unit-test/
  05-release/
test-design/
  00-test-plan/
  01-acceptance-test/
  02-system-test/
  03-integration-test/
  04-unit-test/
  traceability-matrix.md   # requirement ↔ design ↔ test case
```

## Theo loại dự án

| Loại | Thêm |
|---|---|
| greenfield | `docs/architecture/` (kiến trúc tổng thể, chọn stack) |
| feature | `docs/features/` (mỗi tính năng 1 thư mục: impact-analysis; yêu cầu / thiết kế cập nhật vào thư mục chuẩn — [doc-writing](../sdlc-core/doc-writing.md)) |
| maintenance | `docs/issues/` (bug report, root cause, fix note), `docs/system-overview/` (hiểu hệ thống hiện tại) |
| migration | `docs/migration/` gồm `01-inventory/` (hệ thống cũ), `02-mapping/` (cũ → mới), `03-strategy/` (big-bang / strangler, cutover, rollback), `04-verification/` (so sánh kết quả cũ vs mới) |

## Source-code

Chỉ tạo khi repo **chưa có code**. Repo đã có code → không tạo, `paths.source` trỏ tới thư mục hiện có.

| Stack dự kiến | Khung |
|---|---|
| Chỉ backend hoặc chỉ frontend | `source-code/` (scaffold framework vào đây) |
| Fullstack (web + API) | `source-code/backend/`, `source-code/frontend/` |
| Có mobile | thêm `source-code/mobile/` |
| Cần hạ tầng / triển khai | `infra/` (docker, CI/CD, IaC) |
| migration | `source-code/` cho hệ thống **mới**; code cũ giữ nguyên chỗ (hoặc `legacy/` nếu người dùng muốn tách) |

README của `source-code/` (hoặc từng thư mục con) ghi: stack, lệnh scaffold đề xuất, lệnh build/test/lint.
