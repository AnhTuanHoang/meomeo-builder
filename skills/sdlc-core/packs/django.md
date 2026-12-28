# django

extends: python · options: `django_version`, `api` (`drf` | `ninja` | `none`)

## Nhận diện

Dependency `django`, có `manage.py`. `djangorestframework` → `api: drf`; `django-ninja` → `api: ninja`.

## Lệnh

| | Lệnh |
|---|---|
| build | `python manage.py check --deploy --fail-level WARNING` (môi trường prod) · dev: `python manage.py check` |
| test | `pytest` (có `pytest-django`) hoặc `python manage.py test` |
| test_changed | `pytest {test_files}` |
| test_report | `pytest --junitxml={report}/junit.xml` |
| lint | `ruff check . && python manage.py makemigrations --check --dry-run` |
| scip_index | `npx -y @sourcegraph/scip-python index . --output .sdlc/index/index.scip` — tùy chọn, chạy trong venv dự án (cần `pip` và Node) · không thấy truy cập động (`objects`, signal, tên view dạng chuỗi) |

`makemigrations --check` trong lint: model đổi mà quên migration → fail.

## Cấu trúc

```
<project>/settings/   # base.py, dev.py, prod.py — đọc biến môi trường
<project>/urls.py     # include urls của từng app
<app>/
  models.py · admin.py · apps.py · urls.py · views.py (hoặc api/)
  serializers.py (drf) · services.py   # nghiệp vụ, không để trong view
  migrations/         # sinh bằng makemigrations, commit cùng model
  tests/              # test_models.py, test_views.py, test_services.py
templates/<app>/ · static/<app>/
```

## Convention mặc định

- Nghiệp vụ trong `services.py` (hoặc `selectors.py` cho truy vấn), view / serializer mỏng.
- Model: `__str__`, `Meta.ordering` khi danh sách cần thứ tự, `related_name` rõ ràng, `on_delete` có chủ đích.
- Truy vấn: `select_related` / `prefetch_related` cho quan hệ dùng trong vòng lặp.
- Setting đọc qua `env` (django-environ hoặc `os.environ`), không hard-code `SECRET_KEY`, `DEBUG`.
- URL có `name=`; template dùng `{% url %}`, code dùng `reverse()`.

## Checklist implement

- Đổi model → `makemigrations` (tên migration có nghĩa: `--name add_status_to_order`) và commit migration. **Không** sửa migration đã merge; không chạy `migrate` trên DB thật (người dùng chạy).
- Model mới cần quản trị → đăng ký `admin.py`.
- View / API mới → kiểm tra quyền (`permission_classes`, `LoginRequiredMixin`, `@login_required`).
- Form / serializer validate input; không dùng `fields = "__all__"` cho dữ liệu ghi.
- URL mới thêm vào `urls.py` của app.

## Checklist review

Chỉ những gì rule máy không bắt được (migration thiếu đã có `makemigrations --check` trong lint):

- Migration sửa lại file đã merge — critical.
- View không kiểm tra quyền / object-level permission (người A xem dữ liệu người B) — critical.
- N+1 query trong vòng lặp / serializer lồng nhau — major.
- Signal dùng cho nghiệp vụ chính (khó lần theo) — minor, đề xuất gọi service trực tiếp.

## Rule tĩnh (+)

- tool `*.py`: `ruff check --no-fix --select DJ001,DJ008,DJ012,S308,S610,S611 {files}`

| ID | File | Regex | Mức | Thông báo |
|---|---|---|---|---|
| DJ-DEBUG | *settings*.py | `^DEBUG\s*=\s*True` | major | `DEBUG=True` — đọc từ env |
| DJ-HOSTS | *settings*.py | `^ALLOWED_HOSTS\s*=\s*\[\s*["']\*["']` | major | `ALLOWED_HOSTS=["*"]` |
| DJ-CSRF | *.py | `@csrf_exempt` | major | `csrf_exempt` cần lý do (`sdlc-allow: DJ-CSRF ...`) |
| DJ-RAW-SQL | *.py | `\.(raw\|execute)\(\s*f["']` | critical | SQL ghép f-string — dùng tham số |

Mã ruff: DJ001 `null=True` trên field chuỗi · DJ008 model thiếu `__str__` · DJ012 thứ tự thành phần model · S308 `mark_safe` · S610 `extra()` · S611 `RawSQL`.

## Test

- `pytest-django`: `@pytest.mark.django_db`; dữ liệu bằng `factory_boy` hoặc fixture, không phụ thuộc thứ tự test.
- API: `APIClient` (drf) / `Client`; kiểm tra cả trường hợp không quyền (401/403).
- Đếm query cho chỗ nhạy hiệu năng: `django_assert_num_queries`.

## Pitfall

- `USE_TZ=True`: dùng `django.utils.timezone.now()`.
- `queryset.update()` không gọi `save()` / signal.
- `get_or_create` race condition → cần unique constraint ở DB.
- Transaction: thao tác nhiều bảng → `transaction.atomic()`; gửi mail / gọi ngoài → `transaction.on_commit`.
