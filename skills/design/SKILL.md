---
name: design
description: Pha thiết kế — thiết kế cơ bản (kiến trúc, màn hình / UI, DB, API, message, phân quyền), chi tiết (module, xử lý), ADR; thiết kế giao diện, Figma / Penpot (design ui). Dùng khi người dùng gọi /sdlc-builder:design.
disable-model-invocation: true
argument-hint: "[basic | screen | detail | ui <spec|import|mockup|tokens|check> | model-sync] [INC-xxx | REQ-xxx | SCR-xxx | url ...]"
---

# /sdlc-builder:design

**Thứ tự bước: `.sdlc/flows/design.yaml` của dự án nếu có (ghép với flow plugin khi có `extends`), không thì `${CLAUDE_PLUGIN_ROOT}/flows/design.yaml`** — đọc flow và thực hiện lần lượt từng bước (quy tắc: `${CLAUDE_PLUGIN_ROOT}/flows/README.md`). Các mục dưới đây là chi tiết của từng bước (`self#...` trong flow).

Áp dụng thủ tục mở đầu / kết thúc của [`sdlc-core`](../sdlc-core/SKILL.md). Pha: `design-basic` / `design-detail` (waterfall, hybrid, v-model), `design-screen` (hybrid) hoặc `design` (agile).

## 1. Xác định phạm vi

- `basic` / `screen` / `detail` từ `$ARGUMENTS`; không có → theo `current_phase` trong state.
- `hybrid`: `basic` = **BD nền** một lần (kiến trúc, quy ước chung, danh sách chức năng BD-xxx, danh sách + sơ đồ chuyển màn hình, DB mức bảng cho dữ liệu nền, message chung, vai trò) — **không** viết đặc tả SCR. `screen` = BD của một increment (đặc tả SCR, API, thêm message / quyền / bảng / cột vào sổ dùng chung). `screen` / `detail` làm theo increment, các increment chạy chồng lấn ([gates.md](../sdlc-core/gates.md)): `design screen INC-03` được chạy trong khi INC-01 đang `implement`.
- `ui <thao tác>` → chỉ làm phần giao diện theo [ui.md](ui.md) (không qua bước 3–4), rồi tới bước 5.
- Danh sách REQ: từ `$ARGUMENTS`, mặc định toàn bộ REQ của pha plan (agile: các story trong sprint hiện tại).
- Pha design nằm trong `skippable` của loại dự án (`project-types/<project_type>.yaml`, ví dụ maintenance sửa nhỏ) → hỏi người dùng có bỏ qua design không.
- Đầu vào: tài liệu yêu cầu đã duyệt; thiết kế cơ bản đã duyệt (khi làm detail); `docs/system-overview/` (feature/maintenance/migration — chưa có thì chạy [`codebase-analysis`](../sdlc-core/codebase-analysis.md)).

## 2. Thiết kế màn hình (nếu có UI)

`basic` (hybrid: `screen`) + `stack.app_type` có UI (web, fullstack, mobile) + phạm vi có màn hình → làm phần giao diện theo [ui.md](ui.md) **ở phiên chính** (cần MCP của công cụ thiết kế):
- `ui.tool: figma` | `penpot` → thao tác `import`; sau đó `tokens` nếu chưa có design token.
- `ui.tool: none` → thao tác `spec`.

Kết quả (SCR-xxx) đưa vào đầu vào của bước 3.

## 3. Thiết kế

Giao cho agent `designer`. Prompt gồm: REQ trong phạm vi, cấp thiết kế, stack, hiện trạng, danh sách SCR, ADR liên quan trong `docs/adr/`, Quy ước chung của thiết kế cơ bản, pattern trong `patterns.md`, nơi ghi, `ids.basic_design` / `ids.detail_design`, quy tắc [`doc-writing`](../sdlc-core/doc-writing.md).

Nơi ghi:
- `basic` → `docs/02-basic-design/` (kiến trúc, DB, API, tích hợp; màn hình đã ở `screens/`).
- `screen` (hybrid) → `screens/SCR-xxx-*.md` của increment; sổ dùng chung (`message-list.md`, `permission-matrix.md`, `db-design.md`, `api-spec.md`) chỉ **thêm** mục — sửa / xoá mục increment khác đã dùng → CR. Không sửa `basic-design.md` (BD nền, đã khóa); cần thêm chức năng / màn hình mới → CR.
- `detail` → `docs/03-detail-design/` (module, class, xử lý, xử lý lỗi); v-model thêm `docs/04-module-design/` cho thiết kế mức module/unit.
- `agile` → `docs/design/`.
- `migration` → thêm [`migrate-plan`](../migrate-plan/SKILL.md) phần `mapping` (chi tiết) và `strategy`.

### Chọn DD cần mô hình (detail, `config.formal.tla.enabled`)

Trước khi viết DD, giao `designer` ở chế độ **chỉ đề xuất** (không ghi file): đọc REQ / BD / SCR trong phạm vi, trả bảng mỗi module — `model` (có / không) + lý do một dòng theo tiêu chí trong `agents/designer.md`:

```
Mô hình TLA+ đề xuất:
  ✅ DD-005 Duyệt đặt phòng — 2 người cùng gửi, duyệt / từ chối / huỷ đan xen
  ✅ DD-009 Batch gửi thông báo — retry, timeout
  ⏭ DD-001..004, DD-006..008 — CRUD / tra cứu
```

- `config.formal.tla.confirm: true` (mặc định) → hiện bảng, **hỏi người dùng** (AskUserQuestion, multiSelect các module được đề xuất ✅ + "thêm module khác"). Người dùng bỏ / thêm module → quyết định cuối là của người dùng. Chạy không tương tác → dùng đề xuất, ghi rõ đã giả định.
- `false` → dùng đề xuất của designer, không hỏi; vẫn in bảng trong báo cáo.
- `tla_plan` (module, có / không, lý do, người quyết định: `user:<tên>` / `designer`, ngày) → ghi vào dòng **Quyết định** mục 8 của từng DD (bước design-detail) và một dòng `tla-scope` vào `.sdlc/history.log`. Bước design-detail làm **đúng** theo `tla_plan`: module `không` → mục 8 ghi "Không áp dụng — <lý do>", không viết mô hình.
- Hybrid: chọn theo increment đang làm. DD đã duyệt muốn thêm / bỏ mô hình → CR.

### Mô hình TLA+ (detail, `config.formal.tla.enabled`)

Designer viết bất biến (mục 8 template DD) **trước**, rồi mô hình `models/<module>.tla` + `.cfg` (+ `.reach.cfg`) cạnh DD — quy tắc ở `agents/designer.md`. Bước **model-check** (phiên chính, designer không có Bash):

1. `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/tla_check.py <thư mục models/ của DD trong phạm vi> --root .` — runner theo `config.formal.tla.runner`:
   - `statechart` (skill statechart của pstack, tự tìm bản mới nhất trong cache plugin): mỗi luật vỡ có **đường lỗi ngắn nhất riêng** (bỏ luật đã vỡ, chạy lại TLC cho các luật còn lại), `report.md` theo từng bước, sơ đồ trạng thái Mermaid `<module>.chart.mmd` (có `<module>.view.ts` → nhãn câu thường thay giá trị TLA+). Không gọi skill qua tool `Skill` (skill tắt model invocation) — chỉ chạy script của nó.
   - `tlc` (`tla2tools.jar` + java): chạy TLC riêng cho từng invariant để có counterexample của mọi luật vỡ; không có sơ đồ.
   - Script ghi cạnh spec: `<module>.result.json` (luật vỡ / đúng / chưa kiểm, trạng thái không đạt được, `sha256` của `.tla` + `.cfg` + `.reach.cfg`), `<module>.report.md`.
2. Exit `0` → điền dòng "Kết quả TLC" của DD (ngày, runner, pass), có `chart.mmd` → chèn sơ đồ vào mục 7 (khối `mermaid`).
3. Exit `1` → giao lại `designer` kèm `report.md`: mỗi luật vỡ là counterexample (sửa DD hoặc mô hình, ghi bảng Counterexample — không nới bất biến); `unreachable` → mô hình không tới trạng thái đó (sửa mô hình / `.reach.cfg`); `not_checked` → thu nhỏ phạm vi. Chạy lại tới khi pass, tối đa `review.max_rounds` vòng → hỏi người dùng.
4. Exit `2` (thiếu runner, thiếu `.cfg`, TLC lỗi cú pháp) → lỗi cú pháp giao lại `designer`; thiếu runner → hỏi người dùng: cài pstack (cần Node ≥ 22.18 + `mise`), hoặc đặt `formal.tla.tla2tools`; người dùng chọn bỏ qua → ghi `gate_override` lý do vào `.sdlc/history.log`, DD ghi "chưa kiểm".

### Đồng bộ mô hình (`model-sync`)

Mô hình mô tả thiết kế; code thay đổi sau đó có thể làm mô hình **pass mà không còn đúng** — trường hợp nguy hiểm nhất vì trông như đã chứng minh. Implement ghi phạm vi code mỗi mô hình bao phủ (`formal_sync.py record-task`); `formal_sync.py check` (và dòng `formal-drift` của `gate_check`: implement / test cảnh báo, release chặn) báo file đã đổi sau lần đồng bộ.

1. `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/formal_sync.py check --json` → mô hình lệch + file đổi + ngày đồng bộ cuối; `git log -p --since <ngày> -- <file>` lấy diff.
2. Giao `designer` (kèm DD mục 8, mô hình, diff) phân loại **từng** mô hình:
   - **Không đổi hành vi** mà mô hình mô tả (refactor, log, đổi tên) → `formal_sync.py confirm <model>`.
   - **Hành vi đổi có chủ đích** (có REQ / CR / BUG làm căn cứ) → CR cho DD; sửa bảng Hành động / Bất biến + mô hình theo DD **từ code**, không theo kết quả muốn có; `tla_check.py` pass → `confirm`. Không nới / bỏ bất biến nếu chưa có quyết định của người dùng.
   - **Code trái mô hình** (bước bị gộp / tách khác mô hình, thiếu kiểm tra mà bất biến cần) → BUG kèm action và INV bị ảnh hưởng; không `confirm`.
3. Mỗi phân loại một dòng `decision.py add design-model-sync ...`; người dùng xác nhận trước khi `confirm` hay tạo CR.

## 4. Quyết định kiến trúc

Agent đề xuất ADR → hiển thị cho người dùng chọn phương án → ghi `docs/adr/ADR-xxx.md`. ADR là nơi chính thức, không ghi DEC (trừ khi thuộc [Khi nào ghi DEC](../memory/SKILL.md#khi-nào-ghi-dec)).
Quy tắc chung toàn hệ thống (định dạng ngày giờ, đa ngôn ngữ, xử lý lỗi, log...) → mục Quy ước chung của thiết kế cơ bản, không ghi DEC.

## 5. Kết thúc

- `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/spec_check.py fields`: một trường ghi khác nhau giữa DB / API / màn hình / DD / check spec → sửa cho khớp trước khi review; khác có chủ đích → `[khác: lý do]` trên dòng đó. Để máy nối được: cột Đích / Nguồn ghi `bảng.cột`, tên hạng mục giống nhau giữa đặc tả SCR, DD và check spec.
- State: pha design → `in-review`, `outputs` (hybrid `screen` / `detail`: `increments[].phases` của increment đó).
- [`traceability`](../sdlc-core/traceability.md) add: BD/DD/SCR vào dòng REQ; check → REQ chưa có thiết kế.
- Bước tiếp: `/sdlc-builder:review design` (hybrid: `review design screen INC-xx` / `review design detail INC-xx`). V-Model: song song `/sdlc-builder:qa system` (sau basic) hoặc `qa integration` + `qa unit` (sau detail).
