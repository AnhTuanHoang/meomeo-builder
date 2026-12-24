---
name: init
description: Khởi tạo SDLC cho dự án — chọn methodology, loại dự án, stack (dự kiến hoặc phát hiện), tạo khung thư mục (docs/, test-design/, source-code/...) và ghi .sdlc/profile.yaml. Dùng khi người dùng gọi /sdlc-builder:init hoặc muốn thiết lập/cập nhật quy trình SDLC cho repo.
disable-model-invocation: true
---

# /sdlc-builder:init — Khởi tạo SDLC

**Thứ tự bước: `.sdlc/flows/init.yaml` của dự án nếu có (ghép với flow plugin khi có `extends`), không thì `${CLAUDE_PLUGIN_ROOT}/flows/init.yaml`** — đọc flow và thực hiện lần lượt từng bước (quy tắc: `${CLAUDE_PLUGIN_ROOT}/flows/README.md`). Các mục dưới đây là chi tiết của từng bước (`self#...` trong flow).

Kết quả:
1. Khung thư mục dự án theo methodology + loại dự án ([layouts.md](layouts.md)).
2. File `.sdlc/profile.yaml` (mẫu: [profile.template.yaml](profile.template.yaml)). Mọi skill khác của plugin `sdlc-builder` đọc file này.
3. Mục SDLC trong `CLAUDE.md` (mẫu: [CLAUDE.template.md](CLAUDE.template.md)).
4. `.sdlc/config.yaml`: hành vi plugin — safety, git, gates, review, implement, breezing, test, advisor, cleanup, monitor, orchestration (mẫu: [config.template.yaml](config.template.yaml)).
5. `.claude/settings.json`: bật plugin cho cả team, permissions, hooks (mẫu: [settings.template.json](settings.template.json)).

Không copy agent/skill của plugin vào `.claude/` của dự án — chúng nằm trong plugin để nâng cấp được.

## Bước 0 — Chọn ngôn ngữ (luôn hỏi đầu tiên)

Câu hỏi **đầu tiên** của init, hỏi riêng (AskUserQuestion, 1 câu), viết **song ngữ** vì chưa biết người dùng đọc ngôn ngữ nào:
- question: `Language for questions & explanations / Ngôn ngữ hỏi đáp & mô tả / 対話言語?`
- options: `Tiếng Việt (vi)` | `English (en)` | `日本語 (ja)`; "Other" để nhập ngôn ngữ khác.

Bỏ qua nếu `$ARGUMENTS` có `lang=<mã>` hoặc `.sdlc/config.yaml` đã có `i18n.language` (khi giữ profile cũ). Từ đây **mọi câu hỏi, mô tả lựa chọn, báo cáo** của init viết bằng ngôn ngữ đã chọn (dịch nội dung các bước bên dưới khi hỏi); ghi vào `config.i18n.language` ở Bước 5. Ngôn ngữ này cũng là **mặc định** của `docs_lang` ở Bước 2.

## Bước 1 — Kiểm tra trạng thái hiện tại

- `.sdlc/profile.yaml` đã tồn tại → đọc, tóm tắt, hỏi **giữ** / **cập nhật từng mục** / **tạo lại**. Không ghi đè khi chưa được đồng ý.
- Ghi nhận repo đã có code chưa (có file manifest ở Bước 3, hoặc thư mục `src/`, `app/`...). Điều này quyết định có tạo `source-code/` hay không.

## Bước 2 — Hỏi methodology và loại dự án

Hỏi trong **một** lần (AskUserQuestion, 3 câu hỏi). Bỏ qua câu đã có trong `$ARGUMENTS`.

- **Methodology**: `waterfall` | `hybrid` (waterfall lai: yêu cầu + thiết kế cơ bản làm trước, rồi lặp theo increment, cuối cùng system test + UAT) | `v-model` | `agile`. Đã có `.sdlc/methodologies/*.yaml` → liệt kê thêm các methodology đó. "Other" (methodology riêng) → hỏi tên + methodology gốc (`base`) + pha muốn bỏ / thêm / đổi tiêu chí, ghi `.sdlc/methodologies/<tên>.yaml` theo [gates.md](../sdlc-core/gates.md#methodology-của-dự-án), chạy `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/test_flows.py --project .` tới khi không lỗi. Layout Bước 4 lấy theo `base`.
- **Ngôn ngữ tài liệu** (`docs_lang`): `vi` | `en` | `ja` — liệt kê ngôn ngữ đã chọn ở Bước 0 đầu tiên (Recommended); có "Other" để nhập ngôn ngữ khác
- **Loại dự án**: `greenfield` (phát triển mới) | `feature` (thêm/cập nhật tính năng) | `maintenance` (bảo trì, sửa lỗi) | `migration` (chuyển đổi hệ thống/stack) | `mvp` (chỉ yêu cầu → code, bỏ design và qa). Đổi loại khi sang chu kỳ sau: `/sdlc-builder:release close`

## Bước 3 — Stack

### 3a. Repo đã có code → phát hiện

Dùng [`stack-detect`](../sdlc-core/stack-detect.md) → khối `stack:` (ngôn ngữ, framework, DB, stack pack, lệnh build/test/lint/format).

Với `migration`: hỏi thêm **stack đích** (stack hiện tại là stack nguồn).

Có UI → hỏi công cụ thiết kế như 3b. `config.test.ui_tool` lấy theo tool E2E đã có trong repo (`playwright.config.*`, `cypress.config.*`, dependency selenium); chưa có → hỏi như 3b (mặc định Playwright). Không có UI → `none`.

### 3b. Repo chưa có code (thường là greenfield) → hỏi stack dự kiến

Hỏi trong **một** lần (AskUserQuestion), mỗi câu có lựa chọn "Other" để nhập tự do:

- **Loại ứng dụng**: web app | API/backend | web + API (fullstack) | mobile | batch/CLI
- **Backend**: Java Spring Boot | .NET | Node (NestJS/Express) | Python (FastAPI/Django)
- **Frontend** (bỏ qua nếu không có UI): React | Vue | Angular | Next.js
- **Database**: PostgreSQL | MySQL | SQL Server | Oracle

Có UI → hỏi thêm (cùng một lần AskUserQuestion):
- **Công cụ thiết kế**: Figma | Penpot (cả hai: xin link file) | không dùng → `ui.tool` (`figma` | `penpot` | `none`), `ui.file_url`. Chọn Figma / Penpot → sau khi ghi profile, in mục **Kết nối** của pack (`scripts/pack.py ui-<tool> --sections "Kết nối"`); Penpot: hỏi `penpot_mode` (`remote` — server / SaaS | `local`) → `stack.pack_options`. Chưa kết nối MCP không chặn init. Không ghi key MCP vào repo.
- **UI kit / template** → `ui.kit`, `ui.template`: đề xuất 2–3 lựa chọn hợp frontend (React/Next: shadcn-ui + shadcn-admin, MUI, Ant Design Pro; Vue: Vuetify, PrimeVue; Angular: Angular Material, PrimeNG), Recommended là kit phổ biến nhất của frontend đó. Không chấp nhận "tự viết CSS từ đầu" làm mặc định — giao diện tự dựng thường đơn điệu.
- **Công cụ test UI** (UI script nhóm B, có chụp evidence): Playwright (mặc định, Recommended) | Cypress | Selenium | không dùng → `config.test.ui_tool`.

Từ câu trả lời, chọn `stack.packs` (framework có pack — [packs](../sdlc-core/packs/README.md)) và hỏi `options` của pack; skill coding khả dụng trong phiên khớp framework → đề xuất ghi vào `skills:` của pack dự án `.sdlc/packs/<pack>.md` (`extends: plugin:<pack>`); đề xuất `stack.commands` theo bảng của [`stack-detect`](../sdlc-core/stack-detect.md) và **lệnh scaffold chính thức** của framework (ví dụ `npm create vite@latest`, Spring Initializr, `dotnet new webapi`). Lệnh scaffold được chạy ở Bước 5c (mặc định chạy; người dùng có thể từ chối ở Bước 4 khi xác nhận khung thư mục).

## Bước 4 — Đề xuất khung thư mục

1. Ghép layout theo [layouts.md](layouts.md): **phần chung** + **phần theo methodology** + **phần theo loại dự án** + **phần source-code theo stack**.
2. Hiển thị cây thư mục dự kiến cho người dùng, hỏi xác nhận / chỉnh sửa (đổi tên, bỏ bớt thư mục).
3. Quy tắc an toàn:
   - **Không di chuyển, đổi tên hay xoá** file/thư mục có sẵn.
   - Thư mục đã tồn tại → giữ nguyên, chỉ thêm thư mục con còn thiếu.
   - Repo đã có code → **không tạo `source-code/`**; ghi `paths.source` trỏ tới thư mục code hiện có.

## Bước 5 — Tạo thư mục và ghi profile

1. Tạo các thư mục đã xác nhận. Mỗi thư mục lá có một `README.md` ngắn (1–3 dòng): mục đích thư mục, loại tài liệu đặt ở đây, viết bằng ngôn ngữ `docs_lang`. (README giúp git giữ thư mục rỗng.)
2. Ghi `.sdlc/profile.yaml` theo mẫu (`docs_lang` = lựa chọn ở Bước 2), điền `paths` khớp với thư mục thực tế đã tạo.
3. Ghi `.sdlc/config.yaml` từ mẫu, giữ giá trị mặc định; `i18n.language` = lựa chọn ở Bước 0. Chỉ hỏi người dùng 3 điểm: `git.auto_commit`, `gates.approval` và `test.strategy` (`pyramid` mặc định | `trophy` — ưu tiên integration / E2E với DB thật; Recommended khi app chủ yếu là CRUD / tích hợp) (`test.ui_tool` lấy từ Bước 3). `test.mutation.enabled`, `test.fuzz.enabled` để `false` — không hỏi; nhắc trong báo cáo cuối là có thể bật trong `.sdlc/config.yaml`. Loại `mvp` → mặc định `review.max_rounds: 1` (review 1 vòng); hỏi thêm có muốn bỏ hẳn review không (`gates.require_review: false`). Đã có file → giữ nguyên, chỉ thêm khóa còn thiếu.
4. Ghi `.sdlc/state.yaml` ban đầu theo `../sdlc-core/state.md`: `current_phase` = pha đầu tiên của methodology, `iteration: 1`. Tạo `.sdlc/history.log` với dòng `init` (định dạng ở state.md). Đã có → giữ nguyên.
5. Tạo `.sdlc/locks.json` = `{"locked": [], "unlocked": []}` (định dạng: `../sdlc-core/state.md`). `feature` / `maintenance` / `migration` có sẵn tài liệu yêu cầu / thiết kế đã được khách hàng duyệt → hỏi người dùng có đăng ký làm baseline không (thêm vào `locked`, `phase: existing`) để mọi sửa đổi phải qua CR. Thêm `.sdlc/state/` và `.sdlc/index/` (chỉ mục sinh tự động) vào `.gitignore` của dự án (state cá nhân + file tạm của hook). Thêm hai dòng `merge=union` vào `.gitattributes` của dự án (`../sdlc-core/state.md`, không trùng dòng có sẵn) để file chỉ-thêm-dòng không conflict khi nhiều người làm song song.
6. Tạo `.sdlc/memory/decisions.md`, `patterns.md` với phần đầu theo `../memory/formats.md` (nếu chưa có). Ghi luôn **DEC-001** tóm tắt lựa chọn methodology / loại dự án / stack vừa chốt.
   Repo có bộ nhớ của công cụ khác (`.claude/memory/decisions.md`, `patterns.md`, `AGENTS.md`...) → đề xuất skill `memory` migrate.

## Bước 5c — Tạo source base (repo chưa có code)

Chỉ khi Bước 3b đã chạy (`has_code == false`) và có `source-code/`:
1. Chạy lệnh scaffold chính thức của từng phần stack, **không tương tác** (cờ `--yes` / `--template`...), đích là thư mục con tương ứng trong `source-code/` (backend → `source-code/backend/`, frontend → `source-code/frontend/`; chỉ một phần → thẳng `source-code/`). Thư mục đích đã có file → bỏ qua phần đó, không ghi đè. Có `ui.template` → frontend tạo từ template (clone / lệnh create của template) thay cho scaffold trống; chỉ có `ui.kit` → scaffold rồi cài kit theo hướng dẫn chính thức của kit.
2. Cài dependency và chạy `commands.build` + `commands.test` một lần để xác nhận khung chạy được. Lỗi → báo, không tự sửa dài; ghi vào README của `source-code/`.
3. Mỗi phần source tạo file `sample-variable` (định dạng dotenv `KEY=value`; tên không bắt đầu bằng `.env` để agent đọc được): các biến khung cần + giá trị mẫu chạy local — frontend gọi backend (vd Vite: `VITE_BACKEND_URL=http://localhost:<port backend>`), backend: port, URL DB (`changeme` cho password). Agent không được tạo / đọc `.env` thật → nhắc người dùng chạy `! cp source-code/<phần>/sample-variable source-code/<phần>/.env` rồi điền giá trị.
   Thêm `.gitignore` phù hợp stack (nếu chưa có, phải có `.env` và `.env.*`; `sample-variable` được commit), cập nhật `stack.commands` / `paths.source` trong profile theo khung thực tế.
4. Ghi lệnh scaffold đã chạy vào README của `source-code/` và vào DEC-001.

## Bước 5b — Hiện trạng hệ thống (repo đã có code)

`feature` / `maintenance` / `migration` → hỏi người dùng có lập hiện trạng ngay không (tốn thời gian với repo lớn). Nêu lựa chọn `/sdlc-builder:adopt` (chạy sau init): ngoài hiện trạng còn đối chiếu tài liệu cũ, lập tài liệu có ID và test theo chuẩn, từng module — nên dùng khi có tài liệu cũ hoặc sẽ phát triển lâu dài. Đồng ý lập ngay → [`codebase-analysis`](../sdlc-core/codebase-analysis.md) chế độ hiện trạng → `docs/system-overview/`. Không → nhắc rằng `plan` / `design` sẽ cần nó.

## Bước 6 — CLAUDE.md

Điền các `{{...}}` trong mẫu từ profile; bỏ dòng có lệnh còn trống.
- Chưa có `CLAUDE.md` → tạo mới với nội dung mẫu.
- Đã có → thêm mục `## SDLC (sdlc-builder)` vào cuối; nếu mục đó đã tồn tại thì thay đúng mục đó. Không đụng phần khác.

## Bước 7 — .claude/settings.json

Điền `{{commands.*}}` từ profile, rồi:
- Đồng bộ với `config.yaml`: `safety.protected_branch_push` = `deny` → thêm `Bash(git push origin <branch>:*)` của từng `safety.protected_branches` vào `deny`; `allow` → bỏ `Bash(git push:*)` khỏi `ask`. `safety.secret_allow` → bỏ rule `Read(...)` tương ứng khỏi `deny`.
- Lệnh nào trống → bỏ rule `allow` tương ứng. `commands.format` trống → bỏ hook PostToolUse format (để `"hooks": {}` sẵn cho các hook sau).
- Chưa có file → tạo mới.
- Đã có → **gộp**: `enabledPlugins`, `extraKnownMarketplaces` thêm khóa; `permissions.allow/ask/deny` hợp (union) không trùng; `hooks` thêm entry, không trùng lệnh. Không xoá hay sửa khóa có sẵn.
- Không đụng `.claude/settings.local.json` (cài đặt cá nhân).

Hiển thị diff của `CLAUDE.md` và `.claude/settings.json` trước khi ghi, hỏi xác nhận. Nhắc người dùng commit `.claude/settings.json` để cả team dùng chung; hook format chạy trên toàn dự án sau mỗi lần sửa file — nếu repo lớn và chậm, đổi sang formatter theo file.

## Bước 8 — Báo cáo

Cây thư mục đã tạo, các file đã ghi (`.sdlc/profile.yaml`, `.sdlc/config.yaml`, `CLAUDE.md`, `.claude/settings.json`), các mục còn trống cần điền tay.

Ngoài lần kiểm tra khung ở Bước 5c, không tự chạy build/test ở bước này.
