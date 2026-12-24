# Kế hoạch dự án (プロジェクト計画書) — <Tên dự án>

<!-- Template: templates/requirements/project-plan.md. Xoá các comment hướng dẫn khi hoàn thành. -->

| Mục | Nội dung |
|---|---|
| ID tài liệu | PP-<mã dự án> |
| Phiên bản | 0.1 |
| Ngày | YYYY-MM-DD |
| Tác giả | |
| Trạng thái | draft |
| Tài liệu liên quan | srs.md |

## 1. Tổng quan

### 1.1. Mục tiêu dự án
<!-- Mục tiêu đo được: ra mắt gì, khi nào, chỉ số thành công. -->

### 1.2. Phương pháp phát triển
<!-- waterfall / hybrid — lý do chọn. Hybrid: phần nào làm trước, phần nào lặp theo increment. -->

## 2. Phạm vi dự án (Project scope)

<!-- Phạm vi CÔNG VIỆC của dự án. Phạm vi CHỨC NĂNG của hệ thống nằm ở srs.md (mục 1.3, 3.1). -->

### 2.1. Phạm vi hệ thống
| Mục | Nội dung |
|---|---|
| Hệ thống / module | <!-- tóm tắt, link srs.md §3.1 --> |
| Người dùng | |
| Hệ thống liên kết | |
| Môi trường | <!-- dev / staging / production — bên nào chuẩn bị --> |

### 2.2. Phạm vi công việc

| Công việc | Trong phạm vi | Bên thực hiện | Ghi chú |
|---|---|---|---|
| Phân tích yêu cầu | ✓ | | |
| Thiết kế cơ bản | ✓ | | |
| Thiết kế chi tiết | ✓ | | |
| Lập trình + Unit test | ✓ | | |
| Integration test | ✓ | | |
| System test | ✓ | | |
| UAT | <!-- hỗ trợ / thực hiện --> | Khách hàng | |
| Chuyển đổi dữ liệu | | | |
| Triển khai production | | | |
| Đào tạo người dùng | | | |
| Bảo hành / bảo trì sau release | | | <!-- thời gian --> |

### 2.3. Ngoài phạm vi
<!-- Liệt kê rõ những việc / chức năng KHÔNG làm, để tránh hiểu nhầm. -->

| # | Hạng mục | Lý do / ghi chú |
|---|---|---|

### 2.4. Sản phẩm bàn giao chính
<!-- Tóm tắt; chi tiết ở mục 4. -->

### 2.5. Giả định và ràng buộc về phạm vi
| # | Nội dung | Loại | Ảnh hưởng nếu thay đổi |
|---|---|---|---|
| | | giả định / ràng buộc | |

### 2.6. Kiểm soát thay đổi phạm vi
<!-- Mọi thay đổi phạm vi → change request (CR-xxx) → phân tích ảnh hưởng (công, lịch) → duyệt → cập nhật tài liệu này. Xem mục 7.2. -->

## 3. Tổ chức

| Vai trò | Người | Trách nhiệm |
|---|---|---|
| PM | | |
| BA | | |
| Dev lead | | |
| QA lead | | |
| Khách hàng — người duyệt | | Duyệt yêu cầu, thiết kế cơ bản, UAT |

## 4. Sản phẩm bàn giao

| # | Sản phẩm | Pha | Người duyệt | Hạn |
|---|---|---|---|---|
| 1 | Tài liệu yêu cầu | plan | | |
| 2 | Thiết kế cơ bản | design-basic | | |
| 3 | Thiết kế chi tiết | design-detail | | |
| 4 | Test spec + kết quả test | qa / test | | |
| 5 | Source code | implement | | |
| 6 | Release note, tài liệu bàn giao | release | | |

## 5. Lịch và milestone

<!-- Chỉ milestone + Gantt mức pha. WBS, effort, phân bổ người: docs/pm/wbs.md (/sdlc-builder:pm schedule). -->

| Milestone | Nội dung | Ngày dự kiến | Tiêu chí hoàn thành |
|---|---|---|---|
| M1 | Duyệt yêu cầu | | |
| M2 | Duyệt thiết kế cơ bản | | |
| M3 | Hoàn thành implement + UT | | |
| M4 | Hoàn thành ST | | |
| M5 | UAT + release | | |

```mermaid
gantt
  dateFormat YYYY-MM-DD
  section Pha
  Yêu cầu        :a1, 2026-01-01, 14d
  Thiết kế cơ bản :a2, after a1, 14d
```

## 6. Rủi ro

<!-- Rủi ro chính khi lập kế hoạch. Quản lý trong suốt dự án: docs/pm/risk-register.md (/sdlc-builder:pm risk); issue: docs/pm/issue-log.md. -->

| # | Rủi ro | Khả năng | Ảnh hưởng | Biện pháp | Người theo dõi |
|---|---|---|---|---|---|

## 7. Quản lý

### 7.1. Giao tiếp
<!-- Họp định kỳ, báo cáo tiến độ (docs/pm/reports/, /sdlc-builder:pm report), kênh liên lạc, cách gửi Q&A cho khách (docs/pm/client-qa.md). -->

### 7.2. Quản lý thay đổi
<!-- Thay đổi tài liệu đã duyệt → change request (CR-xxx) → duyệt → cập nhật. -->

### 7.3. Quản lý chất lượng
<!-- Review mỗi pha, tiêu chí hoàn thành, mức test. -->

## 8. Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung | Người sửa | CR |
|---|---|---|---|---|
| 0.1 | YYYY-MM-DD | Tạo mới | | — |
