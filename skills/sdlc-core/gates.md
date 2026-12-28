# Luật gate

**Pha và tiêu chí của dự án** = `methodologies/<methodology>.yaml` áp thêm `project-types/<project_type>.yaml` (không có file → giữ nguyên, ví dụ greenfield):
- `skip`: pha bị bỏ — không chạy, coi như approved khi xét `requires` của pha sau. Bỏ `increment-plan` (hybrid) → không có increment, pha loop chạy một lần cho cả phạm vi, trạng thái ở `phases.<pha>`.
- `skippable`: pha được bỏ khi người dùng xác nhận (ví dụ sửa lỗi nhỏ không đổi thiết kế) → ghi dòng `skip` vào `.sdlc/history.log` kèm lý do.
- `exit_criteria.<pha>`: khóa là id pha hoặc glob (`qa*`); `add` thêm vào cuối, `replace` thay toàn bộ tiêu chí của pha. Khóa không khớp pha nào của methodology → bỏ qua.

Mọi chỗ nhắc tới `exit_criteria` / `requires` của pha (review, status, `{{next}}`) đều dùng kết quả sau khi áp.

## Methodology của dự án

`methodologies/<methodology>.yaml` ở mọi skill / agent / flow = file **đã phân giải**. Thứ tự tìm: **dự án → plugin**: `.sdlc/methodologies/<methodology>.yaml` (commit cùng repo), không có → `methodologies/<methodology>.yaml` của plugin. File dự án trùng tên file plugin → thay file plugin.

Methodology riêng **bắt buộc** khai `base: waterfall | hybrid | v-model | agile`:
- Mọi chỗ rẽ nhánh theo **tên** methodology (layout thư mục ở `init`, nơi ghi tài liệu của agent, điều kiện `profile.methodology == hybrid` trong flow, cách chạy `qa` / `test` / `design`) dùng giá trị `base`.
- `phases` có → thay toàn bộ pha của base; không có → dùng pha của base. `traceability`, `iterative` không khai → lấy của base.
- `exit_criteria.<pha>` (`add` / `replace`, khóa là id / glob) như project-types — áp sau pha, trước project-types. Dùng để chỉnh vài tiêu chí mà không chép cả file.
- `command` của pha: command của plugin (`plan`, `design basic|detail|screen`, `qa`, `implement`, `test <mức>`, `release`...) hoặc command của dự án (`.claude/skills/<tên>/SKILL.md`, tạo bằng `/sdlc-builder:add-command`; bước tiếp in `/<tên>` thay cho `/sdlc-builder:<tên>`). Đổi bước bên trong command → flow của dự án ([flows/README.md](../../flows/README.md#flow-của-dự-án--sửa-bước-thêm-command)). `id` pha tự đặt được, `requires` phải trỏ tới id có trong file. Kiểm tra: `python3 <plugin>/scripts/test_flows.py --project .`

Ví dụ — waterfall bỏ thiết kế chi tiết, thêm tiêu chí bảo mật:
```yaml
# .sdlc/methodologies/waterfall-lite.yaml   — profile: methodology: waterfall-lite
name: waterfall-lite
base: waterfall
phases:
  - {id: plan, command: plan, outputs: [docs/01-requirements/]}
  - {id: design-basic, command: design basic, requires: [plan], outputs: [docs/02-basic-design/]}
  - {id: implement, command: implement, requires: [design-basic]}
  - {id: test-system, command: test system, requires: [implement]}
  - {id: release, command: release, requires: [test-system], outputs: [docs/05-release/]}
exit_criteria:
  design-basic:
    add: ["Có threat model cho API công khai"]
```
Chỉ đổi tiêu chí, giữ pha → bỏ `phases`, chỉ khai `base` + `exit_criteria`.

Một pha **qua gate** khi đủ các điều kiện sau (theo `config.gates`):

| Điều kiện | Khi nào áp dụng | Kiểm tra |
|---|---|---|
| Đầu ra bắt buộc tồn tại | luôn | `outputs` của pha trong `methodologies/<methodology>.yaml` |
| Câu hỏi đã xử lý | luôn | `docs/questions/`: câu hỏi của pha này và pha trước không còn `open` ([questions.md](questions.md)) |
| Tiêu chí hoàn thành | pha có `exit_criteria` | reviewer đánh giá **từng** tiêu chí: `đạt` / `không đạt` / `miễn` (miễn phải có lý do + người duyệt, ghi vào báo cáo review). Còn tiêu chí `không đạt` → gate fail |
| Review pass | `gates.require_review: true` | `phases.<pha>.review.result == pass` (không có lỗi thuộc `review.block_on`; review code: chỉ tính phát hiện có repro `reproduced` / `n/a` / chưa chạy — `scripts/repro.py`) |
| Test pass | `gates.require_test_pass: true`, pha implement/test | lệnh test pass; không còn test case `fail` chưa có BUG; không còn BUG `critical` mở |
| Kết quả test thật | `gates.require_test_pass: true`, pha implement / test | `scripts/junit_report.py` (JUnit XML): case có script fail hoặc skip, test ngoài case fail → không đạt (case đã ghi `NG (BUG-xxx)` → cảnh báo). Chưa có báo cáo, báo cáo trên code cũ, case không có trong báo cáo → `v-model` không đạt, còn lại cảnh báo |
| Mô hình TLA+ | `config.formal.tla.enabled: true`, pha `design-detail` / `design` (agile), DD trong phạm vi có `models/*.tla` | mỗi mô hình có `<module>.result.json` với `ok: true` **và** `sha256` khớp `.tla` + `.cfg` + `.reach.cfg` hiện tại (sửa mô hình sau lần chạy → chạy lại); DD có xử lý phức tạp (mục 8) mà ghi "Không áp dụng" không lý do → không đạt; "Không áp dụng" do người dùng quyết (dòng Quyết định `user:<tên>`) → đạt |
| Mutation score | `config.test.mutation.enabled: true` và `threshold > 0`, pha `test-unit` / `test-integration` / `test` | score trong báo cáo mutation mới nhất của mức ≥ `threshold`; không có báo cáo (bước bị bỏ vì test fail / tool thiếu) → không đạt |
| Bảo mật | pha implement / test / release | báo cáo `security_scan.py` đã có không còn phát hiện thuộc `review.block_on` (nợ đã biết trong `.sdlc/security-known.json` → cảnh báo). Release: mỗi loại trong `config.security.required` có báo cáo `ok` cho đúng code hiện tại; pha khác thiếu / cũ → cảnh báo |
| CR khép kín | có CR `approved` trong state | `scripts/cr_check.py`: mọi phần liên quan tới mục đã đổi (trên: BD, REQ; dưới: DD, test, TASK) đã sửa hoặc được người dùng xác nhận không cần sửa. Release: còn sót → không đạt; pha khác → cảnh báo. Riêng việc chuyển CR sang `done` khi còn sót luôn bị hook chặn |
| Trường khớp giữa các bảng | pha design / qa / implement / release | `scripts/spec_check.py fields`: kiểu, độ dài, bắt buộc của cùng một trường ở DB, API, đặc tả màn hình, DD, check spec. Lệch → cảnh báo, release → không đạt. Khác có chủ đích → ghi `[khác: lý do]` trên dòng bảng |
| Tài liệu khớp code | pha implement / test / release | `spec_check.py code`: API, bảng, cột có ở một bên mà không có ở bên kia → cảnh báo (đọc code tĩnh có thể thiếu) |
| Code thuộc task | pha implement / release | `spec_check.py files`: file code đổi không thuộc TASK nào, TASK `done` không ghi `files` → cảnh báo |
| Người duyệt | `gates.approval: human` | `phases.<pha>.approved` có người và ngày — hỏi người dùng xác nhận |
| Truy vết đủ | methodology có `traceability: required` | [`traceability`](traceability.md) (check) không còn khoảng trống ở mức của pha |

**Kiểm bằng máy**: `python3 scripts/gate_check.py [<pha>] [--increment INC-xx]` kiểm các điều kiện cơ học trong bảng trên (đầu ra, câu hỏi, truy vết, TLA+, test pass, kết quả test thật, mutation, bảo mật) cùng bằng chứng của task theo loại (implement) và mô hình TLA+ lệch so với code (`formal_sync.py`: implement / test cảnh báo, release chặn) và in `exit_criteria` thành dòng 👤 cho reviewer — `/sdlc-builder:review` chạy nó trước reviewer ([review](../review/SKILL.md)). Điều kiện nào script quyết được thì **script là nguồn sự thật**, reviewer không đánh giá lại. Truy vết đủ: `scripts/trace_check.py` (methodology `traceability: required` → khoảng trống là `fail`, còn lại `warn`).

Qua gate → `status: approved` (ghi `gate pass` / `approve` vào `.sdlc/history.log`; fail → `gate fail`), đầu ra của pha thêm vào `locked` trong `.sdlc/locks.json` (định dạng: [state.md](state.md)), `current_phase` chuyển sang pha kế tiếp.

**Bỏ qua gate**: chỉ khi người dùng yêu cầu rõ ràng. Ghi dòng `gate_override` vào `.sdlc/history.log` kèm lý do (đối tượng = `<pha>` hoặc `INC-xx/<pha>`; hook hỏi người dùng khi thêm dòng `gate_override` / `skip`).

**Hook `phase_guard`**: gọi `implementer` khi pha trong `requires` của pha code chưa `approved` (và không có `gate_override` / `skip` trong vòng hiện tại) → chặn; đổi `current_phase` sang pha chưa đủ `requires` → hỏi. Hộp thoại duyệt pha kèm kết quả `gate_check.py`. Bỏ cả pha: chỉ pha trong `skippable` của loại dự án (xem đầu file).

**Lặp theo increment (hybrid)** — các increment chạy **chồng lấn**, mỗi increment có gate riêng:
- Pha có `loop: increment` lưu trạng thái trong `increments[].phases`. Increment đang xét = `INC-xx` trong tham số, hoặc increment chứa `SCR / REQ / BD` trong tham số, mặc định `current_increment` trong `.sdlc/state/local.yaml` (increment người đang chạy làm gần nhất — con trỏ cá nhân, không phải gate).
- `requires` được tính theo loại pha:
  - pha loop → pha loop (ví dụ `design-detail` cần `design-screen`): chỉ xét **cùng increment**. INC-01 đang code không chặn INC-02 làm BD.
  - pha loop → pha không loop (`design-screen` cần `increment-plan`): pha đó approved.
  - pha không loop → pha loop (`test-system` cần `increment-review`): **mọi** increment đã approved pha đó.
- Increment có phụ thuộc trong increment-plan (`depends_on`) → pha P của nó chờ pha P của increment được phụ thuộc approved (ví dụ DD màn hình con chờ DD màn hình cha).
- Duyệt pha loop → chỉ thêm vào `locked` **file thuộc phạm vi increment** (SCR, DD, test spec của increment đó), không khóa cả thư mục `outputs`.
- `<paths.docs>/pm/`, `<paths.docs>/questions/`: tài liệu sống của PM / Q&A, **không bao giờ** thêm vào `locked`, không là đầu vào bắt buộc / điều kiện chặn của gate nào (gate chỉ đọc trạng thái câu hỏi). `/sdlc-builder:pm` chạy được ở mọi pha.
- Sổ dùng chung (`message-list.md`, `permission-matrix.md`, `db-design.md`, `api-spec.md`) **không khóa** khi các increment còn chạy: increment chỉ **thêm** mục mới; sửa / xoá mục mà increment khác đã dùng → CR. Reviewer kiểm tra bằng `git diff` của file. Mọi increment approved `design-screen` → khóa cả `docs/02-basic-design/`.
- Gate pha loop không đổi `current_phase` (status đọc `increments[].phases`); mọi increment approved `increment-review` → `current_phase` sang pha không loop kế tiếp.
- `increment-review` approved → increment `approved`. Increment kế tiếp không phải chờ — có thể đã bắt đầu từ trước.

**Lặp lại (agile)**: hết một vòng (release hoặc review sprint) → `iteration + 1`, các pha trong vòng lặp về `not-started`; baseline của vòng trước giữ nguyên.
