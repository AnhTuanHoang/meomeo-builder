---
name: analyze
description: Phân tích codebase có sẵn — lập hiện trạng hệ thống (docs/system-overview/) hoặc phân tích ảnh hưởng của một thay đổi (REQ, BUG, CR). Dùng khi người dùng gọi /sdlc-builder:analyze.
disable-model-invocation: true
argument-hint: "[overview [<module>…] | impact <REQ-xxx | BUG-xxx | CR-xxx | mô tả>]"
---

# /sdlc-builder:analyze — Phân tích codebase

Phạm vi, cách chia việc, nơi ghi: [`codebase-analysis`](../sdlc-core/codebase-analysis.md). Agent thực hiện: `codebase-analyst` (chỉ đọc); **phiên chính** ghi file từ kết quả agent trả về.

**Không phải pha**: gọi bất kỳ lúc nào; không kiểm tra gate, không đổi `current_phase` / trạng thái pha. Thủ tục mở đầu của [`sdlc-core`](../sdlc-core/SKILL.md) chỉ bước 1, 3 (đọc cấu hình, tra memory). Kết thúc: một dòng `runs.log`; convention phát hiện được → đề xuất `memory` record (patterns).

## `overview` (mặc định) — hiện trạng

Chế độ 1 của codebase-analysis → `<paths.docs>/system-overview/`.
- Có tên module trong tham số → chỉ phân tích / cập nhật các module đó.
- Đã có `system-overview/` → chỉ cập nhật phần thay đổi từ ngày cập nhật cuối; báo người dùng phần nào đổi.
- Repo lớn: báo trước số module và số agent sẽ chạy song song, người dùng đồng ý mới chạy.

## `impact <thay đổi>` — phân tích ảnh hưởng

Chế độ 2 của codebase-analysis. Đầu vào: ID (đọc tài liệu của ID) hoặc mô tả.
- Đọc `system-overview/` nếu có làm bối cảnh; chưa có → không bắt buộc lập trước.
- Nơi ghi: `docs/features/<tên>/impact-analysis.md` (REQ / mô tả), `docs/issues/BUG-xxx.md` mục ảnh hưởng (BUG), mục ảnh hưởng của file CR (CR).
- Thêm vào kết quả: tài liệu / ID bị ảnh hưởng — lấy chuỗi từ ma trận truy vết (như `/sdlc-builder:trace <ID>`), và tài liệu baseline trong `locks.json` cần CR nếu phải sửa.

Bước tiếp: `overview` → `/sdlc-builder:plan`; `impact` → `plan` / `design` của thay đổi đó, hoặc tạo CR nếu chạm baseline.
