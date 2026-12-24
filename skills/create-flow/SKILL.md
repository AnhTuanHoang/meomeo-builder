---
name: create-flow
description: Tạo / sửa flow làm việc của dự án cho một command — bỏ, đổi, thêm bước so với flow plugin, hoặc flow đầy đủ cho command của dự án. Dùng khi người dùng gọi /sdlc-builder:create-flow.
disable-model-invocation: true
argument-hint: "<command> [mô tả thay đổi]"
---

# /sdlc-builder:create-flow

Ghi `.sdlc/flows/<command>.yaml` theo [flows/README.md](../../flows/README.md) (schema + mục **Flow của dự án**). Chỉ chạy ở phiên chính; không giao agent.

## 1. Xác định command

`<command>` từ `$ARGUMENTS`; thiếu → hỏi (liệt kê command có flow của plugin `../../flows/*.yaml` + command của dự án `.claude/skills/*/`).
- Command plugin → **flow vá**: `extends: plugin:<command>`.
- Command của dự án (`.claude/skills/<command>/SKILL.md`) → **flow đầy đủ**.
- Không có ở đâu → đề xuất `/sdlc-builder:add-command <command>`, dừng.

Đã có `.sdlc/flows/<command>.yaml` → đọc, sửa tiếp trên file đó (không tạo lại).

## 2. Hiện flow hiện tại

Vẽ flow đã ghép như `/sdlc-builder:status flow <command>`: mỗi bước `id — say`, `condition`, `writes`. Command mới → chưa có bước.

## 3. Hỏi thay đổi

Từ mô tả trong `$ARGUMENTS` hoặc hỏi (AskUserQuestion, một lần): bước nào **bỏ**, bước nào **đổi** (nội dung / điều kiện / file ghi / agent / template), bước **thêm** ở đâu, làm gì. Hướng dẫn riêng dài cho một bước → đề xuất viết vào `.sdlc/flows/notes/<command>-<id bước>.md` rồi thêm `file:` vào `uses`.

Command mới — flow tối thiểu gồm:
1. `open` — `uses: ref:sdlc-core/SKILL.md#Thủ tục mở đầu` (command thuộc pha).
2. Các bước nghiệp vụ — `self#<mục>` trỏ vào mục trong `.claude/skills/<command>/SKILL.md`, agent của plugin (`agent:designer`, `agent:implementer`...), `template:`, `file:`.
3. `close` — `uses: ref:sdlc-core/SKILL.md#Thủ tục kết thúc`.
4. Gate (command là một pha của methodology) — `uses: command:review <id pha>`, bước cuối.
5. `on_success.message` / `on_error.message` mở đầu bằng `{{report}}`.

## 4. Ghi và kiểm tra

1. Hiện YAML dự kiến + flow sau khi ghép, người dùng xác nhận.
2. Ghi `.sdlc/flows/<command>.yaml` (và file `notes/` nếu có).
3. Chạy `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/test_flows.py" --project "$CLAUDE_PROJECT_DIR"` — lỗi → sửa, chạy lại tới khi sạch.
4. Bỏ bước làm ra đầu ra bắt buộc của pha (`outputs`, `exit_criteria` trong methodology) → nhắc sửa methodology của dự án cùng lúc ([gates.md](../sdlc-core/gates.md#methodology-của-dự-án)), nếu không gate sẽ fail.
5. Ghi **DEC** (đổi quy trình — [memory](../memory/SKILL.md#khi-nào-ghi-dec)): command, thay đổi, lý do.
