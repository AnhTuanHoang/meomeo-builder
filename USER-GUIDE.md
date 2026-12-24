# Hướng dẫn sử dụng — sdlc-builder

Tài liệu training cho người dùng plugin. Phần A cho mọi người (PM, BA, Dev, QA) — hiểu quy trình. Phần B cho người chạy command hằng ngày.

> **Nguồn sự thật** về thứ tự pha và tiêu chí hoàn thành là `methodologies/<methodology>.yaml`, áp thêm `project-types/<loại dự án>.yaml`. Tài liệu này mô tả lại cho dễ đọc; trong dự án, xem quy trình **đúng với dự án của bạn** bằng `/sdlc-builder:status flow`.
> Sửa YAML → cập nhật tài liệu này.

---

# Phần A — Quy trình

## A1. Plugin làm gì

`sdlc-builder` dẫn dự án đi qua các pha SDLC (yêu cầu → thiết kế → test design → code → test → release). Mỗi pha có **command** để Claude làm việc, **tài liệu đầu ra** theo template, và **gate** (điều kiện) phải qua trước khi sang pha sau.

Methodology: **Waterfall** (A3), **Hybrid waterfall** (A4), **V-Model** (A4b), **Agile** (A4c). Waterfall và Hybrid hoàn thiện nhất; V-Model và Agile chưa khai báo tiêu chí hoàn thành riêng (xem lưu ý ở từng mục).

## A2. Nhịp của mọi pha — điều quan trọng nhất

Mọi pha đều theo **cùng một nhịp**:

```
① Chạy command của pha      →  Claude tạo / cập nhật tài liệu, code, test
   ↳ tự động: health check (code: build/lint/unit test · tài liệu: cấu trúc, ID, Q&A) — fail thì Claude tự sửa, tối đa 3 lần
② Trả lời câu hỏi (nếu có)  →  docs/questions/
③ Review (gate) TỰ CHẠY ở cuối command → reviewer chấm từng tiêu chí hoàn thành + tìm lỗi
   (còn câu hỏi open → dừng chờ; có trả lời rồi bạn chạy /sdlc-builder:review <pha>)
④ Review fail → Claude tự sửa và review lại, tối đa 3 vòng; vẫn fail mới hỏi bạn
⑤ Người duyệt xác nhận       →  pha DONE, tài liệu bị khóa (baseline, .sdlc/locks.json), sang pha tiếp

Kết thúc mỗi command, Claude in **báo cáo kết quả**: số ✅ pass / ❌ fail / ⏭ bỏ qua theo từng bước và từng loại kiểm tra (health check, tiêu chí hoàn thành, test case, review), giải thích từng fail (nguyên nhân, đã tự sửa gì, ai cần làm gì) và lý do bỏ qua.

Pha implement: mỗi TASK đi qua  code → unit test (tự sửa ≤3) → review code (tự sửa ≤3) → done.
```

```mermaid
stateDiagram-v2
  [*] --> not_started
  not_started --> in_progress: chạy command
  in_progress --> in_review: có đầu ra
  in_review --> in_progress: review fail → sửa
  in_review --> approved: review pass + người duyệt xác nhận
  approved --> in_progress: change request được duyệt
  approved --> [*]
```

**Một pha chỉ DONE khi:** đầu ra đủ · mọi tiêu chí hoàn thành `đạt` (hoặc được miễn có lý do) · không còn lỗi critical / major · câu hỏi của pha không còn `open` · có người duyệt (mặc định `gates.approval: human`).

## A3. Waterfall

```mermaid
flowchart TD
  init([init]) --> plan[plan<br/>Yêu cầu + kế hoạch]
  plan --> db[design basic<br/>Thiết kế cơ bản + màn hình]
  db --> dd[design detail<br/>Thiết kế chi tiết]
  dd --> qa[qa<br/>Test plan + test case mọi mức]
  qa --> impl[implement<br/>Code + unit test]
  impl --> ut[test unit] --> it[test integration] --> st[test system] --> at[test acceptance]
  at --> rel[release]
  classDef r fill:#eef,stroke:#669
  class plan,db,dd,qa,impl,ut,it,st,at,rel r
```
*Mỗi ô: command tự chạy review ở cuối → duyệt. Chạy lại review bằng tay: `/sdlc-builder:review <pha>`.*

| # | Pha | Command | Ai làm (agent) | Đầu ra chính | Duyệt bởi |
|---|---|---|---|---|---|
| 0 | Khởi tạo | `/sdlc-builder:init` | — | Khung thư mục, `.sdlc/`, `CLAUDE.md`, `.claude/settings.json` | — |
| 1 | Yêu cầu | `/sdlc-builder:plan` | requirements-analyst | `docs/01-requirements/srs.md`, `project-plan.md`, `docs/questions/` | BA / khách hàng |
| 2 | Thiết kế cơ bản | `/sdlc-builder:design basic` | designer (+ phần UI ở phiên chính) | `docs/02-basic-design/`: basic-design, db-design, api-spec, message-list, permission-matrix, screens/ | Kiến trúc sư / khách hàng |
| 3 | Thiết kế chi tiết | `/sdlc-builder:design detail` | designer | `docs/03-detail-design/<module>.md` | Dev lead |
| 4 | Thiết kế test | `/sdlc-builder:qa` | qa-engineer | `test-design/test-plan/`, `test-cases/` (UT, IT, ST, UAT) | QA lead |
| 5 | Lập trình | `/sdlc-builder:implement` | implementer (mỗi task 1 agent) | Code + unit test, TASK trong state | Dev lead (review code) |
| 6 | Unit test | `/sdlc-builder:test unit` | tester | Kết quả trong test spec, báo cáo, BUG | QA lead |
| 7 | Integration test | `/sdlc-builder:test integration` | tester | như trên | QA lead |
| 8 | System test | `/sdlc-builder:test system` | tester | như trên | QA lead |
| 9 | UAT | `/sdlc-builder:test acceptance` | tester + khách hàng | như trên | Khách hàng |
| 10 | Release | `/sdlc-builder:release` | release-manager | `docs/05-release/<phiên bản>/`: release note, checklist, rollback | PM / vận hành |

## A4. Hybrid waterfall

Đầu và cuối làm như waterfall (một lần cho cả dự án); phần giữa **cuốn chiếu theo increment** (một màn hình / nhóm chức năng nhỏ). Các increment **chạy chồng lấn**: BD xong màn hình nào thì làm DD + code màn hình đó luôn, không chờ BD các màn hình khác — INC-01 đang code trong khi INC-02 làm DD, INC-03 làm BD.

```mermaid
flowchart TD
  init([init]) --> plan[plan]
  plan --> db[design basic<br/>BD nền]
  db --> qs[qa system<br/>Test case ST + UAT]
  db --> ip[plan increments<br/>Chia INC-01, INC-02...]
  subgraph LOOP [Mỗi increment — các INC chạy song song]
    ds[design screen<br/>BD màn hình] --> dd[design detail] --> qu[qa unit<br/>UT + IT] --> impl[implement] --> tu[test unit<br/>UT + IT] --> ir[review increment<br/>demo + duyệt]
  end
  ip --> ds
  ir -- mọi INC đã duyệt --> st[test system]
  qs --> st
  st --> at[test acceptance] --> rel[release]
```

| Giai đoạn | Pha | Command | Ghi chú |
|---|---|---|---|
| Đầu (1 lần) | Yêu cầu | `/sdlc-builder:plan` | |
| | Thiết kế cơ bản nền | `/sdlc-builder:design basic` | Kiến trúc, quy ước chung, danh sách chức năng + màn hình, DB nền — phải ổn định để các increment làm độc lập. Chưa viết đặc tả từng màn hình |
| | Test case ST + UAT | `/sdlc-builder:qa system` | Viết dần khi BD màn hình của từng increment được duyệt |
| | Chia increment | `/sdlc-builder:plan increments` | Muốn cuốn chiếu theo màn hình → mỗi INC một màn hình; nền tảng và phần rủi ro cao trước |
| Giữa (mỗi INC, chồng lấn) | BD màn hình | `/sdlc-builder:design screen INC-xx` | Đặc tả SCR, API; message / quyền / bảng mới chỉ **thêm** vào sổ dùng chung |
| | Thiết kế chi tiết | `/sdlc-builder:design detail INC-xx` | Chỉ cần BD của **chính increment đó** đã duyệt |
| | Test case UT + IT | `/sdlc-builder:qa unit INC-xx` | Kèm regression cho increment khác đã code |
| | Lập trình | `/sdlc-builder:implement` | |
| | Chạy UT + IT | `/sdlc-builder:test unit INC-xx` | |
| | Review increment | `/sdlc-builder:review increment INC-xx` | Demo với khách hàng; duyệt increment đó |
| Cuối (1 lần) | System test | `/sdlc-builder:test system` | Chỉ mở khi **mọi** increment đã duyệt |
| | UAT | `/sdlc-builder:test acceptance` | |
| | Release | `/sdlc-builder:release` | |

**Chồng lấn trên trục thời gian** — ví dụ 3 increment, mỗi increment một màn hình:

```
             tuần 1   tuần 2   tuần 3   tuần 4   tuần 5   tuần 6
BD nền       ████
INC-01 SCR-001        BD ─ DD ─ UT case ─ code ─ test ─ review
INC-02 SCR-002             BD ─ DD ─── UT case ─ code ─ test ─ review
INC-03 SCR-003                   BD ── DD ─ UT case ─ code ─ test ─ review
qa system                  ─────── viết dần theo BD đã duyệt ───────
```

- Gate tính **riêng từng increment**: DD của INC-02 chỉ cần BD của INC-02 đã duyệt; INC-01 đang code không chặn INC-03 làm BD. Increment có phụ thuộc (cột *Phụ thuộc* trong increment-plan) → chờ cùng pha của increment được phụ thuộc.
- **Khóa tài liệu**: BD nền (`basic-design.md`) khóa ngay khi duyệt. Duyệt pha của một increment → chỉ khóa file của increment đó (SCR, DD, test spec).
- **Sổ dùng chung** (`message-list.md`, `permission-matrix.md`, `db-design.md`, `api-spec.md`) còn mở trong lúc các increment chạy: chỉ được **thêm** mục mới; sửa / xoá mục increment khác đã dùng → CR. Mọi increment duyệt BD màn hình xong → khóa cả `docs/02-basic-design/`.
- Thêm chức năng / màn hình mới giữa chừng = sửa BD nền → CR, rồi gán vào increment (cập nhật increment-plan).
- Không ghi `INC-xx` → command dùng increment làm gần nhất; ghi `SCR-xxx` / `REQ-xxx` → tự tìm increment chứa ID đó.

## A4b. V-Model

Như waterfall nhưng mỗi mức thiết kế **ghép cặp** với một mức test: thiết kế mức nào được duyệt thì viết test case mức đó **ngay**, song song với thiết kế mức dưới — không chờ hết thiết kế mới làm `qa`. Nhánh phải chạy test từ dưới lên. Truy vết **bắt buộc** (`traceability: required`).

```mermaid
flowchart LR
  plan[plan<br/>Yêu cầu] --> db[design basic] --> dd[design detail<br/>+ module design] --> impl[implement]
  impl --> tu[test unit] --> ti[test integration] --> ts[test system] --> ta[test acceptance] --> rel[release]
  plan -.-> qa_a[qa acceptance] -.-> ta
  db -.-> qa_s[qa system] -.-> ts
  dd -.-> qa_i[qa integration] -.-> ti
  dd -.-> qa_u[qa unit] --> impl
  qa_u -.-> tu
```
*Nét đứt: cặp thiết kế ↔ test. `implement` cần `design detail` **và** `qa unit` đã duyệt.*

| Nhánh trái (thiết kế) | Command | Cặp test design | Command | Chạy test | Đầu ra test case |
|---|---|---|---|---|---|
| Yêu cầu | `/sdlc-builder:plan` | Acceptance | `/sdlc-builder:qa acceptance` | `test acceptance` | `test-design/01-acceptance-test/` |
| Thiết kế cơ bản | `/sdlc-builder:design basic` | System | `/sdlc-builder:qa system` | `test system` | `test-design/02-system-test/` |
| Thiết kế chi tiết + module | `/sdlc-builder:design detail` | Integration | `/sdlc-builder:qa integration` | `test integration` | `test-design/03-integration-test/` |
| (module, trong DD) | | Unit | `/sdlc-builder:qa unit` | `test unit` | `test-design/04-unit-test/` |

- Thiết kế chi tiết ghi `docs/03-detail-design/` + `docs/04-module-design/` (mức module / unit). Release: `docs/05-release/<phiên bản>/`.
- Test plan tổng: `/sdlc-builder:qa plan` → `test-design/00-test-plan/`. Báo cáo test nằm cùng thư mục mức test.
- `qa acceptance` được chạy ngay khi `plan` duyệt, song song `design basic`; tương tự `qa system` song song `design detail`.
- Ma trận truy vết phải đủ cặp: REQ ↔ acceptance, BD ↔ system, DD ↔ integration, module ↔ unit — reviewer chặn gate nếu thiếu.
- **Lưu ý**: `v-model.yaml` chưa có `exit_criteria` → gate chỉ xét đầu ra, lỗi critical / major, câu hỏi `open`, người duyệt. Muốn thêm tiêu chí: thêm `exit_criteria` vào `methodologies/v-model.yaml`, hoặc `exit_criteria.<pha>` (`add` / `replace`) trong `project-types/<loại>.yaml` (xem `skills/sdlc-core/gates.md`).

## A4c. Agile

Lặp theo **sprint**. Mỗi sprint đi qua đủ các pha ở mức nhẹ, phạm vi là các story được chọn vào sprint. Hết sprint (`release` duyệt) → `iteration + 1`, mọi pha về `not-started`; tài liệu sprint trước giữ nguyên làm baseline.

```mermaid
flowchart LR
  init([init]) --> plan
  subgraph SPRINT [Mỗi sprint — iteration N]
    plan[plan<br/>backlog + sprint plan] --> design[design<br/>thiết kế nhẹ]
    plan --> qa[qa acceptance<br/>test theo AC]
    design --> impl[implement]
    qa --> impl
    impl --> test[test] --> rel[release<br/>review + retro]
  end
  rel -- iteration + 1 --> plan
```

| Pha | Command | Đầu ra | Ghi chú |
|---|---|---|---|
| Backlog + sprint plan | `/sdlc-builder:plan` | `docs/backlog/` (epic, user story + acceptance criteria Given/When/Then), `docs/sprints/sprint-<N>/plan.md` | Sprint đầu: tạo backlog; sprint sau: bổ sung story, chọn story cho sprint |
| Thiết kế | `/sdlc-builder:design` | `docs/design/` (UI: `docs/design/screens/`) | Chỉ phần story cần — API, model dữ liệu, sơ đồ khi thực sự giúp hiểu. Không tách basic / detail |
| Test design | `/sdlc-builder:qa acceptance` | `test-design/acceptance/`, `test-design/regression/` | Chạy **song song** design ngay sau khi plan duyệt |
| Lập trình | `/sdlc-builder:implement` | Code + unit test | TASK tách từ design + story |
| Test | `/sdlc-builder:test` | Kết quả, BUG | Một pha `test`, không tách mức |
| Release + review sprint | `/sdlc-builder:release` | `docs/sprints/sprint-<N>/`: release note, checklist, rollback, `retro.md` | Duyệt xong → sang sprint N+1 |

- Truy vết khuyến nghị (không bắt buộc): cột BD/DD gộp thành `Design`, bỏ IT/ST nếu không dùng.
- Story chưa rõ → vẫn hỏi qua `docs/questions/`, câu `open` chặn gate của sprint.
- **Lưu ý**: `agile.yaml` chưa có `exit_criteria` (như V-Model) — chưa có Definition of Done riêng. Muốn dùng DoD của team: thêm `exit_criteria` vào `methodologies/agile.yaml`.

## A4d. Theo loại dự án

Loại dự án **không đổi thứ tự pha**, chỉ đổi nội dung trong pha và tiêu chí gate. Phần ghi đè nằm ở `project-types/<loại>.yaml`, áp lên mọi methodology. Greenfield không ghi đè.

| Loại | Pha bỏ / được bỏ | Khác ở đâu |
|---|---|---|
| `greenfield` | — | Làm đủ từ đầu |
| `feature` | — | `plan`: impact-analysis (`docs/features/<tên>/`). Thiết kế cập nhật thẳng vào tài liệu chung của hệ thống, ghi trước / sau, khớp kiến trúc hiện có. Test: regression cho chức năng cũ trong vùng ảnh hưởng |
| `maintenance` | Bỏ: `plan increments`, `review increment` (hybrid). Được bỏ (hỏi bạn): các pha design, `test integration` | `plan` = tiếp nhận + tái hiện bug (`docs/issues/BUG-xxx.md`). `qa`: test tái hiện phải fail trước khi sửa. `implement`: ghi root cause |
| `migration` | — | `plan`: inventory hệ thống cũ. Design: mapping cũ → mới, chiến lược chuyển đổi. Test: so sánh cũ / mới, đối chiếu dữ liệu, diễn tập chuyển dữ liệu. Release: cutover-plan |

Dự án có sẵn tài liệu đã được khách hàng duyệt → lúc `init` có thể đăng ký làm baseline, sửa phải qua CR.

## A5. Việc xuyên suốt (không thuộc pha nào)

| Việc | Ở đâu | Quy tắc |
|---|---|---|
| **Câu hỏi cho khách hàng** | `docs/questions/` (Q-xxx) | Tài liệu chỉ ghi `(chờ Q-xxx)`. Câu `open` **chặn gate** của pha. Trả lời lúc nào cũng được → Claude cập nhật tài liệu liên quan |
| **Thay đổi tài liệu đã duyệt** | `docs/change-requests/CR-xxx.md` | Không sửa trực tiếp baseline. Tạo CR → phân tích ảnh hưởng → duyệt → cập nhật → review lại |
| **Quyết định, bài học** | `.sdlc/memory/decisions.md` (DEC), `patterns.md` (PAT) | DEC chỉ cho quyết định đổi cách chạy plugin / quy trình hoặc cực lớn; quyết định khác nằm trong SRS, thiết kế (quy tắc chung → Quy ước chung của thiết kế cơ bản), ADR. Claude đề xuất ghi; bạn đồng ý mới ghi. Tìm lại: `/sdlc-builder:memory search <từ khóa>` |
| **Truy vết** | `test-design/traceability-matrix.md` | REQ ↔ BD/DD/SCR ↔ test case ↔ TASK ↔ kết quả; Claude tự cập nhật |
| **Biên bản họp** | `docs/meeting-notes/` | Quyết định → DEC, câu hỏi → Q |

## A6. Vai trò

| Vai trò | Thường chạy | Duyệt |
|---|---|---|
| PM | `init`, `status`, `status flow`, `pm`, `release` | project-plan, `docs/pm/` (WBS, issue, rủi ro, Q&A khách, defect list, báo cáo tuần), release |
| BA | `plan`, trả lời / chuyển câu hỏi, `review plan` | srs |
| Kiến trúc sư / Dev lead | `design basic`, `design screen` (hybrid), `design detail`, `review design`, `review code` | thiết kế, code |
| Dev | `implement`, `test unit` | — |
| QA | `qa`, `test integration/system/acceptance`, `review qa`, `review test` | test spec, báo cáo test |
| Khách hàng | (qua PM/BA) trả lời Q&A, duyệt yêu cầu / thiết kế cơ bản, UAT | srs, basic design, UAT |

---

# Phần B — Dùng command

## B1. Bắt đầu

1. Cài plugin (xem [README.md](README.md)); nên bật ở **phạm vi project** để dự án khác không tốn context.
2. Mở Claude Code trong repo dự án, chạy `/sdlc-builder:init`. Claude hỏi:
   - Methodology (waterfall / hybrid / ...), loại dự án (greenfield / feature / maintenance / migration).
   - Stack (repo có code → tự phát hiện; chưa có → hỏi stack dự kiến), công cụ thiết kế (Figma?).
   - Có tự commit không, ai duyệt gate.
3. Kiểm tra các file được tạo: `.sdlc/profile.yaml` (dự án là gì), `.sdlc/config.yaml` (plugin làm việc thế nào), `.sdlc/state.yaml` (đang ở đâu). Commit `.claude/settings.json`, `.gitattributes` để cả team dùng chung. Trạng thái chung (`state.yaml`, `history.log`, `locks.json`, `memory/`) được commit; `.sdlc/state/` là của riêng từng người (increment đang làm, nhật ký chạy command) và không commit.
4. Xem quy trình: `/sdlc-builder:status flow`.

## B2. Bảng tra command

| Command | Làm gì | Tham số thường dùng |
|---|---|---|
| `/sdlc-builder:init` | Khởi tạo dự án | `waterfall` · `hybrid` · `v-model` · `agile` |
| `/sdlc-builder:plan` | Yêu cầu, kế hoạch, câu hỏi | `<file yêu cầu>` · `increments` (hybrid) |
| (hybrid) | Pha theo increment nhận thêm `INC-xx` hoặc `SCR-xxx` / `REQ-xxx` | ví dụ `design screen INC-03` · `design detail SCR-002` · `qa unit INC-01` · `review increment INC-01` |
| `/sdlc-builder:design` | Thiết kế | `basic` · `screen` (hybrid) · `detail` · `ui spec` · `ui from-figma <url>` · `ui tokens` · `ui check SCR-xxx` |
| `/sdlc-builder:qa` | Thiết kế test | `system` · `unit` · `integration` · `acceptance` |
| `/sdlc-builder:implement` | Code theo task; định nghĩa code convention, mô tả cây source (chỉ chạy khi gọi đúng tham số) | `breakdown` · `next` · `all` · `TASK-xxx` · `conventions [update]` · `source-tree [update] [<thư mục>]` |
| `/sdlc-builder:test` | Chạy test, điền kết quả | `unit` · `integration` · `system` · `acceptance` |
| `/sdlc-builder:review` | Review + gate | `plan` · `design` (hybrid: `design screen INC-xx` / `design detail INC-xx`) · `qa` · `code` · `test` · `increment` · `release` · `<file>` · `<ID>` |
| `/sdlc-builder:release` | Release note, triển khai, rollback; bản UAT trung gian (release note); chốt version → archive + chu kỳ mới (đổi loại dự án được) | `<phiên bản>` · `uat [phiên bản]` · `close <phiên bản>` |
| `/sdlc-builder:status` | Tiến độ, cảnh báo, bước tiếp | `ngắn` · `đầy đủ` · `flow` · `flow <pha>` · `flow <command>` (các bước bên trong command) |
| `/sdlc-builder:memory` | Quyết định, bài học | `search <từ khóa>` · `record` · `lessons` · `migrate` |
| `/sdlc-builder:trace` | Ma trận truy vết | `check` · `update` · `rebuild` · `<ID>` |
| `/sdlc-builder:analyze` | Phân tích codebase có sẵn | `overview [<module>]` · `impact <REQ/BUG/CR>` |
| `/sdlc-builder:migrate-plan` | Kế hoạch migration | `inventory` · `mapping` · `strategy` · `verify` · `cutover` |
| `/sdlc-builder:export` | Xuất Markdown → `.xlsx` hoặc slide (HTML / `.pptx`) | `<file.md \| thư mục>` · `--slides [html\|pptx]` · `--template` · `--out` |
| `/sdlc-builder:pm` | Quản lý dự án (PM) | `schedule` · `issue` · `risk [review]` · `qa [pick\|send\|answer]` · `defect` · `report` |

Không nhớ bước tiếp? → `/sdlc-builder:status` luôn ghi **Bước tiếp**.

## B3. Phiên mẫu — waterfall, pha yêu cầu

```
> /sdlc-builder:plan docs/input/yeu-cau-khach-hang.pdf
  Claude: tạo srs.md (12 REQ), project-plan.md, 5 câu hỏi Q-001..Q-005 trong docs/questions/
          → hỏi bạn: câu nào trả lời được ngay, câu nào gửi khách hàng
> Q-001: có, trưởng phòng duyệt. Q-002, Q-003 gửi khách hàng hạn 25/10.
  Claude: cập nhật REQ-003 (quyết định nghiệp vụ nằm trong SRS, không ghi DEC)
  ...(khách hàng trả lời Q-002, Q-003)...
  Claude: còn 2 câu hỏi open → chưa review, pha plan dừng ở in-review
> Khách hàng trả lời Q-002: tối đa 200 người dùng đồng thời; Q-003: không cần.
> /sdlc-builder:review plan
  Claude: 6 tiêu chí — 5 đạt, 1 không đạt (thiếu yêu cầu sao lưu); 1 lỗi major
          → tự sửa (requirements-analyst bổ sung REQ sao lưu) → review lại: pass
  Claude: ai duyệt? > Anh A (BA), duyệt qua email ngày 26/10
  Claude: plan approved, srs.md đã khóa. Bước tiếp: /sdlc-builder:design basic
```

## B3b. Phiên mẫu — hybrid, cuốn chiếu theo màn hình

```
> /sdlc-builder:design basic
  Claude: BD nền — kiến trúc, quy ước chung, BD-001..BD-006, SCR-001..SCR-004 (danh sách + sơ đồ chuyển), DB nền
  ...review → duyệt → basic-design.md đã khóa
> /sdlc-builder:plan increments
  Claude: đề xuất INC-01 (SCR-001 Đăng nhập), INC-02 (SCR-002 Danh sách user, phụ thuộc INC-01), INC-03 (SCR-003), INC-04 (SCR-004) → bạn xác nhận
> /sdlc-builder:design screen INC-01
  Claude: SCR-001 + API đăng nhập; thêm E0010..E0012 vào message-list → review → duyệt (khóa SCR-001)
> /sdlc-builder:design detail INC-01      ← không chờ BD của SCR-002..004
> /sdlc-builder:design screen INC-02      ← chạy trong khi INC-01 đang làm DD
  ...
> /sdlc-builder:status
  Claude: INC-01 implement ▶ · INC-02 design-detail 🔍 · INC-03 design-screen ▶ · INC-04 ○
          Bước tiếp: implement next (INC-01) · review design detail INC-02 · design screen INC-03
```

## B3c. Phiên mẫu — V-Model, thiết kế và test design song song

```
> /sdlc-builder:plan docs/input/yeu-cau.pdf      ...review → duyệt plan
> /sdlc-builder:qa acceptance                     ← chạy song song với design basic
> /sdlc-builder:design basic
  ...duyệt cả hai
> /sdlc-builder:qa system                         ← song song design detail
> /sdlc-builder:design detail
> /sdlc-builder:qa integration
> /sdlc-builder:qa unit                           ← implement chờ pha này + design detail
> /sdlc-builder:implement all
> /sdlc-builder:test unit → test integration → test system → test acceptance
> /sdlc-builder:trace check
  Claude: thiếu cặp DD-004 ↔ IT → gate test-integration chưa qua
```

## B3d. Phiên mẫu — Agile, một sprint

```
> /sdlc-builder:plan docs/input/ideas.md
  Claude: backlog 3 epic, 14 story (US-001..US-014, AC dạng Given/When/Then);
          sprint-01/plan.md: mục tiêu + 5 story → bạn xác nhận
> /sdlc-builder:design                 ← chỉ cho 5 story của sprint
> /sdlc-builder:qa acceptance          ← song song design
> /sdlc-builder:implement all
> /sdlc-builder:test
> /sdlc-builder:release 0.1.0
  Claude: docs/sprints/sprint-01/: release note, checklist, rollback; hỏi 3 câu retro → retro.md
> /sdlc-builder:review release         → duyệt → iteration = 2, các pha về not-started
> /sdlc-builder:plan                   ← sprint 2: chọn story tiếp từ backlog
```

## B4. Câu hỏi thường gặp

| Tình huống | Làm gì |
|---|---|
| Review fail mãi một tiêu chí không áp dụng cho dự án | Nói rõ với Claude "miễn tiêu chí X vì ..." → ghi vào biên bản review kèm người duyệt |
| Cần sửa tài liệu đã duyệt | Nói với Claude nội dung cần đổi → Claude tạo CR, không sửa trực tiếp |
| Gate bị chặn vì câu hỏi `open` | Trả lời, hoặc chuyển `deferred` kèm người chịu trách nhiệm + hạn |
| Muốn bỏ qua một pha (sửa lỗi nhỏ) | Chỉ pha trong `skippable` của loại dự án (ví dụ design với maintenance); hoặc yêu cầu rõ → ghi `gate_override` |
| Không biết đang ở đâu | `/sdlc-builder:status` hoặc `status flow` |
| Implement bị kẹt | Unit test fail 3 lần → Claude hỏi advisor → giao lại; vẫn kẹt → hỏi bạn (log ở `.sdlc/state/health-last.json`) |
| Claude báo "tài liệu đã duyệt, cần tạo CR" | Hook khóa baseline đang chặn — đúng quy trình: nói nội dung cần đổi để Claude tạo CR |
| Hybrid: muốn làm DD / code một màn hình khi màn hình khác chưa xong BD | Được — gate tính riêng từng increment. Nên chia mỗi increment một màn hình (`plan increments`) |
| Hybrid: BD màn hình mới cần đổi message / cột mà màn hình khác đã dùng | Không sửa thẳng → CR (thêm mục mới thì không cần CR) |
| Muốn tắt một hook | `.sdlc/config.yaml` → mục `hooks` |
| Claude code sai kiểu framework (quên migration, Odoo quên access rule...) | Kiểm tra `stack.packs` trong `.sdlc/profile.yaml` đã có pack đúng (python, django, fastapi, odoo, spring-boot, vue3-ts). Quy tắc riêng của dự án → `/sdlc-builder:implement conventions` (ưu tiên hơn pack) |
| Dự án cần lệnh / checklist khác pack của plugin, hoặc framework chưa có pack | Tạo `.sdlc/packs/<tên>.md` — ưu tiên hơn pack plugin; `extends: plugin:<tên>` để chỉ ghi đè vài mục, `## <mục> (+)` để nối thêm. Xem `skills/sdlc-core/packs/README.md` |
| Muốn Claude dùng skill coding đã cài (Vue, Django...) | Ghi `skills: <tên skill>` ở đầu pack dự án; implementer / reviewer / qa gọi skill trước khi làm (`config.packs.use_skills`) |
| Muốn dev / Claude đặt file đúng chỗ | `/sdlc-builder:implement source-tree` → `docs/dev/source-tree.md`; implementer đọc file này khi tạo file mới |
| Khách hàng cần Excel | `/sdlc-builder:export <file.md>` → `.xlsx`. Màn hình / sơ đồ được vẽ lại bằng ô Excel, hoặc `office.drawing: handoff` để Claude in Excel vẽ. Template Excel của dự án: đặt vào `office.template_dir` (mặc định `.sdlc/templates/`, vd `design/screen-design.xlsx` + `.map.json`), xem `skills/export/map-format.md`. Sửa `.md` rồi xuất lại, không sửa tay file Excel |

## B5. Nơi tìm tài liệu

| Loại | Thư mục |
|---|---|
| Yêu cầu | `docs/01-requirements/` (agile: `docs/backlog/`) |
| Thiết kế cơ bản, màn hình | `docs/02-basic-design/`, `docs/02-basic-design/screens/` (agile: `docs/design/`) |
| Thiết kế chi tiết | `docs/03-detail-design/` (v-model thêm `docs/04-module-design/`) |
| Increment (hybrid) | `docs/iterations/` |
| Sprint: plan, release, retro (agile) | `docs/sprints/sprint-<N>/` |
| Release | `docs/05-release/` |
| Test case theo mức (v-model) | `test-design/00-test-plan/` … `04-unit-test/` |
| Câu hỏi, CR, ADR, biên bản họp | `docs/questions/`, `docs/change-requests/`, `docs/adr/`, `docs/meeting-notes/` |
| Test plan, test case, báo cáo, bug | `test-design/` |
| **Kết quả Unit test của bạn** | `test-design/test-results/<tên bạn>/` — mỗi người một thư mục, không sửa test spec chung |
| Code convention, mô tả cây source | `docs/dev/code-conventions.md`, `docs/dev/source-tree.md` |
| Trạng thái, cấu hình, review, memory | `.sdlc/` |
