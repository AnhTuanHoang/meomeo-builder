## SDLC (sdlc-builder)

Dự án theo quy trình **{{methodology}}**, loại **{{project_type}}**. Cấu hình: `.sdlc/profile.yaml` (dự án), `.sdlc/config.yaml` (hành vi plugin) — đọc khi cần. Pha hiện tại được hook nạp khi mở phiên.

- Tài liệu: `{{paths.docs}}/` — test design: `{{paths.test_design}}/` — code: `{{paths.source}}/`
- Build: `{{commands.build}}` · Test: `{{commands.test}}` · Lint: `{{commands.lint}}`
- Ngôn ngữ tài liệu: {{docs_lang}}
- Dùng các command `/sdlc-builder:*` để lập kế hoạch, thực hiện, review. Cập nhật tài liệu thiết kế khi thay đổi code ảnh hưởng tới thiết kế.
