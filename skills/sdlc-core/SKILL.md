---
name: sdlc-core
description: Quy tắc lõi sdlc-builder (state, gate, ID, giao việc agent, stack, truy vết, viết tài liệu) — command /sdlc-builder:* đọc khi chạy.
user-invocable: false
---

# sdlc-core — Quy tắc lõi

## File của dự án

| File | Vai trò | Ai ghi |
|---|---|---|
| `.sdlc/profile.yaml` | Dự án là gì: methodology, project_type, stack, paths, ids, ui, docs_lang | `init` |
| `.sdlc/config.yaml` | Plugin làm việc thế nào: safety, git, gates, review, implement, breezing, test, advisor, cleanup, monitor, orchestration. Thiếu khóa → dùng mặc định ở `../init/config.template.yaml` | `init`, người dùng |
| `.sdlc/state.yaml`, `.sdlc/history.log` | Trạng thái chung (pha, task, bug, CR) và lịch sử thay đổi trạng thái — định dạng: [state.md](state.md) | **chỉ command** (không phải agent) |
| `.sdlc/state/local.yaml`, `.sdlc/state/runs.log` | Cá nhân, không commit: `current_increment`, nhật ký chạy command — [state.md](state.md) | command (hook thêm dòng health check) |
| `.sdlc/memory/decisions.md`, `patterns.md` | SSOT quyết định & bài học — skill `memory` | skill `memory` |
| `<paths.docs>/questions/<MÃ>.md` | Câu hỏi cần người dùng / khách hàng trả lời, mọi pha — [questions.md](questions.md) | command, agent (chỉ thêm dòng) |
| `<paths.docs>/pm/` | WBS, issue, rủi ro, Q&A khách hàng, báo cáo tiến độ — skill `pm` | `/sdlc-builder:pm` |
| `<paths.test_design>/traceability-matrix.md` | Ma trận truy vết — [`traceability`](traceability.md) | command |

Thiếu `.sdlc/profile.yaml` → dừng, đề nghị chạy `/sdlc-builder:init`.

## Tham chiếu (đọc khi cần, cùng thư mục)

| File | Nội dung | Dùng bởi |
|---|---|---|
| [state.md](state.md) | State chung / cá nhân, `history.log`, `runs.log`, ID trùng | mọi command |
| [gates.md](gates.md) | Luật gate, bỏ qua gate, vòng lặp agile | mọi command, review, status |
| [stack-detect.md](stack-detect.md) + [stacks.md](stacks.md) | Phát hiện stack, lệnh build/test/lint/format | init, implement, test |
| [packs/](packs/README.md) | Stack pack: cấu trúc, convention, checklist implement / review, test, pitfall theo framework | init, implement, review code, qa |
| [codebase-analysis.md](codebase-analysis.md) | Hiện trạng hệ thống, phân tích ảnh hưởng (agent `codebase-analyst`) | init, plan, design |
| [traceability.md](traceability.md) | Ma trận truy vết: add, update-results, check | plan, design, qa, implement, test, review, status |
| [questions.md](questions.md) | Danh sách câu hỏi `docs/questions/`: thêm, ghi trả lời, gate | plan, design, qa, status |
| [test-results.md](test-results.md) | Kết quả UT ghi vào thư mục cá nhân `test-results/<tester>/`, cách tổng hợp | implement, test, traceability, status |
| [report.md](report.md) | Báo cáo kết quả khi kết thúc command: pass / fail / bỏ qua, giải thích từng fail | mọi command |
| [doc-writing.md](doc-writing.md) | Template, cấu trúc, văn phong theo `docs_lang` | mọi command sinh tài liệu |

## Pha & gate

Định nghĩa pha của từng methodology: `../../methodologies/<methodology>.yaml` — hoặc `.sdlc/methodologies/<methodology>.yaml` của dự án nếu có (methodology riêng, `base:` quyết định nhánh theo tên — [gates.md](gates.md#methodology-của-dự-án)), áp thêm `../../project-types/<project_type>.yaml` nếu có (đường dẫn tính từ thư mục skill này; cách áp: [gates.md](gates.md)). Luật gate: [gates.md](gates.md). Bước bên trong command: flow `.sdlc/flows/<command>.yaml` của dự án → `../../flows/<command>.yaml`, quy tắc chạy và ghép: [`../../flows/README.md`](../../flows/README.md) — command của dự án (`.claude/skills/<tên>/`) cũng theo quy tắc này.

## Ngôn ngữ

Mọi câu hỏi (AskUserQuestion: question, label, description), mô tả, báo cáo cho người dùng viết bằng `config.i18n.language` (mặc định `vi`) — kể cả khi hướng dẫn trong skill viết tiếng Việt. Giữ nguyên giá trị khóa/ID (`waterfall`, `REQ-001`). Tài liệu sinh ra theo `docs_lang`.

## Thủ tục mở đầu (mọi command theo pha)

1. Đọc profile, config, state.
2. `hybrid` + pha có `loop: increment` → xác định increment theo [gates.md](gates.md) (`INC-xx` / ID trong tham số, mặc định `current_increment` trong `.sdlc/state/local.yaml`); phạm vi làm việc = `scope` của increment đó; cập nhật `current_increment` trong `local.yaml`. ID không thuộc increment nào → hỏi người dùng gán vào increment (cập nhật increment-plan). Đọc định nghĩa pha của methodology → xác định pha của command này, **đầu vào bắt buộc** và **gate của pha trước** ([gates.md](gates.md)). Chưa đạt → báo thiếu gì, hỏi người dùng có muốn tiếp tục không (ghi `gate_override` vào `history.log` nếu tiếp tục).
3. **Tra memory**: tìm trong `decisions.md`, `patterns.md`, `docs/adr/` các mục `active` liên quan tới phạm vi đang làm (theo từ khóa, ID REQ/BD/SCR). Đưa các mục này vào prompt khi giao việc cho agent.
4. Tài liệu cần sửa đã là **baseline** (có trong `.sdlc/locks.json` → `locked`) và `safety.lock_approved_docs: true` → không sửa trực tiếp (hook sẽ chặn); tạo change request (template `common/change-request.md`, mục `change_requests` trong state, ID `ids.change_request`), hỏi người dùng duyệt CR. Bảng ảnh hưởng của CR lấy từ `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/cr_check.py impact <ID | file.md>…`, chỉ bổ sung phần script không thấy. CR được duyệt → **trước khi sửa** chạy `cr_check.py open <CR> <mục sẽ đổi>…` (tài liệu phải commit rồi), rồi thêm các file trong phạm vi CR vào `unlocked` của locks.json.
   Đóng CR: `spec_check.py fields` không còn lệch do CR; `cr_check.py check <CR>` → mỗi mục còn lại phải **sửa**, hoặc hỏi người dùng rồi ghi `cr_check.py ack <CR> <mục>… --by "<tên>" --reason "<lý do>"` (đã xem, không cần sửa). Không tự xác nhận thay người dùng. Còn sót → hook chặn `status: done`, mọi methodology.

5. **Nhắc lại** trong 1–2 câu trước khi làm: mục tiêu của lần chạy, điều kiện xong (pass / fail được) và ràng buộc người dùng nêu. Thiếu điều kiện xong cho việc không có tiêu chí sẵn (gate, `done_check` của task) → tự đề xuất một điều kiện kiểm được, ghi rõ là đề xuất.

## Nhật ký quyết định

Mỗi lựa chọn command / phiên chính tự đưa ra **không hỏi người dùng** — chọn phương án khi có nhiều cách, thứ tự / bỏ qua task, áp dụng ý kiến advisor, tự sửa theo review, `gate_override`, phân loại ở `model-sync` — ghi một dòng:
`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/decision.py add <pha> "<quyết định>" "<lý do>" "<bằng chứng>" "<kết quả>"`.
Không ghi việc làm theo đúng flow (đã có `runs.log`). File `.sdlc/state/decisions.tsv` là cá nhân; báo cáo cuối của lần chạy liệt kê các quyết định đã ghi, người dùng xem lại bằng `/sdlc-builder:status decisions`.

## Giao việc cho agent

- Model: hook `agent_guard` tự đặt theo `config.orchestration.models.<agent>` (advisor: `config.advisor.model`) — không cần truyền `model`, truyền khác config cũng bị ghi đè.
- Agent không đọc được skill → prompt giao việc phải tự chứa:
  - đường dẫn profile/config, đầu vào, nơi ghi đầu ra;
  - quy ước ID (`profile.ids`), `docs_lang`, quy tắc viết tài liệu (tóm tắt từ [`doc-writing`](doc-writing.md));
  - mục memory liên quan (bước mở đầu 3), template nếu có.
- Nhiều agent song song: tối đa `config.orchestration.max_agents`; các agent không được ghi chung một file.
- Agent trả về `blocked`, hoặc `health-last.json` có `result: advise` (hook phát hiện cùng lỗi lặp `config.advisor.retry_threshold` lần) → nếu `config.advisor.enabled`, gọi agent `advisor` (hook chặn quá `advisor.max_consults_per_task` lần / TASK — ghi TASK-xxx trong prompt) kèm `log`, rồi **gửi tiếp cho đúng agent đó** (SendMessage tới agent_id — lượt tự sửa còn lại tính tiếp; không có SendMessage → giao lại agent mới); vẫn kẹt → hỏi người dùng.

## Vòng tự sửa — mọi pha

Mọi pha đều qua **hai lớp kiểm tra**, mỗi lớp có vòng tự sửa trước khi hỏi người dùng:

```
agent của pha làm việc
 └─ [1] Health check (hook SubagentStop, tự động)          ← code: build/lint/unit test · tài liệu: cấu trúc, ID, placeholder, Q&A
      fail → hook chặn agent dừng, đưa log → agent tự sửa   (tối đa health_check.max_attempts = 3)
      cùng lỗi lặp advisor.retry_threshold lần → hook cho dừng sớm (`advise`) → advisor → gửi tiếp cho agent
      hết lượt → agent trả `blocked` → advisor → giao lại / hỏi người dùng
 └─ [2] Review (agent reviewer, command gọi)                ← nội dung: exit_criteria, lỗi critical/major
      fail → command giao lại cho agent của pha kèm bảng phát hiện → agent sửa → review lại
             (tối đa review.max_rounds = 3) → vẫn fail: hỏi người dùng
      pass → duyệt theo gates.approval
```

Sau khi agent trả về: **đọc `.sdlc/state/health-last.json`** (agent, `result`). `exhausted` / `fail` → không coi là xong dù agent báo `done`; `advise` → advisor như trên. Không có file (hook tắt / chưa chạy) → tự chạy kiểm tra tương đương ở phiên chính trước khi review.

Khi giao lại để sửa: prompt gồm đầu ra hiện tại, log health check hoặc bảng phát hiện của review, yêu cầu sửa nguyên nhân gốc, không tắt kiểm tra.

## Thủ tục kết thúc

1. Cập nhật `state.yaml`: trạng thái pha/task, đầu ra. Có thay đổi trạng thái (pha / increment đổi status, gate, duyệt, CR, khóa) → thêm dòng vào `.sdlc/history.log`. Luôn thêm một dòng vào `.sdlc/state/runs.log` (lần chạy này: tham số, kết quả, số vòng tự sửa) — định dạng: [state.md](state.md).
2. Cập nhật ma trận truy vết ([`traceability`](traceability.md)) với ID mới.
3. Có quyết định mới trong quá trình làm (chọn phương án, chốt phạm vi, thỏa thuận) → đề xuất ghi bằng skill `memory` (record). Có bài học / cách làm đáng tái sử dụng → đề xuất `memory` (lessons). Chỉ đề xuất, người dùng đồng ý mới ghi.
4. In **báo cáo kết quả** theo [report.md](report.md): số pass / fail / bỏ qua theo bước và theo loại kiểm tra (health check, tiêu chí hoàn thành, test case, phát hiện review), **giải thích từng fail** (nguyên nhân, đã tự sửa gì, cần ai làm gì), lý do bỏ qua, bước tiếp theo.

## Quy ước ID

Lấy từ `profile.ids`, `{n:03}` = số thứ tự 3 chữ số, `{owner}` = mã người đang chạy (cách tính như [questions.md](questions.md); hook SubagentStart in sẵn). Số tiếp theo = lớn nhất đang có trong tài liệu **cùng tiền tố và owner** + 1 (Grep `BD-TUANHA-`) → nhiều người làm song song không trùng. Dự án cũ có ID không kèm `{owner}` (`BD-001`): giữ nguyên, không migrate; không dùng lại ID đã xoá. Mọi tài liệu nhắc tới mục khác phải dùng ID, không dùng tên.
