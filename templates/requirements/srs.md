# Tài liệu yêu cầu (要件定義書) — <Tên hệ thống>

<!-- Template: templates/requirements/srs.md
     Câu hỏi KHÔNG đặt trong tài liệu này — thêm vào docs/questions/, tại chỗ ghi "(chờ Q-xxx)".
     Mọi REQ có ID theo profile.ids.requirement. Xoá các comment hướng dẫn khi hoàn thành. -->

| Mục | Nội dung |
|---|---|
| ID tài liệu | SRS-<mã dự án> |
| Phiên bản | 0.1 |
| Ngày | YYYY-MM-DD |
| Tác giả | |
| Trạng thái | draft <!-- draft / in-review / approved --> |
| Tài liệu liên quan | [project-plan.md](project-plan.md), [Q&A](../questions/) |

## 1. Giới thiệu

### 1.1. Mục đích
<!-- Tài liệu này dùng để làm gì, ai đọc. -->

### 1.2. Bối cảnh nghiệp vụ
<!-- Vấn đề hiện tại, lý do làm hệ thống, mục tiêu kinh doanh. -->

### 1.3. Phạm vi
| Trong phạm vi | Ngoài phạm vi |
|---|---|
| | |

### 1.4. Thuật ngữ
| Thuật ngữ | Giải thích |
|---|---|

## 2. Tổng quan hệ thống

### 2.1. Người dùng và vai trò
| Vai trò | Mô tả | Số lượng dự kiến | Quyền chính |
|---|---|---|---|

### 2.2. Sơ đồ ngữ cảnh
<!-- Mermaid flowchart: hệ thống, người dùng, hệ thống ngoài. -->
```mermaid
flowchart LR
  U[Người dùng] --> S[Hệ thống]
  S --> E[Hệ thống ngoài]
```

### 2.3. Luồng nghiệp vụ chính
<!-- 3–7 luồng. Mỗi luồng: tên, mô tả, sơ đồ (Mermaid) nếu cần. -->

## 3. Yêu cầu chức năng

### 3.1. Danh sách chức năng
| ID | Chức năng | Vai trò | Ưu tiên | Ghi chú |
|---|---|---|---|---|
| REQ-001 | | | Must <!-- Must / Should / Could --> | |

### 3.2. Danh sách màn hình dự kiến
<!-- Màn hình dự kiến từ yêu cầu — chưa phải thiết kế. ID SCR-xxx được giữ lại ở pha design (`design ui`), thiết kế có thể thêm / gộp / tách màn hình.
     Hệ thống không có giao diện → ghi "Không áp dụng". -->

| ID dự kiến | Tên màn hình | Mục đích | Vai trò | REQ | Ghi chú |
|---|---|---|---|---|---|
| SCR-001 | | | | REQ-001 | |

### 3.3. Chi tiết yêu cầu

#### REQ-001: <Tên chức năng>
| Mục | Nội dung |
|---|---|
| Mô tả | <!-- Hệ thống phải ... --> |
| Vai trò | |
| Ưu tiên | Must |
| Điều kiện trước | |
| Luồng chính | 1. ... |
| Luồng thay thế / ngoại lệ | |
| Quy tắc nghiệp vụ | <!-- Công thức, bảng quyết định giữ dạng bảng, không ép thành câu --> |
| Nguồn | <!-- Biên bản họp, email, ticket --> |

Tiêu chí chấp nhận:

| ID | Tiêu chí (EARS) | Ví dụ |
|---|---|---|
| REQ-001.1 | KHI <sự kiện>, hệ thống PHẢI <phản hồi đo được> | <!-- Given ... When ... Then ... với số liệu cụ thể --> |
| REQ-001.2 | NẾU <điều kiện xấu>, THÌ hệ thống PHẢI <phản hồi an toàn> | |
<!-- Mỗi dòng một hành vi, test được riêng; luồng ngoại lệ và quy tắc nghiệp vụ cũng có dòng. Các mẫu câu: agents/requirements-analyst.md.
     Không đánh lại số khi xoá dòng. -->

## 4. Yêu cầu phi chức năng

| ID | Loại | Yêu cầu | Chỉ tiêu đo | Ưu tiên |
|---|---|---|---|---|
| REQ-0xx | Hiệu năng | <!-- Thời gian phản hồi màn hình chính --> | <!-- ≤ 2 giây với 100 người dùng đồng thời --> | Must |
| REQ-0xx | Bảo mật | <!-- Xác thực, phân quyền, mã hóa, log truy cập --> | | |
| REQ-0xx | Khả dụng | <!-- Giờ hoạt động, uptime --> | | |
| REQ-0xx | Sao lưu / phục hồi | | | |
| REQ-0xx | Tương thích | <!-- Trình duyệt, thiết bị, OS --> | | |
| REQ-0xx | Vận hành / bảo trì | <!-- Log, giám sát --> | | |
<!-- Không áp dụng → ghi "Không áp dụng" kèm lý do, không xoá dòng. -->

## 5. Giao diện ngoài

| Hệ thống | Hướng | Dữ liệu | Phương thức | Tần suất |
|---|---|---|---|---|
| | vào / ra | | API / file / DB | |

## 6. Yêu cầu dữ liệu
<!-- Dữ liệu chính cần quản lý, dữ liệu ban đầu / chuyển đổi, thời gian lưu trữ. -->

## 7. Ràng buộc và giả định

### 7.1. Ràng buộc
<!-- Công nghệ bắt buộc, môi trường, pháp lý, ngân sách, thời hạn. -->

### 7.2. Giả định
| # | Giả định | Ảnh hưởng nếu sai | Người xác nhận |
|---|---|---|---|

## 8. Câu hỏi (Q&A)

Câu hỏi về yêu cầu được quản lý tại **[docs/questions/](../questions/)** (lọc cột Pha = `plan`), không ghi trong tài liệu này. Chỗ chưa rõ trong tài liệu ghi `(chờ Q-xxx)`.

<!-- Khi trình duyệt: ghi số câu hỏi còn open / deferred tại thời điểm phát hành phiên bản này. -->
| Thời điểm | Open | Deferred | Answered |
|---|---|---|---|
| v0.1 | | | |

## 9. Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung | Người sửa | CR |
|---|---|---|---|---|
| 0.1 | YYYY-MM-DD | Tạo mới | | — |
