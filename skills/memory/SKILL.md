---
name: memory
description: SSOT bộ nhớ dự án (.sdlc/memory/decisions.md, patterns.md). Dùng khi: memory, SSOT, ghi lại, quyết định trước đây, bài học, tìm/merge/migrate/sync bộ nhớ, harness-mem. Không dùng khi implement, review, ghi chú tạm, log phiên.
argument-hint: "[record | search <từ khóa> | merge | migrate | sync | lessons]"
---

# /sdlc-builder:memory — SSOT & bộ nhớ dự án

Bộ nhớ dài hạn của dự án nằm trong repo để cả team dùng chung:

| File | Chứa | ID |
|---|---|---|
| `.sdlc/memory/decisions.md` | Chỉ quyết định thay đổi cách chạy plugin / quy trình, hoặc quyết định cực lớn — xem [Khi nào ghi DEC](#khi-nào-ghi-dec) | `ids.decision` (mặc định `DEC-001`) |
| `.sdlc/memory/patterns.md` | Cách làm tái sử dụng được, bài học kinh nghiệm, lỗi đã gặp và cách tránh | `ids.pattern` (mặc định `PAT-001`) |

Định dạng mục: [formats.md](formats.md). Chưa có file → tạo với phần đầu theo formats.md.

## Nguyên tắc SSOT

- **Một sự thật — một chỗ.** Thông tin đã có chỗ chính thức (yêu cầu trong `docs/01-requirements/`, kiến trúc trong ADR, lệnh trong `profile.yaml`) → memory chỉ **link tới**, không chép lại.
- Không xoá quyết định cũ. Quyết định bị thay → đánh `superseded by DEC-xxx`, giữ lịch sử.
- Không ghi: thông tin tạm thời trong phiên, nhật ký làm việc, thứ đọc được từ code hay git log, bí mật (mật khẩu, token, dữ liệu khách hàng).

## Khi nào ghi DEC

DEC hiếm. Phần lớn quyết định có chỗ chính thức trong tài liệu — ghi ở đó, không ghi DEC:

| Quyết định | Ghi ở |
|---|---|
| Phạm vi, nghiệp vụ, thỏa thuận chức năng với khách | SRS / backlog (phạm vi, REQ, ràng buộc) |
| Quy tắc chung toàn hệ thống: định dạng ngày giờ, đa ngôn ngữ, xử lý lỗi, log, phân trang | Thiết kế cơ bản — mục Quy ước chung |
| Kiến trúc, chọn công nghệ / phương án kỹ thuật | ADR (`docs/adr/`) |
| Thứ tự, phạm vi increment | `increment-plan.md` |
| Thay đổi tài liệu baseline | CR (mục Quyết định) |
| Đối sách issue / rủi ro | issue log / risk register |

Chỉ ghi DEC khi:
1. **Đổi cách chạy plugin / quy trình**: methodology, loại dự án, stack (DEC-001 lúc `init`), bỏ / thêm pha hoặc gate, đổi cách review / duyệt, quy ước ID, sửa `profile.yaml` / config. Giá trị nằm trong profile/config; DEC giữ **lý do**.
2. **Cực lớn, xuyên suốt, không tài liệu nào chứa được**: đổi hướng dự án, đổi phương thức giao nhận với khách, cắt phạm vi làm đổi cả kế hoạch. DEC tóm tắt + link tài liệu bị ảnh hưởng.

Không chắc → không ghi DEC; ghi vào tài liệu chính thức.

## Thao tác (theo `$ARGUMENTS` hoặc ý người dùng)

### record — ghi lại
1. Xác định loại: quyết định → `decisions.md`; cách làm / bài học → `patterns.md`.
2. **Tìm trước** (thao tác search) xem đã có mục tương tự chưa. Có → cập nhật mục đó thay vì thêm mới. Mâu thuẫn với mục cũ → hỏi người dùng: thay thế (superseded) hay sửa mục cũ.
3. Soạn mục theo formats.md, hiển thị cho người dùng xác nhận rồi mới ghi.

### search — tìm trong bộ nhớ
Tìm theo thứ tự, gộp kết quả, ghi rõ nguồn (`file:dòng` hoặc ID):
1. `.sdlc/memory/decisions.md`, `.sdlc/memory/patterns.md`
2. `docs/adr/`, mục `## SDLC` trong `CLAUDE.md`
3. Bộ nhớ của công cụ khác nếu có trong repo: `.claude/memory/`, `AGENTS.md`, `Plans.md`
4. MCP bộ nhớ nếu đang kết nối (ví dụ `harness-mem`): dùng tool tìm kiếm của server đó.
5. Chỉ khi cần lịch sử (mục đã bị thay / gộp, ID không còn trong file chính): `.sdlc/archive/*/decisions.md`, `patterns.md`.

Trả về: mục khớp (ID, tóm tắt, trạng thái active/superseded), mục liên quan. Không thấy → nói rõ là không có, không suy đoán.

### merge — hợp nhất
Gộp mục trùng hoặc gần trùng trong `decisions.md` / `patterns.md`: giữ ID cũ nhất, chuyển link, đánh `merged into <ID>` cho mục bị gộp.
**Cùng ID, khác nội dung** (hai người thêm song song, git gộp bằng `merge=union`) → giữ ID cho mục có trong nhánh chính trước (`git log`), đổi số mục kia thành số lớn nhất + 1, sửa link tới nó. Hiển thị danh sách gộp để người dùng xác nhận.

### migrate — di chuyển / nâng cấp SSOT
- Từ công cụ khác (`.claude/memory/decisions.md`, `patterns.md` của claude-code-harness, ghi chú rời rạc, wiki xuất ra Markdown) → chuyển sang định dạng formats.md, gán ID mới, ghi `nguồn: <file cũ>`.
- Định dạng cũ của chính plugin → nâng lên định dạng hiện tại, giữ nguyên ID.
- Không xoá file nguồn; đề xuất người dùng tự xoá sau khi kiểm tra.

### sync — đồng bộ
Kiểm tra bộ nhớ có còn khớp với thực tế:
- Mục `active` mâu thuẫn với tài liệu/code hiện tại (ví dụ quyết định dùng PostgreSQL nhưng profile ghi MySQL) → liệt kê, hỏi người dùng sửa bên nào.
- Link hỏng (ADR, tài liệu đã đổi tên).
- Mục trong `CLAUDE.md` trùng nội dung memory → đề xuất thay bằng link.

### lessons — lưu bài học kinh nghiệm
Thường gọi sau khi xong một pha, release, hay sửa một lỗi khó. Hỏi (hoặc rút ra từ trao đổi): vấn đề gì, nguyên nhân, cách giải quyết, lần sau làm gì.

**Rule máy trước**: bài học / quy tắc viết được thành mẫu code (regex trên một file, hoặc mã rule có sẵn của ruff / eslint / semgrep) → đề xuất thêm dòng vào `## Rule tĩnh (+)` của pack dự án `.sdlc/packs/<pack>.md` (`extends: plugin:<pack>`; cú pháp: `scripts/rules.py`), kèm một mẫu sai và một mẫu đúng, chạy `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/rules.py <file mẫu>` cho thấy bắt đúng — người dùng đồng ý mới ghi. Chỉ khi không viết được thành rule mới ghi `patterns.md` (agent đọc). Ghi `patterns.md` theo thao tác record (pitfall đã thành rule: ghi một dòng trỏ tới ID rule).

## Kết quả
Báo ngắn: mục đã thêm/sửa/gộp (ID), file đã ghi, điểm cần người dùng quyết định.
