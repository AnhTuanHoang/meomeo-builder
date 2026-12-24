# ui-figma

extends: — · options: `ui.file_url` (link file / page Figma)

Pack công cụ thiết kế — nạp khi `profile.ui.tool: figma` (xem [ui.md](../../design/ui.md)). Dùng **Figma MCP server** (remote hoặc Dev Mode trên desktop). Coi là **chỉ đọc**: không ghi vào Figma.

## Kết nối

Kiểm tra phiên có tool của Figma MCP (vd `get_metadata`, `get_design_context`, `get_variable_defs`, `get_screenshot` — tên có thể khác theo version; dùng đúng tên tool đang có). Không có → hướng dẫn người dùng thêm Figma MCP (`/mcp`, xác thực tài khoản Figma) rồi **dừng**, không đoán nội dung thiết kế.

## Đọc thiết kế (`ui import`)

1. Link từ `$ARGUMENTS` hoặc `ui.file_url` → metadata của page (danh sách frame, rẻ) trước; không lấy toàn bộ file một lần.
2. Frame là màn hình: tên theo quy ước `SCR-xxx <tên>` → khớp ID; frame trạng thái `SCR-xxx / empty|error|...`. Không theo quy ước → liệt kê, hỏi người dùng gán SCR.
3. Mỗi frame: design context (cấu trúc, text, component, auto layout) + screenshot. Tên component → cột Loại của bảng hạng mục.
4. Điền [`screen-spec.md`](../../../templates/design/screen-spec.md); phần Figma không thể hiện (validate, nghiệp vụ, API) → "cần bổ sung"; câu hỏi cho khách → Q-xxx. Không bịa.

## Token (`ui tokens`)

Biến (variables) / style của Figma → `design-tokens.md` + đề xuất file theme cho frontend. Giữ tên biến Figma làm khóa.

## Ghi vào công cụ (`ui mockup`)

Không hỗ trợ — wireframe ghi trong Markdown (thao tác `spec`). Pack dự án có thể ghi đè mục này nếu dùng công cụ / plugin ghi được.

## Link

Đặc tả ghi link tới đúng node (`...?node-id=<id>`) + tên frame.

## Check (`ui check`)

So ảnh app thật với screenshot của frame `SCR-xxx` (và frame trạng thái) + text / component đọc từ design context.

## Pitfall

- Code gợi ý từ Figma MCP chỉ là tham khảo — implementer vẫn dùng component / token của `ui.kit`, không chép CSS tuyệt đối.
- Giới hạn lượt gọi theo gói Figma → đọc theo frame cần, không quét cả file.
