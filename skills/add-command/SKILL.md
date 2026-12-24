---
name: add-command
description: Thêm command riêng của dự án (skill .claude/skills/<tên>/ + flow .sdlc/flows/<tên>.yaml), tùy chọn gắn thành một pha của methodology. Dùng khi người dùng gọi /sdlc-builder:add-command.
disable-model-invocation: true
argument-hint: "<tên> [mô tả command]"
---

# /sdlc-builder:add-command

Command của dự án = project skill của Claude Code (gọi `/<tên>`) chạy theo flow của dự án, dùng chung state / gate / agent / template của plugin. Chỉ chạy ở phiên chính.

## 1. Hỏi

`<tên>` (kebab-case) từ `$ARGUMENTS`; trùng command plugin (`../<tên>/SKILL.md` có) → báo dùng `/sdlc-builder:create-flow <tên>` để sửa command đó, dừng. Đã có `.claude/skills/<tên>/` → hỏi sửa hay dừng.

Hỏi một lần (AskUserQuestion): mục đích + đầu ra (file / thư mục), tham số, có phải một **pha** không (có → đứng sau pha nào, đầu ra bắt buộc, tiêu chí gate).

## 2. Ghi skill

`.claude/skills/<tên>/SKILL.md`:
```markdown
---
name: <tên>
description: <một câu — làm gì, khi nào dùng>. Dùng khi người dùng gọi /<tên>.
disable-model-invocation: true
argument-hint: "<tham số>"
---

# /<tên>

Command của dự án, chạy theo sdlc-builder: dùng skill `sdlc-builder:sdlc-core` (thủ tục mở đầu / kết thúc, gate, state). **Thứ tự bước: `.sdlc/flows/<tên>.yaml`** — quy tắc chạy flow: `flows/README.md` của plugin sdlc-builder. Các mục dưới là chi tiết từng bước (`self#...` trong flow).

## 1. <bước nghiệp vụ>
<đầu vào, cách làm, nơi ghi, agent / template dùng>
```
Mỗi mục `## n.` ứng với một `self#n.` trong flow. Skill viết theo `config.i18n.language`; tài liệu command sinh ra theo `docs_lang`.

## 3. Ghi flow

Làm theo [create-flow](../create-flow/SKILL.md) mục 3–4 (flow đầy đủ cho command mới).

## 4. Gắn vào methodology (khi là pha)

Methodology đang dùng là file plugin → tạo `.sdlc/methodologies/<tên methodology>.yaml` (`base:` = methodology hiện tại, chép `phases` của plugin) và đổi `profile.methodology` nếu đặt tên mới. Thêm pha: `{id: <id>, command: <tên>, requires: [...], outputs: [...], exit_criteria: [...]}`; sửa `requires` của pha đứng sau. Luật: [gates.md](../sdlc-core/gates.md#methodology-của-dự-án). Chạy lại `test_flows.py --project`. Pha mới chưa có trong `state.yaml` → thêm `phases.<id>: {status: not-started}`.

## 5. Kết thúc

Ghi **DEC** (thêm command / pha — [memory](../memory/SKILL.md#khi-nào-ghi-dec)). In: lệnh gọi `/<tên>`, flow (`/sdlc-builder:status flow <tên>`), vị trí trong methodology. Skill mới có thể cần mở lại phiên Claude Code mới gọi được.
