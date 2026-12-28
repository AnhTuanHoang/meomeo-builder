# 結合テスト仕様書 / Đặc tả Integration Test — <Phạm vi>

<!-- Template: templates/test/test-spec-it.md
     File: test-design/test-cases/IT-<phạm vi>.md (v-model: test-design/03-integration-test/).
     Chia theo SCENARIO: mỗi scenario là một luồng nối nhiều chức năng (màn hình → API → DB → batch / hệ thống ngoài),
     các bước thao tác thể hiện dữ liệu đi qua từng chức năng. ID scenario theo profile.ids.test.integration.
     qa-engineer điền đến cột Refer, để TRỐNG các cột kết quả; tester điền khi chạy.
     Nội dung cần xác nhận không xác định được → docs/questions/. -->

| Mục | Nội dung |
|---|---|
| ID tài liệu | TS-IT-<phạm vi> |
| Phạm vi | |
| Phiên bản | 0.1 |
| Ngày | YYYY-MM-DD |
| Tác giả | |
| Trạng thái | draft |
| Increment | <!-- INC-xx (chỉ hybrid) --> |
| Cơ sở | <!-- DD / BD / API / SCR liên quan --> |

**Quy ước cột**: giống UT (`templates/test/test-spec-ut.md`), kể cả cột **Kỹ thuật** (`example` · `property` · `snapshot` · `fuzz` · `model`). `config.test.strategy: trophy` → mọi scenario **có script** chạy với DB / dịch vụ thật (Testcontainers, docker compose), chỉ mock hệ thống ngoài không kiểm soát; đầu file script ghi `covers: <file / thư mục / glob>` của code scenario bao phủ (hook health check tính là đã có test). **結果/ Kết quả**: `OK` · `NG (BUG-xxx)` · `保留/Blocked` · `未実施/Not-run`. Scenario `OK` khi mọi bước `OK`.

## Danh sách scenario

| ケース番号/ID | Scenario | Chức năng được nối | タイプ/Type | Kỹ thuật | Refer | 結果/ Kết quả |
|---|---|---|---|---|---|---|
| IT-001 | Đặt phòng họp và nhận thông báo | SCR-002 → API-003 → bookings → batch gửi mail | 正常系/Normal | example | REQ-003.1, DD-005, DD-009<br>`tests/integration/test_booking_flow.py` | |

---

## IT-001: <Tên scenario>

| Mục | Nội dung |
|---|---|
| タイプ/Type | 正常系/Normal <!-- / 異常系/Abnormal / 境界値/Boundary --> |
| テスト観点/ Quan điểm test | <!-- Ví dụ: dữ liệu nhập ở màn hình được lưu đúng và batch đọc được --> |
| Chức năng được nối | <!-- SCR-xxx → API-xxx → bảng → batch / hệ thống ngoài --> |
| 事前準備/ Điều kiện tiền đề | <!-- tài khoản, dữ liệu master, trạng thái hệ thống, mock hệ thống ngoài --> |
| Refer | <!-- REQ / BD / DD / API / SCR + vị trí script --> |

**Các bước**

| Bước | アクション/Action steps | Chức năng | 確認内容/ Nội dung cần xác nhận | 結果/ Kết quả |
|---|---|---|---|---|
| 1 | Đăng nhập bằng tài khoản nhân viên | SCR-001, API-001 | Chuyển tới màn hình danh sách phòng | |
| 2 | Chọn phòng, ngày giờ, nhấn Đặt | SCR-002, API-003 | Thông báo đặt thành công; bảng `bookings` có 1 bản ghi trạng thái `pending` | |
| 3 | Chạy batch gửi thông báo | BATCH-001 | Người duyệt nhận được mail có đúng nội dung đặt phòng | |

**Thực hiện**

| テスト実施日/ Ngày thực hiện test | テスト実施者/ Người thực hiện test | テスト回数/ Số lần test | 結果/ Kết quả | Ghi chú |
|---|---|---|---|---|
| | | | | |

---

## Tổng hợp kết quả

<!-- Tester điền khi chạy xong. -->

| Tổng scenario | OK | NG | 保留/Blocked | 未実施/Not-run |
|---|---|---|---|---|
| | | | | |

## Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung | Người sửa | CR |
|---|---|---|---|---|
| 0.1 | YYYY-MM-DD | Tạo mới | | — |
