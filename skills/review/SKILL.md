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
- `code` → `git diff` từ commit gốc của pha implement (hoặc branch so với nhánh chính); kèm kết quả `commands.lint` và `commands.test`, mục **Checklist review + Pitfall** của pack khớp thư mục code bị sửa (`scripts/pack.py <pack> --sections "Checklist review,Pitfall"`, đã áp pack dự án — [packs](../sdlc-core/packs/README.md)) + tên skill trong `skills:` của pack, `docs/dev/code-conventions.md` nếu có.
- Luôn kèm **đầu vào của pha đó** để reviewer kiểm tra nhất quán (review design → kèm REQ; review code → kèm DD, test case).

## 2. Review

Góc nhìn: `config.review.perspectives.<loại>`.
- `review.mode: default` → một agent `reviewer` với tất cả góc nhìn.
- `review.mode: parallel` → mỗi góc nhìn một agent `reviewer` chạy song song (tối đa `orchestration.max_agents`), gộp kết quả, bỏ trùng.

Prompt gồm: đối tượng, đầu vào, `exit_criteria` của pha (từ `methodologies/<methodology>.yaml`, đã áp `project-types/<project_type>.yaml` — [gates.md](../sdlc-core/gates.md)), góc nhìn, `review.block_on`, quy ước ID, `decisions.md`, ADR, Quy ước chung của thiết kế cơ bản (kiểm tra đầu ra không trái với quyết định đã chốt), `patterns.md` (pitfall đã biết).

Bổ sung theo loại:
- Design / code có màn hình → chạy [`design ui check`](../design/ui.md) cho SCR liên quan, gộp sai lệch vào kết quả.
- Mọi loại → [`traceability`](../sdlc-core/traceability.md) check ở mức của pha.

## 3. Kết quả & gate

Ghi báo cáo `.sdlc/reviews/<ngày>-<đối tượng>.md`: kết luận, bảng tiêu chí hoàn thành (tiêu chí, đạt / không đạt / miễn, bằng chứng), bảng phát hiện (mức độ, vị trí, vấn đề, đề xuất), câu hỏi.

| Kết luận | Xử lý |
|---|---|
| `fail` | **Tự sửa**: giao lại cho agent của pha (plan → requirements-analyst, design → designer, qa → qa-engineer, code → implementer, release → release-manager) kèm bảng phát hiện → review lại; tối đa `review.max_rounds` vòng ([vòng tự sửa](../sdlc-core/SKILL.md)). Hết vòng vẫn fail → báo người dùng các lỗi còn lại, hỏi cách xử lý. Lỗi cần người dùng / khách hàng quyết định → đưa vào `docs/questions/`, không tự sửa |
| `pass` + `gates.approval: auto` | Pha `approved`, thêm đầu ra vào `locked` trong `.sdlc/locks.json` (pha loop hybrid: chỉ file của increment — [gates.md](../sdlc-core/gates.md)) |
| `pass` + `gates.approval: human` | Hỏi người dùng duyệt (tên người duyệt, bằng chứng) → `approved` + thêm vào `locked` trong `.sdlc/locks.json`. Ghi bằng **Edit** (không qua Bash): hook hiện hộp thoại xin phép cho người dùng bấm, đồng ý → hook ghi `approve-confirmed` vào history.log. Người dùng từ chối → giữ `in-review` |

## 4. Kết thúc

- State: `phases.<pha>.review`, `approved`, `current_phase`; `.sdlc/locks.json` (gate qua → pha kế tiếp theo methodology).
- Phát hiện cho thấy một quy tắc nên áp dụng lâu dài (ví dụ "mọi API phải phân trang") → đề xuất thêm vào Quy ước chung của thiết kế cơ bản (baseline → CR), hoặc lessons (pattern).
- Bước tiếp: lệnh của pha kế tiếp.
