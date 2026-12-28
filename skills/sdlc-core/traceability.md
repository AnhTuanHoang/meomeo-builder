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
- File **chỉ gồm** tiêu đề, dòng `Cập nhật: <ngày>` và bảng. Không thêm mục lịch sử / ghi chú cập nhật: lần chạy → `.sdlc/state/runs.log`, thay đổi trạng thái → `.sdlc/history.log`, khoảng trống → kết quả `check`. `rebuild --write` chỉ giữ bảng, phần khác bị xoá.
- Ma trận lớn → không đọc cả file: `trace_check.py chain <ID>` hoặc `check --scope INC-xx`.

## Thao tác

**Tất định trước**: `python3 scripts/trace_check.py` dựng đồ thị liên kết từ tài liệu — `check [<pha>] [--scope INC-xx] [--all]` (khoảng trống theo mức của pha), `chain <ID>`, `rebuild [--write]` (ma trận tính từ tài liệu, giữ mô tả + cột Kết quả cũ). Quy tắc nhận định nghĩa / liên kết: docstring đầu script. Agent chỉ còn **update-results** (cột Kết quả) và giải thích khoảng trống.

Để script đọc đúng: định nghĩa ID bằng heading bắt đầu bằng ID (`### DD-001: ...`), dòng bảng có ô đầu là ID, hoặc tên file bắt đầu bằng ID; ghi liên kết lên (REQ / BD / DD / INV) ngay trong khối định nghĩa hoặc ở bảng đầu file (vd "Cơ sở", "BD liên quan").

**Tiêu chí chấp nhận** `REQ-001.1` (dòng bảng / gạch đầu dòng / heading trong khối REQ-001): từ pha qa, tiêu chí nào chưa có test ghi đúng ID đó → khoảng trống; ID trùng hoặc nhắc tiêu chí không tồn tại cũng bị báo. REQ không có ID con → xét như trước. Xem: `trace_check.py chain REQ-001`.

**Mục hiện trạng** (`/sdlc-builder:adopt` lập từ code đang chạy): `[as-is]` trên chính dòng định nghĩa → `check` không đòi thiết kế / test / TASK cho mục đó, vẫn xét mồ côi và ID treo. Thay đổi chạm tới mục nào → bỏ `[as-is]` ở mục đó. Không dùng `[as-is]` cho yêu cầu mới.

**Task đã archive** (`.sdlc/archive/**/state*.yaml`): vẫn nằm trong đồ thị, ma trận và `impact.py`; không bị xét mồ côi / ID treo. REQ cũ sửa ở chu kỳ mới vẫn tính là đã có TASK nhờ task cũ → tạo TASK mới theo CR, đừng dựa vào `check`.

- **add**: thêm ID mới vào đúng dòng REQ. ID tham chiếu REQ chưa có trong ma trận → thêm dòng REQ đó.
- **update-results**: có báo cáo test thật đúng code hiện tại → `trace_check.py rebuild --write` tự tính cột Kết quả (case có script theo báo cáo, case thủ công theo dòng người ghi), không sửa tay. Chưa có → từ kết quả của `test` / `implement`, cập nhật cột Kết quả. UT: tổng hợp từ **mọi** `test-results/*/` (dòng mới nhất mỗi case — [test-results.md](test-results.md)), không đọc cột kết quả của test spec UT.
- **check** — báo khoảng trống theo mức của pha hiện tại:
  - REQ chưa có thiết kế (sau design), chưa có test case (sau qa), chưa có TASK (sau implement), chưa chạy/fail (sau test).
  - ID mồ côi: BD/DD/test case không liên kết tới REQ nào.
  - DD có mục 8 (bất biến TLA+): INV chưa có test (sau qa), dòng Counterexample (`CE-<lần>`) chưa có test `model` nào ghi `INV-xxx CE-<lần>` ở cột Refer. Ô DD của ma trận ghi kèm INV: `DD-003 (INV-001, INV-002)`.
  - ID được nhắc trong ma trận nhưng không tồn tại trong tài liệu (Grep).

Kết quả check: bảng khoảng trống (ID, thiếu gì) + tỷ lệ bao phủ theo cột. Dùng làm điều kiện gate (`skills/sdlc-core/gates.md`).
