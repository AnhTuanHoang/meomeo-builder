# Defect list — <Tên dự án>

<!-- Template: templates/pm/defect-list.md. File: docs/pm/defect-list.md. SINH LẠI bằng /sdlc-builder:pm defect — không sửa tay.
     Nguồn duy nhất: test-design/bugs/BUG-*.md (+ docs/issues/BUG-*.md với maintenance). Sửa bug → sửa file BUG rồi chạy lại.
     Ngày mở / đóng / mở lại lấy từ mục "7. Lịch sử" của từng file BUG. -->

| Mục | Nội dung |
|---|---|
| Ngày sinh | YYYY-MM-DD |
| Tổng số BUG | |
| Đang mở | <!-- open + in-progress + fixed (chưa verified) --> |

## 1. Danh sách

<!-- Sắp: chưa đóng trước (critical → minor, cũ → mới), sau đó đã đóng. Tuổi = số ngày từ ngày phát hiện tới hôm nay (đã đóng: tới ngày đóng). -->

| ID | Ticket KH | Tóm tắt | Mức test / nguồn | Liên quan | Mức độ | Ưu tiên | Trạng thái | Người xử lý | Ngày phát hiện | Ngày đóng | Tuổi (ngày) | Mở lại | Loại nguyên nhân |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BUG-001 | | | | | | | | | | | | | |

## 2. Thống kê

### 2.1. Theo mức độ × trạng thái

| Mức độ | open | in-progress | fixed | verified | closed | rejected | Tổng |
|---|---|---|---|---|---|---|---|
| critical | | | | | | | |
| major | | | | | | | |
| minor | | | | | | | |
| **Tổng** | | | | | | | |

### 2.2. Theo mức test phát hiện × loại nguyên nhân

<!-- Bug phát hiện muộn (UAT / production) có nguyên nhân yêu cầu / thiết kế → dấu hiệu review / test sớm chưa tốt. -->

| Mức test / nguồn | yêu cầu | thiết kế | code | dữ liệu | môi trường | chưa phân tích | Tổng |
|---|---|---|---|---|---|---|---|
| UT | | | | | | | |
| IT | | | | | | | |
| ST | | | | | | | |
| UAT | | | | | | | |
| production | | | | | | | |

### 2.3. Xu hướng theo tuần

<!-- Mới = phát hiện trong tuần; Đóng = chuyển closed trong tuần; Còn mở = cuối tuần. -->

| Tuần (bắt đầu) | Mới | Đóng | Mở lại | Còn mở |
|---|---|---|---|---|
| YYYY-MM-DD | | | | |

### 2.4. Chỉ số

| Chỉ số | Giá trị | Ghi chú |
|---|---|---|
| Thời gian xử lý trung bình (ngày, BUG đã đóng) | | |
| Tỷ lệ mở lại | | số BUG mở lại ≥ 1 / tổng |
| BUG critical / major đang mở | | |
| BUG mở quá `monitor.bug_stale_days` ngày | | |
| Mật độ bug | | <!-- / KLOC hoặc / số test case — chỉ khi dự án có chuẩn --> |
