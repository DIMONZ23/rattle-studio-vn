# Module 05 — ASP.NET Core local API
Ngày: 30/12/2026 (ICT)
Nhánh: feature/05-local-api (tách từ dev đã đồng bộ).
## Nội dung
- ASP.NET Core .NET 8 bind chỉ 127.0.0.1, port cấu hình được; kiểm tra Host, Origin, remote loopback và token phiên cho API job/workspace.
- Endpoints health/session/adapters/workspaces/jobs/cancel. Chọn workspace root tin cậy và adapter định sẵn; không nhận command từ client.
- Scheduler thực thi Node test thật, trả verdict và log, xem tiến độ/hủy tác vụ. Trạng thái formal verification luôn unavailable cho đến khi tích hợp compiler thật.
## Cách chạy local
1. Tạo workspace root tin cậy và project con (ví dụ Node test).
2. Set RATTLE_STUDIO_WORKSPACE_ROOT là đường dẫn tuyệt đối; RATTLE_STUDIO_PORT tùy chọn mặc định 7215.
3. dotnet run --project src/RattleStudio.Api -c Release
4. GET /api/session chỉ local; gửi X-Rattle-Session khi gọi các API được bảo vệ.
## Kiểm thử HTTP thật
- dotnet build src/RattleStudio.Api -c Release: 0 warning, 0 error.
- python tests/api_smoke.py: 17/17 PASS. Bao gồm health, session, chặn request thiếu token/Origin lạ/Host lạ, danh sách adapter và workspace, từ chối traversal/adapter lạ, nhận job, Node test đúng/sai thực tế, job 404, hủy job đang chạy, hủy job đã kết thúc bị từ chối, lịch sử còn dữ liệu.
- Hồi quy core 24/24 và VSTest integration 2/2: tổng 43 kiểm tra Studio.
## Giới hạn
API chỉ cho local trusted workspaces; không phải sandbox. Log/job history đang trong RAM, chưa persist database. Chưa có giao diện, Rattle adapter, formal proof hoặc benchmark compiler.
