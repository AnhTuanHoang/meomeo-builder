# stack-detect

Tham chiếu của `sdlc-core` — command đọc file này khi cần.

## Cách phát hiện

1. Tìm file manifest ở gốc repo và 1–2 cấp thư mục con (monorepo, `source-code/backend/`...): bảng [stacks.md](stacks.md).
2. **Ưu tiên lệnh đã khai báo trong dự án** hơn lệnh gợi ý, theo thứ tự: `.gitlab-ci.yml` / `.github/workflows/` (lệnh CI thật) → `Makefile` / `Taskfile` → `scripts` của manifest (`package.json`, `composer.json`) → bảng gợi ý.
3. Framework: đọc dependency trong manifest (ví dụ `spring-boot-starter-web`, `react`, `@nestjs/core`, `django`). Khớp bảng nhận diện của [packs](packs/README.md) → `stack.packs` (kèm thư mục nếu monorepo); hỏi các `options` của pack (vd Odoo: version) → `stack.pack_options`. Có pack → **lệnh lấy từ mục Lệnh của pack** (`scripts/pack.py <pack> --sections Lệnh` — pack dự án `.sdlc/packs/` ghi đè được) (ưu tiên hơn bảng chung của stacks.md, sau lệnh CI / Makefile của dự án).
4. DB: driver trong dependency, `docker-compose.yml`, file cấu hình (`application.yml`, `sample-variable` — không đọc `.env*`).
5. Lệnh **giới hạn theo file** (`test_changed`, `lint_changed`): đề xuất theo bảng thứ hai trong [stacks.md](stacks.md) cho tool test / lint dự án đang dùng. Không chắc cú pháp → để trống (hook sẽ chạy lệnh đầy đủ). Lệnh xuất kết quả test (`test_report`): theo bảng cuối [stacks.md](stacks.md); `v-model` bắt buộc có mới qua gate implement / test.
6. Formatter: chỉ đề xuất `format` khi formatter đã được cấu hình trong dự án (file config hoặc dependency có sẵn). Không tự thêm formatter.

## Monorepo / nhiều stack

Mỗi thư mục con có manifest riêng → một bộ lệnh riêng. Lệnh tổng trong profile chạy cả hai, ví dụ `build: "cd source-code/backend && ./gradlew build && cd ../frontend && npm run build"`. Lệnh phức tạp → đề xuất người dùng tạo `Makefile` thay vì ghi chuỗi dài.

## Migration

Stack hiện tại → `stack`; stack đích (người dùng cho biết, hoặc phát hiện từ thư mục code mới) → `stack.target` cùng cấu trúc.

## Xác minh

Chỉ khi người dùng đồng ý: chạy thử từng lệnh (build trước, rồi test, lint). Lệnh fail → báo lỗi, đề xuất sửa; không ghi lệnh chưa chạy được mà không đánh dấu `# chưa xác minh`.

## Kết quả

Khối YAML `stack:` sẵn sàng ghi vào profile + danh sách điểm chưa chắc.
