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

Chỉ mục symbol (làm trước, rẻ): `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/code_index.py build` → `.sdlc/index/symbols.jsonl` (universal-ctags; tăng dần theo size+mtime, không tốn token).
- Ngôn ngữ: `--languages` > `stack.languages` trong profile (dự án khai báo) > tự nhận theo đuôi file.
- Tra: `code_index.py find <tên> [--kind class]`, `code_index.py outline <file>` → `file:dòng`. Giao cho agent: dùng `find`/`outline` để chọn file cần `Read` thay vì Glob/Grep cả repo.
- Giới hạn: chỉ khớp theo tên, không phân giải kiểu → "ai gọi hàm này" vẫn phải Grep xác minh. Thiếu `ctags` → bỏ qua bước này, phân tích như cũ.
- Tầng chính xác hơn (tùy chọn, `impact.py` tự dùng khi có, ghi tầng đã dùng vào `engine`):
  - **SCIP** — khai `stack.commands.scip_index` trong profile (lệnh theo stack: [stacks.md](stacks.md#index-scip-scip_index-tùy-chọn) — Python, TS / React / Vue, Java, Go, .NET) → `build` chạy lệnh đó; nơi gọi lấy từ tham chiếu đã phân giải kiểu, như Find Usages của IDE. Indexer cần project build / cài được dependency. File ngoài index (`.vue`) vẫn qua grep.
  - **tree-sitter** — `pip install tree-sitter tree-sitter-language-pack` → khi không có SCIP, chỗ grep khớp chỉ trong comment / chuỗi bị bỏ.

Bản đồ hệ thống (đọc sẵn FastAPI, Vue 3; stack khác qua `stack.commands.system_map` — tạo bằng `/sdlc-builder:adopt map`, [extractor.md](../adopt/extractor.md)): `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/system_map.py [thư mục source]` → `.sdlc/index/system-map.md` (gọn) và `.json` (đủ cột, FK, lời gọi FE). Màn hình → API → hàm xử lý → bảng, phân tích tĩnh, không chạy app. Có bản đồ (lệnh exit 0) thì:

| File | Lấy từ bản đồ | Vẫn phải đọc source |
|---|---|---|
| `interfaces.md` | Bảng Màn hình, API, Job: phiên chính chép bằng lệnh (`sed`), không gõ lại; tiêu đề đổi theo `docs_lang` | Tích hợp ngoài; mô tả còn trống |
| `data.md` | Tên bảng, model; cột + FK trong `.json` | Bảng không có model: DDL / migration; ý nghĩa dữ liệu |
| `modules.md` | Nhóm API theo thư mục, bảng mỗi nhóm chạm tới | Trách nhiệm, phụ thuộc ngoài bản đồ |
| `flows.md` | Chọn luồng và chuỗi màn hình → API → bảng | Hàm xử lý của 3–7 luồng đã chọn: điều kiện, thứ tự, lỗi |
| `risks.md` | Mục "Chưa rõ" → ứng viên | Xác minh từng ứng viên trước khi ghi là lỗi / code chết |

- `overview.md` không lấy từ bản đồ: đọc manifest, file cấu hình.
- Thiếu liên kết ≠ không có (gọi động, DI container, URL tính lúc chạy, auto-import); API của màn hình có thể thừa (tính cả store Pinia). Nhận định dựa trên chỗ thiếu / thừa phải mở source xác minh.
- Giao cho agent: đường dẫn bản đồ + phần thuộc module của agent đó + cột "Vẫn phải đọc source"; không yêu cầu agent liệt kê lại API / màn hình.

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
