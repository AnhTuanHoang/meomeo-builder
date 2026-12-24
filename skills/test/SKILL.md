---
name: test
description: Pha kiểm thử — chạy test case/test script đã thiết kế theo mức, điền kết quả và bằng chứng, lập báo cáo test, tạo bug report. Không thiết kế test mới. Dùng khi người dùng gọi /sdlc-builder:test.
disable-model-invocation: true
argument-hint: "[unit | integration | system | acceptance] [TC-ID ...]"
---

# /sdlc-builder:test

**Thứ tự bước: `${CLAUDE_PLUGIN_ROOT}/flows/test.yaml`** — đọc flow và thực hiện lần lượt từng bước (quy tắc: `${CLAUDE_PLUGIN_ROOT}/flows/README.md`). Các mục dưới đây là chi tiết của từng bước (`self#...` trong flow).

Áp dụng thủ tục mở đầu / kết thúc của [`sdlc-core`](../sdlc-core/SKILL.md). Pha: `test-<mức>` (waterfall, hybrid, v-model) hoặc `test` (agile).

## 1. Chuẩn bị

- Mức từ `$ARGUMENTS`; không có → theo `current_phase`. Waterfall / V-Model chạy từ dưới lên: unit → integration → system → acceptance. `hybrid`: `test unit` (UT + IT) theo từng increment (`INC-xx`, mặc định `current_increment`); `test system`, `test acceptance` một lần sau khi mọi increment approved.
- Kiểm tra test case của mức đó đã có và đã qua review; implement đã xong các TASK liên quan.
- Test cần môi trường/dữ liệu đặc biệt (DB test, server chạy sẵn, tài khoản) → hỏi người dùng đã sẵn sàng chưa. Không tự khởi tạo môi trường dùng chung.

## 2. Chạy test

`test unit` / `test integration` chạy **toàn bộ** test của mức (`commands.test`), không giới hạn như health check khi implement — để bắt regression giữa các task.


Giao cho agent `tester` (model `orchestration.models.tester`). Prompt gồm: mức test, danh sách test case, lệnh chạy (`commands.test` hoặc lệnh riêng của mức), `config.test.*`, `ids.bug`, quy tắc [`doc-writing`](../sdlc-core/doc-writing.md).

UI script (UT nhóm B, ST / UAT có UI script) chạy bằng `config.test.ui_tool` như script khác — cần app đang chạy ở `baseURL`, evidence screenshot theo từng lần chạy.

Test thủ công (UT nhóm C, D; IT / ST / UAT không có script) → tester ghi `未実施/Not-run` và trả danh sách. Đưa danh sách cho người dùng dạng checklist để chạy tay; người dùng báo kết quả → ghi vào test spec (ngày, người, số lần, `OK` / `NG`), `NG` → tạo BUG. Có thể dùng [`design ui check`](../design/ui.md) để so sánh tĩnh trước.

## 3. Xử lý kết quả

- Mức trong `config.test.personal_results` (mặc định `unit`) → ghi vào **thư mục cá nhân** `test-results/<tester>/` theo [`test-results`](../sdlc-core/test-results.md), bằng chứng vào `test-results/<tester>/evidence/`; **không** điền test spec chung. Mức khác → ghi kết quả vào test case, bằng chứng vào `test.evidence_dir`, báo cáo vào thư mục báo cáo của mức (v-model: cùng thư mục mức test; waterfall: `test-design/test-reports/`).
- BUG mới → `state.bugs` (status `open`). Gợi ý sửa: `/sdlc-builder:implement` với task sửa BUG (maintenance flow: test tái hiện đã có sẵn).
- Cùng một loại lỗi xuất hiện nhiều lần → đề xuất `memory` lessons (loại `pitfall`).

## 4. Kết thúc

- State: pha test → `in-review` khi chạy hết; ghi tổng pass/fail.
- [`traceability`](../sdlc-core/traceability.md) update-results.
- Bước tiếp: `/sdlc-builder:review test`; còn fail → sửa BUG rồi chạy lại.
