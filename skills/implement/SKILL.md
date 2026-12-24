---
name: implement
description: Pha hiện thực — chia task từ thiết kế chi tiết, giao từng task cho agent implementer (song song nếu bật breezing), chạy build/lint/test, cập nhật trạng thái và truy vết. Kèm 2 việc chạy theo yêu cầu - định nghĩa code convention (conventions) và mô tả cây source (source-tree). Dùng khi người dùng gọi /sdlc-builder:implement.
disable-model-invocation: true
argument-hint: "[TASK-xxx ... | next | all | breakdown | conventions [update] | source-tree [update] [<thư mục>]]"
---

# /sdlc-builder:implement

**Thứ tự bước: `${CLAUDE_PLUGIN_ROOT}/flows/implement.yaml`** — đọc flow và thực hiện lần lượt từng bước (quy tắc: `${CLAUDE_PLUGIN_ROOT}/flows/README.md`). Các mục dưới đây là chi tiết của từng bước (`self#...` trong flow).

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

### 0b. `source-tree [update] [<thư mục>]` — mô tả cây source

Đầu ra: `<paths.docs>/dev/source-tree.md` theo template `dev/source-tree.md`.
1. **Khung bằng script** (không tốn token đọc file): `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/source_tree.py <paths.source hoặc thư mục trong tham số> --depth 3` → mỗi thư mục: số file, loại file, file mẫu, số file test, manifest (📦).
2. **Mô tả**: mỗi thư mục chỉ mở 1–3 file đại diện (manifest, file trùng tên thư mục, `index` / `__init__` / entry) — đọc phần đầu / chữ ký, không đọc hết. Vai trò thư mục chuẩn lấy từ mục "Cấu trúc" của pack → chỉ cần xác nhận, không phải đọc. Cột "Thêm code mới loại gì vào đây" để implementer biết đặt file mới.
3. Repo lớn (khung > ~40 thư mục) → mỗi thư mục cấp 1 một agent `codebase-analyst` (chỉ đọc, song song tối đa `orchestration.max_agents`), prompt gồm đúng các dòng khung của thư mục đó + quy tắc mở tối đa 3 file / thư mục; phiên chính gộp kết quả.
4. Ghi commit hiện tại (`git rev-parse --short HEAD`) vào bảng đầu. `update` → chỉ làm lại thư mục có file đổi từ commit đó (`git diff --name-only <sha>..HEAD`), thư mục mới / bị xoá.

## 1. Chia task (`breakdown`, hoặc lần đầu khi state chưa có task)

Từ DD (agile: design + story; `mvp`: thẳng từ REQ + tiêu chí chấp nhận, không có DD) → danh sách TASK (ID `ids.task`):
- Mỗi task: một đơn vị review được (một API, một màn hình, một module), ước lượng sửa không quá `safety.max_files_per_task` file.
- `links`: DD, SCR, test case (UT/IT) liên quan.
- Thứ tự theo phụ thuộc (DB/model → service → API → UI). Ghi rõ task nào **độc lập** (không chung file) để chạy song song.
- `maintenance`: mỗi BUG một task, task đầu tiên là "tái hiện bằng test".

Hiển thị danh sách cho người dùng xác nhận → ghi vào `state.tasks`.

## 2. Chọn task

`$ARGUMENTS`: ID cụ thể | `next` (mặc định: task `todo` đầu tiên không bị chặn) | `all` (lần lượt hết).

## 3. Giao việc

Mỗi task một agent `implementer` (model `orchestration.models.implementer`). Prompt gồm:
- Task, DD/BD liên quan, test case liên kết, profile/config.
- **Stack pack** của phần code task sửa ([packs](../sdlc-core/packs/README.md)): `scripts/pack.py <pack> --sections "Cấu trúc,Checklist implement,Test,Pitfall"` (đã áp pack dự án `.sdlc/packs/` + pack cha). Chỉ pack khớp thư mục của task, không nạp hết. Có `skills:` và `config.packs.use_skills` → ghi tên skill, yêu cầu agent gọi `Skill` trước khi code.
- `docs/dev/code-conventions.md` (nếu có — ưu tiên hơn pack) và các dòng liên quan của `docs/dev/source-tree.md` (nơi đặt file mới).
- Task UI: đặc tả SCR-xxx + link node Figma + design token (từ [`design ui`](../design/ui.md)) + `ui.kit`, `ui.template`, trang mẫu gần nhất, `ui.reference` + quy tắc theo stack từ ui-ux-pro-max nếu có ([ui.md](../design/ui.md#ui-ux-pro-max-tùy-chọn)).
- `patterns.md` liên quan (convention, pitfall) và `decisions.md` liên quan.
- Quy tắc: không sửa tài liệu baseline, không commit.

**Breezing** (`breezing.enabled: true`): chạy song song tối đa `breezing.default_parallel` task **độc lập**, lưu tiến độ vào `breezing.state_file`. Task trả về sửa chung file với task khác đang chạy → dừng task sau, chạy lại tuần tự.

## 4. Xử lý kết quả

| Agent trả về | Xử lý |
|---|---|
| `done` | Đọc `.sdlc/state/health-last.json`: phải `pass` (build + lint + **unit test** do hook chạy). Rồi sang **vòng review task** bên dưới |
| `blocked` / health check `advise` / `exhausted` | `advisor` theo [`sdlc-core`](../sdlc-core/SKILL.md) (kèm log trong health-last.json) → giao lại, tối đa `breezing.max_retakes` lần → vẫn kẹt: hỏi người dùng |
| `needs-design-change` | Dừng task, đề xuất CR cho DD (sdlc-core bước 4), quay lại `/sdlc-builder:design detail` |

**Vòng review task** (`implement.review_each_task: true`) — mỗi task, sau khi unit test pass:
1. Agent `reviewer` review diff của task (góc nhìn `review.perspectives.code`, kèm DD, test case UT, check spec, **Checklist review + Pitfall của pack** (`pack.py --sections "Checklist review,Pitfall"`, kèm `skills:`), `docs/dev/code-conventions.md`).
2. Task UI → thêm [`design ui check SCR-xxx`](../design/ui.md).
3. Có lỗi thuộc `review.block_on` → giao lại `implementer` kèm bảng phát hiện → sửa → hook chạy lại unit test (tự sửa nếu hỏng) → review lại; tối đa `review.max_rounds` vòng → vẫn fail: hỏi người dùng.
4. Pass → task `done`, ghi kết quả review vào state.

```
TASK → implementer → [hook] build/lint/unit test ⟲ ≤3 → reviewer ⟲ ≤3 (sửa → test lại) → done
```

**Kết quả UT** — sau khi health check pass: ghi kết quả từng case UT liên kết với task vào **thư mục cá nhân** `<paths.test_design>/test-results/<tester>/UT-<tính năng>.md` (template `test/test-result.md`, quy tắc [`test-results`](../sdlc-core/test-results.md)). **Không** điền vào test spec chung `test-cases/UT-*.md`. Case nhóm A lấy từ kết quả chạy script; nhóm B (UI script, chạy ở `/sdlc-builder:test`) và C / D (thủ công) để `未実施/Not-run`.

## 5. Git

- `git.auto_commit: true` (và nếu `git.commit_on_review_pass` thì chỉ sau review pass) → commit theo `git.commit_style`, message có TASK-xxx. Không bao giờ push lên `safety.protected_branches` (hook `branch_guard` hỏi / chặn).
- Ngược lại → đề xuất message commit, người dùng tự commit.

## 6. Kết thúc

Hết task của pha / increment → **review code toàn pha** (`/sdlc-builder:review code`, bước `review-phase` của flow) — gate của pha implement cần kết quả này, review từng task không thay được.


- State: task `status`, `files`, `updated`; hết task → pha `in-review`.
- [`traceability`](../sdlc-core/traceability.md) add TASK.
- Sửa lỗi khó, phát hiện cách làm tốt → đề xuất `memory` lessons.
- Bước tiếp: `/sdlc-builder:review code` rồi `/sdlc-builder:test`.
