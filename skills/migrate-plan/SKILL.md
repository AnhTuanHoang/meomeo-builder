---
name: migrate-plan
description: Kế hoạch migration — inventory hệ thống cũ, mapping cũ → mới, chiến lược chuyển đổi, cutover / rollback, kế hoạch đối chiếu (docs/migration/). Dùng khi người dùng gọi /sdlc-builder:migrate-plan.
disable-model-invocation: true
argument-hint: "[inventory | mapping | strategy | cutover | verify]"
---

# /sdlc-builder:migrate-plan — Kế hoạch migration

Chỉ cho `project_type: migration` (loại khác → báo và hỏi có đổi loại dự án không: `/sdlc-builder:release close`). Stack nguồn = `stack`, đích = `stack.target` (trống → hỏi người dùng, ghi vào profile).

Đây là các tài liệu mà tiêu chí của `project-types/migration.yaml` đòi ở từng pha; `plan` / `design` / `release` gọi lại đúng phần tương ứng, command này cho chạy riêng hoặc làm lại một phần. **Không đổi trạng thái pha**; tài liệu thuộc pha nào thì review cùng pha đó (`/sdlc-builder:review`). Áp dụng thủ tục mở đầu / kết thúc của [`sdlc-core`](../sdlc-core/SKILL.md) trừ bước gate và cập nhật trạng thái pha; tài liệu đã baseline → CR.

Không tham số → làm lần lượt các phần còn thiếu theo thứ tự dưới, dừng hỏi người dùng sau mỗi phần.

| Phần | Nơi ghi | Ai làm | Nội dung | Pha cần |
|---|---|---|---|---|
| `inventory` | `docs/migration/01-inventory/` | `codebase-analyst` ([`codebase-analysis`](../sdlc-core/codebase-analysis.md) chế độ 1, dùng lại `system-overview/` nếu có) | Chức năng, màn hình, batch, dữ liệu (bảng, số bản ghi ước tính), giao diện ngoài, cấu hình / hạ tầng; mỗi mục một ID `ids.inventory` (mặc định `LEG-{owner}-{n:03}`) | plan |
| `mapping` | `docs/migration/02-mapping/` | `designer` | Mỗi `LEG-xxx` → thành phần mới (module, bảng/cột, API) hoặc **bỏ** (cần khách hàng xác nhận → câu hỏi) / **thay thế**; bao phủ 100% inventory | plan (sơ bộ), design-basic (chi tiết) |
| `strategy` | `docs/migration/03-strategy/` | `designer` + ADR ([design §4](../design/SKILL.md)) | Big-bang / strangler / song song; thứ tự chuyển module; chuyển dữ liệu (công cụ, chạy thử, delta); đóng băng thay đổi hệ thống cũ; tiêu chí và thời hạn rollback | design-basic |
| `verify` | `docs/migration/04-verification/` | `qa-engineer` | Kế hoạch đối chiếu: test so sánh cũ / mới cùng đầu vào, kiểm tra dữ liệu (số bản ghi, tổng kiểm, mẫu), lịch diễn tập trên bản sao dữ liệu thật | qa / test-acceptance |
| `cutover` | `docs/05-release/cutover-plan.md` | `release-manager` | Thời điểm, thứ tự, chuyển dữ liệu, xác minh sau chuyển, điểm quyết định rollback | release |

- Chỗ chưa rõ → câu hỏi ([`questions`](../sdlc-core/questions.md)), ghi `(chờ Q-xxx)`; không tự giả định chức năng nào được bỏ.
- `ids.inventory` của dự án init từ bản cũ còn là `INV-…` → trùng với bất biến (`ids.invariant`), truy vết báo sai. Đề xuất người dùng đổi sang `LEG-…` trong profile và trong các tài liệu inventory / mapping đã có; đồng ý mới đổi, không đụng `INV-xxx` trong thiết kế chi tiết và test.
- Chọn chiến lược là quyết định → ADR.
- Kết thúc: in độ bao phủ mapping (`LEG` đã map / tổng, số mục bỏ chưa xác nhận), phần còn thiếu, bước tiếp.
