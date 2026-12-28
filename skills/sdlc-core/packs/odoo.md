# odoo

extends: python · options: **`odoo_version`** (bắt buộc hỏi — API khác nhiều giữa version), `odoo_edition` (community | enterprise), `odoo_conf` (đường dẫn file cấu hình), `odoo_test_db`

## Nhận diện

Thư mục có `__manifest__.py` (addon), `odoo-bin`, hoặc dependency `odoo`. Addon custom = thư mục trong `addons_path` **không** thuộc core (`odoo/addons`, enterprise). Chỉ addon custom thuộc phạm vi sửa / phân tích; core chỉ đọc khi cần tra model gốc.

## Lệnh

| | Lệnh |
|---|---|
| test | `odoo-bin -c <odoo_conf> -d <odoo_test_db> -u <các addon custom> --test-enable --stop-after-init` |
| test_changed | `odoo-bin -c <odoo_conf> -d <odoo_test_db> -u {odoo_addons} --test-tags {odoo_test_tags} --stop-after-init` |
| test_report | để trống — `odoo-bin` không xuất JUnit XML; dự án chạy qua `pytest-odoo` → như pack python |
| lint | `pylint --load-plugins=pylint_odoo --disable=all --enable=odoolint <addon>` (nếu đã cài `pylint-odoo`) + `ruff check` |
| lint_changed | `ruff check {files}` |
| scip_index | để trống — ORM động (`env['x.y']`, `_inherit`, gọi theo tên chuỗi) SCIP không phân giải được; impact dùng grep |

Lệnh test cần DB test riêng (không bao giờ dùng DB thật / production). Chưa có DB test → để trống `test` và ghi `# chưa xác minh`.

## Cấu trúc

```
<addon>/
  __manifest__.py    # name, version (<odoo>.x.y.z), depends, data, assets, license
  __init__.py
  models/            # mỗi model một file, tên file = tên model (sale_order.py)
  views/             # <model>_views.xml, menus.xml
  security/          # ir.model.access.csv, <addon>_security.xml (group, ir.rule)
  data/              # dữ liệu nền, ir.cron, sequence (noupdate="1" khi người dùng được sửa)
  wizard/            # TransientModel + view
  report/            # QWeb report
  controllers/       # http.route
  static/src/        # JS (OWL), SCSS, XML template
  i18n/              # .pot / .po
  migrations/<version>/  # pre-/post-migrate.py
  tests/             # test_<model>.py, import trong tests/__init__.py
```

## Convention mặc định

- Theo OCA guidelines. Tên addon `snake_case`, có tiền tố công ty / dự án.
- Model mới `_name = "<prefix>.<tên>"`, có `_description`; mở rộng model có sẵn chỉ `_inherit` (không đặt lại `_name`).
- Field: Many2one kết thúc `_id`, x2many kết thúc `_ids`; compute `_compute_<field>`, onchange `_onchange_<field>`, constraint `_check_<field>`, action nút `action_<việc>`.
- XML id: `<model>_view_<form|tree|list|search|kanban>`, `<model>_action`, `menu_<...>`, `access_<model>_<group>`.
- View kế thừa: `inherit_id` + `xpath` theo `name` / thuộc tính ổn định, không theo vị trí (`//field[3]`).
- Chuỗi hiển thị bọc `_()` (Python) để dịch; không ghép chuỗi trước khi dịch.

## Checklist implement

- **Model mới** → có dòng trong `security/ir.model.access.csv` cho từng group cần dùng (không có → người dùng thường không truy cập được, Odoo 17+ còn cảnh báo).
- **File XML / CSV mới** → khai báo vào `data` (hoặc `assets` với JS/SCSS) của `__manifest__.py`, đúng thứ tự (security trước view, view trước menu).
- **Tăng `version`** trong manifest khi đổi model / data; đổi cấu trúc dữ liệu cũ → script trong `migrations/<version>/`.
- Phụ thuộc addon khác → thêm vào `depends`.
- Override `create` / `write` / `unlink` / method của model gốc → **gọi `super()`** và trả về kết quả của nó; `create` nhận list (`@api.model_create_multi`).
- Compute có `@api.depends` đủ field; field compute cần tìm kiếm / nhóm → `store=True` (cân nhắc chi phí tính lại).
- Quyền theo bản ghi → `ir.rule`, không lọc thủ công trong code.
- Chuỗi mới có `_()` / `string=`; cập nhật `.pot` nếu dự án quản lý dịch.

## Checklist review

Chỉ những gì rule máy không bắt được:

- Override không gọi `super()` / không trả kết quả `super()` — critical.
- `sudo()` có ghi lý do nhưng lý do không thuyết phục (controller public) — critical.
- SQL thô bỏ qua ORM mà không `flush` / `invalidate` — major.
- Model mới thiếu access rule; XML không khai báo trong manifest — major.
- `search` / `browse` / `write` trong vòng lặp trên recordset lớn — major (dùng thao tác theo lô, `read_group`, `mapped`, `filtered`).
- `xpath` theo vị trí (index) — major.
- API sai version (xem Pitfall) — major.
- `noupdate` sai cho dữ liệu người dùng được sửa — minor/major.

## Rule tĩnh (+)

| ID | File | Regex | Mức | Thông báo |
|---|---|---|---|---|
| OD-SUDO | *.py | `\.sudo\(\)` | major | `sudo()` phải ghi lý do: `# sdlc-allow: OD-SUDO <lý do>` |
| OD-SQL | *.py | `cr\.execute\(\s*(f["']\|["'][^"'\n]*["']\s*(%\|\+\|\.format))` | critical | SQL ghép chuỗi — dùng tham số `execute(sql, params)` |
| OD-XPATH-REPLACE | *.xml | `position=["']replace["']` | major | `position="replace"` vỡ khi addon khác cùng kế thừa |
| OD-API-MULTI | *.py | `@api\.(multi\|one)\b` | major | `@api.multi` / `@api.one` đã bỏ từ 13 |

Lint `pylint-odoo` (mục Lệnh) bắt thêm phần còn lại của `odoolint`.

## Test

- `odoo.tests.TransactionCase` (mỗi test rollback); `HttpCase` cho controller / tour JS; tag `@tagged("post_install", "-at_install")` khi cần addon khác đã cài.
- Dữ liệu tạo trong `setUpClass` bằng `cls.env[...]`; không dựa vào dữ liệu demo nếu DB test không có demo.
- Mỗi file test phải được import trong `tests/__init__.py`, nếu không sẽ không chạy.

## Pitfall theo version

| Version | Lưu ý |
|---|---|
| ≥ 13 | Bỏ `@api.multi`, `@api.one`; recordset mặc định là multi |
| ≥ 14 | `fields.Date.today()`; trong view dùng `context_today()` |
| ≥ 16 | JS frontend chuyển hẳn sang OWL; asset khai báo trong `assets` của manifest (không qua XML template) |
| ≥ 17 | Bỏ `attrs` / `states` trong view → biểu thức trực tiếp `invisible="state != 'draft'"`, `readonly=...`; `tree` vẫn dùng được nhưng 18 đổi thành `list` |
| ≥ 18 | View `<list>` thay `<tree>`; `name_get` bỏ → dùng `_compute_display_name` (từ 17) |

Khác: `onchange` không chạy khi tạo bản ghi bằng code / import → ràng buộc nghiệp vụ đặt ở `constrains` hoặc `create` / `write`; `env.context` bất biến → `with_context()`; ngày giờ lưu UTC, hiển thị theo tz người dùng.

## Kỹ thuật test (+)

- Mutation trên Odoo rất chậm (mỗi mutant khởi động lại `odoo-bin`) → `paths_to_mutate` chỉ gồm module logic thuần (không model / view), runner là lệnh `test_changed`; scope `changed` bắt buộc.
- Property / fuzz: áp cho hàm tính toán, parser import thuần Python; với ORM dùng `TransactionCase` + `hypothesis` (`deadline=None`, `max_examples` nhỏ).
