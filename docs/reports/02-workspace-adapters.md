# Module 02 — Workspace và adapter framework
Ngày: 30/12/2026 (ICT)
Nhánh: feature/02-workspace-adapters, tách từ dev đã đồng bộ.
## Nội dung
- Chỉ chọn thư mục project con đã tồn tại trong workspace root tin cậy; từ chối đường dẫn tuyệt đối, traversal và liên kết thư mục.
- Registry adapter khai báo sẵn: Node.js built-in test runner, Python unittest, .NET VSTest; không nhận lệnh tùy ý.
- Phân biệt PASS, FAIL, chưa đủ bằng chứng, chưa hoàn tất, bị chặn, timeout và bị hủy. Không có trạng thái chứng minh hình thức cho các adapter test.
## Kiểm thử
Lệnh: dotnet run --project tests/RattleStudio.Core.Tests/RattleStudio.Core.Tests.csproj -c Release
| Nhóm | Kết quả |
|---|---|
| Hồi quy module 01 | 8 PASS |
| Workspace: tồn tại, traversal/absolute, missing | 3 PASS |
| Registry: từ chối adapter không có | 1 PASS |
| Exit 0 thiếu bằng chứng, log bị cắt | 2 PASS |
| Node: chạy test thật đúng và sai | 1 PASS (2 lần chạy) |
| Python: chạy unittest thật | 1 PASS |
| Node: skipped phân loại chưa hoàn tất | 1 PASS (kiểm thử parser) |
| .NET: đọc summary và exit 0 không có test | 1 PASS (kiểm thử parser) |
Tổng: 18 PASS, 0 FAIL (10 test mới, 8 regression).
## Giới hạn
Adapter .NET mới xác minh parser, chưa chạy bộ test VSTest thật; chưa tích hợp Cypress/Vitest/Spring Boot hay compiler Rattle thật. Không phục vụ code không tin cậy, không phải security sandbox. Cần restore dependency .NET riêng trước khi chạy adapter. Node test runner không đồng nghĩa Cypress. Kết quả test không phải chứng minh AnTT.
