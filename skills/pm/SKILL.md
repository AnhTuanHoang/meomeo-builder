---
name: pm
description: Quản lý dự án cho PM — WBS/lịch + ước lượng effort, issue (課題), rủi ro, Q&A với khách hàng, defect, báo cáo tuần (進捗報告書). Dùng khi người dùng gọi /sdlc-builder:pm.
disable-model-invocation: true
argument-hint: "[schedule | issue [add|update <ID>] | risk [add|update <ID>|review] | qa [pick|send|answer <CQ>] | defect | report [<từ>..<đến>] [ja|vi]]"
---

# /sdlc-builder:pm — Quản lý dự án

**Xuyên suốt dự án — không bị chặn ở pha nào**: gọi bất kỳ lúc nào, kể cả khi pha đang `in-review`, gate fail hay chưa init xong pha nào; **không** kiểm tra gate / đầu vào bắt buộc, **không** ghi `gate_override`, **không** gọi agent, **không** đổi `current_phase` / trạng thái pha. `<paths.docs>/pm/` (và `questions/`) là tài liệu sống: **không bao giờ khóa baseline** (hook bỏ qua, review không thêm vào `locks.json`). Đọc profile, config, state (thủ tục mở đầu của [`sdlc-core`](../sdlc-core/SKILL.md) chỉ bước 1, 3). Viết theo `docs_lang` và [`doc-writing`](../sdlc-core/doc-writing.md).

| File | Template | ID |
|---|---|---|
| `<paths.docs>/pm/wbs.md` | `templates/pm/wbs.md` | Code phân cấp `1.2.3` |
| `<paths.docs>/pm/issue-log.md` | `templates/pm/issue-log.md` | `ids.issue` (mặc định `ISS-{n:03}`) |
| `<paths.docs>/pm/risk-register.md` | `templates/pm/risk-register.md` | `ids.risk` (mặc định `RSK-{n:03}`) |
| `<paths.docs>/pm/client-qa.md` | `templates/pm/client-qa.md` | `ids.client_question` (mặc định `CQ-{n:03}`) |
| `<paths.docs>/pm/defect-list.md` | `templates/pm/defect-list.md` | — (sinh lại từ BUG-xxx) |
| `<paths.docs>/pm/reports/YYYY-MM-DD_{ja,vi}.md` | `templates/pm/weekly-report.md` | — |

Thiếu file → tạo từ template (`${CLAUDE_PLUGIN_ROOT}/templates/pm/`). Thiếu khóa `ids.*` trong profile → dùng mặc định trên. Bảng issue / risk / client-qa: **chỉ thêm dòng ở cuối, không xoá** (như `questions/`); đổi trạng thái thì sửa ô của dòng đó.

Không có tham số → hiển thị tóm tắt (giống phần cuối `report`, không ghi file) và gợi ý việc cần làm.

## 1. `schedule` — WBS, lịch, ước lượng

Cấu trúc theo mẫu WBS Excel của công ty (sheet chính **Project Schedule**): mục 1 Project Schedule, 2 Master Schedule, 3 Estimation, 4 Calendar, 5 Member, 6 History.

1. Nguồn: pha của methodology (`methodologies/<methodology>.yaml` + `project-types/`), `project-plan.md` (milestone), REQ / SCR (SRS, BD), `state.increments`, `state.tasks`.
2. Chưa có `wbs.md` → sinh nháp Project Schedule:
   - Lv 0 = giai đoạn `I. Design`, `II. Development`, `III. Unit Test`, `IV. Integration Testing`, `V. Release`, `VI. UAT` (theo pha của methodology; pha bị `skip` thì bỏ).
   - Giai đoạn tạo tài liệu (Design, Release) có các bước Lv 1: Create → Internal review & Update → Translate to JP (chỉ khi khách cần bản JP — hỏi PM) → Client review (Company = khách hàng) → Update client review.
   - Giai đoạn test: Create testcase → Review testcase → Fix comment → Execute test (→ Create test summary report với IT).
   - Lv 2–4 = chức năng / màn hình / hạng mục con theo SCR / REQ / INC (hybrid: mỗi INC một nhánh). Cột Ref ghi ID.
   - Code đánh số phân cấp, Task name thụt lề theo Lv.
3. **Ước lượng** (mục 3 Estimation): hỏi PM bảng effort chuẩn; có PAT-xxx về năng suất dự án cũ (`memory search` ước lượng / effort) → đề xuất dùng. Effort = số lượng × effort chuẩn theo độ khó + buffer → Effort (MM) ở Master Schedule. **Không tự đặt** PIC / ngày — hỏi PM hoặc để trống. Member lấy danh sách người + công ty.
4. Có ngày + PIC → tính Plan End theo ngày làm việc, bỏ ngày nghỉ ở Calendar; dòng cha = min/max dòng con; Master Schedule tổng hợp theo giai đoạn + Gantt mermaid. Một PIC có hai việc trùng ngày → cảnh báo.
5. Đã có `wbs.md` → **chỉ cập nhật Actual + Progress Rate** từ state theo Ref: pha/task bắt đầu → Actual Start, 10%; agent làm xong, đang tự sửa → 50%; `in-review` → 80%; review pass chờ duyệt → 90%; `approved` / `done` → 100%, Actual End (ngày lấy từ `history.log`). Dòng cha = trung bình dòng con. Mục mới (REQ / INC / TASK chưa có Ref) → đề xuất thêm dòng, PM đồng ý mới thêm. Không sửa cột Plan trừ khi PM yêu cầu — sửa Plan thì tăng Version, thêm dòng Edit History (khách hàng đã duyệt lịch → ghi Approval History; thay đổi lớn → đề xuất CR để khách duyệt, nhưng không chặn việc sửa).
6. `project-plan.md` mục 5 chỉ giữ milestone, ghi "Chi tiết: docs/pm/wbs.md". `project-plan.md` đã baseline → **không sửa**, chỉ cập nhật `wbs.md` (milestone đổi → báo PM cân nhắc CR cho project-plan).

## 2. `issue` — quản lý vấn đề (課題)

- `add` (hoặc mô tả tự do): xác định có đúng là issue không — lỗi sản phẩm → đề nghị BUG; câu hỏi về yêu cầu → Q-xxx; chưa xảy ra → rủi ro. Thêm dòng `open`, hỏi PM người xử lý + hạn nếu thiếu.
- `update <ID>`: đổi trạng thái / đối sách. `resolved` / `closed` phải có kết quả + ngày đóng. Đối sách đổi phạm vi / tài liệu baseline → tạo CR (thủ tục mở đầu bước 4 của sdlc-core). Đối sách đổi cách chạy plugin / quy trình → đề xuất `memory` record.
- Không tham số: liệt kê issue open, quá hạn lên đầu.
- Đổi trạng thái → thêm dòng `history.log` (`issue open|resolved|closed | ISS-xxx`).

## 3. `risk` — quản lý rủi ro

- `add`: ghi theo dạng "nguyên nhân → hậu quả", K, A, điểm = K × A, chiến lược, biện pháp, kế hoạch dự phòng, dấu hiệu kích hoạt, người theo dõi, ngày xem lại. Thiếu → hỏi PM.
- `review` (gợi ý chạy định kỳ / trước mỗi milestone): với mỗi rủi ro `open` / `monitoring`, đối chiếu dấu hiệu với state hiện tại (task trễ, câu hỏi quá hạn, BUG critical, issue mới) → đề xuất cập nhật K / A. Gợi ý rủi ro mới từ: Q `open` lâu, pha quá `monitor.phase_stale_days`, người quá tải trong WBS, phụ thuộc bên ngoài trong SRS. Chỉ đề xuất, PM đồng ý mới ghi. Cập nhật ma trận rủi ro.
- `update <ID>`: rủi ro xảy ra → trạng thái `occurred` + tạo ISS-xxx (cột Liên quan = RSK-xxx).
- `project-plan.md` mục 6 chỉ ghi "Xem docs/pm/risk-register.md" + top rủi ro khi lập kế hoạch; đã baseline thì không sửa — risk register là nguồn cập nhật.

## 4. `qa` — Q&A với khách hàng

Câu hỏi nội bộ (`docs/questions/<MÃ>.md`, Q-xxx, [`questions`](../sdlc-core/questions.md)) **không** gửi thẳng cho khách. `client-qa.md` là bảng gửi khách: PM chọn, gộp, viết lại.

Cột: `ID | Ref | 質問（VN） | 質問（JP） | 回答（VN） | 回答（JP） | 作成者 | 担当者 | プロセス | 優先度 | ステータス | 作成日 | 予定期限 | 回答日 | 備考`.

- `pick` (mặc định): liệt kê Q `open` có "Hỏi ai" = khách hàng, chưa có CQ (cột Xử lý chưa ghi `→ CQ-`). PM chọn câu nào gửi; được gộp nhiều Q thành một CQ, viết lại cho khách dễ hiểu (bỏ ID nội bộ, tên file, thuật ngữ nội bộ — giữ tên màn hình / hạng mục khách hiểu). Thêm CQ `draft`: Ref = các Q, 質問（VN）+ 質問（JP） (Claude dịch, PM kiểm tra), 作成者 = người chạy, プロセス = cột Pha của Q, 予定期限 = Hạn của Q, 作成日 = hôm nay; thiếu 担当者 / 優先度 → hỏi PM. Ghi `→ CQ-xxx` vào cột Xử lý của từng Q (sửa ô ở file của người khác được phép **chỉ** cho cột này). Câu khách hàng tự hỏi → thêm CQ, Ref = `—`.
- `send [<đợt>]`: các CQ `draft` → `sent`; thêm dòng bảng Đợt gửi (ngày, dải CQ). Xuất bảng Markdown để dán email / Excel, **bỏ cột Ref** (ID nội bộ).
- `answer <CQ>` (hoặc PM dán câu trả lời của khách, nhiều câu): ghi 回答 bên ngôn ngữ khách trả lời, dịch sang bên còn lại; 回答日, → `answered`. Với mỗi Q trong Ref, ghi trả lời theo [`questions`](../sdlc-core/questions.md) (cập nhật tài liệu, CR nếu baseline). Khách trả lời chưa đủ → giữ `sent`, thêm CQ mới hỏi lại (Ref = CQ cũ).
- Gate vẫn tính theo Q nội bộ — CQ chỉ là kênh gửi.

## 4b. `defect` — tổng hợp defect

File `BUG-xxx.md` (`test-design/bugs/`, maintenance: `docs/issues/`) là **nguồn duy nhất** — tạo / sửa bug vẫn qua `test`, `implement`, hoặc sửa file BUG. `pm defect` chỉ **đọc** các file đó và **sinh lại toàn bộ** `<paths.docs>/pm/defect-list.md` theo `templates/pm/defect-list.md` (không sửa tay, không giữ nội dung cũ).

1. Đọc mọi `BUG-*.md`: bảng đầu file (Ticket KH, mức test, liên quan, mức độ, ưu tiên, trạng thái, người xử lý, số lần mở lại), loại nguyên nhân (mục 5), mục 7 Lịch sử (ngày phát hiện, ngày `closed`, các lần quay lại `open`). Trạng thái trong file khác `state.bugs` → lấy theo file, báo lệch để cập nhật state.
2. Danh sách + thống kê theo template. Thiếu dữ liệu (chưa phân tích nguyên nhân, thiếu ngày) → để trống / "chưa phân tích", liệt kê BUG thiếu ở báo cáo cuối.
3. Cảnh báo: BUG critical / major đang mở; mở quá `monitor.bug_stale_days` ngày; mở lại ≥ 2 lần; `fixed` chưa `verified` quá `bug_stale_days` ngày.
4. Mở lại: khi người dùng báo bug `closed` / `verified` bị tái phát hoặc verify NG → sửa file BUG (trạng thái `open`, tăng Số lần mở lại, thêm dòng Lịch sử), cập nhật `state.bugs`, rồi sinh lại danh sách.

## 5. `report` — báo cáo tuần (プロジェクト進捗報告書)

`report [<từ>..<đến>] [ja|vi]`. Kỳ mặc định: 7 ngày gần nhất; 報告日 = hôm nay. Điền `templates/pm/weekly-report.md` → `<paths.docs>/pm/reports/<報告日>_ja.md` và `_vi.md` (mặc định cả hai, như sheet JP / VN của mẫu). Tiêu đề, tên cột giữ tiếng Nhật ở cả hai bản; chỉ nội dung tự do đổi ngôn ngữ. **Mọi số liệu đọc từ file**, nguồn chưa có → `—`, không ước đoán. Chạy `schedule` (cập nhật Actual) trước.

| Mục | Nguồn |
|---|---|
| Đầu báo cáo | `project-plan.md` (tên, thời gian, người phụ trách), Member trong `wbs.md`; 報告者 = người chạy |
| 現工程, 現工程完了予定日 | `state.current_phase` → 工程 (plan → 要件定義, design-basic → 基本設計, design-detail → 詳細設計, implement → 製造, test-unit → 単体テスト, test-integration → 結合テスト, test-system → システムテスト, test-acceptance → 受入テスト, release → 本稼働); ngày = Plan End của giai đoạn trong `wbs.md` |
| I. 1–5 (設計 → Release) | `wbs.md` Project Schedule theo giai đoạn Lv 0; ステータス: 0% → 未着手, 1–99% → 対応中, 100% → 完了 (保留中 chỉ khi PM nói); trễ → `（遅延）` |
| I. 6. CR | `state.change_requests` + dòng `wbs.md` có Ref CR-xxx |
| I. 7. UAT ticket | `defect-list.md` (chạy `defect` trước), BUG mức test UAT / khách hàng báo; タスク一覧 = `No<Ticket KH>. <tóm tắt>`; tiến độ theo trạng thái BUG (open 0%, in-progress 50%, fixed 90%, verified/closed 100%) |
| 1. 全体進捗, 1.2 CR対応 | tính từ bảng I theo công thức trong template; 先週 = báo cáo kỳ trước trong `reports/` |
| 2. 進捗詳細 | `history.log` trong kỳ, task đang chạy, CR / BUG mở — Claude viết nháp, PM sửa |
| II. 次週の作業予定 | dòng `wbs.md` có Plan giao với tuần tới + BUG / CR mở |
| III. リスク / 課題 | `risk-register.md`, `issue-log.md` (chưa closed), đổi trạng thái theo chú thích template; tách 原因 / 影響 từ cột "nguyên nhân → hậu quả" |
| IV. その他 | CQ `sent` chưa trả lời trong `client-qa.md`, việc chờ khách hàng — PM bổ sung |

Kết thúc in tóm tắt: số task trễ, BUG UAT mở, rủi ro / issue cao, CQ quá hạn.

## 6. Kết thúc

- Thêm một dòng `.sdlc/state/runs.log` ([state.md](../sdlc-core/state.md)).
- Báo cáo theo [report.md](../sdlc-core/report.md): file đã ghi, số mục thêm / cập nhật, cảnh báo (quá hạn, quá tải, rủi ro cao), bước tiếp.
