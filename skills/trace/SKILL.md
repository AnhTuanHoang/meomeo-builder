---
name: trace
description: Ma trận truy vết REQ ↔ BD/DD/SCR ↔ TASK ↔ test — kiểm tra khoảng trống, cập nhật kết quả, dựng lại ma trận, xem chuỗi của một ID. Dùng khi người dùng gọi /sdlc-builder:trace.
disable-model-invocation: true
argument-hint: "[check | update | rebuild | <ID>]"
---

# /sdlc-builder:trace — Ma trận truy vết

Định dạng, thao tác, quy tắc: [`traceability`](../sdlc-core/traceability.md). File: `<paths.test_design>/traceability-matrix.md`.

**Không phải pha**: gọi bất kỳ lúc nào; không kiểm tra gate, không đổi `current_phase` / trạng thái pha, không gọi agent. Đọc profile, config, state (thủ tục mở đầu của [`sdlc-core`](../sdlc-core/SKILL.md) chỉ bước 1). Ma trận là tài liệu sống: **không khóa baseline**. Kết thúc: thêm một dòng `runs.log` (nếu có ghi file).

ID có thể ở dạng cũ (`BD-001`) hoặc kèm owner (`BD-TUANHA-001`) — coi là hai ID khác nhau, xử lý cả hai.

## `check` (mặc định) — chỉ đọc

Thao tác **check** của traceability theo mức của pha hiện tại (`current_phase`; hybrid: từng increment theo `scope`). In:

```
Bao phủ: thiết kế 18/20 (90%) · test case 14/20 (70%) · TASK 12/20 · test pass 8/20 (40%)
Khoảng trống
| ID | Thiếu |
| REQ-AA-004 | chưa có thiết kế (BD/SCR) |
| DD-012 | mồ côi — không liên kết REQ nào |
| UT-031 | có trong ma trận, không có trong tài liệu |
```

Không ghi file. Có khoảng trống → gợi ý command bổ sung (`design`, `qa`, `implement breakdown`, `test`).

## `update` — thêm ID mới + cập nhật kết quả

1. Grep `<paths.docs>`, `<paths.test_design>`, `state.tasks`: ID mới chưa có trong ma trận → thao tác **add** (theo REQ mà mục đó ghi liên kết).
2. Thao tác **update-results** (UT tổng hợp từ mọi `test-results/*/`).
3. Ghi ngày `Cập nhật`, rồi chạy `check` và in kết quả.

## `rebuild` — dựng lại từ tài liệu

Khi ma trận chưa có, hỏng hoặc lệch nhiều (sau merge nhánh song song). Đọc REQ trong SRS (agile: backlog), mỗi REQ một dòng; điền các cột bằng liên kết REQ ghi trong BD/DD/SCR/test case và `state.tasks`; kết quả như `update`. Hiển thị diff với ma trận cũ → người dùng đồng ý mới ghi đè.

## `<ID>` — chuỗi của một mục — chỉ đọc

Vẽ chuỗi trước/sau của ID (`REQ-…`, `BD-…`, `SCR-…`, `TC`, `BUG-…`, `CR-…`): REQ nguồn → thiết kế → TASK → test case → kết quả, kèm file định nghĩa từng ID. Dùng trước khi sửa một mục để biết sẽ ảnh hưởng tới đâu.
