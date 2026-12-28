# Đặc tả kiểm thử (テスト仕様書) — <ST / UAT> — <Phạm vi>

<!-- Template: templates/test/test-spec.md
     Dùng cho System test (ST) và Acceptance test (UAT). UT → test-spec-ut.md (theo tính năng, nhóm A/B/C/D); IT → test-spec-it.md (theo scenario).
     Mỗi mức test và mỗi module / chức năng một file.
     qa-engineer điền mục 1–3, để TRỐNG các cột kết quả; tester điền kết quả khi chạy.
     Kỳ vọng không xác định được → docs/questions/, không tự đặt kỳ vọng. -->

| Mục | Nội dung |
|---|---|
| ID tài liệu | TS-<mức>-<phạm vi> |
| Mức test | <!-- unit / integration / system / acceptance --> |
| Phiên bản | 0.1 |
| Ngày | YYYY-MM-DD |
| Tác giả | |
| Trạng thái | draft |
| Increment | <!-- INC-xx (chỉ hybrid) --> |
| Cơ sở | <!-- REQ / BD / DD / SCR liên quan --> |

## 1. Phạm vi và quan điểm kiểm thử
<!-- Kiểm tra gì, không kiểm tra gì; quan điểm (テスト観点): luồng chính, luồng thay thế, biên, dữ liệu sai, phân quyền, lỗi, đồng thời. -->

## 2. Điều kiện chung
| Mục | Nội dung |
|---|---|
| Môi trường | |
| Dữ liệu chuẩn bị | |
| Tài khoản | |

## 3. Test case

| ID | Liên kết | Quan điểm | Mục tiêu | Điều kiện trước | Dữ liệu | Các bước | Kết quả mong đợi | Kết quả | Ngày chạy | Người chạy | Bằng chứng | BUG |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ST-001 | REQ-001.1, BD-002, SCR-001 | Luồng chính | | | | 1. ...<br>2. ... | | | | | | |
<!-- Kết quả: pass / fail / blocked / not-run — do tester điền. -->

## 4. Tổng hợp kết quả
<!-- Tester điền khi chạy xong. -->
| Tổng | Pass | Fail | Blocked | Not-run |
|---|---|---|---|---|

## 5. Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung | Người sửa | CR |
|---|---|---|---|---|
| 0.1 | YYYY-MM-DD | Tạo mới | | — |
