# ui-penpot

extends: — · options: `ui.file_url` (link file Penpot), `penpot_mode` (remote | local)

Pack công cụ thiết kế — nạp khi `profile.ui.tool: penpot` (xem [ui.md](../../design/ui.md)). Dùng **Penpot MCP server chính thức** (help.penpot.app/mcp). Penpot MCP **đọc và ghi** được (sửa trực tiếp file đang mở).

## Kết nối

Kiểm tra phiên có tool của server `penpot` (`high_level_overview`, `execute_code`, `penpot_api_info`, `export_shape`, `import_image`). Không có → in hướng dẫn rồi **dừng**, không đoán nội dung thiết kế:

| Mode | Điều kiện | Kết nối Claude Code |
|---|---|---|
| remote (server Penpot tự host / SaaS) | Server: container `penpotapp/mcp`, `PENPOT_FLAGS` có `enable-mcp`; frontend `PENPOT_MCP_URI`, `PENPOT_MCP_URI_WS`; container MCP `PENPOT_MCP_BACKEND_URI`; (tuỳ chọn OAuth) `PENPOT_MCP_AUTH_URI`. Người dùng bật Your account → Integrations → MCP Server | `claude mcp add --transport http penpot https://<domain>/mcp/stream` → `/mcp` → Authenticate. Không bật OAuth → URL kèm `?userToken=<KEY>` (key là bí mật: không ghi vào repo, không vào `.mcp.json` được commit) |
| local | Node 20/22, chạy `npx @penpot/mcp@stable` (giữ terminal mở) | `claude mcp add --transport http penpot http://localhost:4401/mcp`; trong Penpot: Plugins → Load from URL `http://localhost:4400/manifest.json` → Connect to MCP server |

Mỗi lần làm việc: người dùng mở file trong Penpot, **MCP → Connect** (remote) hoặc mở cửa sổ plugin (local), giữ tab hoạt động. Nhiều tab = nhiều session → hỏi người dùng chọn session (ID copy từ menu MCP), không tự chọn.

Kiểm tra nhanh trước khi làm: gọi `high_level_overview` (chỉ đọc) → xác nhận đúng file (tên file, danh sách page) với `ui.file_url`.

## Đọc thiết kế (`ui import`)

1. `high_level_overview` → danh sách page / board (rẻ, gọi trước). Không đọc toàn bộ cây layer một lần.
2. Chọn board là màn hình: tên theo quy ước **`SCR-xxx <tên>`** (khuyến nghị team đặt như vậy) → khớp ID; trạng thái phụ: `SCR-xxx / empty`, `/ error`, `/ no-permission`. Board không theo quy ước → liệt kê, hỏi người dùng gán SCR.
3. Mỗi board: `execute_code` với Plugin API — chỉ lấy những gì đặc tả cần: cây con tới ~3 cấp (tên, loại, kích thước), **text** (nhãn, placeholder, nút), **component instance** (tên component → cột Loại), layout (flex / grid). Không chắc API → `penpot_api_info` tra trước, không đoán tên hàm.
4. Ảnh: `export_shape` board → PNG. Local mode: lưu `screens/img/SCR-xxx.png` cạnh đặc tả. Remote mode: không lưu được file local → chỉ ghi link board, ảnh để người xem mở Penpot.
5. Điền [`screen-spec.md`](../../../templates/design/screen-spec.md). Validate, nghiệp vụ, API không có trong thiết kế → "cần bổ sung"; câu hỏi cho khách → Q-xxx. Không bịa.

## Token (`ui tokens`)

- Nguồn theo thứ tự: **Design tokens** của file (Penpot hỗ trợ token theo chuẩn W3C DTCG) → thư viện màu / typography local (`library.local.colors`, `.typographies`) → theme mặc định của `ui.kit`.
- Lấy bằng `execute_code` (tra `penpot_api_info` phần tokens / library). Ghi `design-tokens.md`, đề xuất file theme cho frontend (CSS variables, Tailwind, theme của kit). Giữ nguyên tên token của Penpot làm khóa để truy vết.

## Ghi vào Penpot (`ui mockup SCR-xxx`)

Penpot cho phép Claude **vẽ wireframe từ đặc tả** — chỉ làm khi người dùng gọi rõ thao tác này.
- **Chỉ ghi vào page riêng `sdlc-mockups`** (tạo nếu chưa có). Không sửa / xoá board của designer ở page khác.
- Trước khi ghi: liệt kê kế hoạch (board nào, kích thước, các khối, component dùng) → người dùng xác nhận.
- Dùng component của thư viện đã kết nối với file (khớp `ui.kit` nếu có) thay vì vẽ hình rời; không có thư viện → khối xám + text, phong cách wireframe.
- Board đặt tên `SCR-xxx <tên> (mockup)`; từng bước nhỏ, mỗi board một lần `execute_code`; xong → `export_shape` để người dùng xem.
- Ghi link board vào đặc tả (dòng "Thiết kế"), đánh dấu `mockup — chờ designer`.

## Link

Đặc tả ghi: link file (`ui.file_url`) + page + **board id** và tên board (lấy từ kết quả `execute_code`, hoặc người dùng copy URL khi chọn board). Tên board phải giữ `SCR-xxx` để tìm lại khi id đổi.

## Check (`ui check`)

So ảnh app thật với ảnh `export_shape` của board `SCR-xxx` (và các board trạng thái), cộng dữ liệu text / component đọc được — sai text, thiếu hạng mục, sai token. Remote không xuất file được → so với dữ liệu layer + ảnh người dùng cung cấp, ghi rõ "chưa so ảnh".

## Pitfall

- Ghi là **sửa trực tiếp** file đang mở (không có nháp) → luôn đọc trước, xác nhận, bước nhỏ; người dùng hoàn tác bằng lịch sử của Penpot.
- Tab Penpot bị trình duyệt tạm dừng → MCP lỗi: Chrome Settings → Performance → "Always keep these sites active"; Firefox ổn định hơn với local mode (Chromium có thể chặn https → localhost).
- Mỗi người một MCP key; tạo lại key → client cũ mất kết nối. Không đưa key vào tài liệu / commit.
- `execute_code` **không có transaction**: lỗi giữa chừng để lại shape dở → kiểm tra lại page mockup, xoá phần dở (chỉ trong `sdlc-mockups`) rồi chạy lại.
- Font weight phải có trong font đang dùng (font mặc định không có `500` — dùng 400 / 600 / 700); không chắc → kiểm tra `penpot.fonts.findByName(<font>).variants` trước.
- `penpot.createPage()` không tự mở page → `await penpot.openPage(page)` trước khi tạo shape, nếu không shape sẽ rơi vào page đang mở.
- Hiểu ảnh cần model có vision; `execute_code` trả về dữ liệu lớn → luôn giới hạn độ sâu / thuộc tính khi đọc.
- Chưa có tài liệu nêu version Penpot tối thiểu cho remote MCP — server cũ không có mục Integrations → MCP thì dùng local mode.
