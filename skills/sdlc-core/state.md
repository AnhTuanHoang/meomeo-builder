# Trạng thái dự án — chung và cá nhân

Nhiều người làm song song trên git → tách theo câu hỏi "người khác có cần biết không?":

| File | Commit | Chứa |
|---|---|---|
| `.sdlc/state.yaml` | ✅ chung | Trạng thái hiện tại: pha, increment, task, bug, CR |
| `.sdlc/history.log` | ✅ chung | Lịch sử **thay đổi trạng thái** (chỉ thêm dòng) |
| `.sdlc/locks.json` | ✅ chung | Baseline |
| `.sdlc/security-known.json` | ✅ chung | Lỗi bảo mật có sẵn đã chốt ở adopt (chỉ `security_scan.py --accept-known` ghi) |
| `.sdlc/cr/<CR>.json` | ✅ chung | Mốc (commit) lúc mở CR, mục sẽ đổi, xác nhận "không cần sửa" (chỉ `scripts/cr_check.py` ghi) |
| `.sdlc/state/local.yaml` | ❌ cá nhân | Con trỏ làm việc: `current_increment` |
| `.sdlc/state/runs.log` | ❌ cá nhân | Nhật ký từng lần chạy command, vòng tự sửa, health check |
| `.sdlc/state/decisions.tsv` | ❌ cá nhân | Quyết định command tự đưa ra không hỏi người dùng (`scripts/decision.py`) |
| `.sdlc/state/test-runs/` | ❌ cá nhân | Kết quả test thật (chỉ `scripts/junit_report.py` ghi) |
| `.sdlc/formal/<mô hình>.json` | ✅ chung | Code mà mô hình TLA+ bao phủ + hash lúc đồng bộ (`scripts/formal_sync.py`) — để cả team thấy mô hình lệch |

`.sdlc/state/` nằm trong `.gitignore`. `.gitattributes` của dự án (init tạo) cho git tự gộp file chỉ-thêm-dòng khi merge:
```
.sdlc/history.log  merge=union
.sdlc/memory/*.md  merge=union
```
Không dùng `union` cho `state.yaml` / `locks.json` (gộp mù làm hỏng cấu trúc) — conflict ở đây là thay đổi trạng thái thật, cần người xem.

## .sdlc/state.yaml

Chỉ command ghi file này; agent trả kết quả để command ghi. Giữ ngắn — chi tiết nằm trong tài liệu, state chỉ lưu trạng thái và đường dẫn. Quá `config.cleanup.state.max_lines` dòng → (hook cảnh báo khi mở phiên) chuyển task `done` cũ nhất sang `.sdlc/archive/state-<ngày>.yaml`.

```yaml
version: 1
current_phase: plan                 # id pha trong methodologies/<methodology>.yaml
iteration: 1                        # agile: số sprint; waterfall/v-model: 1

increments:                         # chỉ hybrid — tạo bởi /sdlc-builder:plan increments; nhiều increment in-progress cùng lúc
  - id: INC-01
    title: Đăng nhập
    scope: [REQ-001, BD-001, SCR-001]
    depends_on: []
    status: in-progress             # not-started | in-progress | approved
    phases: { design-screen: approved, design-detail: approved, qa-unit: approved, implement: in-progress }
  - id: INC-02
    title: Danh sách người dùng
    scope: [REQ-002, BD-002, SCR-002]
    depends_on: [INC-01]
    status: in-progress
    phases: { design-screen: approved, design-detail: in-review }

phases:
  plan:
    status: in-progress             # not-started | in-progress | in-review | approved
    started: 2026-10-20
    outputs: [docs/01-requirements/srs.md]
    review: { result: pass, date: 2026-10-22, report: .sdlc/reviews/2026-10-22-plan.md }
    approved: { by: tuanha, date: 2026-10-22 }

tasks:
  - id: TASK-001
    title: API đăng nhập
    type: feature                   # feature | bugfix | perf — cách làm và bằng chứng theo loại (implement/SKILL.md#3b)
    goal: Người dùng đăng nhập bằng email + mật khẩu, nhận token
    done_check: "POST /api/login trả 200 + token với tài khoản đúng, 401 với sai; UT-001..003 pass"   # pass / fail được
    evidence: [output test UT-001..003, response mẫu của curl]   # bằng chứng phải nộp khi done
    known: "BUG-002: token hết hạn sai múi giờ"                   # điều đã biết (log, repro, BUG, link) — tuỳ chọn
    constraints: "không đổi schema bảng users"                    # ràng buộc thật — tuỳ chọn
    status: todo                    # todo | in-progress | done | blocked
    links: [DD-003, UT-001, UT-002]
    files: []                       # file đã sửa (implementer trả về)
    proof: {}                       # implementer trả, command ghi — gate_check kiểm theo type:
                                    #   feature {check, result: pass} · bugfix {repro, before: fail, after: pass, root_cause}
                                    #   perf {metric, unit, direction: lower|higher, baseline, after, target, runs, command}
    updated: 2026-10-23T10:00

bugs:
  - { id: BUG-001, test: ST-004, severity: major, status: open, file: test-design/bugs/BUG-001.md }

change_requests:
  - { id: CR-001, target: docs/01-requirements/srs.md, reason: "...", status: proposed }   # proposed | approved | done | rejected; done: hook kiểm bằng cr_check.py; TASK của CR ghi mã CR trong links
```

## .sdlc/history.log — lịch sử thay đổi trạng thái (chung)

Mỗi sự kiện **một dòng**, chỉ thêm vào cuối, không sửa / xoá dòng cũ. Chỉ được **dời** (không xoá) dòng cũ sang `.sdlc/archive/<phiên bản>/history.log` khi `release close` hoặc khi quá `config.cleanup.history.max_lines` (hook cảnh báo) — làm ngay sau khi merge vào nhánh chính để `merge=union` không gộp lệch. Cần lịch sử cũ (audit `approve-confirmed`, `gate_override`) → đọc thêm archive. Người = slug `git config user.name` (như `test-results/<tester>/`).

```
<thời điểm> | <người> | <sự kiện> | <đối tượng> | <chi tiết>
2026-10-20T09:00 | tuanha | init | - | hybrid / greenfield
2026-10-22T15:10 | tuanha | gate pass | plan | review: .sdlc/reviews/2026-10-22-plan.md
2026-10-22T15:12 | tuanha | approve | plan | in-review → approved, khóa docs/01-requirements/srs.md
2026-10-28T11:00 | hoang-anh | gate fail | INC-02/design-detail | 2 tiêu chí không đạt
2026-11-02T10:00 | hoang-anh | gate_override | INC-02/qa-unit | lý do: khách hàng duyệt miệng
2026-11-10T14:00 | tuanha | cr approved | CR-001 | mở khóa docs/01-requirements/srs.md
```

`approve-confirmed`: **chỉ hook ghi** (PostToolUse), ngay sau khi người dùng bấm đồng ý ở hộp thoại xin phép cho thay đổi `locks.json` / duyệt trong `state.yaml` / `config.yaml` — bằng chứng cho `approved_by`. Ghi tay dòng này bị chặn.
```
2026-10-22T15:12 | tuanha | approve-confirmed | .sdlc/locks.json | khóa: docs/01-requirements/srs.md
```

Ghi khi: pha / increment đổi `status`, gate pass / fail, duyệt (người duyệt), CR (proposed / approved / done / rejected), khóa / mở khóa baseline, `skip` pha, `gate_override`, sang vòng mới (`iteration`), bản UAT (`uat release`), chốt version (`version close`), đổi loại dự án (`type-change`), làm khác flow theo yêu cầu người dùng. **Không** ghi từng lần chạy command (→ `runs.log`).

## .sdlc/state/local.yaml — con trỏ cá nhân (không commit)

```yaml
current_increment: INC-02   # chỉ hybrid — increment mình làm gần nhất (mặc định khi không chỉ định), không phải gate
```
Mỗi người một giá trị: A làm INC-01, B làm INC-02 không ghi đè nhau. Chưa có file → hỏi người dùng increment nào (gợi ý increment `in-progress`).

## .sdlc/state/runs.log — nhật ký chạy (cá nhân, không commit)

JSON mỗi dòng. Command thêm một dòng khi kết thúc (kể cả dừng giữa chừng); hook health check tự thêm dòng `health` mỗi lần kiểm tra; hook `SubagentStop` thêm dòng `agent` khi agent của plugin kết thúc thật (không ghi lúc bị chặn để tự sửa; tắt bằng `hooks.metrics: false`) — thời gian và token đọc từ transcript của agent; hook `UserPromptSubmit` thêm dòng `prompt` cho **mọi** prompt (tắt bằng `hooks.prompt_log: false`); hook `Stop` thêm dòng `health` với `agent: main` khi kiểm tra tài liệu phiên chính đã sửa.
```
{"time": "2026-10-26T10:00:00", "cmd": "implement", "args": "next", "scope": "INC-01", "result": "done", "steps": {"pass": 6, "fail": 0, "skip": 1}, "heal": 2, "note": "TASK-003 done"}
{"time": "2026-10-26T09:58:12", "hook": "health", "agent": "implementer", "kind": "code", "result": "fail", "attempts": 1}
{"time": "2026-10-26T09:57:01", "hook": "prompt", "session": "s1", "cmd": "implement", "args": "next"}
{"time": "2026-10-26T09:57:30", "hook": "prompt", "session": "s1", "cmd": null, "text": "sửa lỗi login không redirect", "chars": 28}
{"time": "2026-10-26T09:59:40", "hook": "agent", "agent": "implementer", "agent_id": "a1b2", "duration_s": 312, "tokens_in": 182000, "tokens_out": 9400, "health": "pass", "heal": 1}
```
`hook: error` = hook gặp lỗi (kiểm tra bị bỏ qua); `hook: baseline` = lệnh Bash đã đổi tài liệu khóa — cả hai được nhắc khi mở phiên.
`health`: `pass` | `advise` | `exhausted` | `null` (agent không có health check). `heal`: số vòng tự sửa. Tổng hợp: `/sdlc-builder:status metrics` (`scripts/metrics.py`).
Quá `config.cleanup.session_log.max_lines` → chuyển dòng cũ nhất sang `.sdlc/state/runs-<ngày>.log`.

## ID trùng khi làm song song

Hai nhánh cùng cấp số tiếp theo (`TASK-005`, `DEC-007`...) → merge có thể sạch nhưng ID trùng. Profile mới dùng `{owner}` trong ID (`TASK-TUANHA-005`) nên chỉ còn xảy ra với dự án cũ hoặc một người làm trên hai nhánh. Hook SessionStart quét `state.yaml` và `.sdlc/memory/*.md`, có trùng thì cảnh báo. Xử lý: giữ ID của mục được merge trước, đổi số mục còn lại thành số lớn nhất + 1, sửa mọi link tới nó (memory: thao tác `merge`).

## .sdlc/locks.json — tài liệu đã duyệt (baseline)

SSOT của baseline; hook `pre_tool_use.py` đọc file này để chặn sửa. Chỉ command ghi (review khi duyệt, CR khi mở khóa) — hook `control_guard` chặn agent con ghi; phiên chính thêm `locked` / `unlocked` → hộp thoại xin phép người dùng (`gates.approval: auto`: khóa không hỏi, mở khóa vẫn hỏi). JSON để script đọc chắc chắn.

```json
{
  "locked": [
    { "path": "docs/01-requirements/srs.md", "phase": "plan", "date": "2026-10-22", "approved_by": "tuanha" },
    { "path": "docs/02-basic-design/", "phase": "design-basic", "date": "2026-11-05", "approved_by": "tuanha" }
  ],
  "unlocked": [
    { "path": "docs/01-requirements/srs.md", "cr": "CR-001", "date": "2026-11-10" }
  ]
}
```
- `path`: file hoặc thư mục (kết thúc bằng `/` → khóa mọi file bên trong), tính từ gốc dự án.
- CR được duyệt → thêm vào `unlocked` (chỉ file trong phạm vi CR). Sửa xong + review lại + duyệt → **xoá** khỏi `unlocked`, cập nhật `date` trong `locked`.

## .sdlc/state/ — file tạm của hook (không commit)

- `pending-approval.json`: thay đổi file điều khiển đang chờ người dùng đồng ý (hook PreToolUse ghi, PostToolUse đọc để ghi `approve-confirmed`).
- `heal-<agent_id>.json`: bộ đếm vòng tự sửa của từng agent (kèm dấu lỗi để phát hiện lỗi lặp). `heal-main-<session>.json`: bộ đếm kiểm tra tài liệu ở phiên chính (hook Stop).
- `health-last.json`: kết quả health check gần nhất (`agent`, `kind` code/docs, `result` pass/fail/advise/exhausted, `attempts`, `log`). **Command đọc file này sau khi agent trả về** để biết agent có thật sự pass không.
