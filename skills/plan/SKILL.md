---
name: plan
description: Pha chuẩn bị — planning và lấy yêu cầu từ đầu vào thô (mô tả, file, ticket, biên bản họp) thành tài liệu yêu cầu có ID, phạm vi, milestone, câu hỏi còn mở. Dùng khi người dùng gọi /sdlc-builder:plan.
disable-model-invocation: true
argument-hint: "[đường dẫn file | link ticket | mô tả yêu cầu]"
---

# /sdlc-builder:plan

**Thứ tự bước: `.sdlc/flows/plan.yaml` của dự án nếu có (ghép với flow plugin khi có `extends`), không thì `${CLAUDE_PLUGIN_ROOT}/flows/plan.yaml`** — đọc flow và thực hiện lần lượt từng bước (quy tắc: `${CLAUDE_PLUGIN_ROOT}/flows/README.md`). Các mục dưới đây là chi tiết của từng bước (`self#...` trong flow).

Áp dụng thủ tục mở đầu / kết thúc của [`sdlc-core`](../sdlc-core/SKILL.md). Pha: `plan`.

## 1. Thu thập đầu vào

- Từ `$ARGUMENTS`: file (đọc), link (ticket qua MCP nếu có kết nối Jira/Backlog/GitLab; không có → xin người dùng dán nội dung), hoặc mô tả trực tiếp.
- Không có gì → hỏi người dùng nguồn yêu cầu.
- Tra memory (`memory` search): quyết định về phạm vi, thỏa thuận khách hàng, bài học từ dự án/vòng trước.

## 2. Bước đặc thù theo loại dự án

| Loại | Làm thêm trước khi viết yêu cầu |
|---|---|
| `greenfield` | Không có |
| `feature` | [`analyze`](../analyze/SKILL.md) `impact` → `docs/features/<tên>/impact-analysis.md` |
| `maintenance` | Tiếp nhận bug: hiện tượng, bước tái hiện, môi trường, mức độ, mã ticket khách hàng (nếu có) → `docs/issues/BUG-xxx.md`; thử tái hiện nếu có thể (lệnh/test), ghi kết quả |
| `migration` | [`migrate-plan`](../migrate-plan/SKILL.md) phần `inventory` → `docs/migration/01-inventory/`, `mapping` (sơ bộ) → `docs/migration/02-mapping/` (đã có thì dùng lại) |

## 3. Viết yêu cầu

Giao cho agent `requirements-analyst` (model theo `orchestration.models`). Prompt gồm: đầu vào, kết quả bước 2, methodology, project_type, nơi ghi, `ids.requirement`, quy tắc [`doc-writing`](../sdlc-core/doc-writing.md), cách ghi câu hỏi vào `docs/questions/` ([`questions`](../sdlc-core/questions.md)), mục memory liên quan.

Nơi ghi theo methodology:
- `waterfall` / `hybrid` / `v-model`: `docs/01-requirements/` — SRS (chức năng, phi chức năng, ràng buộc, giao diện ngoài) + `project-plan.md` (phạm vi, ngoài phạm vi, milestone, giả định, rủi ro).
- `agile`: `docs/backlog/` (epic, user story + acceptance criteria) + `docs/sprints/sprint-<iteration>/plan.md` (mục tiêu sprint, story được chọn).

Yêu cầu có giao diện → ghi chú màn hình dự kiến; đặc tả màn hình làm ở pha design (`/sdlc-builder:design basic` hoặc `design ui`).

## 4. Câu hỏi

Câu hỏi **không** nằm trong SRS / backlog — quản lý ở `docs/questions/` theo [`questions`](../sdlc-core/questions.md).
- Agent thêm câu hỏi `open` (pha `plan`, cột Liên quan = REQ) và ghi `(chờ Q-xxx)` tại chỗ trong tài liệu yêu cầu.
- Liệt kê các câu `open` cho người dùng: trả lời ngay được → ghi trả lời theo questions.md; cần hỏi khách hàng → giữ `open`, đề xuất hạn và người được hỏi; không cần cho pha này → `deferred` kèm người chịu trách nhiệm.

## 4b. Chia increment (`/sdlc-builder:plan increments`, chỉ `hybrid`)

Sau khi thiết kế cơ bản nền được duyệt:
1. Nhóm REQ/BD/SCR thành increment (ID `ids.increment`). Increment càng nhỏ thì càng cuốn chiếu được: muốn "BD xong màn hình nào thì DD + code màn hình đó" → mỗi increment **một màn hình** (hoặc nhóm màn hình gắn chặt, ví dụ danh sách + chi tiết). Ưu tiên phần nền tảng (đăng nhập, master data) và phần rủi ro cao trước.
2. Mỗi increment: phạm vi (REQ, BD, SCR), phụ thuộc (`depends_on` — chỉ phụ thuộc thật, vì nó chặn chạy song song), milestone, tiêu chí hoàn thành. Các increment chạy chồng lấn, không cần chờ increment trước xong.
3. Ghi `docs/iterations/increment-plan.md`, tạo `docs/iterations/INC-xx/`; hiển thị cho người dùng xác nhận → `state.increments`, `current_increment`.

## 5. Kết thúc

- State: `phases.plan` → `in-review`, `outputs`.
- [`traceability`](../sdlc-core/traceability.md) add: mỗi REQ một dòng.
- Bước tiếp: `/sdlc-builder:review plan`. V-Model: sau khi plan được duyệt có thể chạy song song `/sdlc-builder:qa acceptance` và `/sdlc-builder:design basic`.
