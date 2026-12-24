# Script trích dữ liệu bản đồ của dự án

Tham chiếu của `adopt` bước 1. Plugin đọc sẵn FastAPI + Vue 3; stack khác thì dự án có `.sdlc/scripts/system_map.py` riêng (commit cùng repo).

Script **chỉ trích** dữ liệu và in JSON ra stdout. Nối frontend ↔ backend, tìm chỗ lệch, ghi `.sdlc/index/system-map.md` là việc của `scripts/system_map.py` trong plugin — không chép lại phần đó. Khai trong profile:

```yaml
stack:
  commands:
    system_map: "python3 .sdlc/scripts/system_map.py"
```

Khuôn dạng JSON: docstring của `${CLAUDE_PLUGIN_ROOT}/scripts/system_map.py`. Khóa nào không in thì plugin dùng phần đọc sẵn: Vue 3 + Spring Boot chỉ cần `endpoints`, `jobs`, `tables`; FastAPI + React chỉ cần `screens`, `fe_calls`. In `"jobs": []` = dự án không có job.

## Cách viết

1. Đọc trước: file khai route / controller, 2–3 controller, 1 service, 1 repository, 1 entity, nơi frontend khai route và gọi API. Tìm **quy ước của chính dự án** (hằng số URL, lớp gọi HTTP chung, lớp cha chung).
2. Chỉ dùng thư viện chuẩn Python (hoặc ngôn ngữ của dự án nếu có parser sẵn). Không chạy app, không kết nối DB / mạng, không đọc `.env`. Chỉ in JSON ra stdout, không ghi file.
3. Che comment trước khi dùng regex, giữ nguyên số dòng.
4. Nguồn thường dùng:

| Phần | Lấy từ |
|---|---|
| `endpoints` | Annotation / hàm khai route + prefix của lớp / nhóm; hằng số URL; hoặc file OpenAPI đã có sẵn trong repo |
| `tables` của endpoint | Lần handler → service (field được inject, interface → lớp cài đặt) → repository → entity, SQL |
| `tables` | Annotation / model ORM, migration |
| `screens` | Khai báo router; `files` = component + file nó import (đệ quy), trừ file router |
| `fe_calls` | Lời gọi HTTP, theo lớp bọc của dự án |

5. Không phân giải được → thêm vào `notes` kèm `file:dòng`, không đoán.

Chỗ hay sai:
- **Lời gọi theo quy ước framework** (react-admin `<Resource>`, lớp CRUD chung): ghi `screen` cho từng lời gọi, vì nhiều màn hình chung một file. Đọc code của lớp chung để lấy đúng method, path; màn hình có lớp ghi đè thì lấy theo lớp ghi đè.
- **Hàm bọc nhận tên tài nguyên qua tham số** (`/${resource}/list`): không phải lời gọi thật — ghi ở nơi gọi, hoặc bỏ và đưa vào `notes`.
- Route không ghi method (`@RequestMapping("/x")`) → `ANY`.

## Kiểm tra

Chưa đạt → sửa script, không dùng bản đồ. Làm đủ cả ba:

1. **Đủ**: số endpoint, màn hình, bảng so với `grep` độc lập trên source (đếm annotation / khai báo). Chênh → giải thích được từng cái (nằm trong `notes`, bị comment).
2. **Đúng**: chọn 5 endpoint ở các module khác nhau và 3 màn hình, mở code đi theo tay tới bảng / API, so với bản đồ. Sai do cách trích → sửa rồi chọn mẫu khác.
3. **Chỗ lệch**: mở 5 mục trong "Frontend gọi API không thấy ở backend" và "sai method". Nhiều hơn ~10% số lời gọi, hoặc cùng một kiểu lặp lại → gần như chắc là script trích sai, không phải lỗi sản phẩm.

Báo cho người dùng: số liệu của 1, kết quả mẫu của 2 và 3, số mục trong `notes`.
