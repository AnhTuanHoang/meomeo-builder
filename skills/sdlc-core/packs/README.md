# Stack pack — kiến thức riêng theo framework

Một agent `implementer` / `reviewer` / `qa-engineer` dùng cho mọi stack; phần **khác nhau giữa các framework** nằm trong pack. Chỉ nạp pack của dự án → không tốn context cho stack khác.

| Pack | Nhận diện (manifest / dependency) | Kế thừa |
|---|---|---|
| [python](python.md) | `pyproject.toml`, `requirements*.txt`, `setup.py` | — |
| [django](django.md) | dependency `django`, có `manage.py` | python |
| [fastapi](fastapi.md) | dependency `fastapi` | python |
| [odoo](odoo.md) | thư mục có `__manifest__.py`, hoặc `odoo-bin` / dependency `odoo` | python |
| [spring-boot](spring-boot.md) | `pom.xml` / `build.gradle*` có `spring-boot` | — |
| [vue3-ts](vue3-ts.md) | `package.json` có `vue` ≥ 3 + `typescript` | — |
| [maf](maf.md) | dependency `agent-framework*` (Python) — ghi **cạnh** pack ngôn ngữ: `[python, maf]` | — |

Không khớp pack nào → chỉ dùng [stacks.md](stacks.md) như trước. Framework chưa có pack → tạo pack của dự án (dưới).

## Pack của dự án — ghi đè pack plugin

Đặt `<tên>.md` trong `config.packs.dir` (mặc định `.sdlc/packs/`, commit cùng repo). Thứ tự tìm: **dự án → plugin**.

| Muốn | Viết file dự án |
|---|---|
| Thay hẳn pack plugin | `.sdlc/packs/odoo.md` không có `extends` (hoặc `extends: python` như bình thường) |
| Chỉ đổi vài mục, giữ phần còn lại của plugin | `extends: plugin:odoo` + chỉ các mục cần đổi |
| Thêm vào một mục của plugin | tiêu đề `## Checklist review (+)` → nối vào cuối mục đó |
| Pack mới (framework plugin chưa có) | `.sdlc/packs/nestjs.md`, ghi tên vào `profile.stack.packs` |

Ví dụ — dự án Odoo dùng Makefile và có quy tắc riêng:
```markdown
# odoo
extends: plugin:odoo
skills: odoo-development

## Lệnh
- test_changed: `make test ADDONS={odoo_addons}`

## Checklist review (+)
- Model mới phải có `_order` và `_rec_name` — major.
```

**Luôn resolve bằng script**, không tự gộp tay: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/pack.py <tên> --root <repo> [--sections "Checklist review,Pitfall"]` → nội dung đã gộp (dòng đầu ghi chuỗi file đã dùng), chỉ các mục cần. `--meta` → JSON `chain`, `skills`, danh sách mục.

Hook health check đọc lệnh từ `profile.stack.commands`, không đọc pack → đổi mục **Lệnh** của pack dự án thì cập nhật cả `stack.commands` (chạy lại `init` phần stack, hoặc sửa tay).

Pack dự án khác `docs/dev/code-conventions.md`: conventions là tài liệu cho người đọc (team duyệt); pack là lệnh + checklist máy dùng trong gate. Quy tắc team đã chốt → ghi conventions; checklist / lệnh riêng → pack dự án.

## Tận dụng skill coding có sẵn (`skills:`)

Pack không chép lại best practice chung của framework — phần đó để **skill coding** đã cài (plugin marketplace, `~/.claude/skills/`, `.claude/skills/` của dự án) lo. Pack giữ phần skill không có: lệnh cho hook, checklist cho gate, pitfall đã gặp ở dự án.

- Dòng `skills: <tên>, <tên>` ở đầu pack (gộp qua mọi tầng `extends`). Tên như danh sách skill của phiên (có namespace plugin nếu có, vd `some-plugin:vue-best-practices`).
- Pack của plugin **không ghi sẵn** tên skill (không biết máy bạn cài gì). `init` / lần đầu chạy `implement`: phiên chính so danh sách skill khả dụng với framework trong `stack.packs` (tên / mô tả có nhắc framework, ví dụ "Vue", "Django", "Spring") → đề xuất thêm vào `skills:` của pack dự án; người dùng đồng ý mới ghi.
- `config.packs.use_skills: true` → prompt giao việc cho `implementer` / `reviewer` / `qa-engineer` ghi danh sách skill; agent gọi bằng tool `Skill` **trước khi** code / review. Skill không cài hoặc `disable-model-invocation` → bỏ qua, không lỗi.
- Ưu tiên khi mâu thuẫn: `code-conventions.md` > `patterns.md` > pack dự án > pack plugin > skill ngoài. Skill ngoài chỉ là kiến thức nền, không được ghi đè quy ước đã chốt.
- Chi phí: mỗi skill nạp toàn bộ nội dung vào context của agent → chỉ ghi 1–2 skill thật sự liên quan mỗi pack.

## Chọn pack (`init`, hoặc sửa tay profile)

- Phát hiện theo bảng trên ([stack-detect](stack-detect.md) bước 3) → `profile.stack.packs`, ví dụ `[fastapi, vue3-ts]`. Pack con đã gồm pack cha (`django` ⇒ `python`), không ghi cả hai.
- Hỏi thêm các mục pack yêu cầu (vd Odoo: version) → `profile.stack.pack_options`.
- Monorepo: ghi kèm thư mục, vd `packs: [spring-boot@source-code/backend, vue3-ts@source-code/frontend]` → khi task chỉ sửa một thư mục, chỉ nạp pack của thư mục đó.

## Nạp pack vào prompt

Nội dung lấy bằng `scripts/pack.py <tên> --sections "..."` (đã áp pack dự án). Kèm dòng `skills:` nếu `config.packs.use_skills`.

| Ai | Nạp mục |
|---|---|
| `implementer` | Cấu trúc · Checklist implement · Test · Pitfall |
| `reviewer` (review code, review từng task) | Checklist review · Pitfall (+ kết quả `scripts/rules.py`, không nạp mục Rule tĩnh) |
| `reviewer` (`/sdlc-builder:security agentic`) | Checklist agentic · Pitfall — hệ agentic chưa có pack: [agentic.md](../../security/agentic.md#6-framework-khác) |
| `scripts/rules.py` (hook health check, review code) | Rule tĩnh |
| `qa-engineer` | Test · Kỹ thuật test |
| `tester` (bước mutation / fuzz của `/sdlc-builder:test`) | Kỹ thuật test |
| `implement conventions` | Convention mặc định (làm nền cho file convention của dự án) |
| `implement source-tree` | Cấu trúc (vai trò thư mục chuẩn) |
| `stack-detect` | Lệnh (ưu tiên hơn bảng chung của stacks.md) |

Pack có `extends` → nạp pack cha trước, mục cùng tên của pack con **bổ sung / ghi đè**.

**Thứ tự ưu tiên**: `docs/dev/code-conventions.md` > `patterns.md` > pack dự án > pack plugin > skill ngoài. Pack chỉ là mặc định khi dự án chưa quy định.

## Định dạng một pack

```
# <tên pack>
extends: <pack cha | plugin:<tên> | —> · options: <khóa cần hỏi>
skills: <skill coding ngoài, tuỳ chọn>
## Nhận diện
## Lệnh            — build / test / lint / format + *_changed (placeholder: scripts/test_scope.py)
## Cấu trúc        — thư mục chuẩn và vai trò
## Convention mặc định
## Checklist implement  — mỗi task phải đủ trước khi trả `done` (thứ build/lint không bắt được)
## Rule tĩnh            — máy kiểm (scripts/rules.py): tool có sẵn, regex, import boundary, dead code
## Checklist review     — CHỈ phần rule máy không bắt được; vi phạm ghi mức độ đề xuất
## Checklist agentic    — chỉ framework agent: API / mặc định cần soi khi review bảo mật
## Test
## Kỹ thuật test   — thư viện / lệnh cho integration, property, snapshot, mutation, fuzz (config.test.*)
## Pitfall
```

Giữ pack ngắn (dưới ~120 dòng): chỉ ghi điều **đặc thù framework** và hay sai; không chép tài liệu chính thức.

**Máy trước, prompt sau**: điều gì viết được thành rule (mã rule ruff / eslint / semgrep, regex, cấu hình import boundary) → mục **Rule tĩnh**, không đưa vào Checklist review. Checklist review chỉ giữ thứ cần phán đoán (phân quyền đúng nghiệp vụ, N+1, thiết kế API). Pack dự án thêm rule: `## Rule tĩnh (+)`.
