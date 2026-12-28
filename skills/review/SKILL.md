---
name: review
description: Review đầu ra của bất kỳ pha nào (plan, design, qa, code, test, release) hoặc một file/ID cụ thể, phân loại lỗi, quyết định gate, duyệt baseline. Dùng khi người dùng gọi /sdlc-builder:review.
disable-model-invocation: true
argument-hint: "[plan | design | qa | code | test | release | <đường dẫn> | <ID>]"
---

# /sdlc-builder:review

Áp dụng thủ tục mở đầu / kết thúc của [`sdlc-core`](../sdlc-core/SKILL.md).

## 1. Xác định đối tượng

- `$ARGUMENTS` là pha → đầu ra của pha đó (`state.phases.<pha>.outputs`); là đường dẫn / ID → đúng file/mục đó; trống → pha hiện tại.
- `design` (hybrid) → `design basic` / `design screen INC-xx` / `design detail INC-xx`; không ghi rõ mà có nhiều pha design đang `in-review` (của nhiều increment) → hỏi người dùng chọn. Review pha loop: chỉ đầu ra trong phạm vi increment; `design screen` kèm `git diff` của sổ dùng chung để kiểm tra chỉ thêm, không sửa mục increment khác đã dùng ([gates.md](../sdlc-core/gates.md)).
- `increment` (hybrid) → đầu ra các pha loop của increment (`INC-xx` trong tham số, mặc định `current_increment`): DD, test case UT/IT, code, kết quả UT/IT; kết quả demo nếu người dùng cung cấp. Ghi thêm `docs/iterations/INC-xx/review.md`.
- Health check trước: đọc `.sdlc/state/health-last.json`; code / tài liệu chưa pass health check → chạy lại agent của pha để tự sửa trước, không review đầu ra đang hỏng.
- `code` → `git diff` từ commit gốc của pha implement (hoặc branch so với nhánh chính); kèm kết quả `commands.lint` và `commands.test`; **rule máy** trên file trong diff: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/rules.py <file> --json` (rule tĩnh, import boundary) và `rules.py <file> --deadcode --json` (dead code / unused export liên quan file đã đổi) — vi phạm là phát hiện có sẵn với mức của rule (dead code: minor, code mới không ai dùng: major), reviewer không kiểm lại; mục **Checklist review + Pitfall** của pack (chỉ còn phần máy không bắt được) khớp thư mục code bị sửa (`scripts/pack.py <pack> --sections "Checklist review,Pitfall"`, đã áp pack dự án — [packs](../sdlc-core/packs/README.md)) + tên skill trong `skills:` của pack, `docs/dev/code-conventions.md` nếu có.
- `code` → **ảnh hưởng phải được chạy**: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/impact.py --base <commit gốc> --run --json` — symbol đổi → nơi gọi → test phủ → chạy. Test fail → phát hiện `critical` có sẵn (repro = lệnh `run.cmd`); `untested` (file bị ảnh hưởng chưa có test nào) → giao reviewer đọc kỹ; `ids` → tài liệu cần đối chiếu.
- `code` → **yêu cầu gốc**: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/trace_check.py brief <TASK>` của từng TASK trong phạm vi → vào prompt reviewer nguyên văn (so nghĩa: tiêu chí ↔ code ↔ test). `design` → `spec_check.py fields`; `code` → thêm `spec_check.py code`, `spec_check.py files`: chỗ lệch là phát hiện có sẵn.
- `code` → **quét bảo mật**: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/security_scan.py` (deps + sast + secret). Tool chưa cài → ghi rõ "chưa quét", không chặn review. Phát hiện chặn → phân loại theo [`security`](../security/SKILL.md) mục 3 trước khi chạy gate; diff thêm dòng bỏ qua (`nosemgrep`, `osv-scanner.toml`, `.trivyignore`) không có lý do → major.
- `code`, `test` → **kết quả test thật**: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/junit_report.py run` (thêm bộ khác nếu profile có `test_report_<bộ>`), chạy lại sau **mọi** lần sửa code — gate chỉ nhận báo cáo đúng code hiện tại. Chưa khai `stack.commands.test_report` → đề xuất lệnh theo [stacks](../sdlc-core/stacks.md), người dùng đồng ý thì thêm vào profile.
- Luôn kèm **đầu vào của pha đó** để reviewer kiểm tra nhất quán (review design → kèm REQ; review code → kèm DD, test case).

## 1b. Gate máy (tất định) — chạy trước reviewer

`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/gate_check.py <pha> [--increment INC-xx] --json` (review file / ID lẻ → bỏ bước này). Script kiểm mọi điều kiện cơ học: đầu ra tồn tại, câu hỏi open / deferred thiếu hạn, `(chờ Q-xxx)` đã trả lời, truy vết (`trace_check.py` theo mức của pha), mô hình TLA+ (`result.json` ok + `sha256` khớp), script ở Refer của test case tồn tại, `covers:` (trophy), test pass (BUG critical mở, NG thiếu BUG), mutation score — chi tiết ở đầu file script.

- Dòng `fail` → **không** gọi reviewer cho tới khi sửa: đầu ra / script / truy vết thiếu → agent của pha (vòng tự sửa như bảng mục 3); câu hỏi open → dừng ở `in-review`, liệt kê câu hỏi; mô hình TLA+ lệch → chạy lại `tla_check.py`. Sửa xong chạy lại `gate_check.py`.
- Không còn `fail` → reviewer nhận nguyên bảng (dòng `warn` = phát hiện minor có sẵn), chỉ đánh giá dòng `criteria` (👤) + góc nhìn review. Tiêu chí mà một dòng máy đã quyết (vd "ma trận truy vết không còn khoảng trống" ↔ `trace`) → lấy kết quả máy, ghi "máy: gate_check".
- Báo cáo review chép bảng gate máy vào đầu. Gate pass = `mechanical_ok` **và** reviewer `pass`.

## 2. Review

Góc nhìn: `config.review.perspectives.<loại>`.
- `review.mode: default` → một agent `reviewer` với tất cả góc nhìn.
- `review.mode: parallel` → mỗi góc nhìn một agent `reviewer` chạy song song (tối đa `orchestration.max_agents`), gộp kết quả, bỏ trùng.
- `review code` + `review.adversarial.enabled` → thêm, song song, mỗi phần tử của `review.adversarial.models` một agent `reviewer` góc nhìn `adversarial` (tham số `model` của Agent; danh sách trống → một agent model mặc định), kèm kết quả `impact.py`. Phát hiện trùng giữa các reviewer → gộp, giữ repro chạy được.

Prompt gồm: đối tượng, đầu vào, **bảng gate máy** (mục 1b), `exit_criteria` của pha (từ `methodologies/<methodology>.yaml`, đã áp `project-types/<project_type>.yaml` — [gates.md](../sdlc-core/gates.md)), góc nhìn, `review.block_on`, quy ước ID, `decisions.md`, ADR, Quy ước chung của thiết kế cơ bản (kiểm tra đầu ra không trái với quyết định đã chốt), `patterns.md` (pitfall đã biết).

Bổ sung theo loại:
- Design / code có màn hình → chạy [`design ui check`](../design/ui.md) cho SCR liên quan, gộp sai lệch vào kết quả.
- Truy vết: đã có trong bảng gate máy (dòng `trace`) — reviewer không tự Grep ma trận.

## 3. Kết quả & gate

Ghi báo cáo `.sdlc/reviews/<ngày>-<đối tượng>.md`: kết luận, bảng tiêu chí hoàn thành (tiêu chí, đạt / không đạt / miễn, bằng chứng), bảng phát hiện (mức độ, vị trí, vấn đề, đề xuất, repro), khối repro, câu hỏi.

**Phát hiện phải tái hiện được** (review code, `review.require_repro`): sau khi ghi báo cáo, chạy `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/repro.py <báo cáo> --json` → chỉ liệt kê lệnh và `code` (exit 3 = chưa chạy, không phải đạt); chạy thật bằng cùng lệnh thêm `--run <code>`, gọi **thành một lệnh Bash riêng** — hook hiện các lệnh để người dùng duyệt. Chép kết quả vào mục 3b. Người dùng từ chối, hoặc chạy không tương tác → ghi "chưa chạy", **giữ mức** (vẫn tính vào `review.block_on`), không tự chạy từng lệnh repro bằng cách khác.
- `reproduced` → giữ mức. `n/a` → giữ mức (reviewer đã nêu lý do). `not-reproduced` / `missing` → hạ thành câu hỏi (không tính vào `review.block_on`), ghi lý do "repro không fail". `error` → chạy lại reviewer cho phát hiện đó để sửa repro, một lần; vẫn lỗi → câu hỏi.
- Kết luận gate tính **sau** bước này. Mỗi lần hạ mức → `decision.py add review "<#n> hạ thành câu hỏi" "repro <trạng thái>"`.
- Sửa xong (vòng tự sửa) → implementer chuyển khối R thành test hồi quy trong bộ test (giữ nguyên khẳng định); review lại chạy `repro.py <báo cáo> --expect pass --run <code>` — phát hiện chỉ `fixed` khi repro pass.

| Kết luận | Xử lý |
|---|---|
| `fail` | **Tự sửa**: giao lại cho agent của pha (plan → requirements-analyst, design → designer, qa → qa-engineer, code → implementer, release → release-manager) kèm bảng phát hiện → review lại; tối đa `review.max_rounds` vòng ([vòng tự sửa](../sdlc-core/SKILL.md)). Hết vòng vẫn fail → báo người dùng các lỗi còn lại, hỏi cách xử lý. Lỗi cần người dùng / khách hàng quyết định → đưa vào `docs/questions/`, không tự sửa |
| `pass` + `gates.approval: auto` | Pha `approved`, thêm đầu ra vào `locked` trong `.sdlc/locks.json` (pha loop hybrid: chỉ file của increment — [gates.md](../sdlc-core/gates.md)) |
| `pass` + `gates.approval: human` | Hỏi người dùng duyệt (tên người duyệt, bằng chứng) → `approved` + thêm vào `locked` trong `.sdlc/locks.json`. Ghi bằng **Edit** (không qua Bash): hook hiện hộp thoại xin phép cho người dùng bấm, đồng ý → hook ghi `approve-confirmed` vào history.log. Người dùng từ chối → giữ `in-review` |

## 4. Kết thúc

- State: `phases.<pha>.review`, `approved`, `current_phase`; `.sdlc/locks.json` (gate qua → pha kế tiếp theo methodology).
- Phát hiện cho thấy một quy tắc nên áp dụng lâu dài (ví dụ "mọi API phải phân trang") → đề xuất thêm vào Quy ước chung của thiết kế cơ bản (baseline → CR), hoặc lessons — viết được thành mẫu code → rule máy trong pack dự án trước ([memory lessons](../memory/SKILL.md)); không được mới ghi pattern.
- Bước tiếp: lệnh của pha kế tiếp.
