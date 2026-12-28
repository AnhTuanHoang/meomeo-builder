# python

extends: — · options: `python_version`

## Nhận diện

`pyproject.toml`, `requirements*.txt`, `setup.py` / `setup.cfg`. Package manager: `uv.lock` → `uv run`, `poetry.lock` → `poetry run`, còn lại → venv + `pip`.

## Lệnh

| | Lệnh |
|---|---|
| test | `pytest` |
| test_changed | `pytest {test_files}` |
| test_report | `pytest --junitxml={report}/junit.xml` |
| lint | `ruff check .` (+ `mypy .` nếu dự án đã cấu hình mypy) |
| lint_changed | `ruff check {files}` |
| format | `ruff format .` — chỉ khi dự án đã dùng ruff/black |
| scip_index | `npx -y @sourcegraph/scip-python index . --output .sdlc/index/index.scip` — tùy chọn, chạy trong venv dự án (cần `pip` và Node) |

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

Chỉ những gì rule máy (mục Rule tĩnh) không bắt được:

- Cấu hình phụ thuộc môi trường (URL, đường dẫn, cờ) hard-code thay vì đọc từ env một chỗ — major.
- Lỗi nuốt có log nhưng sai mức (lỗi nghiệp vụ ghi `debug`, mất dữ liệu ghi `warning`) — minor.
- Tiền tệ tính bằng `float` — major.

## Rule tĩnh

Máy kiểm bằng `scripts/rules.py` (hook health check khi implementer kết thúc, `review code`) — **reviewer không kiểm lại** các mục ở đây. Cú pháp: docstring của `scripts/rules.py`. Vi phạm có lý do chính đáng → comment `sdlc-allow: <ID> <lý do>` tại dòng đó.

- tool `*.py`: `ruff check --no-fix --select B006,BLE001,S110,E722,S608,S105,S106,S107,S113,SIM115,DTZ003,DTZ005,T100,T201,F403 {files}`
- boundary `*.py` khi `.importlinter`: `lint-imports`
- deadcode `*.py`: `vulture {source} --min-confidence 80`

Mã ruff thay cho checklist: B006 default mutable argument · BLE001 / S110 / E722 nuốt lỗi, `except:` trần · S608 SQL ghép chuỗi · S105–S107 secret hard-code · S113 HTTP không timeout · SIM115 mở file không `with` · DTZ003 / DTZ005 `utcnow()`, `now()` không timezone · T100 / T201 debugger, `print` · F403 `import *`. Dự án dùng `uv` / `poetry` → pack dự án ghi đè dòng tool với tiền tố `uv run` / `poetry run`.
Import boundary: `.importlinter` (contract `layers` theo phân lớp trong `docs/dev/source-tree.md`) — tạo bằng `/sdlc-builder:implement conventions`.

## Test

- pytest; fixture trong `conftest.py`; mock bằng `unittest.mock` / `pytest-mock`, chỉ mock ranh giới ngoài (HTTP, DB ngoài, thời gian).
- Tham số hóa trường hợp biên bằng `@pytest.mark.parametrize`.

## Kỹ thuật test

`{files}` = file code của phạm vi (`config.test.mutation.scope`); `{time_budget}` = `config.test.fuzz.time_budget` (giây).

| Kỹ thuật | Thư viện / lệnh |
|---|---|
| integration | `testcontainers` (fixture scope `session` khởi động DB thật) — đánh dấu `@pytest.mark.integration`, chạy riêng: `pytest -m integration` |
| property | `hypothesis`: `@given(...)`; ví dụ fail đã thu gọn → `@example(...)` cố định; CI đặt profile `max_examples` ổn định |
| snapshot | `syrupy`: fixture `snapshot`, `assert data == snapshot`; cập nhật bằng `pytest --snapshot-update` **chỉ khi** thiết kế đổi |
| mutation | `mutmut run` (`[tool.mutmut]` trong `pyproject.toml`: `paths_to_mutate` = {files}, `tests_dir`) → `mutmut results` liệt kê mutant sống |
| fuzz | `atheris`: `python fuzz/fuzz_<target>.py -max_total_time={time_budget}` (corpus `fuzz/corpus/<target>/`) · API có OpenAPI: `schemathesis run <url openapi> --checks all` |

## Pitfall

- Timezone: dùng `datetime.now(timezone.utc)`, không `utcnow()` (deprecated 3.12).
- So sánh float tiền tệ → dùng `Decimal`.
- Circular import khi tách module — import trong hàm chỉ là giải pháp tạm, nên tách lại module.
