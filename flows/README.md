# flows/ — các bước bên trong một command

`methodologies/<methodology>.yaml` = **vòng ngoài**: thứ tự các PHA.
`flows/<command>.yaml` = **vòng trong**: thứ tự các BƯỚC trong một command — SSOT về thứ tự bước.
`skills/<command>/SKILL.md` = chi tiết nghiệp vụ của từng bước (flow trỏ tới bằng `self#<mục>`).

Command đọc `${CLAUDE_PLUGIN_ROOT}/flows/<command>.yaml` và thực hiện lần lượt từng bước. Xem flow trong dự án: `/sdlc-builder:status flow <command>`. Kiểm tra flow hợp lệ: `python3 scripts/test_flows.py`.

> Không đặt file `.js` ở đây. Thư mục `workflows/` (Workflow script của Claude Code) để riêng.

## Phân vai với `methodologies/` (để không xung đột)

| Việc | Ở đâu | Flow KHÔNG được |
|---|---|---|
| Thứ tự pha, `requires`, pha nào lặp (increment / sprint) | `methodologies/*.yaml` | ghi cứng "bước tiếp là pha X" — dùng `{{next}}`, tính từ methodology như `status` |
| Điều kiện qua gate, `exit_criteria` | `methodologies/*.yaml` + `project-types/*.yaml` + `sdlc-core/gates.md` | tự định nghĩa tiêu chí riêng |
| Tham số của command cho từng pha (`qa system`, `test unit`, `plan increments`) | `command:` của pha trong methodology | thiếu tham số đó trong `args` |
| Các bước bên trong một command | `flows/<command>.yaml` | — |

Quy tắc thứ tự trong flow:
1. Bước `close` (ghi state `in-review`, truy vết) đứng **trước** bước gate `command:review …`; gate là bước cuối, chuyển pha sang `approved`.
2. Gate chờ khi còn câu hỏi `open` của pha (không tự sửa được) — pha dừng ở `in-review`.
3. Command có review nhỏ bên trong (review từng task) vẫn phải có gate ở mức pha.

`scripts/test_flows.py` kiểm tra 1, việc mọi `command:` + tham số trong methodology đều có trong flow, và `project-types/*.yaml` chỉ nhắc tới pha có thật.

## Schema

```yaml
command: <tên command>
description: <một câu>
args: { <tên>: <mô tả> }          # tham số $ARGUMENTS
steps:
  - id: <kebab-case, duy nhất>
    say: <mô tả bước, một câu>     # hiện khi chạy / training
    uses: <khối> | [<khối>, ...]    # xem bảng dưới
    condition: "<biểu thức>"        # bỏ qua bước khi sai; viết bằng lời hoặc giả mã đọc được
    input: [<biến / file>]
    output: [<biến>]
    writes: [<đường dẫn>]           # file bước này ghi (dùng {{biến}})
    loop: <biến danh sách>          # lặp bước cho từng phần tử
    parallel: <số | biến>           # với loop: số phần tử chạy cùng lúc (mặc định 1 = tuần tự)
    confirm: true | "<biểu thức>"   # hiện kết quả, hỏi người dùng trước khi ghi / đi tiếp (biểu thức: chỉ hỏi khi đúng)
    end: true                       # bước chạy (condition đúng) xong → kết thúc flow, bỏ các bước sau (việc theo tham số riêng)
    on_fail:                        # kết quả kiểm tra fail (review fail, check fail)
      uses: <khối>
      max_retries: <số | biến>
      then: ask | stop | continue   # hết lượt
    on_error:                       # lỗi khi thực hiện (agent blocked, lệnh lỗi)
      uses: <khối>
      max_retries: <số>
      then: ask | stop | continue
    mode: required | optional       # optional: lỗi thì ghi nhận và đi tiếp
on_success: { message: <mẫu> }
on_error:   { max_retries: <số>, message: <mẫu> }
```

### Khối (`uses`)

| Dạng | Là gì | Ví dụ |
|---|---|---|
| `self#<mục>` | Mục trong SKILL.md của chính command | `self#chia-task` |
| `ref:<đường dẫn>[#mục]` | File / mục trong `skills/` | `ref:sdlc-core/state.md`, `ref:design/ui.md#check` |
| `agent:<tên>` | Agent trong `agents/` | `agent:implementer` |
| `command:<tên> [tham số]` | Command khác của plugin | `command:review plan` |
| `template:<đường dẫn>` | Template trong `templates/` | `template:test/test-result.md` |
| `script:<file>` | Script trong `scripts/` | `script:subagent_stop.py` |
| `hook:<tên>` | Việc hook tự làm (ghi để biết, command không gọi) | `hook:health-check` |
| `file:<đường dẫn>[#mục]` | File trong repo **dự án** (chỉ dùng trong flow của dự án) | `file:.sdlc/flows/notes/design-detail.md` |
| `ask` | Hỏi người dùng. Chạy không tương tác (eval, `-p`) → dùng mặc định, ghi rõ đã giả định | |

### Biến dùng chung

| Biến | Nguồn |
|---|---|
| `profile`, `config`, `state` | `.sdlc/*.yaml` |
| `args` | `$ARGUMENTS` đã phân tích |
| `tester` | người thực hiện: slug của `git config user.name` (fallback `$USER`) — xem `ref:sdlc-core/test-results.md` |
| `phase`, `increment` | `state.current_phase`, `current_increment` trong `.sdlc/state/local.yaml` (cá nhân) |

### Quy tắc thực hiện

1. Theo đúng thứ tự `steps`. Bước có `condition` sai → bỏ qua, ghi lý do khi báo cáo. Bước có `end: true` đã chạy → dừng flow sau bước đó (vẫn in báo cáo + `on_success`).
2. `mode: required` lỗi → xử lý `on_error` của bước; vẫn lỗi → `on_error` của flow → dừng.
3. Không tự thêm / bỏ bước. Cần làm khác flow (người dùng yêu cầu) → làm theo người dùng, ghi vào `.sdlc/history.log`.
4. Kết thúc (kể cả dừng giữa chừng): in **báo cáo kết quả** theo `ref:sdlc-core/report.md` — bảng bước ✅ / ❌ / ⏭, bảng kiểm tra, chi tiết từng fail, lý do bỏ qua — rồi in `on_success.message` / `on_error.message` (thay `{{biến}}`, `{{report}}` = báo cáo đó).

## Flow của dự án — sửa bước, thêm command

Thứ tự tìm flow: **dự án → plugin**: `.sdlc/flows/<command>.yaml` (commit cùng repo), không có → `flows/<command>.yaml` của plugin. Tạo bằng `/sdlc-builder:create-flow <command>`; command mới: `/sdlc-builder:add-command <tên>`. Kiểm tra: `python3 <plugin>/scripts/test_flows.py --project .`

| Muốn | Viết |
|---|---|
| Bỏ bước của plugin | `extends: plugin:<command>` + `remove: [<id bước>]` |
| Đổi một bước (say, uses, condition, writes...) | `extends` + bước **cùng `id`** trong `steps:` — chỉ các khóa khai báo ghi đè, khóa khác giữ của plugin |
| Thêm bước | `extends` + bước `id` mới, **bắt buộc** `after: <id bước>` (chèn ngay sau bước đó) |
| Thay hẳn flow của plugin | file không có `extends` — flow đầy đủ theo schema trên |
| Command mới của dự án | `.claude/skills/<tên>/SKILL.md` (gọi `/<tên>`, `self#` trỏ vào file này) + `.sdlc/flows/<tên>.yaml` đầy đủ |

Khóa khác ở đầu file (`description`, `args`, `on_success`...) ghi đè của plugin. Flow sau khi ghép vẫn phải đúng mọi quy tắc của file này (bước `close` trước gate, có `on_success.message` với `{{report}}`). Hướng dẫn riêng của dự án cho một bước → viết vào file markdown trong repo, thêm `file:<đường dẫn>` vào `uses` của bước.

Ví dụ — dự án làm thẳng thiết kế chi tiết từ REQ, không có thiết kế cơ bản (đi cùng methodology riêng bỏ pha `design-basic`, `design-detail` có `requires: [plan]` — [gates.md](../skills/sdlc-core/gates.md#methodology-của-dự-án)):
```yaml
# .sdlc/flows/design.yaml
command: design
extends: plugin:design
remove: [ui, design-basic]
steps:
  - id: design-detail
    say: Thiết kế chi tiết trực tiếp từ REQ (dự án không có thiết kế cơ bản)
    uses: [self#3., agent:designer, template:design/detail-design.md, file:.sdlc/flows/notes/design-detail.md]
  - id: security-check
    after: design-detail
    say: Kiểm tra bảo mật API theo checklist của khách hàng
    uses: [file:docs/standards/security-checklist.md, agent:reviewer]
    mode: required
```
