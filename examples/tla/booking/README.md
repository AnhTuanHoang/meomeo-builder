# Ví dụ — bất biến + TLA+ cho đặt phòng họp

Mẫu cho mục 8 "Bất biến và mô hình TLA+" của thiết kế chi tiết (`templates/design/detail-design.md`) và bước `model-check` của `/sdlc-builder:design detail`. Trong dự án thật, các file này nằm ở `docs/03-detail-design/models/` cạnh DD.

| File | Vai trò |
|---|---|
| `booking.tla` | Mô hình có **lỗi thiết kế cố ý**: bước Duyệt không kiểm trùng lại |
| `booking_fixed.tla` | Đã sửa: Duyệt kiểm trùng (`~Taken(q)`) |
| `*.cfg` | Phạm vi kiểm (2 người dùng, 1 phòng, 1 khung giờ) + luật `INVARIANT` |
| `*.reach.cfg` | Trạng thái phải đạt được (đã duyệt / từ chối / huỷ) — phải bị TLC "vi phạm" |
| `*.view.ts` | View của statechart: nhãn trạng thái / bước bằng câu thường cho sơ đồ |
| `*.result.json`, `*.report.md`, `*.chart.mmd` | Output do `scripts/tla_check.py` sinh ra (runner statechart) |

## Chạy

```sh
python3 scripts/tla_check.py examples/tla/booking     # từ gốc repo plugin
```

Cần một runner (`config.formal.tla.runner`):
- **statechart** (pstack đã cài): cần Node ≥ 22.18 và `mise` trong `PATH` (`~/.local/bin`); lần đầu tự cài TLC + Java (cần mạng).
- **tlc**: `tla2tools.jar` + java — đặt `formal.tla.tla2tools` hoặc env `TLA2TOOLS_JAR`.

Exit `1` là đúng kỳ vọng: `booking.tla` vỡ `NoDoubleBooking`, `booking_fixed.tla` pass.

## Kết quả

`booking.report.md` — đường lỗi ngắn nhất:

```
0. Phòng trống
1. gửi đặt phòng: 1 yêu cầu chờ duyệt
2. gửi đặt phòng: 2 yêu cầu chờ duyệt
3. quản lý duyệt: Đã có lượt duyệt, còn yêu cầu chờ
4. quản lý duyệt: Hai lượt cùng được duyệt      ← vỡ INV-001
```

## Ghi vào DD (mục 8) như thế nào

**Bất biến**

| ID | Bất biến (câu thường) | Tên TLA+ | Nguồn | Hậu quả nếu vỡ |
|---|---|---|---|---|
| INV-001 | Một phòng không có hai lượt `approved` cùng khung giờ | NoDoubleBooking | REQ-003, DD-005, check spec #5 | Hai người cùng đến một phòng |

**Hành động**

| Action TLA+ | Xử lý / sự kiện | DD |
|---|---|---|
| Submit(q) | Người dùng gửi đặt phòng (chặn nếu khung đã có lượt duyệt) | DD-004 |
| Approve(q) | Quản lý duyệt | DD-005 |
| Reject(q) | Quản lý từ chối | DD-005 |
| Cancel(q) | Người dùng / quản lý huỷ | DD-006 |

**Counterexample đã tìm**

| Lần | INV | Đường lỗi | Nguyên nhân / cách sửa thiết kế |
|---|---|---|---|
| CE-1 | INV-001 | 1. A gửi đặt r1 s1 → 2. B gửi đặt r1 s1 → 3. Duyệt A → 4. Duyệt B | Kiểm trùng chỉ ở bước gửi; hai yêu cầu cùng chờ thì đều qua → DD-005 kiểm trùng lại trong transaction khi duyệt (khóa hàng theo phòng + khung giờ) |

**Test do qa-engineer viết từ đây**

| Test | Kỹ thuật | Refer |
|---|---|---|
| IT-0xx: hai người gửi đặt cùng khung, duyệt lần lượt → lần duyệt thứ hai bị từ chối (E0020) | `model` | DD-005 INV-001 CE-1 |
| UT-0xx: chuỗi thao tác ngẫu nhiên Submit / Approve / Reject / Cancel, sau mỗi bước không có hai lượt `approved` trùng khung | `property` (stateful) | DD-005 INV-001 |
