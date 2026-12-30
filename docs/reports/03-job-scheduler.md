# Module 03 — Job Scheduler
Ngày: 30/12/2026 (ICT)
Nhánh: feature/03-job-scheduler, tách từ dev đã đồng bộ.
## Nội dung
- Hàng đợi bounded, số worker cấu hình, mặc định 2; không khởi tạo quá số tác vụ đồng thời.
- Trạng thái queued/running/finished, cancellation khi đang chờ hoặc đang chạy, kết quả adapter và log thực thi.
- Giới hạn số bản ghi, chỉ loại lịch sử đã hoàn tất; từ chối khi queue đầy.
- Lỗi hạ tầng được đánh dấu Blocked, không được tính PASS.
## Kiểm thử
Lệnh: dotnet run --project tests/RattleStudio.Core.Tests/RattleStudio.Core.Tests.csproj -c Release
| Test | Kết quả |
|---|---|
| Hồi quy 01/02 | 18 PASS |
| Scheduler chạy Node test thật qua adapter | PASS |
| Queue đầy và 1 worker (executor kiểm soát) | PASS |
| Hủy queued/running (executor kiểm soát) | PASS |
| Giới hạn song song 2 job (executor kiểm soát) | PASS |
| Lỗi executor không thành PASS | PASS |
| Giới hạn lịch sử hoàn tất | PASS |
Tổng 24 PASS, 0 FAIL (6 test mới + 18 regression).
## Giới hạn
Các test concurrency dùng executor kiểm soát để tái hiện hàng đợi một cách xác định, không phải benchmark hiệu năng Rattle. Chạy Node thật xác nhận tích hợp. Chưa có ASP.NET API, cache, CPU/memory profiling hoặc proof engine Rattle thật. Không phải sandbox để chạy code không tin cậy.
