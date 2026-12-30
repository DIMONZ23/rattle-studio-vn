# Rattle Studio VN — bản cài Windows local (candidate)

Bộ cài self-contained cho Windows x64; không cần cài .NET SDK để mở Studio.
Đây là **bản candidate**, không phải bản release cuối cùng, không chứa Rattle/AnTT WSL toolchain.
Các adapter cần runtime/dependency riêng của dự án: Node.js/npm, Python, .NET SDK,
Cypress binary, Vitest và JDK/Maven. Formal engine chỉ được đánh dấu sẵn sàng sau khi được cấu hình và kiểm chứng.

## Cài và mở
1. Giải nén ZIP vào thư mục riêng; đối chiếu SHA-256 ZIP từ nguồn phát hành mà anh tin cậy.
2. PowerShell: `.\Verify-Package.ps1 -PackageRoot .`
3. PowerShell: `.\Install.ps1` (không yêu cầu admin, không sửa PATH/registry).
4. Dùng đường dẫn Start mà installer in ra; mặc định cổng 7215. Chọn `-Port 7217` nếu 7215 đang dùng.
5. Mở trình duyệt tại localhost theo dòng thông báo. Ctrl+C để dừng. Có thể chạy portable trực tiếp bằng `.\Start-Studio.ps1`.

Mỗi version nằm trong thư mục versions; không ghi đè version đã có. Các file đã lưu và history nằm trong workspaces riêng;
không xóa workspaces khi thay phiên bản. Gỡ bằng cách dừng phiên bản và tự xóa chính xác thư mục version nếu muốn, giữ dữ liệu.
Không bỏ qua chính sách thực thi PowerShell của máy hay chạy trình cài không rõ nguồn gốc. Hash manifest là kiểm tra toàn vẹn, không phải chữ ký.
Bản cài hiện không gồm WSL/Ubuntu, Rattle compiler hay AnTT. Khi có engine đã kiểm chứng, cấu hình executable đúng theo tài liệu Engine.
