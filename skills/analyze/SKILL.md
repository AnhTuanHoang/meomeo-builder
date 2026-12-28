---
name: analyze
description: Phân tích codebase có sẵn — lập hiện trạng hệ thống (docs/system-overview/), mô tả cây source (docs/dev/source-tree.md) hoặc phân tích ảnh hưởng của một thay đổi (REQ, BUG, CR). Dùng khi người dùng gọi /sdlc-builder:analyze.
disable-model-invocation: true
argument-hint: "[overview [<module>…] | source-tree [update] [<thư mục>] | impact <REQ-xxx | BUG-xxx | CR-xxx | mô tả>]"
---

# /sdlc-builder:analyze — Phân tích codebase

Phạm vi, cách chia việc, nơi ghi: [`codebase-analysis`](../sdlc-core/codebase-analysis.md). Agent thực hiện: `codebase-analyst` (chỉ đọc); **phiên chính** ghi file từ kết quả agent trả về.

**Không phải pha**: gọi bất kỳ lúc nào; không kiểm tra gate, không đổi `current_phase` / trạng thái pha. Thủ tục mở đầu của [`sdlc-core`](../sdlc-core/SKILL.md) chỉ bước 1, 3 (đọc cấu hình, tra memory). Kết thúc: một dòng `runs.log`; convention phát hiện được → đề xuất `memory` record (patterns).

## `overview` (mặc định) — hiện trạng

Trước khi giao agent: chạy `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/code_index.py build` (bỏ qua nếu thiếu ctags). Với `impact` cũng chạy để index mới.

Rồi dựng bản đồ: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/system_map.py [thư mục source]` (đọc sẵn FastAPI / Vue 3; stack khác: script của dự án ở `stack.commands.system_map`; không tốn token) → `.sdlc/index/system-map.md`.
- Exit 0 → đi theo mục "Bản đồ hệ thống" của codebase-analysis: đọc bản đồ trước, chỉ mở source cho phần bản đồ không trả lời được.
- Exit 1 / 2, hoặc phần nào "Không đọc được…" → phần đó phân tích như cũ, gợi ý `/sdlc-builder:adopt map` để tạo script cho stack của dự án; không dùng `system-map.md` cũ còn sót.
- Báo người dùng số màn hình / API / bảng và các mục "Chưa rõ" đáng chú ý (frontend gọi API không có, sai method).

Chế độ 1 của codebase-analysis → `<paths.docs>/system-overview/`.
- Có tên module trong tham số → chỉ phân tích / cập nhật các module đó.
- Đã có `system-overview/` → chỉ cập nhật phần thay đổi từ ngày cập nhật cuối; báo người dùng phần nào đổi.
- Repo lớn: báo trước số module và số agent sẽ chạy song song, người dùng đồng ý mới chạy.

## `source-tree [update] [<thư mục>]` — cây source

Làm đúng mục **0b** của [`implement`](../implement/SKILL.md) (khung bằng `source_tree.py`, mở 1–3 file đại diện mỗi thư mục) → `<paths.docs>/dev/source-tree.md`. Cùng một việc với `/sdlc-builder:implement source-tree`. Đã có file mà không ghi `update` → hỏi cập nhật phần đổi hay làm lại.

## `impact <thay đổi>` — phân tích ảnh hưởng

Chế độ 2 của codebase-analysis. Đầu vào: ID (đọc tài liệu của ID) hoặc mô tả.
- Đọc `system-overview/` nếu có làm bối cảnh; chưa có → không bắt buộc lập trước.
- Nơi ghi: `docs/features/<tên>/impact-analysis.md` (REQ / mô tả), `docs/issues/BUG-xxx.md` mục ảnh hưởng (BUG), mục ảnh hưởng của file CR (CR).
- Đã biết file code liên quan (BUG có vị trí, CR sửa module có sẵn) → chạy trước `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/impact.py --files <file…> --json` (không `--run`): nơi gọi, test phủ, file chưa có test — giao agent làm điểm xuất phát thay vì tự Grep; agent chỉ đào sâu phần script không thấy (gọi động, reflection, cấu hình, SQL).
- Thêm vào kết quả: tài liệu / ID bị ảnh hưởng — lấy từ `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/cr_check.py impact <ID | file.md>…` (cả phía trên lẫn phía dưới, kèm file), và tài liệu baseline trong `locks.json` cần CR nếu phải sửa.

Bước tiếp: `overview` → `/sdlc-builder:plan`; `source-tree` → `/sdlc-builder:implement conventions` nếu chưa có convention; `impact` → `plan` / `design` của thay đổi đó, hoặc tạo CR nếu chạm baseline.
