# Biên bản review (レビュー記録票) — <Đối tượng>

<!-- Template: templates/review/review-report.md. Ghi vào .sdlc/reviews/<ngày>-<đối tượng>.md. -->

| Mục | Nội dung |
|---|---|
| Đối tượng | <!-- pha / tài liệu / commit range --> |
| Pha | |
| Phiên bản đối tượng | |
| Ngày review | YYYY-MM-DD |
| Reviewer | <!-- agent reviewer / tên người --> |
| Góc nhìn | <!-- theo config.review.perspectives --> |
| Vòng | 1 <!-- / review.max_rounds --> |
| Tài liệu đầu vào đối chiếu | |

## 1. Kết luận

**Gate**: <!-- pass / fail -->

| Critical | Major | Minor | Câu hỏi |
|---|---|---|---|
| | | | |

## 2. Tiêu chí hoàn thành

| # | Tiêu chí (exit_criteria) | Kết quả | Bằng chứng |
|---|---|---|---|
| 1 | | đạt / không đạt / miễn | |
<!-- "miễn" chỉ khi người dùng quyết định: ghi lý do và người duyệt. -->

## 3. Phát hiện

| # | Mức độ | Vị trí | Vấn đề | Lý do | Đề xuất sửa | Repro | Trạng thái |
|---|---|---|---|---|---|---|---|
| 1 | major | srs.md §3.2 REQ-004 | | | | n/a: tài liệu | open <!-- open / fixed / won't fix --> |
<!-- Repro (critical / major khi review code): lệnh fail khi lỗi còn, vd `pytest tests/test_x.py::test_y` (`|` viết `\|`),
     hoặc `R1: <lệnh>` chạy file của khối R1 ở mục 3b; `n/a: <lý do>` khi không phải hành vi chạy được.
     scripts/repro.py chạy cột này: không tái hiện / thiếu → hạ thành câu hỏi. -->

## 3b. Repro
<!-- Mỗi khối: heading `#### R<n> \`<đường dẫn file>\`` + code block. repro.py ghi file, chạy lệnh, xoá file.
#### R1 `tests/test_repro_r1.py`
```python
def test_total_empty():
    assert total([]) == 0
```
-->

| # | Repro | Kết quả (repro.py) |
|---|---|---|

## 4. Câu hỏi cho tác giả

| # | Câu hỏi | Trả lời |
|---|---|---|

## 5. Truy vết
<!-- Kết quả traceability check: khoảng trống, ID mồ côi. -->

## 6. Duyệt

| Vai trò | Người | Ngày | Bằng chứng |
|---|---|---|---|
| Người duyệt | | | <!-- email / biên bản / chữ ký --> |
