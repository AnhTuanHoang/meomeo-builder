---
name: qa
description: Thiết kế test — test plan, test case theo mức (acceptance/system/integration/unit), test script tự động, liên kết về REQ/BD/DD/SCR. Không chạy test (việc của /sdlc-builder:test). Dùng khi người dùng gọi /sdlc-builder:qa.
disable-model-invocation: true
argument-hint: "[plan | acceptance | system | integration | unit] [REQ-xxx | BD-xxx | DD-xxx ...] [mutants]"
---

# /sdlc-builder:qa

**Thứ tự bước: `.sdlc/flows/qa.yaml` của dự án nếu có (ghép với flow plugin khi có `extends`), không thì `${CLAUDE_PLUGIN_ROOT}/flows/qa.yaml`** — đọc flow và thực hiện lần lượt từng bước (quy tắc: `${CLAUDE_PLUGIN_ROOT}/flows/README.md`). Các mục dưới đây là chi tiết của từng bước (`self#...` trong flow).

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
- **Bất biến TLA+ (DD mục 8)**: mỗi INV → test property / stateful (assert bất biến sau mỗi bước); mỗi dòng Counterexample `CE-<lần>` → test kỹ thuật `model` chạy lại đúng đường lỗi trên code thật. Ở mức `unit` (logic thuần) hoặc `integration` (đồng thời, transaction, nhiều service) tuỳ nơi bất biến được giữ.
- **Memory**: `patterns.md` loại `pitfall` / `lesson` và BUG cũ trong state → test case cho lỗi đã từng xảy ra.
- `maintenance`: test tái hiện BUG (phải fail trên code hiện tại) + regression vùng ảnh hưởng (từ impact-analysis).
- `migration`: test so sánh kết quả cũ vs mới với cùng đầu vào.

## 3. Thiết kế test

Giao cho agent `qa-engineer`. Prompt gồm: mức test, đầu vào, nguồn bổ sung, nơi ghi test case và test script (thư mục test theo convention stack — mục **Test** của pack trong `profile.stack.packs`, lấy bằng `scripts/pack.py <pack> --sections "Test,Kỹ thuật test"`, [packs](../sdlc-core/packs/README.md)), `ids.test.<mức>`, `config.test.result_format`, `config.test.strategy`, `config.test.techniques`, `config.test.fuzz.enabled`, quy tắc [`doc-writing`](../sdlc-core/doc-writing.md).

Template theo mức: UT → `test-spec-ut.md` (mỗi tính năng một file, nhóm A script / B UI script / C thủ công / D monkey); IT → `test-spec-it.md` (scenario nối chức năng); ST / UAT → `test-spec.md`. Bảng ánh xạ: [`doc-writing`](../sdlc-core/doc-writing.md).

**Chiến lược và kỹ thuật**: `config.test.strategy: trophy` → IT scenario bắt buộc có script chạy với DB / dịch vụ thật, đầu script ghi `covers:` (hook health check tính file được bao phủ là đã có test); UT nhóm A chỉ cho logic thuần. Cột **Kỹ thuật** (`example` / `property` / `snapshot` / `fuzz`) chọn theo quy tắc trong `agents/qa-engineer.md`; chỉ dùng kỹ thuật trong `config.test.techniques`, `fuzz` chỉ khi `config.test.fuzz.enabled`. Pack chưa có thư viện cho kỹ thuật được chọn → thêm dev dependency tối thiểu, ghi vào kết quả trả về.

**Harness E2E** (tuỳ chọn): dự án chưa có cách chạy app + thao tác như người dùng → gợi ý người dùng chạy `/pstack:create-verification-skill` một lần (nếu đã cài pstack; skill sinh ra đặt ở `.claude/skills/verify-<app>/`), rồi ghi `verify-<app>` vào dòng `skills:` của pack dự án để qa-engineer / tester dùng làm harness. Không tự gọi skill pstack (chúng tắt model invocation).

**Bổ sung case từ mutant sống** (`$ARGUMENTS` có `mutants`, do `/sdlc-builder:test` gợi ý): đọc danh sách mutant sống trong báo cáo mutation mới nhất (`test-design/test-reports/mutation-*.md`), giao `qa-engineer` thêm / sửa case + script cho từng mutant; mức theo test spec chứa code bị mutate. Sau đó chạy lại `/sdlc-builder:test <mức>`.

Test script tự động: unit/integration theo framework test của stack; case trên màn hình (UT nhóm B, ST / UAT có UI) → UI script bằng `config.test.ui_tool` (mặc định Playwright), mỗi bước xác nhận chụp screenshot evidence. `ui_tool: none` → các case đó là thủ công.

## 4. Kết thúc

- State: pha qa → `in-review`, `outputs`.
- [`traceability`](../sdlc-core/traceability.md) add test ID; check → REQ/BD/DD chưa có test case ở mức này.
- Bước tiếp: `/sdlc-builder:review qa`.
