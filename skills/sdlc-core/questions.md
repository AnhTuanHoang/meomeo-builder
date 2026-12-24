# Danh sách câu hỏi (Q&A)

Tham chiếu của `sdlc-core`. Mọi câu hỏi cần người dùng / khách hàng trả lời — ở **mọi pha** — nằm trong `<paths.docs>/questions/`, **mỗi người một file** `<MÃ>.md` (nhiều người chạy song song không ghi đè / không trùng ID). Tài liệu (SRS, thiết kế, đặc tả màn hình, test case) **không** chứa danh sách câu hỏi; chỗ chưa rõ chỉ ghi `(chờ Q-xxx)`.

## Định dạng

Viết theo `docs_lang`. Câu mới thêm ở **cuối** bảng trong file **của chính người đang chạy** (chỉ thêm, không xoá dòng; không sửa file của người khác).

- **MÃ**: `owner` trong `.sdlc/state/local.yaml` (cá nhân, tuỳ chọn) > phần trước `@` của `git config user.email` (viết hoa, bỏ ký tự lạ) > `user.name`. Ví dụ `tuanha@x.vn` → `TUANHA`.
- **ID** = `Q-<MÃ>-NNN` (`ids.question`, mặc định `Q-{owner}-{n:03}`), NNN = lớn nhất trong **file của người đó** (kể cả `ID cuối đã cấp` ở đầu file) + 1. Hook SessionStart/SubagentStart đã tính sẵn ID tiếp theo — dùng đúng số đó.
- File chưa có → tạo `<paths.docs>/questions/<MÃ>.md` theo định dạng dưới.
- **Dự án cũ** còn `<paths.docs>/questions.md` (ID `Q-001`): giữ nguyên, **không migrate**, không thêm câu mới vào đó. Hook, gate, status vẫn đọc cả file cũ lẫn `questions/*.md`; trả lời câu cũ thì sửa ngay trong file cũ.
- Câu đã xong của version trước nằm ở `<paths.docs>/archive/<phiên bản>/questions/<MÃ>.md` (`release close`). Khi lưu trữ làm file hết dòng, ghi `ID cuối đã cấp: Q-<MÃ>-NNN` ở đầu file để số không bị dùng lại.

```markdown
# Danh sách câu hỏi

Quản lý bởi sdlc-builder. Trạng thái: open | answered | deferred | closed.

| ID | Ngày hỏi | Pha | Liên quan | Câu hỏi | Hỏi ai | Hạn | Trạng thái | Trả lời | Người trả lời | Ngày trả lời | Xử lý |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Q-TUANHA-001 | 2026-10-20 | plan | REQ-003 | Phòng họp có cần duyệt trước khi đặt không? | Khách hàng | 2026-10-25 | answered | Có, trưởng phòng duyệt | Anh A | 2026-10-22 | REQ-003 cập nhật |
| Q-TUANHA-002 | 2026-10-20 | plan | REQ-007 | Số người dùng đồng thời tối đa? | Khách hàng | 2026-10-25 | deferred | — | — | — | Hoãn tới design-basic, chịu trách nhiệm: PM |
```

- **Liên quan**: ID mục bị ảnh hưởng (REQ, BD, DD, SCR, TC). Câu chung → `—`.
- **Xử lý**: sau khi trả lời đã làm gì — tài liệu nào cập nhật, CR nào tạo, DEC nào ghi.
- `deferred` phải có người chịu trách nhiệm và hạn mới (ghi ở cột Xử lý / Hạn).
- `closed`: câu hỏi không còn cần (phạm vi đổi) — ghi lý do ở cột Xử lý.

## Thêm câu hỏi

Agent hoặc command phát hiện chỗ thiếu / mâu thuẫn → thêm dòng `open` vào bảng của mình, ghi `(chờ Q-xxx)` tại chỗ trong tài liệu. Không tự điền giả định thay cho câu trả lời.

## Ghi câu trả lời

Người dùng trả lời (bất kỳ lúc nào, kể cả ngoài pha plan; ID cho biết file nào — `Q-TUANHA-003` → `questions/TUANHA.md`):
1. Cập nhật dòng: `answered`, trả lời, người trả lời, ngày.
2. Cập nhật tài liệu liên quan, xoá `(chờ Q-xxx)`. Tài liệu đã là baseline → tạo CR thay vì sửa trực tiếp.
3. Câu trả lời đổi cách chạy plugin / quy trình hoặc là quyết định cực lớn ([Khi nào ghi DEC](../memory/SKILL.md#khi-nào-ghi-dec)) → đề xuất `memory` record, ghi DEC-xxx vào cột Xử lý. Quyết định khác chỉ cần bước 2.

## Gate

Pha chỉ qua gate khi mọi câu hỏi có cột **Pha** là pha đó (hoặc pha trước) ở trạng thái `answered` / `closed`, hoặc `deferred` có người chịu trách nhiệm và hạn.

## Gửi cho khách hàng

Không gửi thẳng file này. PM chọn / gộp / viết lại câu cần hỏi khách vào `<paths.docs>/pm/client-qa.md` (CQ-xxx) bằng `/sdlc-builder:pm qa` — cột Xử lý của Q ghi `→ CQ-xxx`; khách trả lời CQ thì ghi lại vào các Q nguồn. Xuất `.xlsx`: `/sdlc-builder:export <paths.docs>/pm/client-qa.md`.
