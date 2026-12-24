---
name: qa
description: Thiết kế test — test plan, test case theo mức (acceptance/system/integration/unit), test script tự động, liên kết về REQ/BD/DD/SCR. Không chạy test (việc của /sdlc-builder:test). Dùng khi người dùng gọi /sdlc-builder:qa.
disable-model-invocation: true
argument-hint: "[plan | acceptance | system | integration | unit] [REQ-xxx | BD-xxx | DD-xxx ...]"
---

# /sdlc-builder:qa

**Thứ tự bước: `${CLAUDE_PLUGIN_ROOT}/flows/qa.yaml`** — đọc flow và thực hiện lần lượt từng bước (quy tắc: `${CLAUDE_PLUGIN_ROOT}/flows/README.md`). Các mục dưới đây là chi tiết của từng bước (`self#...` trong flow).

Áp dụng thủ tục mở đầu / kết thúc của [`sdlc-core`](../sdlc-core/SKILL.md). Pha: `qa-<mức>` (v-model) hoặc `qa` (waterfall, agile).

## 1. Mức test và đầu vào

| Mức | Đầu vào (đã duyệt) | Nơi ghi (v-model / waterfall, hybrid / agile) |
|---|---|---|
| `plan` | REQ, project-plan | `test-design/00-test-plan/` / `test-plan/` / — |
| `acceptance` | REQ, SCR | `01-acceptance-test/` / `test-cases/` / `acceptance/` |
| `system` | BD, SCR | `02-system-test/` / `test-cases/` / `regression/` |
| `integration` | DD | `03-integration-test/` / `test-cases/` / — |
| `unit` | DD (module) | `04-unit-test/` / `test-cases/` / — |

Không có `$ARGUMENTS` → mức theo `current_phase`; waterfall mặc định làm `plan` rồi lần lượt các mức. `hybrid`: `qa system` (ST + UAT, cả dự án, sau thiết kế cơ bản) và `qa unit` (UT + IT, theo một increment — `INC-xx` trong tham số, mặc định `current_increment`); `qa system` viết dần theo increment đã duyệt `design-screen`.

## 2. Nguồn bổ sung

- **SCR (đặc tả màn hình, `design ui`)**: bảng hạng mục, validate, sự kiện, trạng thái của từng màn hình → test case UI (nhập liệu, validate, chuyển màn hình, trạng thái rỗng/lỗi/không quyền).
- **Memory**: `patterns.md` loại `pitfall` / `lesson` và BUG cũ trong state → test case cho lỗi đã từng xảy ra.
- `maintenance`: test tái hiện BUG (phải fail trên code hiện tại) + regression vùng ảnh hưởng (từ impact-analysis).
- `migration`: test so sánh kết quả cũ vs mới với cùng đầu vào.

## 3. Thiết kế test

Giao cho agent `qa-engineer`. Prompt gồm: mức test, đầu vào, nguồn bổ sung, nơi ghi test case và test script (thư mục test theo convention stack — mục **Test** của pack trong `profile.stack.packs`, lấy bằng `scripts/pack.py <pack> --sections Test`, [packs](../sdlc-core/packs/README.md)), `ids.test.<mức>`, `config.test.result_format`, quy tắc [`doc-writing`](../sdlc-core/doc-writing.md).

Template theo mức: UT → `test-spec-ut.md` (mỗi tính năng một file, nhóm A script / B UI script / C thủ công / D monkey); IT → `test-spec-it.md` (scenario nối chức năng); ST / UAT → `test-spec.md`. Bảng ánh xạ: [`doc-writing`](../sdlc-core/doc-writing.md).

Test script tự động: unit/integration theo framework test của stack; case trên màn hình (UT nhóm B, ST / UAT có UI) → UI script bằng `config.test.ui_tool` (mặc định Playwright), mỗi bước xác nhận chụp screenshot evidence. `ui_tool: none` → các case đó là thủ công.

## 4. Kết thúc

- State: pha qa → `in-review`, `outputs`.
- [`traceability`](../sdlc-core/traceability.md) add test ID; check → REQ/BD/DD chưa có test case ở mức này.
- Bước tiếp: `/sdlc-builder:review qa`.
