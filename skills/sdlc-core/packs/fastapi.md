# fastapi

extends: python · options: `orm` (`sqlalchemy` | `sqlmodel` | `none`), `async` (true | false)

## Nhận diện

Dependency `fastapi`. ORM: `sqlalchemy` / `sqlmodel`; migration: `alembic` (có `alembic.ini`).

## Lệnh

| | Lệnh |
|---|---|
| test | `pytest` |
| test_changed | `pytest {test_files}` |
| lint | `ruff check . && mypy app` (nếu đã cấu hình mypy) |
| migration check | `alembic check` (alembic ≥ 1.9) — model đổi mà chưa có revision → fail |

## Cấu trúc

```
app/
  main.py            # tạo FastAPI(), include router, middleware, lifespan
  core/              # config (pydantic-settings), security, logging
  api/<version>/     # router theo tài nguyên: users.py, orders.py
  schemas/           # Pydantic model request / response
  models/            # ORM model
  services/          # nghiệp vụ
  repositories/      # truy cập DB (nếu dự án tách lớp này)
  deps.py            # Depends dùng chung: db session, current_user
alembic/versions/
tests/
```

## Convention mặc định

- Router mỏng: nhận schema, gọi service, trả schema. Không truy vấn DB trực tiếp trong router.
- Schema tách `XCreate`, `XUpdate`, `XRead`; **không** trả ORM model hay dict tự do — luôn `response_model`.
- Pydantic v2: `model_config = ConfigDict(from_attributes=True)`, `model_dump()` (không `.dict()`).
- Cấu hình bằng `pydantic-settings` (`BaseSettings`), đọc một lần qua `Depends` / `lru_cache`.
- Lỗi nghiệp vụ → exception riêng + exception handler chung → mã HTTP + body thống nhất.
- Async: route `async def` chỉ gọi thư viện async (driver async, `httpx.AsyncClient`); code đồng bộ chặn → `def` thường hoặc `run_in_threadpool`.

## Checklist implement

- Endpoint mới: `response_model`, `status_code`, `tags`, `summary`; mã lỗi khai báo trong `responses=`.
- Có xác thực / phân quyền qua `Depends(get_current_user)` / scope, trừ endpoint public đã ghi trong thiết kế.
- Đổi ORM model → `alembic revision --autogenerate -m "<mô tả>"`, **đọc lại** file revision (autogenerate bỏ sót đổi tên cột, enum), commit. Không chạy `alembic upgrade` trên DB thật.
- Session DB qua `Depends`, đóng đúng (yield); không dùng session toàn cục.
- Danh sách có phân trang (`limit` / `offset` hoặc cursor) với giới hạn tối đa.

## Checklist review

- Gọi hàm đồng bộ chặn (`requests`, `time.sleep`, driver sync) trong `async def` — major.
- Endpoint trả ORM / dict chứa field nhạy cảm (password hash) — critical.
- Thiếu `Depends` xác thực ở endpoint không public — critical.
- SQL text ghép chuỗi (`text(f"...")`) — critical.
- Revision alembic thiếu / không khớp model — major.
- CORS `allow_origins=["*"]` kèm `allow_credentials=True` — major.

## Test

- `TestClient` (sync) hoặc `httpx.AsyncClient` + `ASGITransport` (async, `pytest-asyncio` / `anyio`).
- Ghi đè dependency bằng `app.dependency_overrides` (DB test, user giả) — dọn lại sau test.
- DB test: SQLite in-memory chỉ khi không dùng tính năng riêng của DB thật; còn lại dùng container / DB test.

## Pitfall

- `BackgroundTasks` chạy trong cùng process — việc dài / cần retry → queue (Celery, RQ, arq).
- Pydantic v1 ↔ v2 khác API (`orm_mode` → `from_attributes`, `validator` → `field_validator`) — theo version dự án.
- `lifespan` thay cho `@app.on_event` (deprecated).
