# Kết quả test theo cá nhân

Tham chiếu của `sdlc-core`. Kết quả **Unit test** (khi implement và khi `/sdlc-builder:test unit`) ghi vào **thư mục riêng của người thực hiện**, không điền vào test spec chung — nhiều dev chạy UT song song không ghi đè / conflict cùng một file.

Các mức áp dụng: `config.test.personal_results` (mặc định `[unit]`). Mức khác (IT / ST / UAT) điền vào test spec như trước.

## Người thực hiện (`tester`)

Slug của `git config user.name` (chữ thường, bỏ dấu, khoảng trắng → `-`; ví dụ `Hoàng Anh Tuấn` → `hoang-anh-tuan`). Không có git user → `$USER`. Agent / hook không tự đặt tên khác.

## Vị trí

```
<paths.test_design>/test-results/
  <tester>/
    UT-<tính năng>.md        # một file mỗi test spec UT, cập nhật mỗi lần chạy
    evidence/                # log, screenshot (thay cho test.evidence_dir chung khi ghi kết quả cá nhân)
```

Template: `templates/test/test-result.md`. Mỗi lần chạy lại một case → **thêm dòng mới** (không sửa dòng cũ), số lần test tăng 1.

## Test spec chung

`test-design/test-cases/UT-<tính năng>.md` chỉ chứa **thiết kế** case. 4 cột kết quả (ngày, người, số lần, kết quả) của UT **để trống** — không ai ghi vào.

## Tổng hợp

Báo cáo test (`test-report.md`), ma trận truy vết (cột Kết quả), `status`, `review test`: đọc **mọi** thư mục `test-results/*/`, mỗi case lấy **dòng mới nhất** (theo ngày, rồi số lần). Hai người có kết quả khác nhau cho cùng case → báo xung đột, lấy kết quả mới nhất, ghi chú người còn lại.
