# python

extends: — · options: `python_version`

## Nhận diện

`pyproject.toml`, `requirements*.txt`, `setup.py` / `setup.cfg`. Package manager: `uv.lock` → `uv run`, `poetry.lock` → `poetry run`, còn lại → venv + `pip`.

## Lệnh

| | Lệnh |
|---|---|
| test | `pytest` |
| test_changed | `pytest {test_files}` |
| lint | `ruff check .` (+ `mypy .` nếu dự án đã cấu hình mypy) |
| lint_changed | `ruff check {files}` |
| format | `ruff format .` — chỉ khi dự án đã dùng ruff/black |

Thêm tiền tố `uv run` / `poetry run` theo package manager.

## Cấu trúc

```
src/<package>/ hoặc <package>/   # code; không để module rời ở gốc repo
tests/                           # test_<module>.py, cấu trúc song song với package
pyproject.toml                   # dependency + cấu hình ruff / pytest / mypy
```

## Convention mặc định

- PEP 8 qua ruff; dòng tối đa theo cấu hình dự án (mặc định 100).
- Type hint cho mọi hàm public; dùng `X | None` (3.10+) thay `Optional[X]` nếu version cho phép.
- Tên: `snake_case` hàm/biến/module, `PascalCase` class, `UPPER_CASE` hằng.
- Import: tuyệt đối, nhóm stdlib → bên thứ ba → nội bộ (ruff `I`). Không `import *`.
- Lỗi: raise exception cụ thể (tự định nghĩa khi cần), không `except:` trần, không nuốt lỗi im lặng.
- Log bằng `logging.getLogger(__name__)`, không `print`.
- Cấu hình từ biến môi trường (đọc một chỗ), không hard-code.

## Checklist implement

- Dependency mới → khai báo vào `pyproject.toml` / `requirements` (và lock file nếu có). Không tự thêm dependency ngoài task.
- Hàm public có type hint; ruff pass.
- Test đặt trong `tests/`, tên `test_<module>.py` (hook tìm test theo tên này).

## Checklist review

- Default mutable argument (`def f(x=[])`) — major.
- `except Exception` nuốt lỗi không log / không raise lại — major.
- SQL ghép chuỗi / f-string với input — critical.
- Đọc secret / cấu hình hard-code trong code — major.
- Thao tác file / mạng không có timeout hoặc không đóng tài nguyên (thiếu `with`) — minor/major.

## Test

- pytest; fixture trong `conftest.py`; mock bằng `unittest.mock` / `pytest-mock`, chỉ mock ranh giới ngoài (HTTP, DB ngoài, thời gian).
- Tham số hóa trường hợp biên bằng `@pytest.mark.parametrize`.

## Pitfall

- Timezone: dùng `datetime.now(timezone.utc)`, không `utcnow()` (deprecated 3.12).
- So sánh float tiền tệ → dùng `Decimal`.
- Circular import khi tách module — import trong hàm chỉ là giải pháp tạm, nên tách lại module.
