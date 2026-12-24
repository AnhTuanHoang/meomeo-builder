# Thiết kế chi tiết (詳細設計書) — <Tên module>

<!-- Template: templates/design/detail-design.md
     Mỗi module (hoặc nhóm chức năng) một file. Mỗi mục xử lý có ID DD-xxx và ghi BD nó chi tiết hóa.
     Phải đủ chi tiết để implement mà không phải đoán. Hybrid: ghi increment (INC-xx).
     Message dùng ID trong message-list.md; quyền theo permission-matrix.md — không viết lại nội dung ở đây. -->

| Mục | Nội dung |
|---|---|
| ID tài liệu | DD-DOC-<module> |
| Phiên bản | 0.1 |
| Ngày | YYYY-MM-DD |
| Tác giả | |
| Trạng thái | draft |
| Increment | <!-- INC-xx (chỉ hybrid) --> |
| Tài liệu liên quan | basic-design.md, api-spec.md, db-design.md, message-list.md, permission-matrix.md, screens/ |

## 1. Tổng quan module

| Mục | Nội dung |
|---|---|
| Trách nhiệm | |
| BD liên quan | BD-0xx |
| Màn hình / API / Batch | SCR-0xx, API-0xx |
| Phụ thuộc | <!-- module khác, thư viện, hệ thống ngoài --> |
| Quyền | <!-- vai trò được dùng — theo permission-matrix.md --> |

## 2. Cấu trúc

### 2.1. Thành phần / class
| Thành phần | Layer | Trách nhiệm |
|---|---|---|
| BookingController | controller | |
| BookingService | service | |
| BookingRepository | repository | |

```mermaid
classDiagram
  BookingController --> BookingService
  BookingService --> BookingRepository
```

## 3. Định nghĩa hạng mục màn hình (画面項目定義)

<!-- Mỗi màn hình của module một bảng. Danh sách hạng mục lấy từ đặc tả màn hình SCR-xxx (thiết kế cơ bản),
     ở đây bổ sung chi tiết để implement: tên vật lý, kiểu dữ liệu, nguồn / đích dữ liệu, điều kiện hiển thị.
     Module không có màn hình → ghi "Không áp dụng". -->

### 3.1. SCR-001: <Tên màn hình>

| No | Tên hạng mục | Tên vật lý | Loại control | I/O | Kiểu dữ liệu | Độ dài / định dạng | Bắt buộc | Giá trị mặc định | Nguồn dữ liệu (hiển thị) | Đích dữ liệu (lưu) | Điều kiện hiển thị / enable | Ghi chú |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Tên phòng | roomName | select | I | string | | ✓ | | `rooms.name` (API-002) | `bookings.room_id` | | |
| 2 | Ngày đặt | bookingDate | date picker | I | date | YYYY-MM-DD | ✓ | Hôm nay | | `bookings.booking_date` | | |
| 3 | Lưu | btnSave | button | — | — | | | | | | Khi form hợp lệ | DD-001 |

<!-- Loại control: label / text / textarea / number / date picker / select / radio / checkbox / table / button / link / file.
     I/O: I (nhập) / O (chỉ hiển thị) / IO. -->

## 4. Check spec (チェック仕様)

<!-- Mọi kiểm tra đầu vào của màn hình / API trong module. Thứ tự thực hiện: theo cột Thứ tự; dừng ở lỗi đầu tiên của mỗi hạng mục hay kiểm tra hết — ghi ở quy ước chung. -->

**Quy ước chung**: <!-- ví dụ: kiểm tra client khi blur + submit; server kiểm tra lại toàn bộ; hiển thị lỗi inline dưới hạng mục; kiểm tra hết các hạng mục rồi mới hiển thị. -->

| No | Màn hình / API | Hạng mục | Loại kiểm tra | Điều kiện lỗi | Thời điểm | Phía | Thứ tự | Message ID |
|---|---|---|---|---|---|---|---|---|
| 1 | SCR-001 | Tên phòng | Bắt buộc | Chưa chọn | submit | client + server | 1 | E0001 |
| 2 | SCR-001 | Ngày đặt | Định dạng | Không đúng YYYY-MM-DD | blur | client | 1 | E0002 |
| 3 | SCR-001 | Ngày đặt | Phạm vi | Trước hôm nay | submit | server | 2 | E0010 |
| 4 | SCR-001 | Ngày đặt + Giờ | Tương quan (相関) | Giờ kết thúc ≤ giờ bắt đầu | submit | client + server | 3 | E0011 |
| 5 | API-003 | room_id + thời gian | Tồn tại / trùng (DB) | Phòng đã có người đặt trùng giờ | — | server | 4 | E0020 |

<!-- Loại kiểm tra: bắt buộc / kiểu / độ dài / định dạng / phạm vi / danh sách giá trị / tương quan giữa hạng mục /
     tồn tại trong DB / trùng lặp / quyền / trạng thái dữ liệu (ví dụ không sửa được khi đã duyệt).
     Message ID tham chiếu message-list.md; message mới → thêm vào message-list.md trước. -->

## 5. Danh sách bảng và quyền truy cập (CRUD)

<!-- Bảng DB mà module dùng và thao tác của từng xử lý. C: thêm · R: đọc · U: sửa · D: xoá (ghi "D(logic)" nếu xoá logic). -->

| Bảng | Tên logic | DD-001 | DD-002 | DD-003 | Ghi chú |
|---|---|---|---|---|---|
| bookings | Đặt phòng | C R | R U | D(logic) | |
| rooms | Phòng | R | R | | |

**Quyền truy cập dữ liệu theo vai trò**
<!-- Giới hạn ở mức dữ liệu (row-level) nếu có, ví dụ nhân viên chỉ xem được đặt phòng của mình; quản lý xem cả phòng ban. Quyền chức năng theo permission-matrix.md. -->

| Bảng | Vai trò | Phạm vi dữ liệu | Thao tác |
|---|---|---|---|

## 6. Chi tiết xử lý

### DD-001: <Tên xử lý>

| Mục | Nội dung |
|---|---|
| BD / REQ | BD-0xx / REQ-0xx |
| Kích hoạt | <!-- API-001, sự kiện click trên SCR-001, batch --> |
| Input | |
| Output | |
| Quyền | <!-- theo permission-matrix.md --> |

**Các bước xử lý**
1. Kiểm tra quyền.
2. Kiểm tra đầu vào: theo check spec mục 4, No x–y.
3. ...

**Sequence**
```mermaid
sequenceDiagram
  Client->>Controller: request
  Controller->>Service: ...
  Service->>Repository: ...
```

**Truy cập dữ liệu**
| Bảng | Thao tác | Điều kiện | Ghi chú |
|---|---|---|---|
| | SELECT / INSERT / UPDATE / DELETE | | |

**Transaction / lock**
<!-- Phạm vi transaction, cách xử lý đồng thời (optimistic / pessimistic lock). -->

**Xử lý lỗi**
| Trường hợp | Xử lý | Message ID | Log |
|---|---|---|---|

## 7. Quy tắc nghiệp vụ / tính toán
<!-- Công thức, bảng quyết định, trạng thái (stateDiagram nếu có vòng đời). -->

## 8. Bất biến và mô hình TLA+

<!-- Bắt buộc khi xử lý có: state machine / vòng đời nhiều trạng thái, nhiều điều kiện chồng chéo, retry / timeout,
     thao tác đồng thời (2 người cùng sửa, batch song song), workflow duyệt nhiều bước. Còn lại → ghi "Không áp dụng — <lý do>".
     Thứ tự: viết bảng bất biến TRƯỚC (câu thường, lấy từ yêu cầu / quy tắc nghiệp vụ), rồi mới viết mô hình.
     Mô hình: models/<tên file DD này>.tla + .cfg cạnh file này (+ .reach.cfg) — đúng tên để implement / model-sync tìm được mô hình của DD.
     Kết quả do bước model-check ghi (<module>.result.json). -->

| Mục | Nội dung |
|---|---|
| Quyết định | <!-- có / không mô hình — user:<tên> / designer, YYYY-MM-DD, lý do (từ bước chọn DD cần mô hình) --> |
| Mô hình | `models/<module>.tla`, `.cfg`, `.reach.cfg` (+ `.view.ts` cho sơ đồ) |
| Phạm vi kiểm | <!-- CONSTANTS: 2 người dùng, 2 phòng, 3 khung giờ, MaxRetry = 2 --> |
| Ngoài mô hình | <!-- những gì mô hình bỏ qua: UI, định dạng dữ liệu, hiệu năng, lỗi mạng ngoài retry... --> |
| Kết quả TLC | <!-- pass / ngày / runner / số trạng thái — theo <module>.result.json --> |

**Bất biến** — mỗi dòng là một `INVARIANT` trong `.cfg`, tên TLA+ không đổi khi sửa mô hình.

| ID | Bất biến (câu thường) | Tên TLA+ | Nguồn (REQ / DD / check spec) | Hậu quả nếu vỡ |
|---|---|---|---|---|
| INV-0xx | Một phòng không có hai lượt đặt `approved` chồng giờ | NoDoubleBooking | REQ-0xx, DD-0xx, check spec #5 | Hai người cùng đến một phòng |

**Hành động** — mỗi action trong `Next` ứng với một xử lý / sự kiện thật.

| Action TLA+ | Xử lý / sự kiện | DD |
|---|---|---|
| Submit(u, r, t) | Người dùng gửi đặt phòng | DD-0xx |

**Trạng thái phải đạt được** (`.reach.cfg`, mỗi dòng phải bị TLC "vi phạm" — chứng minh mô hình không rỗng)

| Tên TLA+ | Trạng thái | 
|---|---|
| Reach_Approved | Có ít nhất một lượt đặt được duyệt |

**Counterexample đã tìm** — giữ cả khi đã sửa; mỗi dòng là nguồn của một test hồi quy kỹ thuật `model` (test spec ghi ở cột Refer `INV-xxx CE-<lần>` — DD đã khóa sau gate, không ghi ngược vào đây).

| Lần | INV | Đường lỗi (từng bước = action) | Nguyên nhân / cách sửa thiết kế |
|---|---|---|---|
| CE-1 | INV-0xx | 1. A gửi đặt P1 9h → 2. B gửi đặt P1 9h → 3. Duyệt A → 4. Duyệt B | Duyệt không kiểm trùng lại → DD-0xx thêm kiểm trùng trong transaction khi duyệt |

## 9. Ghi chú cho implement và unit test
<!-- Điểm dễ sai, trường hợp biên cần UT. Check spec mục 4 là nguồn chính cho test case UT nhóm A / B; mục 8 (bất biến, counterexample) là nguồn cho test kỹ thuật property / model. -->

## 10. Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung | Người sửa | CR |
|---|---|---|---|---|
| 0.1 | YYYY-MM-DD | Tạo mới | | — |
