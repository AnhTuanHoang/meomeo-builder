# Định dạng bộ nhớ

Viết theo `docs_lang` trong `.sdlc/profile.yaml`. Mục mới thêm ở **cuối** file (git gộp bằng `merge=union` khi nhiều người cùng thêm — ID trùng xử lý bằng `memory merge`). ID tiếp theo = lớn nhất trong file (kể cả `ID cuối đã cấp` ở đầu file) + 1. Mục `superseded` / `merged` của version trước nằm ở `.sdlc/archive/<phiên bản>/` (`release close`).

## decisions.md

```markdown
# Decisions

Quyết định đổi cách chạy plugin / quy trình, hoặc quyết định cực lớn. Quyết định khác nằm trong SRS / thiết kế / ADR.
Quản lý bởi /sdlc-builder:memory.

## DEC-001: <tiêu đề ngắn>
- Ngày: 2026-10-20
- Trạng thái: active            <!-- active | superseded by DEC-xxx | merged into DEC-xxx -->
- Loại: quy trình               <!-- quy trình (cách chạy plugin) | dự án (cực lớn) -->
- Bối cảnh: <vì sao phải quyết định>
- Quyết định: <chốt gì>
- Lý do: <tại sao chọn, phương án bị loại>
- Liên quan: ADR-xxx, REQ-xxx, BD-xxx
- Nguồn: <người quyết định / biên bản họp / ticket>
```

## patterns.md

```markdown
# Patterns

Cách làm tái sử dụng được và bài học kinh nghiệm của dự án.
Quản lý bởi /sdlc-builder:memory.

## PAT-001: <tiêu đề ngắn>
- Ngày: 2026-10-20
- Trạng thái: active            <!-- active | superseded by PAT-xxx | merged into PAT-xxx -->
- Loại: pattern                 <!-- pattern | lesson | pitfall -->
- Khi nào áp dụng: <tình huống>
- Cách làm: <các bước / quy tắc>
- Ví dụ: `đường/dẫn/file:dòng`
- Tránh: <cách làm sai đã gặp, nếu có>
- Liên quan: DEC-xxx, BUG-xxx
```
