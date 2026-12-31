# Hướng dẫn sử dụng — sdlc-builder

[English](USER-GUIDE.md) | **Tiếng Việt** | [日本語](USER-GUIDE.ja.md)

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

Hệ thống đang chạy, tài liệu cũ lệch hoặc thiếu → `/sdlc-builder:adopt` sau `init`: chọn độ sâu cho từng module (`full` / `basic` / `map`, chỉ làm sâu phần sắp sửa), chỗ tài liệu và code mâu thuẫn được hỏi bạn chứ không tự chọn; các chỗ thiếu / lệch gom vào `gap-plan.md` để bạn chốt ưu tiên. Mục lập từ code có `[as-is]`, không bị đòi TASK / test cho tới khi bị thay đổi. Hướng dẫn từng bước: [ADOPT-GUIDE.vi.md](ADOPT-GUIDE.vi.md).

Dự án có sẵn tài liệu đã được khách hàng duyệt → lúc `init` có thể đăng ký làm baseline, sửa phải qua CR.

## A5. Việc xuyên suốt (không thuộc pha nào)

| Việc | Ở đâu | Quy tắc |
|---|---|---|
| **Câu hỏi cho khách hàng** | `docs/questions/` (Q-xxx) | Tài liệu chỉ ghi `(chờ Q-xxx)`. Câu `open` **chặn gate** của pha. Trả lời lúc nào cũng được → Claude cập nhật tài liệu liên quan |
| **Thay đổi tài liệu đã duyệt** | `docs/change-requests/CR-xxx.md` | Không sửa trực tiếp baseline. Tạo CR → phân tích ảnh hưởng → duyệt → cập nhật → review lại. CR chỉ đóng được khi mọi phần liên quan đã sửa hoặc bạn xác nhận không cần sửa |
| **Quyết định, bài học** | `.sdlc/memory/decisions.md` (DEC), `patterns.md` (PAT) | DEC chỉ cho quyết định đổi cách chạy plugin / quy trình hoặc cực lớn; quyết định khác nằm trong SRS, thiết kế (quy tắc chung → Quy ước chung của thiết kế cơ bản), ADR. Claude đề xuất ghi; bạn đồng ý mới ghi. Tìm lại: `/sdlc-builder:memory search <từ khóa>` |
| **Truy vết** | `test-design/traceability-matrix.md` | REQ ↔ BD/DD/SCR ↔ test case ↔ TASK ↔ kết quả; Claude tự cập nhật |
| **Biên bản họp** | `docs/meeting-notes/` | Quyết định → DEC, câu hỏi → Q |

## A5b. Chất lượng test và kiểm chứng hình thức

Ba lớp, bật dần theo nhu cầu. Cấu hình trong `.sdlc/config.yaml`; thư viện / lệnh theo stack nằm ở mục **Kỹ thuật test** của pack (python, django, fastapi, odoo, spring-boot, vue3-ts).

**1. Ưu tiên integration / E2E** — `test.strategy`

| Giá trị | Ý nghĩa |
|---|---|
| `pyramid` (mặc định) | Nhiều unit test, ít integration / E2E |
| `trophy` | Integration test chạy với DB / dịch vụ thật (Testcontainers, docker compose) là chính; unit test chỉ cho logic thuần (tính toán, validate). Mọi IT scenario phải có script |

Với `trophy`, controller / repository không cần unit test mock từng lớp: ghi comment `covers: <file | thư mục/ | glob>` ở đầu file IT, hook kiểm tra khi implement tính các file đó là đã có test (IT không chạy trong hook — chạy ở `/sdlc-builder:test`).

```python
# tests/integration/test_booking_flow.py
# covers: src/app/booking/, src/repo/booking_repo.py
```

**2. Kỹ thuật test** — cột **Kỹ thuật** trong test spec UT (nhóm A) và IT

| Kỹ thuật | Dùng khi | Bật |
|---|---|---|
| `example` | Mặc định — đầu vào cụ thể, kết quả cụ thể | luôn |
| `property` | Quy tắc dạng bất biến: tổng ≥ 0, serialize ↔ parse, chạy 2 lần = 1 lần, cũ vs mới (migration) | `test.techniques` (mặc định bật) |
| `snapshot` | Output có cấu trúc, ổn định: JSON response, component render, file xuất | `test.techniques` (mặc định bật) |
| `model` | Chạy lại đường lỗi TLA+ (counterexample) của DD trên code thật | tự động khi DD có mô hình |
| `fuzz` | Input không tin cậy: parser, import file, API public | `test.fuzz.enabled: true` |

Reviewer bắt: test không fail khi hành vi hỏng (assert lỏng, chỉ assert mock được gọi), cập nhật snapshot khi thiết kế không đổi, nới property test để cho pass.

**3. Đo chất lượng bộ test** — mặc định **tắt**, bạn tự bật

| Tính năng | Bật | Chạy ở | Kết quả |
|---|---|---|---|
| Mutation testing | `test.mutation.enabled: true` | `/sdlc-builder:test unit` / `integration`, sau khi test pass hết; chỉ code thay đổi (`scope: changed`) | Mutation score + danh sách mutant sống trong `test-design/test-reports/mutation-*.md`. Mutant sống **không phải BUG** → `/sdlc-builder:qa <mức> mutants` để bổ sung case. `threshold > 0` → điểm dưới ngưỡng chặn gate (để `0` lúc đầu, chỉ báo cáo) |
| Fuzzing | `test.fuzz.enabled: true` | `/sdlc-builder:test`, case có Kỹ thuật `fuzz`, mỗi target tối đa `fuzz.time_budget` | Crash → NG + BUG, input gây crash lưu vào corpus thành regression |

**4. Bất biến + TLA+ cho logic phức tạp** (thiết kế chi tiết) — `formal.tla.enabled` (mặc định bật, chỉ áp dụng khi DD phức tạp)

Khi xử lý có state machine, nhiều điều kiện chồng chéo, retry / timeout, thao tác đồng thời, workflow duyệt nhiều bước:

0. **Chọn DD cần mô hình** — trước khi viết DD, designer đề xuất từng module có / không mô hình + lý do. `formal.tla.confirm: true` (mặc định) → **bạn duyệt danh sách** (bỏ / thêm module), quyết định của bạn là cuối cùng, reviewer không chất vấn lại. `false` → designer tự quyết, reviewer vẫn kiểm (module phức tạp mà bỏ qua → major). Module không mô hình → DD ghi "Không áp dụng — <lý do>", không cần TLC.
1. Designer viết **bảng bất biến INV-xxx trước** (câu thường, từ yêu cầu / quy tắc nghiệp vụ) — mục 8 của DD.
2. Rồi viết mô hình `models/<module>.tla` + `.cfg` (phạm vi kiểm nhỏ: 2–3 phần tử mỗi tập) + `.reach.cfg` (trạng thái phải đạt được) + tuỳ chọn `.view.ts` (sơ đồ bằng câu thường).
3. Bước `model-check` chạy TLC (`scripts/tla_check.py`). Có vi phạm → **đường lỗi ngắn nhất** từng bước → designer sửa thiết kế (không được nới bất biến), ghi vào bảng Counterexample `CE-n`.
4. Gate design-detail: mô hình pass và kết quả khớp file mô hình hiện tại.
5. qa-engineer: mỗi `CE-n` → test `model` chạy lại đường lỗi trên code; mỗi INV → property test dạng stateful. `/sdlc-builder:trace check` báo INV / CE chưa có test.

Runner (`formal.tla.runner: auto`): **statechart** của pstack nếu đã cài (cần Node ≥ 22.18 + `mise`; lần đầu tự cài TLC + Java) — có sơ đồ trạng thái Mermaid; không thì **tlc** (`tla2tools.jar` + java, đặt `formal.tla.tla2tools`). Ví dụ đầy đủ: [`examples/tla/booking/`](examples/tla/booking/README.md).

## A5c. Kiểm tra tất định — máy trước, agent sau

Điều gì script / công cụ quyết được thì **máy quyết** (chạy lại cho cùng kết quả, không tốn token); agent (reviewer, prompt) chỉ còn phần cần phán đoán.

| Việc | Công cụ | Chạy khi |
|---|---|---|
| Điều kiện gate (đầu ra, câu hỏi, truy vết, TLA+, script test, test pass, mutation) | `scripts/gate_check.py [pha]` | `/sdlc-builder:review` trước reviewer; `status` |
| Truy vết (khoảng trống, mồ côi, ID treo, INV / CE chưa có test, ma trận) | `scripts/trace_check.py check \| chain <ID> \| rebuild` | `trace`, gate |
| Rule tĩnh theo stack (ruff / eslint rule có sẵn + regex của pack) | `scripts/rules.py [file]` — mục **Rule tĩnh** của pack | hook khi implementer kết thúc (`health_check.code` có `rules`), `review code` |
| Import boundary (lớp nào được import lớp nào) | import-linter / dependency-cruiser / ArchUnit — tạo bằng `/sdlc-builder:implement conventions` | như rule tĩnh (khi có file cấu hình); ArchUnit chạy cùng test |
| Dead code / unused export | vulture / knip (`rules.py --deadcode`) | `review code`, chỉ báo phần liên quan file đã đổi |
| Mô hình TLA+ | `scripts/tla_check.py` | `design detail` |
| Bảo mật: dependency, source, secret, app đang chạy | `scripts/security_scan.py [deps\|sast\|secret\|dast]` | `security`, `review code`, `test system` (dast, khi có target), `release` |
| Kết quả test thật (JUnit XML) của từng test case | `scripts/junit_report.py run [<bộ>] \| cases` | `review code`, `test`, gate, ma trận truy vết |
| CR còn sót phần nào (tài liệu, test, TASK, tên cũ trong code) | `scripts/cr_check.py impact \| open \| check \| ack` | tạo / đóng CR, gate |
| Một trường khớp giữa DB / API / màn hình / DD / check spec; API và bảng khớp code; code thuộc TASK | `scripts/spec_check.py fields \| code \| files` | `design`, `implement`, `review`, gate |
| Phạm vi ảnh hưởng của thay đổi (symbol đổi → nơi gọi → test phủ → chạy; file bị ảnh hưởng chưa có test) | `scripts/impact.py [--base ref \| --files …] [--run]` | `review code` (có chạy test), `analyze impact` (không chạy) |
| Bản đồ màn hình → API → hàm xử lý → bảng (đọc sẵn FastAPI, Vue 3; stack khác: `stack.commands.system_map` của dự án), chỗ frontend và backend lệch nhau | `scripts/system_map.py [thư mục source]` | `analyze overview` |
| Phát hiện review có thật không (lệnh repro fail khi lỗi còn, pass khi đã sửa) | `scripts/repro.py <báo cáo review>` liệt kê lệnh → `--run <mã> [--expect pass]` chạy (hộp thoại hiện các lệnh để bạn duyệt) | `review code`, sau mỗi vòng sửa |

**Review code — phát hiện phải tái hiện được, ảnh hưởng phải được chạy.** `review code` chạy `impact.py` trên diff: test của mọi nơi gọi symbol đã đổi được chạy thật; file bị ảnh hưởng mà chưa có test nào được giao reviewer đọc kỹ. Mỗi phát hiện `critical` / `major` phải kèm **repro** — lệnh (hoặc test reviewer viết trong báo cáo) fail khi lỗi còn. `repro.py` chạy chúng: không fail → phát hiện hạ thành câu hỏi, không chặn gate. Sau khi sửa, repro thành test hồi quy và phải pass. Tắt: `review.require_repro: false`. Thêm reviewer "phá diff" (tốn token hơn): `review.adversarial.enabled: true`, `models: [opus, sonnet]`.

**Thêm rule cho dự án** — `.sdlc/packs/<pack>.md`:
```markdown
# python
extends: plugin:python

## Rule tĩnh (+)

| ID | File | Regex | Mức | Thông báo |
|---|---|---|---|---|
| PRJ-NO-PRINT | *.py | `print\(` | major | dùng logger |
```
Mức `critical` / `major` chặn health check; `minor` chỉ báo. Vi phạm có lý do chính đáng → comment `sdlc-allow: <ID> <lý do>` tại dòng đó (reviewer xem lý do). Bài học lặp lại (`memory lessons`, lỗi test cùng loại) → Claude đề xuất thành rule trước, chỉ ghi `patterns.md` khi không viết được thành rule.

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

1. Cài plugin (xem [README.vi.md](README.vi.md)); nên bật ở **phạm vi project** để dự án khác không tốn context.
2. Mở Claude Code trong repo dự án, chạy `/sdlc-builder:init`. Claude hỏi:
   - Methodology (waterfall / hybrid / ...), loại dự án (greenfield / feature / maintenance / migration).
   - Stack (repo có code → tự phát hiện; chưa có → hỏi stack dự kiến), công cụ thiết kế (Figma / Penpot?).
   - Có tự commit không, ai duyệt gate, chiến lược test (`pyramid` / `trophy` — xem A5b). Mutation, fuzzing không hỏi: mặc định tắt, tự bật trong `.sdlc/config.yaml`.
3. Kiểm tra các file được tạo: `.sdlc/profile.yaml` (dự án là gì), `.sdlc/config.yaml` (plugin làm việc thế nào), `.sdlc/state.yaml` (đang ở đâu). Commit `.claude/settings.json`, `.gitattributes` để cả team dùng chung. Trạng thái chung (`state.yaml`, `history.log`, `locks.json`, `memory/`) được commit; `.sdlc/state/` là của riêng từng người (increment đang làm, nhật ký chạy command) và không commit.
4. Xem quy trình: `/sdlc-builder:status flow`.

## B1b. Viết yêu cầu cho Claude — 5 phần

Một yêu cầu tốt (tham số command, câu trả lời khi Claude hỏi, mô tả task, mô tả BUG) có tối đa 5 phần, mỗi phần một câu:

| Phần | Ví dụ |
|---|---|
| **Mục tiêu** — điều sai, hoặc điều muốn có | "export CSV mất dòng cuối từ bản deploy hôm qua" |
| **Điều kiện xong** — pass / fail được | "file 60k dòng xuất đủ 60k dòng" — không phải "chạy tốt hơn", "làm trong 1 giờ" |
| **Bằng chứng muốn thấy** | "số dòng trước / sau", "output test", "p95 trước / sau" |
| **Điều đã biết** | job id, log, bước tái hiện, link, BUG-xxx |
| **Ràng buộc thật** | "tái hiện trước rồi mới sửa", "không đổi schema", "chưa sửa code, chỉ phân tích" |

Bỏ hai thứ: **cách làm** (để Claude tìm, có khi ra cách tốt hơn) và **giả thuyết nguyên nhân của bạn** lúc đầu (nó kéo việc tìm kiếm về đúng chỗ bạn chỉ). Đưa giả thuyết sau khi Claude đã nhắc lại vấn đề, hoặc ghi rõ "giả thuyết".

Ví dụ:
```
/sdlc-builder:implement TASK-TUANHA-012
  (task bugfix) mục tiêu: người dùng nhận 2 thông báo sau khi retry · xong khi: retry 3 lần → đúng 1 thông báo,
  test tái hiện fail trên code cũ, pass sau khi sửa · đã biết: BUG-TUANHA-004, log job 4812 · ràng buộc: không đổi bảng notifications
```

Khi chia task (`implement breakdown`), Claude ghi đủ 5 phần vào từng task (`goal`, `done_check`, `evidence`, `known`, `constraints`) và loại task:

| Loại | Cách làm | Bằng chứng máy kiểm trước khi task `done` |
|---|---|---|
| `feature` | Luồng chung | lệnh / test chứng minh điều kiện xong, kết quả pass |
| `bugfix` | Test tái hiện **fail trên code cũ** → nguyên nhân gốc (file:dòng) → sửa ở gốc | repro, fail trước, pass sau, root cause |
| `perf` | Đo baseline ≥ 3 lần → mỗi lần một thay đổi → đo lại; giữ khi tốt hơn vượt nhiễu | baseline, sau, mục tiêu (số), số lần đo; sau phải tốt hơn và đạt mục tiêu |

Claude tự chọn khi không hỏi bạn (phương án, thứ tự task, áp dụng ý kiến advisor…) được ghi vào nhật ký quyết định: xem bằng `/sdlc-builder:status decisions`.

## B2. Bảng tra command

| Command | Làm gì | Tham số thường dùng |
|---|---|---|
| `/sdlc-builder:init` | Khởi tạo dự án | `waterfall` · `hybrid` · `v-model` · `agile` |
| `/sdlc-builder:plan` | Yêu cầu, kế hoạch, câu hỏi | `<file yêu cầu>` · `increments` (hybrid) |
| (hybrid) | Pha theo increment nhận thêm `INC-xx` hoặc `SCR-xxx` / `REQ-xxx` | ví dụ `design screen INC-03` · `design detail SCR-002` · `qa unit INC-01` · `review increment INC-01` |
| `/sdlc-builder:design` | Thiết kế; `detail` có bước kiểm mô hình TLA+ khi DD phức tạp; `model-sync` khi code đã đổi so với mô hình | `basic` · `screen` (hybrid) · `detail` · `model-sync` · `ui spec` · `ui import <SCR-xxx \| url>` (Figma, Penpot) · `ui mockup SCR-xxx` (vẽ wireframe vào Penpot) · `ui tokens` · `ui check SCR-xxx` |
| `/sdlc-builder:qa` | Thiết kế test (kỹ thuật example / property / snapshot / model / fuzz) | `system` · `unit` · `integration` · `acceptance` · `<mức> mutants` (bổ sung case cho mutant sống) |
| `/sdlc-builder:implement` | Code theo task; định nghĩa code convention, mô tả cây source (chỉ chạy khi gọi đúng tham số) | `breakdown` · `next` · `all` · `TASK-xxx` · `conventions [update]` · `source-tree [update] [<thư mục>]` |
| `/sdlc-builder:test` | Chạy test, điền kết quả; mutation / fuzz khi bật trong config | `unit` · `integration` · `system` · `acceptance` |
| `/sdlc-builder:review` | Review + gate | `plan` · `design` (hybrid: `design screen INC-xx` / `design detail INC-xx`) · `qa` · `code` · `test` · `increment` · `release` · `<file>` · `<ID>` |
| `/sdlc-builder:release` | Release note, triển khai, rollback; bản UAT trung gian (release note); chốt version → archive + chu kỳ mới (đổi loại dự án được) | `<phiên bản>` · `uat [phiên bản]` · `close <phiên bản>` |
| `/sdlc-builder:status` | Tiến độ, cảnh báo, bước tiếp | `ngắn` · `đầy đủ` · `flow` · `flow <pha>` · `flow <command>` (các bước bên trong command) |
| `/sdlc-builder:memory` | Quyết định, bài học | `search <từ khóa>` · `record` · `lessons` · `migrate` |
| `/sdlc-builder:security` | Kiểm tra bảo mật: quét, phân loại, tạo BUG | (trống = `deps` + `sast` + `secret`, thêm `agentic` khi dự án có agent) · `deps` · `sast` · `secret` · `agentic` · `dast <URL>` |
| `/sdlc-builder:trace` | Ma trận truy vết | `check` · `update` · `rebuild` · `<ID>` |
| `/sdlc-builder:adopt` | Đưa hệ thống đang chạy vào quy trình (một lần, sau `init`; làm theo module, chạy lại để làm tiếp) | `source-tree` · `map` · `inventory` · `reconcile` · `security` · `gap-plan` · `docs` · `tests` · `baseline` · `<module>` |
| `/sdlc-builder:analyze` | Phân tích codebase có sẵn | `overview [<module>]` · `source-tree [update] [<thư mục>]` · `impact <REQ/BUG/CR>` |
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

## B3e. Phiên mẫu — DD phức tạp có mô hình TLA+, rồi test

```
> /sdlc-builder:design detail DD-005
  Claude: Mô hình TLA+ đề xuất:
            ✅ DD-005 Duyệt đặt phòng — 2 người cùng gửi, duyệt / từ chối / huỷ đan xen
            ⏭ DD-004, DD-006 — CRUD / tra cứu
          Đồng ý?
> Đồng ý
  Claude: DD-005 → mục 8: INV-001 "một phòng không có hai lượt
          approved cùng khung giờ"; mô hình models/booking.tla (2 người, 1 phòng, 1 khung)
  Claude: model-check (statechart) — ❌ NoDoubleBooking vỡ, 4 bước:
          gửi đặt (A) → gửi đặt (B) → duyệt A → duyệt B
          → designer: kiểm trùng chỉ ở bước gửi; sửa DD-005 kiểm trùng lại trong transaction khi duyệt, ghi CE-1
  Claude: model-check lại — ✅ mọi luật đúng, 3 trạng thái phải đạt đều đạt
  ...review design → duyệt
> /sdlc-builder:qa integration
  Claude: IT-007 (model, Refer DD-005 INV-001 CE-1) chạy lại 4 bước trên API thật;
          UT-031 (property, stateful) — chuỗi thao tác ngẫu nhiên, sau mỗi bước kiểm INV-001
> /sdlc-builder:implement next
> /sdlc-builder:test integration
  Claude: 24 OK · 0 NG — mutation (đã bật): score 78 %, 6 mutant sống → /sdlc-builder:qa integration mutants
```

## B4. Câu hỏi thường gặp

| Tình huống | Làm gì |
|---|---|
| Review fail mãi một tiêu chí không áp dụng cho dự án | Nói rõ với Claude "miễn tiêu chí X vì ..." → ghi vào biên bản review kèm người duyệt |
| Cần sửa tài liệu đã duyệt | Nói với Claude nội dung cần đổi → Claude tạo CR, không sửa trực tiếp |
| Gate bị chặn vì câu hỏi `open` | Trả lời, hoặc chuyển `deferred` kèm người chịu trách nhiệm + hạn |
| Muốn bỏ qua một pha (sửa lỗi nhỏ) | Chỉ pha trong `skippable` của loại dự án (ví dụ design với maintenance); hoặc yêu cầu rõ → ghi `gate_override` |
| Không biết đang ở đâu | `/sdlc-builder:status` hoặc `status flow` |
| Muốn xem Claude đã tự quyết những gì khi bạn không trả lời | `/sdlc-builder:status decisions` |
| Gate báo `formal-drift` (code mô hình TLA+ bao phủ đã đổi) | `/sdlc-builder:design model-sync`: không đổi hành vi → xác nhận; đổi có chủ đích → CR + sửa mô hình; code trái mô hình → BUG. Ở pha release, lệch là chặn |
| Phát hiện review bị hạ thành câu hỏi "repro không fail" | Repro không chứng minh được lỗi: tự kiểm tra; nếu đúng là lỗi, đưa cách tái hiện cho Claude → review lại |
| Task bị trả lại vì thiếu bằng chứng (`task-evidence`) | Task `bugfix` cần test tái hiện fail trước / pass sau + nguyên nhân gốc; `perf` cần số đo baseline / sau / mục tiêu — Claude không được tự điền |
| Implement bị kẹt | Unit test fail 3 lần → Claude hỏi advisor → giao lại; vẫn kẹt → hỏi bạn (log ở `.sdlc/state/health-last.json`) |
| Claude báo "tài liệu đã duyệt, cần tạo CR" | Hook khóa baseline đang chặn — đúng quy trình: nói nội dung cần đổi để Claude tạo CR |
| Hybrid: muốn làm DD / code một màn hình khi màn hình khác chưa xong BD | Được — gate tính riêng từng increment. Nên chia mỗi increment một màn hình (`plan increments`) |
| Hybrid: BD màn hình mới cần đổi message / cột mà màn hình khác đã dùng | Không sửa thẳng → CR (thêm mục mới thì không cần CR) |
| Muốn tắt một hook | `.sdlc/config.yaml` → mục `hooks` |
| Claude code sai kiểu framework (quên migration, Odoo quên access rule...) | Kiểm tra `stack.packs` trong `.sdlc/profile.yaml` đã có pack đúng (python, django, fastapi, odoo, spring-boot, vue3-ts). Quy tắc riêng của dự án → `/sdlc-builder:implement conventions` (ưu tiên hơn pack) |
| Dự án cần lệnh / checklist khác pack của plugin, hoặc framework chưa có pack | Tạo `.sdlc/packs/<tên>.md` — ưu tiên hơn pack plugin; `extends: plugin:<tên>` để chỉ ghi đè vài mục, `## <mục> (+)` để nối thêm. Xem `skills/sdlc-core/packs/README.md` |
| Muốn Claude dùng skill coding đã cài (Vue, Django...) | Ghi `skills: <tên skill>` ở đầu pack dự án; implementer / reviewer / qa gọi skill trước khi làm (`config.packs.use_skills`) |
| Muốn dev / Claude đặt file đúng chỗ | `/sdlc-builder:implement source-tree` → `docs/dev/source-tree.md`; implementer đọc file này khi tạo file mới |
| Hook implement báo "chưa có unit test" cho controller / repository đã có integration test | Ghi `covers: <file \| thư mục/ \| glob>` ở đầu file IT. Muốn chuyển cả dự án sang ưu tiên IT → `test.strategy: trophy` |
| Muốn biết bộ test có bắt được lỗi không | Bật `test.mutation.enabled` (cần tool trong pack: mutmut / Stryker / PIT). Mutant sống → `/sdlc-builder:qa <mức> mutants` |
| Muốn fuzz parser / API public | Bật `test.fuzz.enabled`; qa đánh Kỹ thuật `fuzz` cho case đó |
| Không muốn bị hỏi DD nào cần TLA+ mỗi lần `design detail` | `formal.tla.confirm: false` — designer tự quyết (vẫn ghi lý do trong DD, reviewer vẫn kiểm) |
| Đã duyệt DD không mô hình, sau thấy cần | DD đã khóa → CR, rồi `design detail` lại cho module đó |
| Bước model-check báo "không tìm thấy runner TLA+" | Cài pstack + `mise` (statechart), hoặc tải `tla2tools.jar` và đặt `formal.tla.tla2tools`. Không muốn mô hình hoá → `formal.tla.enabled: false` |
| TLC báo vỡ luật nhưng bạn thấy luật không còn đúng với nghiệp vụ | Không nới luật trong mô hình — xác nhận với khách hàng (câu hỏi Q), đổi yêu cầu / DD qua CR rồi mới đổi INV |
| `unreachable` trong kết quả model-check | Mô hình không bao giờ tới trạng thái đó → luật pass vô nghĩa; sửa mô hình (thường do điều kiện action quá chặt) |
| Sơ đồ trạng thái khó đọc (nhãn là giá trị TLA+) | Thêm `models/<module>.view.ts` (`state`, `step`, `title`) — xem `examples/tla/booking/booking.view.ts` |
| Muốn biết pha hiện tại đã đủ điều kiện gate chưa (không tốn token) | `python3 <plugin>/scripts/gate_check.py [pha] [--increment INC-xx]` — ❌ máy phát hiện, ⚠️ cảnh báo, 👤 tiêu chí reviewer đánh giá. `/sdlc-builder:review` tự chạy nó trước reviewer |
| Hook implement báo vi phạm rule (`rules`) mà code đúng có chủ đích | Thêm `sdlc-allow: <ID> <lý do>` tại dòng đó; rule sai với dự án → ghi đè mục Rule tĩnh trong pack dự án (không có `(+)` = thay hẳn) |
| Công cụ rule chưa cài (ruff, eslint, vulture, knip) | `rules.py` báo "bỏ qua — công cụ chưa cài", không chặn; cài vào dev dependency để rule có hiệu lực |
| Gate báo `security` ❌ | Xem `test-design/test-reports/security/<loại>.md`: sửa hoặc bỏ qua có lý do (`/sdlc-builder:security` mục 3) rồi quét lại. `code đã đổi sau lần quét` → chỉ cần quét lại |
| Gate báo `test-report` ❌ / ⚠️ | Chưa có báo cáo hoặc code đã đổi → `python3 <plugin>/scripts/junit_report.py run`. `chưa khai stack.commands.test_report` → thêm lệnh theo `skills/sdlc-core/stacks.md`. "không có trong báo cáo" → sửa cột Refer (`file::tên`) hoặc đặt ID vào tên test |
| "Chưa gọi implementer: pha cần trước chưa duyệt" | Duyệt pha được nêu (`/sdlc-builder:review <pha>`). Muốn vượt → yêu cầu ghi `gate_override` kèm lý do, bấm đồng ý ở hộp thoại. Tắt: `hooks.phase_guard: false` |
| Hộp thoại "implementer sửa … (test có sẵn)" | Chỉ đồng ý khi yêu cầu / đặc tả test đổi thật. Test fail do code → từ chối, để agent sửa code |
| Mở phiên báo "Tài liệu đã duyệt bị đổi qua Bash" / "Hook lỗi" | Xem `git diff` tài liệu được nêu: khôi phục hoặc tạo CR. Hook lỗi = kiểm tra bị bỏ qua, chi tiết ở `.sdlc/state/runs.log` |
| Gate báo "tiêu chí chấp nhận chưa có test nào ghi ID này" | Thêm test case ghi `REQ-xxx.n` ở cột liên kết / Refer (`/sdlc-builder:qa`). Xem tiêu chí nào có test: `trace_check.py chain REQ-xxx` |
| Gate báo `fields` / `code-spec` / `task-files` | `python3 <plugin>/scripts/spec_check.py fields` (hoặc `code`, `files`) để xem đủ. Sửa bên sai; khác có chủ đích → ghi `[khác: lý do]` ngay trên dòng bảng (tài liệu đã duyệt → qua CR) |
| Không đóng được CR / gate báo `change-request` | `python3 <plugin>/scripts/cr_check.py check CR-xxx` liệt kê phần còn lại: sửa, hoặc xác nhận không cần sửa kèm lý do. "chưa có mốc" → CR mở từ trước: `cr_check.py open CR-xxx <mục> --base <commit trước khi sửa>` |
| Dự án dùng hệ agentic khác Microsoft Agent Framework | Tạo `.sdlc/packs/<tên>.md` có mục `## Checklist agentic`, ghi vào `stack.packs`; cần quy trình riêng → skill của dự án hoặc `/sdlc-builder:create-flow security`. Mẫu: `skills/security/agentic.md` mục 6 |
| Muốn tắt rule tĩnh trong hook | `health_check.code` bỏ `rules` |
| Ma trận truy vết lệch / sau khi merge nhánh | `python3 <plugin>/scripts/trace_check.py rebuild` xem diff → `--write`; `check` xem khoảng trống; `chain <ID>` xem ảnh hưởng |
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
| Mô hình TLA+ của DD, kết quả kiểm | `docs/03-detail-design/models/` (`*.tla`, `*.cfg`, `*.result.json`, `*.report.md`, `*.chart.mmd`) |
| Báo cáo quét bảo mật | `test-design/test-reports/security/` |
| Báo cáo mutation | `test-design/test-reports/mutation-<mức>-<ngày>.md` |
| Code convention, mô tả cây source | `docs/dev/code-conventions.md`, `docs/dev/source-tree.md` |
| Trạng thái, cấu hình, review, memory | `.sdlc/` |
