# Developer Workspace — báo cáo module

## Chức năng
- Tạo dự án rỗng dưới thư mục tin cậy; chọn và duyệt file mã nguồn UTF-8, tạo file mới trong thư mục có sẵn, chỉnh sửa và lưu trực tiếp trên đĩa.
- Revision SHA-256 theo bytes thực tế; xung đột HTTP 409 khi tab hoặc tiến trình ngoài Studio đã sửa file trước lần lưu. Giao diện giữ bản nháp, chỉ bỏ khi người dùng xác nhận. Giữ UTF-8 BOM và CRLF đồng nhất; tạo file mới không ghi đè file đã tồn tại.
- File tạm cùng thư mục/volume. Không truy cập path traversal, linked files, thư mục ẩn hoặc generated; danh sách giới hạn 1.000 file, 10.000 mục duyệt, độ sâu 12, file tối đa 1 MiB.
- Lịch sử revision được lưu cục bộ (metadata hash/ngày/bytes, không phải bản sao phục hồi toàn bộ file). Lịch sử job đã hoàn thành gồm kết quả và log có giới hạn, 100 job gần nhất. Lock độc quyền ngăn 2 instance cùng cập nhật history. Nếu history hỏng hoặc không ghi được, báo không khả dụng, không tự xóa.
- Không thêm quyền thực thi lệnh tùy ý, các API editor dùng session localhost hiện hữu. Không đụng dữ liệu NAM.

## Kiểm thử
- Core 32 kiểm tra: 24 hồi quy + 8 Workspace thực tế.
- VSTest 2 kiểm tra tích hợp thật (fixture cố ý FAIL phải được phân loại Failed).
- API 17 kiểm tra hồi quy.
- Workspace API 24 kiểm tra thực tế: UTF-8, revision, tạo dự án/file, HTTP409, server restart giữ hash và file history, job Node.js đã hoàn thành được phục hồi không chạy lại, instance thứ hai không ghi đè, history hỏng báo unavailable.
- Playwright Chrome 4 kịch bản thật: 3 hồi quy và 1 kịch bản mở hai tab, thay đổi ngoài ứng dụng, bản nháp giữ nguyên, file trên đĩa được đối chiếu.
- Build .NET 0 warning/error, TypeScript typecheck và Vue production build thành công. Trước merge ngày 30/12/2026: 79/79 PASS, 0 FAIL, 0 skipped.

## Giới hạn
- Trình soạn thảo văn bản, chưa phải IDE đầy đủ (không LSP/debugger, không đổi tên/xóa file hay quản lý Git từ UI). Không khôi phục job đang chạy sau khi tiến trình dừng.
- Lưu file và history là hai thao tác riêng; không cam kết transaction xuyên tiến trình, không ngăn tiến trình ngoài Studio sửa ngay tại thời điểm giữa kiểm tra hash và thay file. Không phải sandbox chống chương trình độc hại; chỉ chọn workspace tin cậy.
- Log job có thể chứa nội dung đầu ra công cụ; lưu dưới root local, không gửi lên cloud. Không commit thư mục history, fixtures phát sinh hoặc credentials.
- Formal proof không thuộc phạm vi module này; trạng thái Rattle vẫn unavailable cho bản nền tảng cho tới khi module Engine qua kiểm chứng thực tế.

## Chạy kiểm thử
```powershell
dotnet run --project tests/RattleStudio.Core.Tests -c Release
.\scripts\test-vstest.ps1
dotnet build src/RattleStudio.Api -c Release
python tests/api_smoke.py
python tests/workspace_smoke.py
cd frontend
npm ci
npm run typecheck
npm run build
cd ..
dotnet publish src/RattleStudio.Api -c Release -o artifacts/studio
cd frontend
npm run test:e2e
```
Playwright tự tạo bản sao fixture dưới artifacts, cổng 7228. Preview của người dùng tại 7215 không được dừng hay ghi đè.
