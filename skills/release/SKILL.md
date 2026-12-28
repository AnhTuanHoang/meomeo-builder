---
name: release
description: Pha release — kiểm tra điều kiện release, sinh release note từ thay đổi thực tế, checklist triển khai, kế hoạch rollback, tài liệu bàn giao; tổng kết bài học; bản UAT trung gian (release note); chốt version. Không tag/push/deploy. Dùng khi người dùng gọi /sdlc-builder:release.
disable-model-invocation: true
argument-hint: "[phiên bản, ví dụ 1.2.0] | uat [phiên bản] | close [phiên bản]"
---

# /sdlc-builder:release

Áp dụng thủ tục mở đầu / kết thúc của [`sdlc-core`](../sdlc-core/SKILL.md). Pha: `release`.

## 1. Chuẩn bị

- Phiên bản từ `$ARGUMENTS`; không có → đề xuất từ tag gần nhất (`git describe --tags`) theo semver.
- Phạm vi thay đổi: commit từ tag trước, TASK `done`, REQ hoàn thành, BUG đã sửa (state).
- Quét bảo mật lại trên đúng code sẽ release, kể cả khi code không đổi (lỗ hổng mới được công bố hằng ngày): các loại trong `config.security.required` theo [`security`](../security/SKILL.md). Gate release chặn khi thiếu, dở dang hoặc báo cáo thuộc code cũ.

## 2. Giao việc

Agent `release-manager` (model `orchestration.models.release-manager`). Prompt gồm: phiên bản, phạm vi thay đổi, state (pha, bug, review), báo cáo test, `ids`, nơi ghi, quy tắc [`doc-writing`](../sdlc-core/doc-writing.md).

Nơi ghi: `docs/05-release/<phiên bản>/` (waterfall, hybrid, v-model) hoặc `docs/sprints/sprint-<iteration>/` (agile):
- `release-note.md`, `deploy-checklist.md`, `rollback-plan.md`
- `migration`: `cutover-plan.md` ([`migrate-plan`](../migrate-plan/SKILL.md) phần `cutover`)
- Bàn giao (khi kết thúc dự án): `handover.md` — tài liệu liên quan, cách vận hành, liên hệ.

## 3. Kết quả

- `not-ready` → liệt kê điều kiện chưa đạt, dừng.
- `ready` → hiển thị lệnh tag/deploy đề xuất để **người dùng tự chạy**.

## 4. Tổng kết (retro)

Hỏi người dùng 3 câu: điều gì làm tốt, điều gì gặp khó, lần sau thay đổi gì → ghi bằng `memory` lessons. Agile: lưu thêm `docs/sprints/sprint-<iteration>/retro.md`.

## 5. Kết thúc

- State: release → `in-review`; sau khi review pass và người dùng xác nhận đã deploy → `approved`.
- Agile: chuyển sang vòng mới (`iteration + 1`, theo `sdlc-core/gates.md`).
- Bước tiếp: `/sdlc-builder:review release`, sau khi approved → `/sdlc-builder:release close <phiên bản>`.

## 6. Bản UAT — `/sdlc-builder:release uat [phiên bản]`

Đưa bản build lên môi trường UAT (lần đầu và mỗi lần sửa BUG UAT). **Việc phụ, không phải pha**: không đổi `current_phase`, không gate, không review bắt buộc, không qua thủ tục tổng kết (§4, §5). Thường dùng từ khi bắt đầu `test-acceptance` tới release chính thức; gọi ở pha khác → hỏi người dùng xác nhận.

- **Phiên bản**: `<phiên bản đích>-uat.<n>` (ví dụ `1.2.0-uat.3`). Không có `$ARGUMENTS` → `n` = bản UAT lớn nhất trong `docs/05-release/uat/` + 1; phiên bản đích hỏi một lần ở bản đầu.
- **Phạm vi**: commit từ bản UAT trước (commit ghi trong release note của nó; bản đầu → từ tag release trước), BUG đã sửa trong khoảng đó, BUG UAT còn mở.
- **Giao việc**: agent `release-manager` chế độ `uat`. Nơi ghi `docs/05-release/uat/<phiên bản>/`:
  - `release-note.md` (bắt buộc, [template](../../templates/release/release-note.md)): môi trường UAT, commit, BUG đã sửa, vấn đề đã biết, **test case cần test lại** (AT-xxx của BUG đã sửa + AT trong vùng ảnh hưởng).
  - `deploy-checklist.md`: chỉ khi cách triển khai khác bản UAT trước (DB, cấu hình, biến môi trường). Không cần rollback plan.
- **Kết quả**: release note + lệnh tag đề xuất (`v<phiên bản>`) để **người dùng tự chạy**. Có BUG critical chưa sửa → cảnh báo nhưng không chặn (người dùng quyết định).
- `.sdlc/history.log`: dòng `uat release | <phiên bản> | commit <sha>, sửa <BUG-xxx...>`.

Release chính thức (§2) liệt kê các bản UAT đã phát hành (link) trong release note; phạm vi vẫn tính từ tag release chính thức trước.

## 7. Chốt version — `/sdlc-builder:release close [phiên bản]`

Đóng một chu kỳ phát triển: dời phần đã xong ra archive để file đang dùng gọn lại, rồi mở chu kỳ mới (có thể đổi loại dự án). Điều kiện: pha `release` đã `approved`. Chưa đạt → báo và dừng, trừ khi người dùng yêu cầu rõ (ghi `gate_override`). Phiên bản mặc định = phiên bản release gần nhất. Hiển thị danh sách sẽ dời và hỏi người dùng xác nhận trước khi ghi.

**Dời sang archive** (chỉ chuyển, không xoá nội dung; tài liệu chính SRS / thiết kế / test **không** sao chép — snapshot của chúng là git tag):

| File | Dời đi | Giữ lại | Nơi archive |
|---|---|---|---|
| `<paths.docs>/questions/*.md` (và `questions.md` cũ nếu có) | `answered`, `closed` | `open`, `deferred` | `<paths.docs>/archive/<phiên bản>/questions/<MÃ>.md` |
| `.sdlc/memory/decisions.md`, `patterns.md` | mục `superseded` / `merged` (chạy `memory merge` trước) | mục `active` | `.sdlc/archive/<phiên bản>/decisions.md`, `patterns.md` |
| `.sdlc/state.yaml` | task `done`, bug đã đóng, CR `done` / `rejected`, `phases`, `increments` | task / bug / CR còn mở | `.sdlc/archive/<phiên bản>/state.yaml` |
| `.sdlc/history.log` | mọi dòng tới trước dòng `version close` của lần này (giữ nguyên, kể cả `approve-confirmed`) | dòng `version close` + dòng sau đó | `.sdlc/archive/<phiên bản>/history.log` |

File giữ lại: thêm dòng dưới tiêu đề `Version trước: <link archive>. ID cuối đã cấp: <ID lớn nhất>` (thay dòng cũ nếu có) — ID tiếp theo tính cả số này, không cấp lại ID đã dời đi. `locks.json` giữ nguyên: tài liệu đã duyệt là baseline của chu kỳ sau, sửa phải qua CR.

**Mở chu kỳ mới**: hỏi loại dự án cho chu kỳ sau (mặc định: `greenfield` / `mvp` → `feature`, còn lại giữ nguyên). `state.yaml`: `iteration + 1`, mọi pha `not-started`, `current_phase` = pha đầu của methodology. Đổi loại → thêm:
1. `project_type` trong `.sdlc/profile.yaml` và dòng loại dự án trong `CLAUDE.md`.
2. Chuẩn bị theo loại mới như init: thư mục theo [layouts](../init/layouts.md); `migration` hỏi stack đích (`stack.target`); chưa có `docs/system-overview/` → hỏi có lập hiện trạng ([`codebase-analysis`](../sdlc-core/codebase-analysis.md)) ngay không.

`.sdlc/history.log`: dòng `version close | <phiên bản> | archive: .sdlc/archive/<phiên bản>/`; đổi loại thêm `type-change | - | <cũ> → <mới>`. Đề xuất lệnh `git tag v<phiên bản>` để **người dùng tự chạy** (nếu chưa tag).
