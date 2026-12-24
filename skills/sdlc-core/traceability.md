# traceability

Tham chiếu của `sdlc-core` — command đọc file này khi cần.

File: `<paths.test_design>/traceability-matrix.md`. Bắt buộc với `v-model` (`traceability: required`), khuyến nghị với methodology khác.

## Định dạng

```markdown
# Ma trận truy vết

Cập nhật: 2026-10-22 — quản lý bởi sdlc-builder, không sửa tay cột Kết quả.

| REQ | Mô tả ngắn | BD | DD | SCR | TASK | AT | ST | IT | UT | Kết quả |
|---|---|---|---|---|---|---|---|---|---|---|
| REQ-001 | Đăng nhập | BD-001 | DD-003, DD-004 | SCR-001 | TASK-001 | AT-001 | ST-001, ST-002 | IT-001 | UT-001, UT-002 | ✅ 6/6 |
```

- Mỗi dòng một REQ. Ô nhiều ID → phân tách bằng dấu phẩy.
- Cột `Kết quả`: `✅ pass/tổng`, `❌ có fail (BUG-xxx)`, `⏳ chưa chạy`, `—` chưa có test.
- Agile: cột BD/DD gộp thành `Design`, bỏ IT/ST nếu không dùng.
- Ma trận quá lớn (trên ~200 REQ) → tách theo module: `traceability-matrix/<module>.md`.

## Thao tác

- **add**: thêm ID mới vào đúng dòng REQ. ID tham chiếu REQ chưa có trong ma trận → thêm dòng REQ đó.
- **update-results**: từ kết quả của `test` / `implement`, cập nhật cột Kết quả. UT: tổng hợp từ **mọi** `test-results/*/` (dòng mới nhất mỗi case — [test-results.md](test-results.md)), không đọc cột kết quả của test spec UT.
- **check** — báo khoảng trống theo mức của pha hiện tại:
  - REQ chưa có thiết kế (sau design), chưa có test case (sau qa), chưa có TASK (sau implement), chưa chạy/fail (sau test).
  - ID mồ côi: BD/DD/test case không liên kết tới REQ nào.
  - ID được nhắc trong ma trận nhưng không tồn tại trong tài liệu (Grep).

Kết quả check: bảng khoảng trống (ID, thiếu gì) + tỷ lệ bao phủ theo cột. Dùng làm điều kiện gate (`skills/sdlc-core/gates.md`).
