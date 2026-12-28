# 単体テスト仕様書 / Đặc tả Unit Test — <Tên tính năng>

<!-- Template: templates/test/test-spec-ut.md
     Mỗi TÍNH NĂNG một file: test-design/test-cases/UT-<tính năng>.md (v-model: test-design/04-unit-test/).
     Mỗi tính năng chia 4 nhóm A / B / C / D (bỏ nhóm không có case; không có UI → không có B). ID theo profile.ids.test.unit, đánh số liên tục trong file.
     qa-engineer điền đến cột Refer, để TRỐNG 4 cột cuối. Kết quả UT KHÔNG điền ở file chung này —
     mỗi người ghi vào test-design/test-results/<tester>/UT-<tính năng>.md (templates/test/test-result.md).
     Nội dung cần xác nhận không xác định được → docs/questions/, không tự đặt kỳ vọng. -->

| Mục | Nội dung |
|---|---|
| ID tài liệu | TS-UT-<tính năng> |
| Tính năng | |
| Phiên bản | 0.1 |
| Ngày | YYYY-MM-DD |
| Tác giả | |
| Trạng thái | draft |
| Increment | <!-- INC-xx (chỉ hybrid) --> |
| Cơ sở | <!-- DD / SCR / API / REQ liên quan --> |

**Quy ước cột**
- **タイプ/Type**: `正常系/Normal` · `異常系/Abnormal` · `境界値/Boundary`
- **Kỹ thuật** (chỉ nhóm A): `example` (mặc định) · `property` (bất biến / round-trip, thư viện property-based của stack) · `snapshot` (output có cấu trúc ổn định) · `fuzz` (input không tin cậy, chỉ khi `config.test.fuzz.enabled`) · `model` (chạy lại đường lỗi TLA+ trong bảng Counterexample của DD; Refer ghi `INV-xxx CE-<lần>`). `property` / `fuzz`: cột Nội dung cần xác nhận ghi **bất biến** phải luôn đúng, không ghi một giá trị.
- **Refer**: ID tài liệu cơ sở (DD-xxx, SCR-xxx, API-xxx, REQ-xxx; tiêu chí chấp nhận ghi ID con REQ-xxx.n); nhóm A / B ghi thêm vị trí test script (`đường/dẫn/test_file::tên_test`).
- **テスト回数/ Số lần test**: số lần đã chạy; chạy lại sau khi sửa BUG → tăng lên 1.
- **結果/ Kết quả**: `OK` · `NG` · `保留/Blocked` · `未実施/Not-run`. Kết quả `NG` → ghi BUG-xxx ngay sau kết quả, ví dụ `NG (BUG-003)`.

## A. Test case có thể kiểm bằng script

<!-- Case kiểm được tự động: logic xử lý, validate, tính toán, API, truy cập DB.
     Mỗi case có test script tương ứng trong thư mục test của source (cột Refer). -->

| ケース番号/ID | タイプ/Type | Kỹ thuật | テスト観点/ Quan điểm test | 事前準備/ Điều kiện tiền đề | アクション/Action steps | 確認内容/ Nội dung cần xác nhận | Refer | テスト実施日/ Ngày thực hiện test | テスト実施者/ Người thực hiện test | テスト回数/ Số lần test | 結果/ Kết quả |
|---|---|---|---|---|---|---|---|---|---|---|---|
| UT-001 | 正常系/Normal | example | | | 1. ...<br>2. ... | | DD-001<br>`tests/...::test_xxx` | | | | |
| UT-002 | 境界値/Boundary | property | Tổng tiền đơn hàng | Sinh ngẫu nhiên danh sách dòng hàng (số lượng 0–999, đơn giá ≥ 0) | 1. Tính tổng | Bất biến: tổng ≥ 0 và bằng Σ(số lượng × đơn giá) | DD-001<br>`tests/...::test_total_property` | | | | |

## B. Test case kiểm bằng UI script trên trình duyệt (config.test.ui_tool, mặc định Playwright)

<!-- Thao tác trên trình duyệt có kỳ vọng xác định được bằng assertion: nhập liệu, validate hiển thị lỗi, chuyển màn hình,
     trạng thái (đang tải / rỗng / lỗi / không quyền), phân quyền theo màn hình. Lấy từ đặc tả SCR-xxx.
     Mỗi case một test script; script chụp screenshot evidence sau mỗi bước có xác nhận (xem agents/qa-engineer.md). -->

| ケース番号/ID | タイプ/Type | テスト観点/ Quan điểm test | 事前準備/ Điều kiện tiền đề | アクション/Action steps | 確認内容/ Nội dung cần xác nhận | Refer | テスト実施日/ Ngày thực hiện test | テスト実施者/ Người thực hiện test | テスト回数/ Số lần test | 結果/ Kết quả |
|---|---|---|---|---|---|---|---|---|---|---|
| UT-0xx | 正常系/Normal | | | 1. ...<br>2. ... | | SCR-001<br>`e2e/...spec.ts::UT-0xx` | | | | |

## C. Test case cần thực hiện và đánh giá thủ công

<!-- Case cần người nhìn và đánh giá, không assert được ổn định: bố cục, thẩm mỹ, so với Figma, câu chữ thông báo,
     trải nghiệm thao tác bàn phím / trình đọc màn hình, in ấn, thiết bị thật. -->

| ケース番号/ID | タイプ/Type | テスト観点/ Quan điểm test | 事前準備/ Điều kiện tiền đề | アクション/Action steps | 確認内容/ Nội dung cần xác nhận | Refer | テスト実施日/ Ngày thực hiện test | テスト実施者/ Người thực hiện test | テスト回数/ Số lần test | 結果/ Kết quả |
|---|---|---|---|---|---|---|---|---|---|---|
| UT-0xx | 正常系/Normal | | | 1. ...<br>2. ... | | SCR-001 | | | | |

## D. Monkey test case — thao tác của người dùng

<!-- Danh sách thao tác người dùng có thể làm, KHÔNG phụ thuộc vào thiết kế: hệ thống phải không lỗi, không mất dữ liệu, không hiển thị sai.
     Gợi ý: nhấn nút nhiều lần liên tiếp, double click; nhấn Back / Forward / Reload giữa chừng; mở nhiều tab cùng thao tác;
     nhập ký tự đặc biệt, emoji, chuỗi rất dài, khoảng trắng, HTML / script; dán dữ liệu lớn; đổi kích thước cửa sổ;
     mất mạng / mạng chậm khi đang gửi; hết phiên đăng nhập giữa chừng; thao tác khi đang tải; truy cập URL trực tiếp không qua màn hình trước. -->

| ケース番号/ID | タイプ/Type | テスト観点/ Quan điểm test | 事前準備/ Điều kiện tiền đề | アクション/Action steps | 確認内容/ Nội dung cần xác nhận | Refer | テスト実施日/ Ngày thực hiện test | テスト実施者/ Người thực hiện test | テスト回数/ Số lần test | 結果/ Kết quả |
|---|---|---|---|---|---|---|---|---|---|---|
| UT-0xx | 異常系/Abnormal | Nhấn nút Lưu liên tục | | 1. Nhập dữ liệu hợp lệ<br>2. Nhấn Lưu 5 lần liên tiếp | Chỉ tạo 1 bản ghi; không lỗi | SCR-001 | | | | |

## Tổng hợp kết quả

<!-- Tổng hợp từ test-design/test-results/*/ (dòng mới nhất mỗi case) — điền khi lập báo cáo test, không điền khi chạy. -->

| Nhóm | Tổng | OK | NG | 保留/Blocked | 未実施/Not-run |
|---|---|---|---|---|---|
| A. Script | | | | | |
| B. UI script | | | | | |
| C. Thủ công | | | | | |
| D. Monkey | | | | | |
| **Tổng** | | | | | |

## Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung | Người sửa | CR |
|---|---|---|---|---|
| 0.1 | YYYY-MM-DD | Tạo mới | | — |
