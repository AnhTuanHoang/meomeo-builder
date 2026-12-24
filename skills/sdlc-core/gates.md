# Luật gate

**Pha và tiêu chí của dự án** = `methodologies/<methodology>.yaml` áp thêm `project-types/<project_type>.yaml` (không có file → giữ nguyên, ví dụ greenfield):
- `skip`: pha bị bỏ — không chạy, coi như approved khi xét `requires` của pha sau. Bỏ `increment-plan` (hybrid) → không có increment, pha loop chạy một lần cho cả phạm vi, trạng thái ở `phases.<pha>`.
- `skippable`: pha được bỏ khi người dùng xác nhận (ví dụ sửa lỗi nhỏ không đổi thiết kế) → ghi dòng `skip` vào `.sdlc/history.log` kèm lý do.
- `exit_criteria.<pha>`: khóa là id pha hoặc glob (`qa*`); `add` thêm vào cuối, `replace` thay toàn bộ tiêu chí của pha. Khóa không khớp pha nào của methodology → bỏ qua.

Mọi chỗ nhắc tới `exit_criteria` / `requires` của pha (review, status, `{{next}}`) đều dùng kết quả sau khi áp.

Một pha **qua gate** khi đủ các điều kiện sau (theo `config.gates`):

| Điều kiện | Khi nào áp dụng | Kiểm tra |
|---|---|---|
| Đầu ra bắt buộc tồn tại | luôn | `outputs` của pha trong `methodologies/<methodology>.yaml` |
| Câu hỏi đã xử lý | luôn | `docs/questions/`: câu hỏi của pha này và pha trước không còn `open` ([questions.md](questions.md)) |
| Tiêu chí hoàn thành | pha có `exit_criteria` | reviewer đánh giá **từng** tiêu chí: `đạt` / `không đạt` / `miễn` (miễn phải có lý do + người duyệt, ghi vào báo cáo review). Còn tiêu chí `không đạt` → gate fail |
| Review pass | `gates.require_review: true` | `phases.<pha>.review.result == pass` (không có lỗi thuộc `review.block_on`) |
| Test pass | `gates.require_test_pass: true`, pha implement/test | lệnh test pass; không còn test case `fail` chưa có BUG; không còn BUG `critical` mở |
| Người duyệt | `gates.approval: human` | `phases.<pha>.approved` có người và ngày — hỏi người dùng xác nhận |
| Truy vết đủ | methodology có `traceability: required` | [`traceability`](traceability.md) (check) không còn khoảng trống ở mức của pha |

Qua gate → `status: approved` (ghi `gate pass` / `approve` vào `.sdlc/history.log`; fail → `gate fail`), đầu ra của pha thêm vào `locked` trong `.sdlc/locks.json` (định dạng: [state.md](state.md)), `current_phase` chuyển sang pha kế tiếp.

**Bỏ qua gate**: chỉ khi người dùng yêu cầu rõ ràng. Ghi dòng `gate_override` vào `.sdlc/history.log` kèm lý do. Bỏ cả pha: chỉ pha trong `skippable` của loại dự án (xem đầu file).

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
