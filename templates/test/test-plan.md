# Kế hoạch kiểm thử (テスト計画書) — <Tên hệ thống>

<!-- Template: templates/test/test-plan.md. -->

| Mục | Nội dung |
|---|---|
| ID tài liệu | TP-<mã dự án> |
| Phiên bản | 0.1 |
| Ngày | YYYY-MM-DD |
| Tác giả | |
| Trạng thái | draft |
| Tài liệu liên quan | srs.md, basic-design.md, traceability-matrix.md |

## 1. Mục tiêu và phạm vi

### 1.1. Mục tiêu
### 1.2. Trong phạm vi / ngoài phạm vi
| Trong phạm vi | Ngoài phạm vi |
|---|---|

## 2. Mức kiểm thử

| Mức | Cơ sở | Người thực hiện | Môi trường | Tự động / thủ công | ID test case |
|---|---|---|---|---|---|
| Unit (UT) | DD | Dev | Local / CI | Tự động | UT-xxx |
| Integration (IT) | DD, API | Dev / QA | Staging | | IT-xxx |
| System (ST) | BD, SCR | QA | Staging | | ST-xxx |
| Acceptance (UAT) | REQ | Khách hàng / QA | Staging / UAT | Thủ công | AT-xxx |

## 3. Loại kiểm thử
<!-- Chức năng, giao diện, hiệu năng, bảo mật, tương thích, regression, chuyển đổi dữ liệu — đánh dấu áp dụng / không. -->

| Loại | Áp dụng | Mức | Ghi chú |
|---|---|---|---|

## 4. Môi trường và dữ liệu

### 4.1. Môi trường
| Môi trường | Cấu hình | Người chuẩn bị | Ngày sẵn sàng |
|---|---|---|---|

### 4.2. Dữ liệu test
<!-- Nguồn dữ liệu, cách tạo, ẩn danh hóa dữ liệu thật. -->

### 4.3. Công cụ
<!-- Test framework, E2E tool, quản lý bug. -->

## 5. Tiêu chí

| Mức | Tiêu chí bắt đầu | Tiêu chí kết thúc |
|---|---|---|
| UT | Code hoàn thành, review pass | 100% UT pass, coverage ≥ <!-- 80% --> |
| IT | UT pass | Mọi IT chạy, không BUG critical/major mở |
| ST | IT pass, môi trường sẵn sàng | Mọi ST chạy, không BUG critical/major mở |
| UAT | ST pass | Khách hàng ký xác nhận |

**Tạm dừng / tiếp tục**: <!-- Ví dụ: tạm dừng khi > 30% test case blocked; tiếp tục khi lỗi chặn được sửa. -->

## 6. Phân loại BUG

| Mức độ | Định nghĩa |
|---|---|
| critical | Hệ thống dừng, mất dữ liệu, lỗi bảo mật nghiêm trọng, chức năng chính không dùng được |
| major | Chức năng sai, không có cách khắc phục tạm |
| minor | Sai lệch nhỏ, có cách khắc phục tạm, lỗi hiển thị |

## 7. Lịch

| Mức | Bắt đầu | Kết thúc | Người phụ trách |
|---|---|---|---|

## 8. Rủi ro

| # | Rủi ro | Biện pháp |
|---|---|---|

## 9. Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung | Người sửa | CR |
|---|---|---|---|---|
| 0.1 | YYYY-MM-DD | Tạo mới | | — |
