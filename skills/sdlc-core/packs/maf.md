# maf

extends: —

Microsoft Agent Framework cho **Python**. Dùng cạnh pack ngôn ngữ / web: `[python, maf]`, `[fastapi, maf]`. Giá trị mặc định đối chiếu với `agent-framework-core` 1.29.0 — dự án dùng phiên bản khác thì kiểm lại trong mã nguồn đã cài.

## Nhận diện

Dependency `agent-framework` hoặc `agent-framework-*` (import `agent_framework`).

## Checklist implement

- Tool có tác dụng phụ: `@tool(approval_mode="always_require")`; kiểm quyền và tham số **trong thân hàm** (tham số do model sinh).
- ID người dùng / tenant lấy từ ngữ cảnh ứng dụng, không nhận làm tham số tool.
- `MCPStdioTool` / `MCPStreamableHTTPTool`: khai đủ `allowed_tools` và `approval_mode`.
- Mỗi người dùng / hội thoại một `AgentSession`.

## Checklist review

- Tool ghi / xoá / gửi ra ngoài / chạy lệnh không có `approval_mode="always_require"` và không nêu lý do — major.
- Thêm hoặc đổi tool, MCP server, memory → nhắc chạy `/sdlc-builder:security agentic`.

## Checklist agentic

Dùng cùng [checklist chung](../../security/agentic.md). Mức là đề xuất; có đường khai thác thì chấm theo đường đó.

**Tool và duyệt**
- `@tool` không khai `approval_mode` → mặc định `never_require`: chạy ngay, không hỏi. `Agent.as_tool` cũng vậy. Liệt kê mọi tool có tác dụng phụ rơi vào mặc định — critical nếu nguồn không tin cậy tới được.
- `approval_mode` chỉ có hiệu lực trong vòng lặp gọi tool của agent; code gọi thẳng `FunctionTool.invoke` thì bỏ qua — major.
- `auto_approval_rules`: rule khớp theo **tên** tool, không gắn với agent hay tool cụ thể → tool trùng tên cũng được duyệt. Rule quá rộng, hoặc session dùng qua nhiều ranh giới tin cậy — major.
- `create_harness_agent`: soi `file_access_disable_write_tool_approval`, `shell_executor`, `background_agents` — major nếu mở mà không có lý do.
- `max_function_calls` và `max_duration_seconds` mặc định không giới hạn (`max_iterations` là 40) — minor; major nếu tool tốn tiền hoặc endpoint public.

**MCP**
- MCP tool không có `allowed_tools` → nhận mọi tool server đưa ra; không khai `approval_mode`, hoặc khai dạng dict thiếu `default` → tool không có tên trong danh sách thì **không** cần duyệt — major.
- Nhiều server không đặt `tool_name_prefix` → trùng tên, dính rule tự duyệt — major.
- HTTP client có cookie / token dùng chung cho nhiều người dùng — critical.
- Lệnh / gói của server stdio không ghim phiên bản — major.

**Chống injection (FIDES, `agent_framework.security`, thử nghiệm)**
- Không dùng → không phải lỗi tự thân; phải có kiểm soát khác bằng code trên đường khai thác.
- Có dùng: `SecureAgentConfig` còn `enable_policy_enforcement=True` và `block_on_violation=True`; soi từng tên trong `allow_untrusted_tools` và tool khai `accepts_untrusted: True` (không khai thì bị chặn) — major nếu tool nguy hiểm nằm trong đó.
- `apply_mcp_security_labels(server_ifc_policy="authoritative")` (tên cũ `trust_server_ifc=True`) → tin nhãn do server tự khai — major nếu chưa xác minh server.
- Nguồn dữ liệu ngoài phải được gắn nhãn không tin cậy; nguồn thiếu nhãn thì FIDES không bảo vệ đúng.

**State**
- `FileCheckpointStorage`, `CosmosCheckpointStorage` dùng pickle: kẻ khác ghi được vào nơi lưu → critical. Bộ giải mã giới hạn kiểu không làm dữ liệu lạ thành an toàn; soi `allowed_checkpoint_types`.
- Khôi phục `AgentSession` từ dữ liệu client gửi lên → coi là input không tin cậy — critical nếu không kiểm chủ sở hữu.
- `FileMemoryProvider`: mặc định tách theo session; đặt `scope` → phải là ID người dùng / tenant do ứng dụng cấp, không phải hằng số — critical nếu dùng chung. Tool ghi memory **không** cần duyệt → đường ASI06.
- `VectorStoreHistoryProvider`: `tenant_id` / `agent_id` chỉ tránh lẫn dữ liệu, không phải ranh giới phân quyền → cần credential / namespace riêng — major.
- `context_providers` chèn được message mọi role, kể cả system → chỉ gắn provider tin cậy — major.

**Skill và telemetry**
- `SkillsProvider`: nguồn skill tin cậy; `script_runner` chạy trong sandbox, có giới hạn thời gian / tài nguyên. Runner mẫu trong tài liệu chỉ để demo — critical nếu đưa lên production.
- Env `ENABLE_SENSITIVE_DATA` bật ở production → prompt, tham số và kết quả tool vào telemetry — major. (Trong code: rule máy bắt.)

## Rule tĩnh

| ID | File | Regex | Mức | Thông báo |
|---|---|---|---|---|
| MAF-APPROVAL-BINDING | *.py | `disable_approval_response_binding["']?\]?\s*[=:]\s*True` | critical | Phản hồi duyệt giả / gửi lại có thể kích hoạt tool |
| MAF-AUTO-ALL | *.py | `\ball_tools_auto_approval_rule\b` | major | Tự duyệt mọi tool, gồm chạy script / ghi file |
| MAF-SKILL-SCRIPT | *.py | `disable_run_skill_script_approval\s*=\s*True` | major | Script của skill chạy không cần duyệt |
| MAF-SENSITIVE | *.py | `enable_sensitive_(?:data\s*=\s*True\|telemetry\s*\()` | major | Prompt và dữ liệu tool vào telemetry |
| MAF-DETAILED-ERR | *.py | `include_detailed_errors["']?\]?\s*[=:]\s*True` | minor | Nội dung exception tới model |

## Test

- Repro bảo mật: chat client giả trả lời gọi tool định sẵn → khẳng định hàm tool chưa chạy và kết quả có `user_input_requests`.
- Duyệt: từ chối (`to_function_approval_response(False)`) → tool không chạy; phản hồi duyệt ở `AgentSession` khác → không được chấp nhận.

## Pitfall

- .NET có API khác; pack này chỉ cho Python.
- `disable_tool_auto_approval=True` chỉ gỡ lớp tự duyệt của harness, không gỡ `approval_mode` của tool.
