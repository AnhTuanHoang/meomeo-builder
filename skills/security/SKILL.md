---
name: security
description: Kiểm tra bảo mật — supply chain (osv-scanner), source code (SAST semgrep, secret trivy), app đang chạy (DAST nuclei), phân loại phát hiện, tạo BUG, xét phân quyền, review hệ agentic (OWASP ASI / AIVSS). Dùng khi người dùng gọi /sdlc-builder:security.
disable-model-invocation: true
argument-hint: "[deps | sast | secret | agentic | dast [URL ...]] (trống = deps + sast + secret, thêm agentic khi dự án có agent)"
---

# /sdlc-builder:security — Kiểm tra bảo mật

**Thứ tự bước: `.sdlc/flows/security.yaml` của dự án nếu có (ghép với flow plugin khi có `extends`), không thì `${CLAUDE_PLUGIN_ROOT}/flows/security.yaml`** — đọc flow và thực hiện lần lượt từng bước (quy tắc: `${CLAUDE_PLUGIN_ROOT}/flows/README.md`). Các mục dưới đây là chi tiết của từng bước (`self#...` trong flow).

**Không phải pha**: gọi bất kỳ lúc nào, không đổi `current_phase`. Đọc profile, config, state (thủ tục mở đầu của [`sdlc-core`](../sdlc-core/SKILL.md) chỉ bước 1). Kết quả là **đầu vào của gate** (dòng `security` của `gate_check.py` — [gates](../sdlc-core/gates.md)).

## 1. Quét

`python3 ${CLAUDE_PLUGIN_ROOT}/scripts/security_scan.py [deps] [sast] [secret]` → `<paths.test_design>/test-reports/security/<loại>.md` + `.json` (commit cùng repo).

- **Trạng thái khác `ok` không phải là sạch** — nói rõ với người dùng, không tóm tắt thành "không có lỗi":
  - `missing` → đưa lệnh cài, người dùng tự cài: `go install github.com/google/osv-scanner/v2/cmd/osv-scanner@latest` · `uv tool install semgrep` · trivy, nuclei theo trang chính thức. Không thay bằng cách đọc code rồi ghi là đã quét.
  - `empty` → dự án có dependency mà không có lockfile → đề xuất tạo và commit lockfile.
  - `incomplete` / `error` → đọc `detail`; hết giờ → tăng `security.timeout_seconds` hoặc thu hẹp ruleset / tags.
- Không sửa tay báo cáo; muốn đổi kết quả thì sửa code hoặc bỏ qua theo mục 3, rồi quét lại.

## 2. DAST

`security_scan.py dast [--target URL ...]` (mặc định `config.security.dast.targets`). Script gửi request thật tới app.

- App phải đang chạy; chưa chạy → hỏi người dùng khởi động, không tự dựng môi trường dùng chung. Nuclei chưa có template → người dùng chạy `nuclei -update-templates`.
- Trước khi chạy: nêu target và chế độ, **hỏi người dùng xác nhận**. Chỉ quét hệ thống người dùng có quyền kiểm thử, không quét production. Host ngoài localhost phải có trong `security.dast.allow_hosts` do người dùng thêm (hook hỏi).
- `security.dast.active: true` chèn payload XSS / SQLi / LFI vào tham số → có thể ghi rác vào DB: chỉ dùng với dữ liệu test. Cần URL có tham số (`/search?q=1`); lấy danh sách từ api-spec / `system-map.md`.
- Quét sau đăng nhập: người dùng đặt env `SECURITY_DAST_HEADER="Authorization: Bearer <token test>"` trước khi mở phiên. Không ghi token vào config, báo cáo, hội thoại.
- Nuclei tìm cấu hình sai, file lộ và lỗi theo mẫu; **không** hiểu nghiệp vụ → mục 4 vẫn cần làm.

## 3. Phân loại phát hiện

Phát hiện `critical` / `major` → agent `reviewer` (góc nhìn `security`), kèm báo cáo và đoạn code liên quan. Mỗi phát hiện một kết luận có bằng chứng (đường đi của dữ liệu từ input tới chỗ nguy hiểm):

| Kết luận | Xử lý |
|---|---|
| Lỗi thật | BUG (`ids.bug`, [template](../../templates/test/bug-report.md), `state.bugs`), nhiều phát hiện cùng nguyên nhân → một BUG. Sửa bằng `/sdlc-builder:implement`. `deps`: nâng lên phiên bản ở cột **Bản vá**, chạy lại test |
| Báo nhầm / chấp nhận rủi ro | **Người dùng quyết**, không tự bỏ qua. Ghi lý do ở cơ chế của tool: `osv-scanner.toml` (`[[IgnoredVulns]]` `id`, `reason`, `ignoreUntil`) · `# nosemgrep: <rule>` kèm lý do · `.trivyignore` · `security.dast.exclude_ids`. Chấp nhận rủi ro → thêm `/sdlc-builder:memory record` |
| Lỗi có sẵn từ trước khi adopt | `.sdlc/security-known.json` — chỉ qua [`adopt`](../adopt/SKILL.md) mục 3b; gate cảnh báo thay vì chặn. Không dùng cho lỗi mới |
| Package độc hại (`MAL-`) | Báo ngay: gỡ package, coi mọi secret trên máy / CI đã cài nó là đã lộ |
| Secret lộ | Thu hồi / đổi key **trước**, rồi mới xoá khỏi code — xoá file không xoá khỏi lịch sử git |

Tool báo mức theo mẫu chung → reviewer được nâng mức của BUG theo ngữ cảnh (XSS ở trang quản trị).

## 4. Phần máy không thấy

Giao `reviewer` (góc nhìn `security`) đối chiếu code với `permission-matrix.md` và `api-spec.md`: endpoint thiếu kiểm quyền, xem / sửa bản ghi của người khác bằng cách đổi ID, vượt bước duyệt, gán hàng loạt trường không được phép. Phát hiện phải có repro ([review](../review/SKILL.md) mục 3).

Thiếu test cho các tình huống này → gợi ý `/sdlc-builder:qa integration` thêm case (mỗi vai trò × thao tác bị cấm → 403, dữ liệu không đổi): đây là phần kiểm thử động có giá trị nhất và chạy lại được mỗi lần test.

## 4b. Hệ agentic

Chạy khi gọi `agentic`, hoặc khi không ghi loại mà dự án có agent: pack trong `stack.packs` có mục `Checklist agentic`, hoặc dependency là framework agent / code tự gọi LLM kèm tool. Không có → bỏ qua, ghi lý do.

`agentic` là review, không phải loại quét của `security_scan.py` — không truyền cho script. Quy trình, checklist chung, cách chấm AIVSS, mẫu báo cáo: [agentic.md](agentic.md).

1. Pack của framework: `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/pack.py <pack> --root . --sections "Checklist agentic,Pitfall"` và `--meta` lấy `skills`. Chưa có pack → làm theo agentic.md mục 6, **không** mượn checklist của framework khác.
2. Giao `reviewer` (góc nhìn `security`): agentic.md mục 1–5 + nội dung pack + danh sách skill (`packs.use_skills`). Trả về bản đồ và các đường khai thác có `file:dòng`, repro, nhãn đề xuất.
3. Phiên chính chạy repro của phát hiện critical / major (liệt kê → người dùng duyệt → `--run`, [review](../review/SKILL.md) mục 3); hỏi người dùng xác nhận vector CVSS và nhãn; chạy `scripts/aivss.py`; ghi báo cáo.
4. Phân loại theo mục 3; mức của BUG = `severity` của `aivss.py` khi đã chấm. BUG chặn gate như mọi BUG khác; bản thân báo cáo agentic không phải điều kiện của gate.

## 5. Sửa và quét lại

- Hỏi người dùng sửa BUG nào ngay (đề xuất: critical trước, rồi major có bản vá). Không chọn → bỏ qua, BUG vẫn mở, gate vẫn chặn.
- Mỗi BUG → một TASK `type: bugfix`, `known` trỏ tới BUG ([implement](../implement/SKILL.md) mục 1), rồi `/sdlc-builder:implement <TASK-ID>` theo đúng quy trình của nó — gate của `implement` chưa cho chạy → để BUG mở, báo người dùng; không sửa code trực tiếp trong command này. Bước tái hiện: `deps` dùng chính kết quả quét (fail trước, sạch sau); `sast` cần test đưa input nguy hiểm qua đúng đường dữ liệu. `deps`: ưu tiên bản vá nhỏ nhất, nâng major version → nêu thay đổi phá vỡ và hỏi trước.
- Sửa xong **tất cả** → quét lại **mọi loại đã chạy**, không chỉ loại vừa sửa: gate so báo cáo với code hiện tại nên sửa code làm báo cáo cũ hết hạn. `dast` → app phải chạy bản mới, hỏi lại như mục 2.
- BUG chỉ coi là hết khi phát hiện biến mất ở lần quét lại (BUG từ mục 4, 4b: test tái hiện pass). Còn hoặc phát sinh critical / major mới → phân loại theo mục 3, báo người dùng, không tự lặp thêm vòng.

## 6. Kết thúc

Bảng tổng hợp: loại, trạng thái, số critical / major / minor, đã bỏ qua, BUG mới. Một dòng `runs.log`. Bước tiếp: còn BUG → `/sdlc-builder:implement`; sạch → bước tiếp như `/sdlc-builder:status`.
