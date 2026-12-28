---
name: test
description: Pha kiểm thử — chạy test case/test script đã thiết kế theo mức, điền kết quả và bằng chứng, lập báo cáo test, tạo bug report. Không thiết kế test mới. Dùng khi người dùng gọi /sdlc-builder:test.
disable-model-invocation: true
argument-hint: "[unit | integration | system | acceptance] [TC-ID ...]"
---

# /sdlc-builder:test

**Thứ tự bước: `.sdlc/flows/test.yaml` của dự án nếu có (ghép với flow plugin khi có `extends`), không thì `${CLAUDE_PLUGIN_ROOT}/flows/test.yaml`** — đọc flow và thực hiện lần lượt từng bước (quy tắc: `${CLAUDE_PLUGIN_ROOT}/flows/README.md`). Các mục dưới đây là chi tiết của từng bước (`self#...` trong flow).

Áp dụng thủ tục mở đầu / kết thúc của [`sdlc-core`](../sdlc-core/SKILL.md). Pha: `test-<mức>` (waterfall, hybrid, v-model) hoặc `test` (agile).

## 1. Chuẩn bị

- Mức từ `$ARGUMENTS`; không có → theo `current_phase`. Đọc thêm `config.test.mutation`, `config.test.fuzz` (mặc định tắt — người dùng bật trong `.sdlc/config.yaml`). Waterfall / V-Model chạy từ dưới lên: unit → integration → system → acceptance. `hybrid`: `test unit` (UT + IT) theo từng increment (`INC-xx`, mặc định `current_increment`); `test system`, `test acceptance` một lần sau khi mọi increment approved.
- Kiểm tra test case của mức đó đã có và đã qua review; implement đã xong các TASK liên quan.
- Test cần môi trường/dữ liệu đặc biệt (DB test, server chạy sẵn, tài khoản) → hỏi người dùng đã sẵn sàng chưa. Không tự khởi tạo môi trường dùng chung.

## 2. Chạy test

`test unit` / `test integration` chạy **toàn bộ** test của mức (`commands.test`), không giới hạn như health check khi implement — để bắt regression giữa các task. Có `stack.commands.test_report` → chạy bằng `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/junit_report.py run` (UI script: `run e2e` khi có `test_report_e2e`): kết quả case có script lấy từ `junit_report.py cases`, không tự suy từ log. Test bị skip **không phải** `OK`.


Giao cho agent `tester` (model `orchestration.models.tester`). Prompt gồm: mức test, danh sách test case, lệnh chạy (`commands.test` hoặc lệnh riêng của mức), `config.test.*`, `ids.bug`, quy tắc [`doc-writing`](../sdlc-core/doc-writing.md).

UI script (UT nhóm B, ST / UAT có UI script) chạy bằng `config.test.ui_tool` như script khác — cần app đang chạy ở `baseURL`, evidence screenshot theo từng lần chạy.

Test thủ công (UT nhóm C, D; IT / ST / UAT không có script) → tester ghi `未実施/Not-run` và trả danh sách. Đưa danh sách cho người dùng dạng checklist để chạy tay; người dùng báo kết quả → ghi vào test spec (ngày, người, số lần, `OK` / `NG`), `NG` → tạo BUG. Có thể dùng [`design ui check`](../design/ui.md) để so sánh tĩnh trước.

## 3. Mutation testing (chỉ khi `config.test.mutation.enabled: true`)

Đo **bộ test có bắt được lỗi không**: tool cố ý sửa code (đổi `>` thành `>=`, bỏ lệnh, đổi hằng), chạy lại test; test không fail → mutant **sống** = lỗ hổng của test. Tắt (mặc định) → bỏ bước, ghi lý do trong báo cáo.

- Điều kiện: test tự động của mức vừa chạy **pass hết** (test đang fail → mutation vô nghĩa, bỏ bước, ghi lý do). Chạy ở `test unit` / `test integration`, không chạy ở system / acceptance.
- Phạm vi `config.test.mutation.scope`: `changed` (mặc định) — file code của increment / TASK đang test (`git diff` so với nhánh gốc hoặc `files` của TASK trong state); `all` — toàn bộ, chỉ khi người dùng xác nhận vì rất chậm.
- Lệnh: dòng `mutation` mục **Kỹ thuật test** của pack (`scripts/pack.py <pack> --sections "Kỹ thuật test"`). Pack không có / tool chưa cài → hỏi người dùng cho thêm dev dependency; không đồng ý → `blocked`, không bịa kết quả.
- Giao `tester`. Kết quả: mutation score (% mutant bị giết trên tổng, bỏ mutant timeout / không biên dịch), danh sách mutant sống (file:dòng, thay đổi, test liên quan) → `test-design/test-reports/mutation-<mức>-<ngày>.md`.
- Mutant sống **không phải BUG** (code không sai, test thiếu) → không tạo BUG. Gợi ý `/sdlc-builder:qa <mức> mutants` để bổ sung case.
- Gate: `config.test.mutation.threshold > 0` → score dưới ngưỡng = tiêu chí gate không đạt ([gates](../sdlc-core/gates.md)). `threshold: 0` → chỉ báo cáo.

## 4. Fuzzing (chỉ khi `config.test.fuzz.enabled: true`)

Chạy fuzz target cho case có Kỹ thuật `fuzz` trong test spec của mức (parser, import file, API public). Tắt (mặc định) hoặc không có case `fuzz` → bỏ bước, ghi lý do.

- Lệnh: dòng `fuzz` mục **Kỹ thuật test** của pack; mỗi target chạy tối đa `config.test.fuzz.time_budget`. Cần app đang chạy (schemathesis) → như UI script: không có → `保留/Blocked`.
- Giao `tester`. Không crash / không 5xx / không treo trong thời gian cho phép → case `OK`.
- Crash / lỗi → case `NG` + **BUG** (input tái hiện đính kèm bug report); input đó lưu vào corpus (`fuzz/corpus/<target>/` hoặc thư mục theo tool) để lần sau chạy lại như regression. Tester chỉ thêm file corpus, không sửa fuzz target.
- Không fuzz môi trường dùng chung / production — chỉ app local hoặc môi trường test.

## 5. Xử lý kết quả

- Mức trong `config.test.personal_results` (mặc định `unit`) → ghi vào **thư mục cá nhân** `test-results/<tester>/` theo [`test-results`](../sdlc-core/test-results.md), bằng chứng vào `test-results/<tester>/evidence/`; **không** điền test spec chung. Mức khác → ghi kết quả vào test case, bằng chứng vào `test.evidence_dir`, báo cáo vào thư mục báo cáo của mức (v-model: cùng thư mục mức test; waterfall: `test-design/test-reports/`).
- BUG mới → `state.bugs` (status `open`). Gợi ý sửa: `/sdlc-builder:implement` với task sửa BUG (maintenance flow: test tái hiện đã có sẵn).
- Cùng một loại lỗi xuất hiện nhiều lần → đề xuất `memory` lessons (loại `pitfall`) — ưu tiên thành rule máy trong pack dự án ([memory lessons](../memory/SKILL.md)).

## 6. Kết thúc

- State: pha test → `in-review` khi chạy hết; ghi tổng pass/fail (và mutation score nếu có).
- [`traceability`](../sdlc-core/traceability.md) update-results.
- Bước tiếp: `/sdlc-builder:review test`; còn fail → sửa BUG rồi chạy lại; mutation score dưới ngưỡng → `/sdlc-builder:qa <mức> mutants` rồi chạy lại.
