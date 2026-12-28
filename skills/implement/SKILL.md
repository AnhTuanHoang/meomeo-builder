---
name: implement
description: Pha hiện thực — chia task từ thiết kế chi tiết, giao từng task cho agent implementer (song song nếu bật breezing), chạy build/lint/test, cập nhật trạng thái và truy vết. Kèm 2 việc chạy theo yêu cầu - định nghĩa code convention (conventions) và mô tả cây source (source-tree). Dùng khi người dùng gọi /sdlc-builder:implement.
disable-model-invocation: true
argument-hint: "[TASK-xxx ... | next | all | breakdown | conventions [update] | source-tree [update] [<thư mục>]]"
---

# /sdlc-builder:implement

**Thứ tự bước: `.sdlc/flows/implement.yaml` của dự án nếu có (ghép với flow plugin khi có `extends`), không thì `${CLAUDE_PLUGIN_ROOT}/flows/implement.yaml`** — đọc flow và thực hiện lần lượt từng bước (quy tắc: `${CLAUDE_PLUGIN_ROOT}/flows/README.md`). Các mục dưới đây là chi tiết của từng bước (`self#...` trong flow).

Áp dụng thủ tục mở đầu / kết thúc của [`sdlc-core`](../sdlc-core/SKILL.md). Pha: `implement`.

## 0. Việc theo yêu cầu: `conventions`, `source-tree`

Chỉ chạy khi người dùng gọi đúng tham số — **không tự chạy** trong luồng implement. Không phải pha: không kiểm tra gate, không đổi trạng thái pha / task; thủ tục mở đầu chỉ bước 1, 3 (đọc cấu hình, tra memory). Hai file là **tài liệu sống** trong `<paths.docs>/dev/` — không khóa baseline, sửa không cần CR. Ghi ở phiên chính, hiện bản nháp / diff cho người dùng xác nhận trước khi ghi. Kết thúc: một dòng `runs.log`.

### 0a. `conventions [update]` — định nghĩa code convention

Đầu ra: `<paths.docs>/dev/code-conventions.md` theo template `dev/code-conventions.md`.
1. **Thu thập, không đọc cả repo**:
   - Cấu hình tool có sẵn: `.editorconfig`, `pyproject.toml` (`[tool.ruff]`, `[tool.mypy]`), `.eslintrc*` / `eslint.config.*`, `.prettierrc*`, `tsconfig.json`, `checkstyle.xml`, `.pylintrc`, `setup.cfg`... → mục 1 (công cụ) và quy tắc đã được tool đảm bảo (không chép lại chi tiết).
   - Code hiện có: lấy mẫu 2–3 file mỗi loại (controller / service / model / component / test) theo `docs/dev/source-tree.md` (chưa có → chạy `scripts/source_tree.py` lấy khung) → suy ra cách đặt tên, phân lớp, xử lý lỗi **đang dùng thật**.
   - Mục "Convention mặc định" của pack (`profile.stack.packs` — [packs](../sdlc-core/packs/README.md)), `patterns.md` loại `convention`, Quy ước chung của thiết kế cơ bản.
2. **Hợp nhất**: code hiện có và quy ước đã chốt **thắng** pack. Mâu thuẫn (code làm hai kiểu, hoặc khác pack) → liệt kê, hỏi người dùng chọn; repo chưa có code → lấy pack làm đề xuất.
3. `update` (hoặc file đã có) → chỉ bổ sung / sửa mục thay đổi, hiện diff, thêm dòng **Lịch sử**. Quy tắc mới áp dụng cho code mới; code cũ không tự sửa theo (đề xuất task riêng nếu cần).
4. Đề xuất cấu hình tool tương ứng (vd thêm rule ruff / eslint) — chỉ ghi file cấu hình khi người dùng đồng ý.
5. **Import boundary** — phân lớp (kiến trúc trong thiết kế cơ bản + vai trò thư mục trong `docs/dev/source-tree.md`) thành cấu hình máy kiểm, theo mục **Rule tĩnh** của pack: Python `.importlinter` (contract `layers`, vd `app.api` → `app.service` → `app.repository`), TS / Vue `.dependency-cruiser.cjs` (rule `forbidden`, vd `src/components` không import `src/api` trực tiếp nếu kiến trúc quy định qua store), Java ArchUnit `ArchitectureTest` (`layeredArchitecture()`). Chạy thử một lần trên code hiện có: vi phạm sẵn có → liệt kê, người dùng chọn sửa (task riêng) hay ghi ngoại lệ trong cấu hình; không nới luật cho pass. Hiện bản nháp → người dùng đồng ý mới ghi. Sau đó `scripts/rules.py` (hook health check) tự chạy khi file cấu hình tồn tại.
6. Quy tắc trong convention mà tool kiểm được → ghi ở mục 1 (công cụ) kèm tên rule, không viết lại thành văn cho agent đọc.

### 0b. `source-tree [update] [<thư mục>]` — mô tả cây source

Đầu ra: `<paths.docs>/dev/source-tree.md` theo template `dev/source-tree.md`.
1. **Khung bằng script** (không tốn token đọc file): `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/source_tree.py <paths.source hoặc thư mục trong tham số> --depth 3` → mỗi thư mục: số file, loại file, file mẫu, số file test, manifest (📦).
2. **Mô tả**: mỗi thư mục chỉ mở 1–3 file đại diện (manifest, file trùng tên thư mục, `index` / `__init__` / entry) — đọc phần đầu / chữ ký, không đọc hết. Vai trò thư mục chuẩn lấy từ mục "Cấu trúc" của pack → chỉ cần xác nhận, không phải đọc. Cột "Thêm code mới loại gì vào đây" để implementer biết đặt file mới.
3. Repo lớn (khung > ~40 thư mục) → mỗi thư mục cấp 1 một agent `codebase-analyst` (chỉ đọc, song song tối đa `orchestration.max_agents`), prompt gồm đúng các dòng khung của thư mục đó + quy tắc mở tối đa 3 file / thư mục; phiên chính gộp kết quả.
4. Ghi commit hiện tại (`git rev-parse --short HEAD`) vào bảng đầu. `update` → chỉ làm lại thư mục có file đổi từ commit đó (`git diff --name-only <sha>..HEAD`), thư mục mới / bị xoá.

## 1. Chia task (`breakdown`, hoặc lần đầu khi state chưa có task)

**Đối chiếu trước khi chia** (có DD / design): giao `reviewer` so DD trong phạm vi với BD, `api-spec`, `db-design`, `message-list`, `permission-matrix` và code hiện có mà DD chạm tới. Chạy trước `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/spec_check.py fields` (một trường ghi khác nhau ở các bảng) và `spec_check.py code` (API / bảng khác code hiện có) — kết quả đưa vào prompt, reviewer không so lại phần đó. Trả bảng: mục · DD ghi · nơi kia ghi (file:dòng) · bên nào đúng (nếu biết). Có mâu thuẫn → gom vào **một** CR (sdlc-core bước 4), xử lý xong mới chia TASK phần đó; không để tới lúc code mới sửa lẻ.

Từ DD (agile: design + story; `mvp`: thẳng từ REQ + tiêu chí chấp nhận, không có DD) → danh sách TASK (ID `ids.task`):
- Mỗi task: một đơn vị review được (một API, một màn hình, một module), ước lượng sửa không quá `safety.max_files_per_task` file.
- `links`: DD, SCR, test case (UT/IT) liên quan.
- **5 phần của một yêu cầu tốt** (ghi vào task, [state.md](../sdlc-core/state.md)): `goal` (một câu), `done_check` (**pass / fail được** — lệnh, test, giá trị; "chạy tốt", "tối ưu" không phải check), `evidence` (bằng chứng phải nộp: output test, số đo, response, screenshot), `known` (log, bước tái hiện, BUG, link — tuỳ chọn), `constraints` (ràng buộc thật: không đổi schema, không thêm dependency — tuỳ chọn). Không ghi *cách làm* (để implementer tìm) và không ghi giả thuyết nguyên nhân vào `goal` (ghi ở `known`, đánh dấu "giả thuyết").
- `type`: `feature` (mặc định) · `bugfix` (sửa BUG — mỗi BUG một task) · `perf` (cải thiện số đo có mục tiêu bằng số, ghi `done_check` dạng `p95 < 300 ms trên <fixture>`). Cách làm theo loại: mục 3b.
- Thứ tự theo phụ thuộc (DB/model → service → API → UI). Ghi rõ task nào **độc lập** (không chung file) để chạy song song.
- `maintenance`: mỗi BUG một task `type: bugfix` (tái hiện bằng test là bước đầu của chính task đó — mục 3b).

Hiển thị danh sách cho người dùng xác nhận → ghi vào `state.tasks`.

## 2. Chọn task

`$ARGUMENTS`: ID cụ thể | `next` (mặc định: task `todo` đầu tiên không bị chặn) | `all` (lần lượt hết).

## 3. Giao việc

Mỗi task một agent `implementer` (model `orchestration.models.implementer`). Prompt gồm:
- Task, DD/BD liên quan, test case liên kết, profile/config.
- **Stack pack** của phần code task sửa ([packs](../sdlc-core/packs/README.md)): `scripts/pack.py <pack> --sections "Cấu trúc,Checklist implement,Test,Pitfall"` (đã áp pack dự án `.sdlc/packs/` + pack cha). Chỉ pack khớp thư mục của task, không nạp hết. Có `skills:` và `config.packs.use_skills` → ghi tên skill, yêu cầu agent gọi `Skill` trước khi code.
- `docs/dev/code-conventions.md` (nếu có — ưu tiên hơn pack) và các dòng liên quan của `docs/dev/source-tree.md` (nơi đặt file mới).
- Task UI: đặc tả SCR-xxx + link node Figma / board Penpot + design token (từ [`design ui`](../design/ui.md)) + `ui.kit`, `ui.template`, trang mẫu gần nhất, `ui.reference` + quy tắc theo stack từ ui-ux-pro-max nếu có ([ui.md](../design/ui.md#ui-ux-pro-max-tùy-chọn)).
- `patterns.md` liên quan (convention, pitfall) và `decisions.md` liên quan.
- Quy tắc: không sửa tài liệu baseline, không commit.

**Breezing** (`breezing.enabled: true`): chạy song song tối đa `breezing.default_parallel` task **độc lập** (hook `agent_guard` chặn implementer thứ N+1; `breezing.enabled: false` → chỉ 1), lưu tiến độ vào `.sdlc/state/breezing.json`. Task trả về sửa chung file với task khác đang chạy → dừng task sau, chạy lại tuần tự.

## 3b. Theo loại task

Prompt cho implementer kèm `type`, 5 phần của task và đúng mục dưới đây. Bằng chứng trả về trong `proof` (command ghi vào state); `gate_check.py implement` (dòng `task-evidence`) kiểm máy — thiếu là task chưa `done`.

**`feature`** — luồng chung (mục 3). `proof`: `check` (lệnh / test chứng minh `done_check`), `result: pass`.

**`bugfix`** — tái hiện → nguyên nhân gốc → sửa → chứng minh:
1. Viết test / lệnh tái hiện theo `known` và BUG, **chạy trên code hiện tại, phải fail** đúng hiện tượng. Không tái hiện được → `blocked` kèm điều đã thử, không sửa mò.
2. Lần ngược từ hiện tượng tới chỗ đầu tiên hệ thống sai; ghi `root_cause` (file:dòng + vì sao) vào kết quả và mục nguyên nhân của `BUG-xxx.md`. Hai lần sửa cùng một giả định đều fail → viết giả định ra và kiểm tra trực tiếp nó trước khi sửa tiếp.
3. Sửa ở chỗ gốc (guard chỉ là cách sửa khi trạng thái nó chặn là hợp lệ). Test tái hiện pass, test liên quan pass.
`proof`: `repro` (test / lệnh), `before: fail`, `after: pass`, `root_cause`.

**`perf`** — đo → giả thuyết → một thay đổi → đo lại:
1. **Baseline**: lệnh đo cố định (`command`), cùng máy / dữ liệu / cấu hình, chạy ≥ 3 lần lấy trung vị (`runs`); ghi `metric`, `unit`, `direction` (`lower` / `higher` là tốt).
2. Trước khi tin số: cái gì đang giới hạn nó (CPU, I/O, DB, mạng, lock)? Có warm-up / cache làm lệch không? Chênh giữa các lần chạy bao nhiêu? Lệnh có đo đúng phần việc cần cải thiện không (không phải đo setup / fixture)?
3. Giả thuyết từ profile / trace / query log, không đoán. Mỗi lần **một** thay đổi → đo lại như baseline; chỉ giữ khi tốt hơn vượt mức nhiễu, không thì hoàn tác. Hành vi không đổi: test hiện có vẫn pass.
4. Dừng khi đạt `target`, hoặc hết cải thiện (báo `blocked` kèm bảng các lần thử: giả thuyết, thay đổi, số đo).
`proof`: `metric`, `unit`, `direction`, `baseline`, `after`, `target` (số), `runs`, `command` — máy kiểm after tốt hơn baseline và đạt target.

## 4. Xử lý kết quả

| Agent trả về | Xử lý |
|---|---|
| `done` | Đọc `.sdlc/state/health-last.json`: phải `pass` (build + lint + **unit test** do hook chạy). Ghi `proof` vào task; task có `type` → `gate_check.py implement --json`, dòng `task-evidence` còn nhắc task này → giao lại implementer kèm phần thiếu (không tự điền bằng chứng). Rồi sang **vòng review task** bên dưới |
| `blocked` / health check `advise` / `exhausted` | `advisor` theo [`sdlc-core`](../sdlc-core/SKILL.md) (kèm log trong health-last.json) → giao lại, tối đa `breezing.max_retakes` lần → vẫn kẹt: hỏi người dùng |
| `needs-design-change` | Dừng task, đề xuất CR cho DD (sdlc-core bước 4), quay lại `/sdlc-builder:design detail` |

**Vòng review task** (`implement.review_each_task: true`) — mỗi task, sau khi unit test pass:
1. Agent `reviewer` review diff của task (**yêu cầu gốc**: chép nguyên kết quả `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/trace_check.py brief <TASK>` — REQ, từng tiêu chí, thiết kế, test case — để so nghĩa, không tóm tắt lại; góc nhìn `review.perspectives.code`, kèm DD, test case UT, check spec, **Checklist review + Pitfall của pack** (`pack.py --sections "Checklist review,Pitfall"`, kèm `skills:` — rule máy của pack đã pass trong health check, không review lại), `docs/dev/code-conventions.md`).
2. Task UI → thêm [`design ui check SCR-xxx`](../design/ui.md).
3. Có lỗi thuộc `review.block_on` → giao lại `implementer` kèm bảng phát hiện → sửa → hook chạy lại unit test (tự sửa nếu hỏng) → review lại; tối đa `review.max_rounds` vòng → vẫn fail: hỏi người dùng.
4. Pass → task `done`, ghi kết quả review vào state.

```
TASK → implementer → [hook] build/lint/unit test ⟲ ≤3 → reviewer ⟲ ≤3 (sửa → test lại) → done
```

**Kết quả UT** — sau khi health check pass: ghi kết quả từng case UT liên kết với task vào **thư mục cá nhân** `<paths.test_design>/test-results/<tester>/UT-<tính năng>.md` (template `test/test-result.md`, quy tắc [`test-results`](../sdlc-core/test-results.md)). **Không** điền vào test spec chung `test-cases/UT-*.md`. Case nhóm A lấy từ kết quả chạy script; nhóm B (UI script, chạy ở `/sdlc-builder:test`) và C / D (thủ công) để `未実施/Not-run`.

## 5. Git

- Nhánh theo `git.branch_pattern` (`{owner}/{type}/{name}`): `{owner}` = mã owner (như `Q-<MÃ>`, viết thường), `{type}` theo loại task — `feature` → `feat`, `bugfix` → `fixbug`, `perf` → `perf` (phải có trong `git.branch_types`), `{name}` = `TASK-xxx-<tên ngắn>`. Đang ở nhánh khác dạng → `git switch -c <nhánh>` trước khi commit (hook `git_guard` chặn commit / tạo nhánh sai dạng).
- `git.auto_commit: true` (và nếu `git.commit_on_review_pass` thì chỉ sau review pass) → commit theo `git.commit_style`, message có TASK-xxx. Không bao giờ push lên `safety.protected_branches` (hook `branch_guard` hỏi / chặn).
- Ngược lại → đề xuất message commit, người dùng tự commit.

## 6. Kết thúc

Hết task của pha / increment → **review code toàn pha** (`/sdlc-builder:review code`, bước `review-phase` của flow) — gate của pha implement cần kết quả này, review từng task không thay được.


- `files` phải đủ mọi file code task đã sửa (so với `git status`): `spec_check.py files` báo code không thuộc task nào; file sửa ngoài phạm vi → hoàn tác, hoặc tạo TASK cho nó.
- State: task `status`, `files`, `proof`, `updated`; hết task → pha `in-review`.
- Task `done` liên kết DD có mô hình TLA+ (`models/<tên file DD>.tla`) → `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/formal_sync.py record-task TASK-xxx`: file code của task thành phạm vi mô hình bao phủ, chụp hash để sau phát hiện code đổi mà mô hình không đổi ([design model-sync](../design/SKILL.md)).
- [`traceability`](../sdlc-core/traceability.md) add TASK.
- Sửa lỗi khó, phát hiện cách làm tốt → đề xuất `memory` lessons.
- Bước tiếp: `/sdlc-builder:review code` rồi `/sdlc-builder:test`.
