# Module 04 — VSTest integration thật
Ngày: 30/12/2026 (ICT)
Nhánh: feature/04-vstest-integration (từ dev mới nhất).
## Nội dung
- Hai project xUnit tối thiểu được tạo từ template .NET 8, khóa dependency bằng packages.lock.json.
- Kiểm thử end-to-end adapter dotnet-test bằng VSTest thực tế. Fixture negative cố ý assertion sai, chỉ được gọi trong script kiểm chứng adapter.
- Thêm script PowerShell/Bash có restore --locked-mode. Không kết nối dữ liệu NAM.
## Bằng chứng chạy thực tế
| Fixture | Verdict mong muốn | Actual | Exit code | Tổng / Pass / Fail |
|---|---|---|---|---|
| vstest-positive | Passed | Passed | 0 | 1 / 1 / 0 |
| vstest-negative (cố ý sai) | Failed | Failed | 1 | 1 / 0 / 1 |
VSTest phiên bản 17.9.0, .NET 8.0.200. Test sai cố ý bị phát hiện đúng; 2/2 test integration của adapter PASS, không biến lỗi fixture thành PASS của chương trình.
## Hồi quy
Core 24/24 PASS; integration 2/2 PASS. Tổng 26 kiểm tra của Studio (không phải 26 proof).
## Giới hạn
Chỉ xác minh single-project VSTest hiện tại, chưa tổng hợp solution nhiều project và chưa hỗ trợ mọi phiên bản output. Chưa có Rattle formal verification.
