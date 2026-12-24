# codebase-analysis

Tham chiếu của `sdlc-core` — command đọc file này khi cần.

Agent `codebase-analyst` **thực hiện** (chỉ đọc, trả về Markdown); skill này quy định **phạm vi, cách chia việc và nơi ghi kết quả**.

## Chế độ 1 — Hiện trạng hệ thống

Đầu ra trong `<paths.docs>/system-overview/`:

| File | Nội dung |
|---|---|
| `overview.md` | Stack, phiên bản, cấu trúc thư mục, cách build/chạy, sơ đồ thành phần (Mermaid) |
| `modules.md` | Module/thành phần, trách nhiệm, phụ thuộc |
| `data.md` | Bảng/entity chính, quan hệ (Mermaid `erDiagram`) |
| `interfaces.md` | API endpoint, màn hình, batch job, tích hợp ngoài |
| `flows.md` | 3–7 luồng nghiệp vụ chính (Mermaid `sequenceDiagram`) |
| `risks.md` | Code chết, vùng không có test, phụ thuộc lỗi thời, hard-code |

Cách chia việc:
- Repo nhỏ (dưới ~300 file code): một agent làm cả.
- Repo lớn: liệt kê module cấp 1 trước (Glob), rồi mỗi module một agent `codebase-analyst` chạy song song (tối đa `orchestration.max_agents`), cuối cùng tổng hợp `overview.md`, `flows.md` ở phiên chính.
- Đã có `system-overview/` → chỉ cập nhật phần thay đổi (so `git log` từ ngày cập nhật cuối ghi trong file).

Có giao diện → `interfaces.md` liệt kê màn hình hiện có; đề xuất chạy `/sdlc-builder:design ui spec` để lập đặc tả màn hình hiện trạng nếu dự án cần.

## Chế độ 2 — Phân tích ảnh hưởng

Đầu vào: yêu cầu thay đổi (REQ, BUG, CR). Agent trả về: file/module ảnh hưởng trực tiếp và gián tiếp, test hiện có liên quan, mức rủi ro. Ghi vào tài liệu của pha gọi (ví dụ `docs/features/<tên>/impact-analysis.md`), không ghi vào `system-overview/`.

## Memory

- Convention phát hiện được (cách đặt tên, cấu trúc layer, cách xử lý lỗi chung) → đề xuất ghi vào `patterns.md` qua skill `memory` (record), để `implementer` sau này làm theo.
- Trước khi phân tích, tra `decisions.md` — quyết định cũ có thể giải thích vì sao code như vậy.

## Prompt giao việc cho agent

Gồm: chế độ, phạm vi (thư mục/module), đường dẫn profile, `docs_lang`, các mục memory liên quan, yêu cầu trích dẫn `file:dòng`.
