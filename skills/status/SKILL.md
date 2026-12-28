---
name: status
description: Tiến độ SDLC: pha, gate, task, bug, truy vết, cảnh báo, bước tiếp. Dùng khi hỏi dự án đang ở đâu.
argument-hint: "[ngắn | đầy đủ | flow [<methodology> | <id pha> | <command>] | metrics [--since YYYY-MM-DD] | decisions [--last N]]"
---

# /sdlc-builder:status

**Chỉ đọc** — không ghi file nào, không gọi agent.

## 1. Đọc

`.sdlc/profile.yaml`, `config.yaml`, `state.yaml`, `history.log`, `state/local.yaml`, `<paths.docs>/pm/` (issue-log, risk-register, client-qa, wbs — có thì đọc), `methodologies/<methodology>.yaml` áp thêm `project-types/<project_type>.yaml` (`../../methodologies/`, `../../project-types/` từ thư mục skill này; cách áp: [gates.md](../sdlc-core/gates.md)), ma trận truy vết. Thiếu state → báo chưa init.

## 2. Báo cáo

```
<tên dự án> — <methodology> / <project_type> — vòng <iteration>
Pha hiện tại: <pha> (<status>, bắt đầu <ngày>)
Increment (hybrid): INC-01 implement ▶ · INC-02 design-detail 🔍 · INC-03 design-screen ▶ · INC-04 ○

Pha            Trạng thái    Review   Duyệt
plan           approved      pass     tuanha 10/20
design-basic   in-review     —        —
...

Task: 3/8 done · 1 in-progress · 1 blocked (TASK-005: <lý do>)
Bug: 2 open (1 major) · CR: 1 proposed · Câu hỏi: 4 open (1 quá hạn), 2 deferred
PM: Issue 2 open (1 quá hạn) · Rủi ro 1 cao · Q&A khách 5 sent (2 quá hạn) · M2 dự báo trễ 3 ngày
Truy vết: REQ có thiết kế 90% · có test 70% · test pass 40%

⚠ Cảnh báo
Bước tiếp: /sdlc-builder:review design
```

`ngắn` (mặc định khi hỏi nhanh): chỉ dòng pha hiện tại, task, cảnh báo, bước tiếp.

## 3. Cảnh báo (theo `config.monitor`)

- Task `in-progress` vượt `monitor.state_drift.wip_threshold`.
- Task `in-progress` không cập nhật quá `monitor.state_drift.stale_hours` giờ.
- Pha hiện tại quá `monitor.phase_stale_days` ngày.
- `monitor.docs_drift`: file code trong `tasks[].files` có commit mới hơn ngày cập nhật của DD liên kết (`git log -1 --format=%cs`) → tài liệu có thể đã lệch.
- Câu hỏi `open` quá hạn, hoặc câu `open` của pha hiện tại chặn gate.
- `scripts/gate_check.py` (pha hiện tại; hybrid: từng increment đang chạy) → dòng `fail` là cảnh báo "gate sẽ không qua" kèm chi tiết.
- `scripts/formal_sync.py check` → mô hình TLA+ lệch so với code (code bao phủ đổi sau lần đồng bộ) → gợi ý `/sdlc-builder:design model-sync`.
- Gate bị bỏ qua (`gate_override` trong `history.log`).
- BUG critical đang mở; BUG chưa đóng quá `monitor.bug_stale_days` ngày (tính từ ngày phát hiện trong file BUG).
- PM (có `docs/pm/`): issue `open` quá hạn; rủi ro điểm ≥ 6 quá ngày xem lại; CQ `sent` quá hạn trả lời; milestone trong `wbs.md` quá ngày KH mà chưa xong.
- ID trùng trong `state.yaml` / memory (thường do merge nhánh làm song song) → cách xử lý: [state.md](../sdlc-core/state.md).
- `config.cleanup`: state, `state/runs.log`, `CLAUDE.md`, `decisions.md`/`patterns.md` vượt `max_lines` → gợi ý dọn (`memory merge`).

## 4. Bước tiếp theo

Từ methodology: pha kế tiếp chưa xong mà điều kiện `requires` đã đạt; ưu tiên review đang chờ, rồi BUG mở, rồi pha mới. Hybrid: mỗi increment đang chạy một bước tiếp (`requires` tính theo [gates.md](../sdlc-core/gates.md)), increment tiến xa nhất trước.

## 5. `flow` — sơ đồ quy trình

`/sdlc-builder:status flow`: vẽ **toàn bộ** các pha của methodology theo thứ tự, đánh dấu vị trí hiện tại. Dùng để người dùng biết còn những bước nào, chạy command gì. Nguồn duy nhất là `methodologies/<methodology>.yaml` + `project-types/<project_type>.yaml` — **không** vẽ từ trí nhớ hay từ USER-GUIDE.md. Chưa init → vẽ theo methodology người dùng nêu trong `$ARGUMENTS` (ví dụ `flow hybrid`), không đánh dấu trạng thái.

Cách vẽ:
1. Sắp pha theo `requires` (pha không có `requires` đứng đầu). Pha cùng `requires` → nhánh song song (`├`).
2. Pha có `loop: increment` → gom thành khối `LẶP mỗi increment`: một bảng INC × pha loop (các increment chạy chồng lấn nên mỗi INC có vị trí riêng).
3. Mỗi pha một dòng: ký hiệu trạng thái, id pha, **command để chạy**, số tiêu chí `exit_criteria`, đầu ra (`outputs`).
4. Mỗi command tự chạy review (gate) ở bước cuối của flow → duyệt (theo `config.gates`); pha dừng ở `in-review` khi còn câu hỏi open → bước tiếp là `review <pha>`; ghi một lần ở chú thích, không lặp mỗi dòng.

Ký hiệu: `✅` approved · `🔍` in-review · `▶` in-progress · `○` chưa làm · `⏭` bỏ qua (`skip` / `skippable` của loại dự án, `gate_override`). Số tiêu chí tính sau khi áp loại dự án.

```
Quy trình hybrid — dự án <tên>                        (mỗi pha: chạy command → review → duyệt)

✅ plan              /sdlc-builder:plan                   6 tiêu chí  → docs/01-requirements/
✅ design-basic      /sdlc-builder:design basic           7 tiêu chí  → docs/02-basic-design/basic-design.md
├ ▶ qa-system        /sdlc-builder:qa system              3 tiêu chí  → test-design/test-cases/
└ ✅ increment-plan  /sdlc-builder:plan increments        4 tiêu chí  → docs/iterations/increment-plan.md
   LẶP mỗi increment (chồng lấn)          screen  detail  qa-unit  implement  test-unit  review
     design-screen     design screen INC-xx     5 tiêu chí
     design-detail     design detail INC-xx     6 tiêu chí
     qa-unit           qa unit INC-xx           2 tiêu chí
     implement         implement                5 tiêu chí
     test-unit         test unit INC-xx         4 tiêu chí
     increment-review  review increment INC-xx  4 tiêu chí
   INC-01 Đăng nhập                         ✅      ✅       ✅       ▶          ○          ○
   INC-02 Danh sách người dùng              ✅      🔍       ○        ○          ○          ○
   INC-03 Đổi mật khẩu                      ▶       ○        ○        ○          ○          ○
○ test-system        /sdlc-builder:test system            4 tiêu chí   (mở khi mọi INC ✅)
○ test-acceptance    /sdlc-builder:test acceptance        4 tiêu chí
○ release            /sdlc-builder:release                5 tiêu chí  → docs/05-release/

Bất kỳ lúc nào: /sdlc-builder:status · /sdlc-builder:memory · trả lời câu hỏi trong docs/questions/
Bước tiếp: /sdlc-builder:implement next (INC-01) · /sdlc-builder:review design detail INC-02 · /sdlc-builder:design screen INC-03
```

`flow <id pha>` → thêm chi tiết của pha đó: `requires`, `outputs`, danh sách `exit_criteria` đầy đủ.

`flow <command>` (init / adopt / plan / design / qa / implement / test / security, hoặc command của dự án) → các **bước bên trong** command, đọc từ flow đã ghép (`.sdlc/flows/<command>.yaml` của dự án → `${CLAUDE_PLUGIN_ROOT}/flows/<command>.yaml` — [flows/README.md](../../flows/README.md#flow-của-dự-án--sửa-bước-thêm-command)); bước đến từ dự án đánh dấu `(dự án)`, bước bị `remove` không vẽ: mỗi bước một dòng `id — say`, kèm điều kiện (`condition`), vòng lặp / song song, file ghi (`writes`), cách tự sửa (`on_fail`, `on_error`: khối + số lần). Bước `hook:` ghi "(tự động)".

## 5b. `decisions` — nhật ký quyết định

`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/decision.py" list --last <N, mặc định 20>` → in nguyên kết quả (thời điểm, pha, quyết định, lý do, bằng chứng, kết quả). Không diễn giải lại.

## 6. `metrics` — số liệu chạy

`/sdlc-builder:status metrics [--since YYYY-MM-DD]`: chạy `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/metrics.py" "$CLAUDE_PROJECT_DIR" [--since ...]`, in nguyên bảng kết quả (theo agent: số lần chạy, thời gian TB, token, tỉ lệ qua health check ngay / sau tự sửa / hết lượt; theo command: số lần, kết quả, vòng tự sửa). Sau bảng thêm tối đa 3 dòng nhận xét: agent hay phải tự sửa / hết lượt nhất, agent tốn token nhất. Không tự tính lại số. Số liệu là cá nhân (`runs.log` không commit) — chỉ phản ánh máy người chạy.
