# Hướng dẫn adopt — đưa dự án có sẵn vào quy trình

[English](ADOPT-GUIDE.md) | **Tiếng Việt** | [日本語](ADOPT-GUIDE.ja.md)

Dành cho dự án **đã có code** (có hoặc chưa có tài liệu, test) muốn làm việc theo sdlc-builder. Dự án mới hoàn toàn: chỉ cần `/sdlc-builder:init`.

Quy trình chung và bảng tra command: [USER-GUIDE.vi.md](USER-GUIDE.vi.md).

## Tóm tắt

```
/sdlc-builder:init          ← một lần: khung thư mục, cấu hình
/sdlc-builder:adopt         ← làm theo module, dừng và chạy lại được
/sdlc-builder:plan …        ← việc mới, theo quy trình thường
```

- `adopt` không sửa code sản phẩm; không sửa, xoá, di chuyển tài liệu cũ.
- **Không cần làm hết hệ thống.** Chỉ làm sâu module sắp sửa; phần còn lại có bản đồ là đủ.
- Tài liệu và code mâu thuẫn → Claude hỏi, **bạn quyết** bên nào đúng.

## Trước khi bắt đầu

- [ ] Code đã commit, tạo nhánh riêng cho việc adopt.
- [ ] Gom tài liệu cũ vào repo. File Office / PDF → xuất ra Markdown để Claude đối chiếu được.
- [ ] Biết tài liệu nào **khách hàng đã duyệt**.
- [ ] Có người nắm nghiệp vụ để trả lời câu hỏi.
- [ ] Biết việc sắp làm chạm tới module nào — đó là các module làm sâu.
- [ ] Muốn chạy test cũ: có môi trường test riêng, không trỏ vào DB thật.

## Các bước

Chạy `/sdlc-builder:adopt` để đi lần lượt, hoặc `/sdlc-builder:adopt <bước> [<module>]` để làm một bước.

| Bước | Claude làm | Bạn làm | Kết quả |
|---|---|---|---|
| 0. `source-tree` | Mô tả từng thư mục: vai trò, chứa gì, code mới đặt ở đâu | Đọc lướt, sửa chỗ sai | `docs/dev/source-tree.md` |
| 1. `map` | Phát hiện stack, dựng bản đồ màn hình → API → bảng | Xem kết quả kiểm tra độ đúng | `.sdlc/index/system-map.md` |
| 2. `inventory` | Kiểm kê tài liệu, test, module; đề xuất độ sâu | **Chốt độ sâu từng module** | `docs/system-overview/adoption.md` |
| — (tự chạy) | Lập hiện trạng toàn hệ thống | — | `docs/system-overview/` |
| 3. `reconcile` | So tài liệu cũ với code | **Trả lời câu hỏi** | `docs/system-overview/reconcile/`, `docs/questions/` |
| 3a. `security` | Quét dependency, source, secret của toàn hệ thống; xác minh, tạo BUG | Cài tool còn thiếu; đổi key bị lộ; **quyết báo nhầm** | `test-design/test-reports/security/` |
| 3b. `gap-plan` | Gom chỗ thiếu, chỗ lệch thành danh sách việc, đề xuất cách xử lý | **Chốt ưu tiên, người, hạn** | `docs/system-overview/gap-plan.md` |
| 4. `docs` | Lập REQ / BD / DD / SCR hiện trạng, review với code | **Xác nhận nội dung** | Tài liệu theo thư mục chuẩn |
| 5. `tests` | Gắn ID cho test cũ, viết test giữ hành vi hiện tại, chạy thử | Chuẩn bị môi trường test | `test-design/`, test script |
| 6. `baseline` | Đăng ký tài liệu đã chốt | **Đồng ý khóa** | `.sdlc/locks.json` |

### Bước 1 — bản đồ theo stack

| Dự án | Script dùng |
|---|---|
| FastAPI + Vue 3 (vue-router) | Có sẵn trong plugin, không tạo file nào |
| Khớp một phần (vd Vue 3 + Spring Boot) | Phần khớp dùng bản có sẵn, phần còn lại tạo script |
| Stack khác | Claude viết `.sdlc/scripts/system_map.py` cho dự án |

Script riêng thuộc về dự án: commit cùng repo, sửa được. Đổi cách khai route hoặc gọi API → chạy lại `/sdlc-builder:adopt map` để kiểm tra.

Đọc kết quả:
- Claude phải báo: số API / màn hình / bảng so với đếm độc lập, và kết quả mở code kiểm tra vài mẫu. Thiếu → yêu cầu làm đủ trước khi đi tiếp.
- Mục **Chưa rõ** là ứng viên, chưa phải lỗi. Quá nhiều chỗ "frontend gọi API không thấy" (khoảng trên 10%) → thường là script đọc sai, không phải hệ thống sai.
- Phân tích tĩnh: không thấy liên kết không có nghĩa là không có.

### Bước 2 — chọn độ sâu

| Độ sâu | Chọn khi | Được gì |
|---|---|---|
| `full` | Sắp sửa / mở rộng, nghiệp vụ quan trọng | Đối chiếu, REQ, BD, DD, SCR, test đầy đủ |
| `basic` | Còn dùng, ít đổi | Đối chiếu, REQ, BD, test luồng chính |
| `map` (mặc định) | Ổn định, không định sửa | Chỉ hiện trạng chung |

Module `map` làm sâu sau, khi có thay đổi chạm tới: sửa độ sâu trong `adoption.md` rồi chạy `/sdlc-builder:adopt <module>`.

### Bước 3 — trả lời câu hỏi

| Tình huống | Bạn trả lời | Sau đó |
|---|---|---|
| Tài liệu nói A, code làm B | Code đúng | Tài liệu hiện trạng ghi theo code |
| | Tài liệu đúng | Tạo BUG, sửa sau theo quy trình bảo trì |
| Tài liệu có, code không có | Chưa làm / đã bỏ / tài liệu sai | Thành yêu cầu mới, hoặc ghi nhận đã bỏ |
| Chưa biết | Chuyển `deferred`, kèm hạn và người chịu trách nhiệm | Không chặn việc khác |

Câu còn `open` chặn gate của **mọi** pha → câu thuộc module chưa làm tới nên chuyển `deferred`.

### Bước 3a — quét bảo mật

- Quét cả module `map`: không định sửa nhưng vẫn đang chạy.
- Tool chưa cài → loại đó ghi "chưa quét", không có nghĩa là an toàn. Cài rồi chạy lại `/sdlc-builder:adopt security`.
- Hệ thống cũ thường ra nhiều phát hiện. Không cần sửa hết ngay: đưa vào `gap-plan.md` với người + hạn, rồi đồng ý ghi vào `.sdlc/security-known.json`. Gate khi đó chỉ cảnh báo lỗi cũ, vẫn chặn lỗi **mới**.
- Package độc hại và secret lộ không đưa vào danh sách này được — phải xử lý.

### Bước 3b — kế hoạch xử lý gap

`adoption.md` cho biết adopt làm tới đâu; `gap-plan.md` là danh sách chỗ hệ thống còn thiếu hoặc lệch, dùng tiếp sau khi adopt xong.

- Claude lấy gap từ bản đồ, kiểm kê, đối chiếu và quét bảo mật, kèm bằng chứng. Bạn chốt ưu tiên, người, hạn.
- Không xử lý gap nào → chuyển `chấp nhận`, ghi lý do và người đồng ý.
- Module chưa đối chiếu được ghi riêng: chưa biết có gap hay không.
- Chạy lại `/sdlc-builder:adopt gap-plan` để cập nhật; ô bạn đã điền được giữ nguyên.

### Bước 4 — dấu `[as-is]`

```markdown
### REQ-001: Đăng nhập bằng email [as-is]
```

- Nghĩa là: mục lập từ code đang chạy. Truy vết không đòi TASK, thiết kế, test cho mục này.
- Giữ dấu cho tới khi mục **bị thay đổi**; lúc đó bỏ `[as-is]` để được kiểm tra đầy đủ.
- Không gắn cho yêu cầu mới.

Khi xác nhận, đọc như người dùng nghiệp vụ: đúng cách hệ thống đang chạy không, có câu nào Claude tự suy ra lý do không.

### Bước 5 — test giữ hành vi

Test khóa lại hành vi **hiện tại** để sau này sửa không làm hỏng, nên phải pass trên code chưa sửa. Hành vi đang là BUG hoặc chờ trả lời thì không viết test.

## Chọn cách làm theo tình huống

| Dự án | Nên làm |
|---|---|
| Sắp thêm tính năng vào vài module | `init` loại `feature` → `full` cho module bị chạm, còn lại `map` |
| Bảo trì, chỉ sửa lỗi | `init` loại `maintenance` → `basic` cho module hay lỗi, còn lại `map` |
| Chuyển sang stack mới | `init` loại `migration` → `full` / `basic` cho module sẽ chuyển, rồi `/sdlc-builder:migrate-plan` |
| Không có tài liệu nào | Bước 3 rất ngắn; dành thời gian cho xác nhận ở bước 4 |
| Tài liệu đã duyệt và còn đúng | Giữ nguyên file cũ, đăng ký baseline ở bước 6 |
| Chỉ cần hiểu hệ thống | `/sdlc-builder:analyze overview`, không cần `adopt` |

Hệ thống lớn: làm trọn một module nhỏ trước, xem chất lượng tài liệu và số câu hỏi, rồi mới mở rộng.

## Làm nhiều người

- Một người chạy `init`, bước 0 đến 2, commit, rồi chia module.
- Mỗi người một nhánh, một hoặc vài module: `/sdlc-builder:adopt <module>`. Câu hỏi và ID có mã người tạo nên không trùng.
- `adoption.md`, `gap-plan.md` dùng chung → chỉ sửa dòng module của mình.

## Xong khi nào

- [ ] Mọi module có độ sâu; module `full` / `basic` có đủ cột `xong` trong `adoption.md`.
- [ ] Không còn câu hỏi `open`.
- [ ] Đã quét bảo mật đủ `deps`, `sast`, `secret`; không còn package độc hại, secret lộ.
- [ ] Mỗi gap trong `gap-plan.md` có ưu tiên, và có người + hạn hoặc là `chấp nhận`.
- [ ] Test giữ hành vi pass trên code hiện tại.
- [ ] `/sdlc-builder:trace check` không báo mồ côi / ID treo.
- [ ] Đã commit `.sdlc/` (trừ `.sdlc/state/`, `.sdlc/index/`), `docs/`, `test-design/`, test script, `.claude/settings.json`.

Từ đây mọi thay đổi đi qua `/sdlc-builder:plan`; tài liệu đã khóa thì qua CR.

## Lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| Báo thiếu profile | Chạy `/sdlc-builder:init` trước |
| Đang làm thì dừng | Chạy lại `/sdlc-builder:adopt`, làm tiếp theo `adoption.md` |
| Bản đồ ra 0 API / màn hình | Kiểm tra `paths.source` trong `.sdlc/profile.yaml`; đúng rồi → `/sdlc-builder:adopt map` để tạo script |
| `system_map của dự án … lỗi` | Script của dự án in sai dữ liệu; thông báo có mục và file sai → `/sdlc-builder:adopt map` để sửa |
| Gate của việc mới bị chặn bởi câu hỏi adopt | Trả lời, hoặc chuyển `deferred` kèm hạn và người chịu trách nhiệm |
| Gate việc mới bị chặn bởi lỗi bảo mật cũ | Đưa lỗi vào `gap-plan.md`, chốt người + hạn, rồi đồng ý ghi nợ đã biết (`/sdlc-builder:adopt gap-plan`) |
| Test giữ hành vi fail | Sửa test hoặc tài liệu hiện trạng cho đúng code; không sửa code ở bước này |
| Truy vết đòi TASK cho mục cũ | Thiếu `[as-is]` trên **chính dòng** định nghĩa ID |
