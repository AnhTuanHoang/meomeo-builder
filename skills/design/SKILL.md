---
name: design
description: Pha thiết kế — thiết kế cơ bản (kiến trúc, màn hình / UI, DB, API, message, phân quyền), chi tiết (module, xử lý), ADR; thiết kế giao diện và Figma (design ui). Dùng khi người dùng gọi /sdlc-builder:design.
disable-model-invocation: true
argument-hint: "[basic | screen | detail | ui <spec|from-figma|tokens|check>] [INC-xxx | REQ-xxx | SCR-xxx | url ...]"
---

# /sdlc-builder:design

**Thứ tự bước: `${CLAUDE_PLUGIN_ROOT}/flows/design.yaml`** — đọc flow và thực hiện lần lượt từng bước (quy tắc: `${CLAUDE_PLUGIN_ROOT}/flows/README.md`). Các mục dưới đây là chi tiết của từng bước (`self#...` trong flow).

Áp dụng thủ tục mở đầu / kết thúc của [`sdlc-core`](../sdlc-core/SKILL.md). Pha: `design-basic` / `design-detail` (waterfall, hybrid, v-model), `design-screen` (hybrid) hoặc `design` (agile).

## 1. Xác định phạm vi

- `basic` / `screen` / `detail` từ `$ARGUMENTS`; không có → theo `current_phase` trong state.
- `hybrid`: `basic` = **BD nền** một lần (kiến trúc, quy ước chung, danh sách chức năng BD-xxx, danh sách + sơ đồ chuyển màn hình, DB mức bảng cho dữ liệu nền, message chung, vai trò) — **không** viết đặc tả SCR. `screen` = BD của một increment (đặc tả SCR, API, thêm message / quyền / bảng / cột vào sổ dùng chung). `screen` / `detail` làm theo increment, các increment chạy chồng lấn ([gates.md](../sdlc-core/gates.md)): `design screen INC-03` được chạy trong khi INC-01 đang `implement`.
- `ui <thao tác>` → chỉ làm phần giao diện theo [ui.md](ui.md) (không qua bước 3–4), rồi tới bước 5.
- Danh sách REQ: từ `$ARGUMENTS`, mặc định toàn bộ REQ của pha plan (agile: các story trong sprint hiện tại).
- Pha design nằm trong `skippable` của loại dự án (`project-types/<project_type>.yaml`, ví dụ maintenance sửa nhỏ) → hỏi người dùng có bỏ qua design không.
- Đầu vào: tài liệu yêu cầu đã duyệt; thiết kế cơ bản đã duyệt (khi làm detail); `docs/system-overview/` (feature/maintenance/migration — chưa có thì chạy [`codebase-analysis`](../sdlc-core/codebase-analysis.md)).

## 2. Thiết kế màn hình (nếu có UI)

`basic` (hybrid: `screen`) + `stack.app_type` có UI (web, fullstack, mobile) + phạm vi có màn hình → làm phần giao diện theo [ui.md](ui.md) **ở phiên chính** (cần MCP Figma):
- `ui.tool: figma` → thao tác `from-figma`; sau đó `tokens` nếu chưa có design token.
- Không có Figma → thao tác `spec`.

Kết quả (SCR-xxx) đưa vào đầu vào của bước 3.

## 3. Thiết kế

Giao cho agent `designer`. Prompt gồm: REQ trong phạm vi, cấp thiết kế, stack, hiện trạng, danh sách SCR, ADR liên quan trong `docs/adr/`, Quy ước chung của thiết kế cơ bản, pattern trong `patterns.md`, nơi ghi, `ids.basic_design` / `ids.detail_design`, quy tắc [`doc-writing`](../sdlc-core/doc-writing.md).

Nơi ghi:
- `basic` → `docs/02-basic-design/` (kiến trúc, DB, API, tích hợp; màn hình đã ở `screens/`).
- `screen` (hybrid) → `screens/SCR-xxx-*.md` của increment; sổ dùng chung (`message-list.md`, `permission-matrix.md`, `db-design.md`, `api-spec.md`) chỉ **thêm** mục — sửa / xoá mục increment khác đã dùng → CR. Không sửa `basic-design.md` (BD nền, đã khóa); cần thêm chức năng / màn hình mới → CR.
- `detail` → `docs/03-detail-design/` (module, class, xử lý, xử lý lỗi); v-model thêm `docs/04-module-design/` cho thiết kế mức module/unit.
- `agile` → `docs/design/`.
- `migration` → thêm [`migrate-plan`](../migrate-plan/SKILL.md) phần `mapping` (chi tiết) và `strategy`.

## 4. Quyết định kiến trúc

Agent đề xuất ADR → hiển thị cho người dùng chọn phương án → ghi `docs/adr/ADR-xxx.md`. ADR là nơi chính thức, không ghi DEC (trừ khi thuộc [Khi nào ghi DEC](../memory/SKILL.md#khi-nào-ghi-dec)).
Quy tắc chung toàn hệ thống (định dạng ngày giờ, đa ngôn ngữ, xử lý lỗi, log...) → mục Quy ước chung của thiết kế cơ bản, không ghi DEC.

## 5. Kết thúc

- State: pha design → `in-review`, `outputs` (hybrid `screen` / `detail`: `increments[].phases` của increment đó).
- [`traceability`](../sdlc-core/traceability.md) add: BD/DD/SCR vào dòng REQ; check → REQ chưa có thiết kế.
- Bước tiếp: `/sdlc-builder:review design` (hybrid: `review design screen INC-xx` / `review design detail INC-xx`). V-Model: song song `/sdlc-builder:qa system` (sau basic) hoặc `qa integration` + `qa unit` (sau detail).
