---
name: adopt
description: Đưa hệ thống đang chạy vào quy trình sdlc-builder (một lần, sau init) — tạo bản đồ hệ thống theo stack của dự án, kiểm kê và đối chiếu tài liệu cũ với code, lập kế hoạch xử lý gap, tài liệu hiện trạng có ID, test giữ hành vi hiện tại, đăng ký baseline. Dùng khi người dùng gọi /sdlc-builder:adopt.
disable-model-invocation: true
argument-hint: "[source-tree | map | inventory | reconcile | security | gap-plan | docs | tests | baseline] [<module>…]"
---

# /sdlc-builder:adopt — Chuyển dự án có sẵn sang quy trình

**Thứ tự bước: `.sdlc/flows/adopt.yaml` của dự án nếu có (ghép với flow plugin khi có `extends`), không thì `${CLAUDE_PLUGIN_ROOT}/flows/adopt.yaml`** — đọc flow và thực hiện lần lượt từng bước (quy tắc: `${CLAUDE_PLUGIN_ROOT}/flows/README.md`). Các mục dưới đây là chi tiết của từng bước (`self#...` trong flow).

**Không phải pha**: không kiểm tra gate, không đổi `current_phase`. Cần `init` xong và repo có code; thiếu → báo, dừng. Không sửa code sản phẩm; không sửa, xoá, di chuyển tài liệu cũ.

Tham số: không có → làm tiếp từ bước / module chưa xong trong `adoption.md`; tên bước → chỉ bước đó; tên module → chỉ module đó. Làm theo từng module, dừng giữa chừng được.

## 0. Cây source

Lập `<paths.docs>/dev/source-tree.md` như `/sdlc-builder:analyze source-tree` (mục 0b của [`implement`](../implement/SKILL.md)). Đã có → chỉ cập nhật thư mục đổi. Dùng cho các bước sau: tìm manifest và nơi khai route (mục 1), chia module (mục 2).

## 1. Bản đồ hệ thống

1. **Phát hiện stack** từ manifest và code theo [stack-detect](../sdlc-core/stack-detect.md), tách backend / frontend (monorepo: từng phần). Khác `profile.stack` → báo người dùng, cập nhật profile khi họ đồng ý.
2. **Chọn script theo stack**, quyết định trước khi chạy:

| Phần | Stack | Script |
|---|---|---|
| Backend | FastAPI | Có sẵn của plugin |
| Backend | Khác (Spring Boot, Django, Flask, Go, .NET, NestJS…) | Tạo cho dự án: `endpoints`, `jobs`, `tables` |
| Frontend | Vue 3 + vue-router | Có sẵn của plugin |
| Frontend | Khác (React, Angular, Nuxt, Vue 2…) | Tạo cho dự án: `screens`, `fe_calls` |
| Không có phần đó | — | Bỏ qua |

   Có phần cần tạo → viết **một** file `.sdlc/scripts/system_map.py` theo [extractor.md](extractor.md) cho các phần đó, khai `stack.commands.system_map` trong profile. Mọi phần đều có sẵn → không tạo file, để trống khóa này. Một phần có nhiều backend / frontend mà chỉ một cái có sẵn → script của dự án trích cả phần đó (khóa in ra thay toàn bộ phần đọc sẵn).
3. Chạy `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/system_map.py` (tự gọi script của dự án nếu đã khai). Phần dự án có mà ra 0, dù stack có sẵn → dự án khai route khác thường: tạo script cho phần đó như bước 2.
4. Kiểm tra độ đúng theo mục "Kiểm tra" của extractor.md trước khi dùng bản đồ (cả khi script đọc sẵn là đủ). Báo người dùng kết quả kiểm tra.

Đã khai `stack.commands.system_map` → không viết lại; chỉ sửa khi lệnh lỗi hoặc kiểm tra không đạt. Stack không có màn hình, API lẫn job (thư viện, CLI) → bỏ qua bước này, ghi lý do vào `adoption.md`.

## 2. Kiểm kê và chọn độ sâu

Ghi `<paths.docs>/system-overview/adoption.md` — vừa là kế hoạch vừa là tiến độ (theo `docs_lang`):

- **Tài liệu có sẵn**: đường dẫn · loại (yêu cầu / thiết kế / test / vận hành) · module · ngày sửa cuối (`git log`) · đã được khách hàng duyệt chưa (không rõ → hỏi). File Office / PDF không đọc được → ghi "chưa đọc", nhờ người dùng xuất ra Markdown.
- **Test có sẵn**: thư mục, framework, số file, chạy được không (lệnh `stack.commands.test`, chỉ chạy khi người dùng đồng ý — test có thể chạm DB thật).
- **Module** (chia theo cây source, gộp thư mục backend / frontend cùng nghiệp vụ): tên · thư mục · số màn hình / API / bảng (từ bản đồ) · độ sâu · tài liệu · đối chiếu · test · baseline (`—` | `đang làm` | `xong` | `bỏ qua`).

Đề xuất **độ sâu** cho từng module, người dùng chốt:

| Độ sâu | Khi nào | Làm gì |
|---|---|---|
| `full` | Sắp sửa / mở rộng, nghiệp vụ quan trọng | Đối chiếu + REQ, BD, DD, SCR + test |
| `basic` | Còn dùng, ít đổi | Đối chiếu + REQ, BD; test cho luồng chính |
| `map` | Ổn định, không định sửa | Chỉ `system-overview/`; làm sâu khi có thay đổi chạm tới |

Mặc định `map`; chỉ `full` cho module nằm trong việc sắp làm. Cột đầu của các bảng là tên module / đường dẫn, không phải ID.

## 3. Đối chiếu tài liệu với code

Từng module `full` / `basic`, agent `codebase-analyst` (chỉ đọc) nhận: phần bản đồ của module, tài liệu cũ của module. Trả về bảng: nội dung tài liệu nói · code làm (`file:dòng`) · loại · đề xuất.

| Loại | Xử lý |
|---|---|
| Khớp | Dùng làm nguồn cho bước 4 |
| Code có, tài liệu không | Ghi vào tài liệu hiện trạng |
| Tài liệu có, code không | Câu hỏi: chưa làm / đã bỏ / tài liệu sai? |
| Mâu thuẫn | Câu hỏi: bên nào đúng? Code sai → BUG; tài liệu sai → theo code |

**Không tự chọn bên đúng.** Code chạy không có nghĩa là đúng nghiệp vụ. Câu hỏi ghi theo [questions](../sdlc-core/questions.md) (cột Pha: `adopt` — câu `open` chặn gate của **mọi** pha). Câu của module chưa nằm trong việc sắp làm → hỏi người dùng chuyển `deferred` kèm hạn và người chịu trách nhiệm, để không chặn việc khác. Mục "Chưa rõ" của bản đồ phải mở code xác minh trước khi thành câu hỏi. Phiên chính ghi bảng vào `<paths.docs>/system-overview/reconcile/<module>.md`.

## 3a. Quét bảo mật

Theo [`security`](../security/SKILL.md) mục 1 và 3, trên **toàn hệ thống** — kể cả module độ sâu `map`: module không định sửa vẫn đang chạy.

1. `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/security_scan.py` (deps + sast + secret). Loại nào không `ok` → ghi trạng thái vào `adoption.md`, **chưa quét ≠ không có lỗi**; tool thiếu → đưa lệnh cài, đi tiếp bước sau được. DAST không chạy ở đây; người dùng muốn → `/sdlc-builder:security dast`.
2. Package độc hại (`MAL-`), secret lộ → báo người dùng **ngay**, không đợi hết bước.
3. Hệ thống cũ thường có hàng trăm phát hiện → gom trước, phân loại sau: `deps` theo package (một lần nâng phiên bản xử lý nhiều CVE), `sast` theo rule × module. Giao `reviewer` xác minh mọi nhóm `critical`, nhóm `major` của module `full` / `basic`; còn lại ghi "chưa xác minh".
4. Lỗi thật → BUG; báo nhầm → người dùng quyết, bỏ qua có lý do bằng cơ chế của tool. `# nosemgrep` là sửa file code → để lại thành việc trong gap-plan, không làm trong adopt.

Không sửa code, không nâng phiên bản dependency trong lúc adopt.

## 3b. Kế hoạch xử lý gap

Phiên chính lập `<paths.docs>/system-overview/gap-plan.md` theo [template](../../templates/dev/gap-plan.md) (tìm template: [doc-writing](../sdlc-core/doc-writing.md)), **chỉ gom từ kết quả đã có**, không quét lại source:

| Nguồn | Gap | Cách xử lý đề xuất |
|---|---|---|
| `adoption.md` | Module thiếu tài liệu / thiếu test | `full`, `basic` → `/sdlc-builder:adopt docs` / `tests <module>`; `map` → đề xuất chấp nhận, làm khi có thay đổi chạm tới |
| `reconcile/<module>.md` | Code có, tài liệu không | `/sdlc-builder:adopt docs <module>` (gộp vào dòng "thiếu tài liệu" của module) |
| `reconcile/<module>.md` | Tài liệu có, code không · mâu thuẫn | Dẫn câu hỏi `Q-…`; đã trả lời → BUG, yêu cầu mới, hoặc sửa tài liệu theo câu trả lời |
| `system-map.md`, mục "Chưa rõ" | Frontend gọi API không thấy · API không thấy nơi dùng | Mở code xác minh trước; đúng là lệch → câu hỏi hoặc BUG; chưa xác minh → ghi "chưa xác minh" |

| `test-reports/security/*.md` | Lỗ hổng dependency (một dòng mỗi package) · lỗi source (một dòng mỗi rule × module) · loại chưa quét được | Dẫn `BUG-…`, phiên bản cần nâng; chưa quét → cài tool, `/sdlc-builder:security` |

- ID `GAP-<MÃ>-001`, `<MÃ>` = mã owner như câu hỏi ([questions](../sdlc-core/questions.md)). Nguồn nào chưa có, module nào chưa đối chiếu → ghi ở bảng đầu file, không coi là không có gap.
- Claude đề xuất ưu tiên; **người dùng chốt** ưu tiên, người, hạn và gap nào chấp nhận. Chưa chốt → để trống người / hạn, không tự điền.
- Đã có file → cập nhật tại chỗ: khớp theo module + loại + nội dung, giữ ID và mọi ô người dùng đã điền; gap mới thêm dòng; không xoá dòng. Tham số là module → chỉ dòng của module đó.
- Trạng thái `xong` chỉ khi có bằng chứng (tài liệu đã xác nhận, test pass, BUG đã đóng, câu hỏi đã trả lời và đã xử lý theo).
- **Nợ bảo mật đã biết**: gate chặn mọi phát hiện critical / major nên việc mới sẽ bị khóa bởi lỗi cũ. Sau khi người dùng chốt gap-plan, mọi phát hiện chặn của `deps` / `sast` đã có dòng GAP với người + hạn (hoặc `chấp nhận`) → hỏi người dùng rồi chạy `security_scan.py --accept-known` (hook hiện hộp thoại) → `.sdlc/security-known.json`. Từ đó gate chỉ **cảnh báo** nợ cũ, vẫn chặn phát hiện mới; package độc hại và secret luôn bị chặn. Xử lý xong một phần → quét lại rồi chạy lại lệnh để danh sách co lại; không chạy lại khi báo cáo có phát hiện mới chưa phân loại.
- Chỉ lập kế hoạch: gap cần sửa code đi qua BUG / CR / `/sdlc-builder:plan`, không sửa trong lúc adopt.

## 4. Tài liệu hiện trạng

Từng module, theo độ sâu: `requirements-analyst` lập REQ, `designer` lập BD / DD / SCR. Template và nơi ghi như `/sdlc-builder:plan` và `/sdlc-builder:design` ([doc-writing](../sdlc-core/doc-writing.md)); đầu vào: `system-overview/`, bảng đối chiếu, câu trả lời của người dùng.

- Mỗi mục có `[as-is]` trên **chính dòng định nghĩa** (`### REQ-001: Đăng nhập [as-is]`, hoặc trong dòng bảng có ô đầu là ID) → truy vết không đòi TASK / test / thiết kế cho mục đó ([traceability](../sdlc-core/traceability.md)).
- Viết **hành vi đang có**, kèm `file:dòng`; không thêm yêu cầu mới, không viết lý do nghiệp vụ khi không có nguồn (→ câu hỏi).
- REQ viết ở mức người dùng / nghiệp vụ, không mỗi API một REQ.
- Tài liệu cũ đã duyệt và còn đúng → giữ nguyên file, dẫn link; không viết lại.

Xong mỗi module: `reviewer` đối chiếu tài liệu với code (mẫu ít nhất 5 mục, đủ khi không còn lỗi critical / major), rồi người dùng xác nhận.

## 5. Test giữ hành vi hiện tại

`qa-engineer`, ghi rõ trong prompt **chế độ characterization**; mức và nơi ghi như `/sdlc-builder:qa`. Kỳ vọng = hành vi hiện tại đã xác nhận ở bước 3–4.

- Test cũ còn chạy: giữ nguyên, gắn ID và liên kết REQ / BD / DD trong test spec; không viết lại.
- `full`: luồng chính, biên, quyền, lỗi của module. `basic`: luồng chính.
- Hành vi đang chờ trả lời câu hỏi hoặc là BUG → không viết test giữ hành vi đó.
- Chạy: giao agent `tester` đúng các case vừa viết / vừa gắn ID (không gọi `/sdlc-builder:test` — lệnh đó kiểm tra gate và đổi trạng thái pha); hỏi người dùng môi trường test đã sẵn sàng chưa. Phải pass trên code hiện tại. Fail → test sai, hoặc tài liệu hiện trạng sai: sửa cho đúng code, không sửa code.

## 6. Đăng ký baseline

Module xong tài liệu, không còn câu hỏi `open` → hỏi người dùng có đăng ký baseline không: thêm vào `.sdlc/locks.json` → `locked` với `phase: existing` ([state.md](../sdlc-core/state.md)). Module còn sắp sửa nhiều → nên để chưa khóa.

Từ đó thay đổi đi theo quy trình thường. REQ / BD / DD hiện trạng nào bị thay đổi → bỏ `[as-is]` ở mục đó để truy vết xét đầy đủ.

## 7. Kết thúc

Cập nhật `adoption.md`; có `gap-plan.md` → cập nhật trạng thái các gap vừa xử lý (mục 3b); một dòng `runs.log`; convention phát hiện được → đề xuất `memory` (patterns). Nhắc commit `.sdlc/scripts/`, `.sdlc/security-known.json`, `.sdlc/profile.yaml`, tài liệu. Báo: module xong / còn lại, câu hỏi đang chờ, BUG tìm thấy, gap còn mở theo ưu tiên, độ đúng của bản đồ.
