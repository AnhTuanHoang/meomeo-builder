# Danh sách message (メッセージ一覧) — <Tên hệ thống>

<!-- Template: templates/design/message-list.md. File: docs/02-basic-design/message-list.md
     SSOT cho mọi message hiển thị cho người dùng và mã lỗi API. Thiết kế chi tiết, check spec, api-spec chỉ tham chiếu Message ID.
     Thêm message mới ở cuối nhóm; không đổi nghĩa / không dùng lại ID đã dùng — message bỏ đi → trạng thái "ngừng dùng". -->

| Mục | Nội dung |
|---|---|
| ID tài liệu | MSG-DOC-<mã dự án> |
| Phiên bản | 0.1 |
| Ngày | YYYY-MM-DD |
| Tác giả | |
| Trạng thái | draft |
| Ngôn ngữ hiển thị | <!-- vi / ja / en --> |
| Tài liệu liên quan | basic-design.md, api-spec.md, detail-design |

## 1. Quy ước

### 1.1. Message ID

| Tiền tố | Loại | Dùng khi | Cách hiển thị mặc định |
|---|---|---|---|
| E | Lỗi (Error) | Không thực hiện được, người dùng phải sửa | Inline dưới hạng mục / dialog |
| W | Cảnh báo (Warning) | Thực hiện được nhưng cần lưu ý | Dialog / banner |
| I | Thông tin (Info) | Thông báo kết quả thành công | Toast |
| C | Xác nhận (Confirm) | Hỏi trước thao tác khó hoàn tác | Dialog OK / Hủy |
| S | Lỗi hệ thống (System) | Lỗi không lường trước, lỗi kết nối | Màn hình lỗi / dialog |

Định dạng: `<tiền tố><4 chữ số>`, ví dụ `E0001`. Khoảng số: <!-- 0001–0099 chung, 0100–0199 module A ... -->

### 1.2. Tham số
Tham số trong message viết `{0}`, `{1}`... theo thứ tự; cột Tham số ghi ý nghĩa.

### 1.3. Văn phong
<!-- Ví dụ: câu ngắn, không đổ lỗi cho người dùng, nói cách khắc phục; kết thúc bằng dấu chấm; không dùng mã kỹ thuật trong nội dung. -->

## 2. Message dùng chung

| Message ID | Loại | Nội dung (vi) | Nội dung (ja) | Tham số | Cách hiển thị | Ghi chú |
|---|---|---|---|---|---|---|
| E0001 | E | Vui lòng nhập {0}. | {0}を入力してください。 | {0}: tên hạng mục | Inline | Bắt buộc |
| E0002 | E | {0} không đúng định dạng. | {0}の形式が正しくありません。 | {0}: tên hạng mục | Inline | Định dạng |
| E0003 | E | {0} tối đa {1} ký tự. | {0}は{1}文字以内で入力してください。 | {0}: tên hạng mục, {1}: độ dài | Inline | Độ dài |
| I0001 | I | Đã lưu. | 保存しました。 | | Toast | |
| C0001 | C | Bạn có chắc muốn xoá? | 削除してもよろしいですか？ | | Dialog | |
| S0001 | S | Đã xảy ra lỗi hệ thống. Vui lòng thử lại sau. | システムエラーが発生しました。しばらくしてから再度お試しください。 | | Dialog | HTTP 500 |
| S0002 | S | Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại. | セッションの有効期限が切れました。再度ログインしてください。 | | Dialog → màn hình đăng nhập | HTTP 401 |
| S0003 | S | Bạn không có quyền thực hiện thao tác này. | この操作を行う権限がありません。 | | Dialog | HTTP 403 |
| S0004 | S | Không tìm thấy dữ liệu. Dữ liệu có thể đã bị xoá. | データが見つかりません。削除された可能性があります。 | | Dialog | HTTP 404 |
<!-- Cột ngôn ngữ: giữ cột theo ngôn ngữ hiển thị của hệ thống, bỏ cột không dùng. -->

## 3. Message theo module

### 3.1. <Tên module>

| Message ID | Loại | Nội dung (vi) | Nội dung (ja) | Tham số | Cách hiển thị | Dùng ở | Trạng thái |
|---|---|---|---|---|---|---|---|
| E0100 | E | | | | | SCR-0xx, API-0xx | dùng <!-- dùng / ngừng dùng --> |

## 4. Ánh xạ mã lỗi API

<!-- API trả mã lỗi trùng Message ID để frontend hiển thị đúng message. -->

| HTTP | Message ID | Ý nghĩa |
|---|---|---|
| 400 | E0001–E0099 | Lỗi validate |
| 401 | S0002 | Chưa xác thực / hết phiên |
| 403 | S0003 | Không có quyền |
| 404 | S0004 | Không tìm thấy |
| 500 | S0001 | Lỗi hệ thống |

## 5. Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung | Người sửa | CR |
|---|---|---|---|---|
| 0.1 | YYYY-MM-DD | Tạo mới | | — |
