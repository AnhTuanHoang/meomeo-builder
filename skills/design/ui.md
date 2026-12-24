# Thiết kế giao diện — `/sdlc-builder:design ui <thao tác>`

Tham chiếu của command `design`. Chạy **ở phiên chính** (không giao cho agent) vì cần tool MCP của công cụ thiết kế.

## Bối cảnh

Đọc `.sdlc/profile.yaml`: `methodology`, `stack` (framework frontend), `paths`, `ids.screen`, `ui.tool`, `ui.file_url`, `ui.kit`, `ui.template`, `ui.reference`, `docs_lang`. Đọc tài liệu yêu cầu liên quan (REQ), danh sách màn hình dự kiến trong SRS (mục 3.2), `message-list.md`, `permission-matrix.md` nếu đã có.

Nơi ghi đặc tả màn hình:
- `waterfall` / `hybrid` / `v-model`: `docs/02-basic-design/screens/`
- `agile`: `docs/design/screens/`

## Công cụ thiết kế

- `ui.tool: figma` → dùng tool của **Figma MCP server** nếu đang kết nối (lấy cấu trúc frame, component, biến / design token, ảnh chụp, code gợi ý). Chưa kết nối → hướng dẫn người dùng thêm Figma MCP (`/mcp`) rồi dừng, không đoán nội dung bản thiết kế.
- Công cụ khác có MCP (Penpot, Sketch...) → làm tương tự với tool của server đó.
- `ui.tool: none` → wireframe bằng Mermaid hoặc ASCII trong Markdown, **dựa trên `ui.kit` / `ui.template`** — không tự sáng tác phong cách. `ui.kit` trống → dừng, đề xuất 2–3 kit / template hợp frontend cho người dùng chọn rồi ghi vào profile.
- Link Figma lấy từ `$ARGUMENTS` hoặc `ui.file_url`; mỗi màn hình ghi lại link tới đúng frame / node.

## ui-ux-pro-max (tùy chọn)

Plugin `ui-ux-pro-max` có trong danh sách skill → dùng làm **nguồn tham khảo**, không thay `ui.kit` / `ui.template` / Figma (thứ tự ưu tiên: Figma > kit / template > ui-ux-pro-max). Không có → bỏ qua phần này, không nhắc cài.
- Gọi skill `ui-ux-pro-max:ui-ux-pro-max`, chạy `scripts/search.py` của nó theo hướng dẫn trong skill. Query chỉ gồm loại sản phẩm / ngành / nền tảng chung — **không** đưa tên khách hàng, tên dự án, dữ liệu nghiệp vụ.
- Không dùng `--persist` (không tạo `design-system/` ngoài cấu trúc `docs/`); kết quả cần giữ → ghi vào tài liệu của bước tương ứng.
- Kết quả là đề xuất: hiển thị cho người dùng chọn, không tự áp.

| Thao tác | Dùng |
|---|---|
| `ui.kit` trống | `--design-system` + `--stack <frontend>` → căn cứ đề xuất 2–3 kit / template, kèm style, palette, font gợi ý |
| `spec` | `--domain ux` cho form, điều hướng, bảng dữ liệu → bổ sung validate, trạng thái, hành vi vào đặc tả |
| `tokens` (không Figma) | `--design-system --tokens` → chỉ lấy **màu brand / font** để phủ lên theme của kit khi khách hàng chưa có; cấu trúc token theo skill `ui-ux-pro-max:design-system` (primitive → semantic → component) |
| `check` | Thêm nhóm kiểm tra UX theo bảng ưu tiên của skill (Accessibility, Touch & Interaction, Layout & Responsive, Forms & Feedback): vi phạm CRITICAL → `major`, còn lại → `minor` |
| `implement` task UI | `--stack <frontend>` → quy tắc theo stack, đưa vào prompt implementer; `ui.kit` là shadcn/ui → thêm hướng dẫn của skill `ui-ux-pro-max:ui-styling` |

## Thao tác

### spec — đặc tả màn hình (mặc định khi không có Figma)
1. Bắt đầu từ **danh sách màn hình dự kiến** trong SRS (mục 3.2) — giữ nguyên ID SCR-xxx đã có, chỉ thêm / gộp / tách khi cần và ghi lý do. Thiếu → lập từ REQ (ID `ids.screen`, tên, mục đích, vai trò, REQ liên quan).
2. **Sơ đồ chuyển màn hình** bằng Mermaid `flowchart` (ghi vào `basic-design.md` mục 4.2).
3. Mỗi màn hình một file theo template [`screen-spec.md`](../../templates/design/screen-spec.md): **trang mẫu gần nhất** trong `ui.template` (dashboard, list / table, form, detail...), bố cục / wireframe, bảng hạng mục (cột Loại ghi component của `ui.kit`), validate, sự kiện, trạng thái. Message tham chiếu Message ID, quyền tham chiếu mã vai trò.
4. Hiển thị cho người dùng xác nhận trước khi ghi.

### from-figma — lấy từ Figma (mặc định khi `ui.tool: figma`)
1. Đọc các frame trong file / page được chỉ định qua Figma MCP.
2. Mỗi frame chính → một màn hình: điền đặc tả theo screen-spec.md từ dữ liệu Figma (tên layer, text, component, trạng thái). Phần Figma không thể hiện (validate, nghiệp vụ, API) → đánh dấu "cần bổ sung"; điểm cần khách hàng trả lời → thêm Q-xxx vào `docs/questions/`. Không bịa.
3. Ghi link node Figma vào từng đặc tả.

### tokens — design token
Lấy màu, font, spacing, radius, shadow từ biến / style của Figma; không có Figma → **lấy theme mặc định của `ui.kit` / `ui.template`**, chỉ đổi màu brand (và font nếu khách hàng yêu cầu), không tự đặt bộ token mới → `docs/02-basic-design/design-tokens.md` (agile: `docs/design/`) và đề xuất file token theo stack frontend (CSS variables, Tailwind config, theme MUI / Vuetify...). Chỉ ghi file vào source khi người dùng đồng ý.

### check — so giao diện đã code với thiết kế
Chụp màn hình thật: app đang chạy ở `baseURL` (như UI script của `test`) → chụp bằng `config.test.ui_tool` (Playwright: `npx playwright screenshot <url> <file>`) hoặc browser tool đang kết nối; không chạy được → dùng ảnh người dùng cung cấp, hoặc chỉ so code và ghi rõ "chưa so ảnh". Xem ảnh và so với `ui.reference` / trang mẫu của template (bố cục, khoảng cách, phân cấp chữ, màu) và với đặc tả, định nghĩa hạng mục trong thiết kế chi tiết và Figma: hạng mục thiếu / thừa, sai text / message, sai token, thiếu trạng thái (đang tải, rỗng, lỗi, không quyền), **style tự viết thay cho component / token của kit** (CSS inline, màu hard-code, component tự dựng trùng với kit). Trả về danh sách sai lệch theo mức `major` / `minor`. Không tự sửa code.

## Được gọi từ

| Nơi gọi | Thao tác |
|---|---|
| `design basic` bước 2 | `from-figma` hoặc `spec`, rồi `tokens` |
| `implement` (task UI xong) | `check SCR-xxx` |
| `review design` / `review code` có màn hình | `check` |
| `test` (trước khi chạy tay nhóm C) | `check` — so sánh tĩnh |

## Kết quả
File đặc tả đã ghi, danh sách SCR-xxx ↔ REQ-xxx, mục còn "cần bổ sung", Q-xxx mới.
