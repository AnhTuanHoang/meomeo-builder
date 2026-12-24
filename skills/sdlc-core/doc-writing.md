# doc-writing

Tham chiếu của `sdlc-core` — command đọc file này khi cần.

## Chọn template (theo thứ tự ưu tiên)

1. Template của dự án: `.sdlc/templates/<cùng đường dẫn>` (template công ty / khách hàng — người dùng đặt vào).
2. Template của plugin: `../../templates/<đường dẫn>` (tính từ thư mục skill này).
3. Không có → dùng cấu trúc mặc định của agent tương ứng.

| Tài liệu | Template | Ghi vào (waterfall / hybrid) | Command |
|---|---|---|---|
| Tài liệu yêu cầu | `requirements/srs.md` | `docs/01-requirements/srs.md` | plan |
| Kế hoạch dự án | `requirements/project-plan.md` | `docs/01-requirements/project-plan.md` | plan |
| Kế hoạch increment | `iteration/increment-plan.md` | `docs/iterations/increment-plan.md` | plan increments |
| Thiết kế cơ bản | `design/basic-design.md` | `docs/02-basic-design/basic-design.md` | design basic |
| Thiết kế DB | `design/db-design.md` | `docs/02-basic-design/db-design.md` (chi tiết ở design detail) | design |
| Đặc tả API | `design/api-spec.md` | `docs/02-basic-design/api-spec.md` | design |
| Danh sách message | `design/message-list.md` | `docs/02-basic-design/message-list.md` (SSOT message + mã lỗi API) | design basic; design detail bổ sung |
| Ma trận phân quyền | `design/permission-matrix.md` | `docs/02-basic-design/permission-matrix.md` (SSOT quyền) | design basic; design detail bổ sung |
| Đặc tả màn hình | `design/screen-spec.md` | `docs/02-basic-design/screens/SCR-xxx-<slug>.md` | design basic (hybrid: design screen) / design ui |
| Thiết kế chi tiết | `design/detail-design.md` | `docs/03-detail-design/<module>.md` | design detail |
| ADR | `design/adr.md` | `docs/adr/ADR-xxx-<slug>.md` | design |
| Kế hoạch kiểm thử | `test/test-plan.md` | `test-design/test-plan/test-plan.md` | qa |
| Đặc tả Unit test | `test/test-spec-ut.md` | `test-design/test-cases/UT-<tính năng>.md` — mỗi tính năng một file, nhóm A (script) / B (UI script) / C (thủ công) / D (monkey) | qa unit (thiết kế), test unit (điền kết quả) |
| Đặc tả Integration test | `test/test-spec-it.md` | `test-design/test-cases/IT-<phạm vi>.md` — theo scenario nối nhiều chức năng | qa (thiết kế), test integration (điền kết quả) |
| Đặc tả ST / UAT | `test/test-spec.md` | `test-design/test-cases/<ST\|AT>-<phạm vi>.md` | qa (thiết kế), test (điền kết quả) |
| Kết quả UT cá nhân | `test/test-result.md` | `test-design/test-results/<tester>/UT-<tính năng>.md` | implement, test unit |
| Báo cáo kiểm thử | `test/test-report.md` | `test-design/test-reports/<mức>[-INC-xx].md` | test |
| Bug report | `test/bug-report.md` | `test-design/bugs/BUG-xxx.md` (maintenance: `docs/issues/`) | test |
| Biên bản review | `review/review-report.md` | `.sdlc/reviews/<ngày>-<đối tượng>.md` | review |
| Review increment | `iteration/increment-review.md` | `docs/iterations/INC-xx/review.md` | review increment |
| Release note | `release/release-note.md` | `docs/05-release/<phiên bản>/release-note.md` | release |
| Checklist triển khai | `release/deploy-checklist.md` | `docs/05-release/<phiên bản>/deploy-checklist.md` | release |
| Release note bản UAT | `release/release-note.md` | `docs/05-release/uat/<phiên bản>-uat.<n>/release-note.md` | release uat |
| Kế hoạch rollback | `release/rollback-plan.md` | `docs/05-release/<phiên bản>/rollback-plan.md` | release |
| Bàn giao | `release/handover.md` | `docs/05-release/handover.md` | release |
| Change request | `common/change-request.md` | `docs/change-requests/CR-xxx.md` | mọi pha (sdlc-core bước 4) |
| Biên bản họp | `common/meeting-minutes.md` | `docs/meeting-notes/<ngày>-<chủ đề>.md` | khi người dùng yêu cầu |
| WBS, lịch, ước lượng | `pm/wbs.md` | `docs/pm/wbs.md` | `pm schedule` |
| Quản lý vấn đề (課題) | `pm/issue-log.md` | `docs/pm/issue-log.md` | `pm issue` |
| Quản lý rủi ro | `pm/risk-register.md` | `docs/pm/risk-register.md` | `pm risk` |
| Q&A với khách hàng | `pm/client-qa.md` | `docs/pm/client-qa.md` | `pm qa` |
| Defect list | `pm/defect-list.md` | `docs/pm/defect-list.md` (sinh lại) | `pm defect` |
| Báo cáo tuần (進捗報告書) | `pm/weekly-report.md` | `docs/pm/reports/YYYY-MM-DD_{ja,vi}.md` | `pm report` |

**Loại dự án `feature` / `maintenance`**: yêu cầu và thiết kế **cập nhật thẳng vào thư mục chuẩn ở trên** (một bộ tài liệu của hệ thống, không tách bản riêng cho tính năng), ghi rõ trước / sau và lịch sử thay đổi. Tài liệu đã duyệt (có trong `locks.json`) → qua CR. Chỉ tài liệu riêng của đợt thay đổi nằm ngoài: `docs/features/<tên>/impact-analysis.md` (feature), `docs/issues/BUG-xxx.md` (maintenance).

Cách dùng template: giữ cấu trúc mục và bảng; điền theo comment `<!-- ... -->` rồi **xoá comment**; mục không áp dụng → ghi "Không áp dụng" + lý do, không xoá mục. `docs_lang: ja` / `en` → dịch tiêu đề và nội dung, giữ thuật ngữ tiếng Nhật trong ngoặc làm tiêu đề chính khi `ja`. Cần file `.xlsx` → vẫn viết `.md` (nguồn), rồi xuất bằng `/sdlc-builder:export` (template Excel: `office.template_dir` của dự án → style mặc định; wireframe Bố cục viết theo cú pháp ở `skills/export/map-format.md` để vẽ lại được). `.docx` / `.pptx` chưa hỗ trợ, báo người dùng.

## Quy tắc chung

- Mỗi tài liệu mở đầu bằng bảng thông tin: tên, ID tài liệu, phiên bản, ngày, tác giả, trạng thái (draft / in-review / approved), tài liệu liên quan.
- Lịch sử thay đổi ở cuối: phiên bản, ngày, nội dung, người sửa, CR liên quan.
- Đánh số mục `1.`, `1.1.`, `1.1.1.` — không quá 3 cấp.
- Nhắc tới mục khác → dùng ID (REQ-001, BD-002), không dùng tên.
- Bảng cho dữ liệu có cấu trúc; sơ đồ bằng Mermaid; không chèn ảnh nếu Mermaid diễn đạt được.
- Không để placeholder trống kiểu "TBD". Chỗ chưa rõ → thêm câu hỏi vào `docs/questions/` ([questions.md](questions.md)), tại chỗ ghi `(chờ Q-xxx)`. **Không** đặt danh sách câu hỏi trong tài liệu.
- Mỗi file một chủ đề; file quá ~500 dòng → tách theo module.

## Văn phong theo `docs_lang`

**vi** — Câu ngắn, chủ động, rõ chủ ngữ ("Hệ thống hiển thị...", "Người dùng nhập..."). Dùng thuật ngữ tiếng Anh phổ biến khi không có từ Việt thông dụng (API, token, deploy); giữ nhất quán trong toàn tài liệu. Yêu cầu: "phải" (bắt buộc), "nên" (khuyến nghị), "có thể" (tùy chọn).

**ja** — Thể である (だ・である調) cho tài liệu thiết kế, thể です・ます cho tài liệu gửi khách hàng nếu người dùng yêu cầu. Thuật ngữ theo chuẩn tài liệu Nhật: 要件定義書, 基本設計書, 詳細設計書, テスト仕様書, 画面項目定義, 処理概要. Yêu cầu: 「〜すること」(bắt buộc), 「〜が望ましい」(khuyến nghị).

**en** — Plain English, active voice, present tense. Requirements use RFC 2119 keywords: MUST, SHOULD, MAY.

## Khi giao việc cho agent

Tóm tắt vào prompt: template dùng (đường dẫn), `docs_lang` + 2–3 quy tắc văn phong trên, quy ước ID, cách ghi câu hỏi vào `docs/questions/`.
