# Báo cáo kết quả của command

Tham chiếu của `sdlc-core`. **Mọi command** (init, plan, design, qa, implement, test, review, release) kết thúc — thành công hay dừng giữa chừng — đều in báo cáo theo khuôn này, rồi mới in `on_success.message` / `on_error.message` của flow.

## Quy đổi pass / fail / bỏ qua

| Loại | ✅ pass | ❌ fail | ⏭ bỏ qua |
|---|---|---|---|
| Bước của flow | thực hiện xong | lỗi, đã hết lượt tự sửa / dừng | `condition` sai, `mode: optional` lỗi, người dùng yêu cầu bỏ |
| Health check (hook) | `health-last.json` = pass | fail / exhausted | hook tắt, không có lệnh / không có file thay đổi |
| Tiêu chí hoàn thành (`exit_criteria`) | đạt | không đạt | miễn (kèm người duyệt) |
| Test case | OK | NG | 保留 / Blocked, 未実施 / Not-run |
| Phát hiện review | — | critical / major (chặn gate) | minor (không chặn) |
| Task (implement) | done | blocked / needs-design-change | không chọn trong lần chạy này |

Số liệu lấy từ kết quả thật (state, `health-last.json`, biên bản review, test spec / `test-results/`), **không ước lượng**. Không có dữ liệu → ghi `—` và lý do.

## Khuôn

```markdown
## Kết quả /sdlc-builder:<command> <tham số> — <phạm vi / increment>

**Tổng:** ✅ <n> pass · ❌ <n> fail · ⏭ <n> bỏ qua   →   <Hoàn thành | Dừng ở bước <id>>

| Bước | Kết quả | Ghi chú |
|---|---|---|
| open | ✅ | |
| project-type-prep | ⏭ | greenfield — không cần |
| write-requirements | ✅ | tự sửa 1 lần (health check: placeholder) |
| review | ❌ | 1 tiêu chí không đạt — xem chi tiết |

| Kiểm tra | ✅ pass | ❌ fail | ⏭ bỏ qua |
|---|---|---|---|
| Health check | 2 | 0 | 0 |
| Tiêu chí hoàn thành | 5 | 1 | 0 |
| Test case | — | — | — |
| Phát hiện review (chặn / không chặn) | — | 1 | 2 |

### ❌ Chi tiết fail
1. **<ID / vị trí>** — <hiện tượng: kỳ vọng gì, thực tế gì>
   - Nguyên nhân: <nguyên nhân gốc; chưa rõ → ghi "chưa xác định" + đã thử gì>
   - Đã làm: <tự sửa n/<tối đa> lần, advisor, ...>
   - Cần làm: <ai — làm gì; ví dụ "bạn: trả lời Q-004", "dev: sửa BUG-002">

### ⏭ Bỏ qua
- <mục> — <lý do>

**Bước tiếp:** <lệnh>
```

## Quy tắc

- Mỗi fail **phải có** nguyên nhân (hoặc "chưa xác định") và "cần làm"; không chỉ liệt kê ID.
- Fail đã được tự sửa thành pass trong lần chạy → tính là ✅, ghi "tự sửa n lần" ở Ghi chú; không đưa vào "Chi tiết fail".
- Nhiều hơn 10 fail cùng loại → nhóm theo nguyên nhân, liệt kê 10 mục đầu, ghi đường dẫn tài liệu chứa đầy đủ (biên bản review, báo cáo test).
- Dừng giữa chừng (`on_error`) → vẫn in báo cáo, các bước chưa chạy ghi `⏭ chưa chạy`.
- Viết theo `config.i18n.language`.
