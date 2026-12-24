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

Chạy `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/trace_check.py check [--scope INC-xx]` (hybrid: mỗi increment đang chạy một lần) — in nguyên kết quả, không tự Grep / suy luận thêm. Dạng:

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

1. Cột ID: `trace_check.py rebuild --write` (tất định, giữ cột Kết quả).
2. Thao tác **update-results** (UT tổng hợp từ mọi `test-results/*/`).
3. Ghi ngày `Cập nhật`, rồi chạy `check` và in kết quả.

## `rebuild` — dựng lại từ tài liệu

Khi ma trận chưa có, hỏng hoặc lệch nhiều (sau merge nhánh song song). `trace_check.py rebuild` → in diff ma trận tính được vs file hiện tại (giữ mô tả + cột Kết quả) → người dùng đồng ý → `rebuild --write`.

## `<ID>` — chuỗi của một mục — chỉ đọc

`trace_check.py chain <ID>` → chuỗi lên (REQ nguồn) và xuống theo loại; diễn giải thêm kết quả nếu cần. Vẽ chuỗi trước/sau của ID (`REQ-…`, `BD-…`, `SCR-…`, `TC`, `BUG-…`, `CR-…`): REQ nguồn → thiết kế → TASK → test case → kết quả, kèm file định nghĩa từng ID. Dùng trước khi sửa một mục để biết sẽ ảnh hưởng tới đâu.
