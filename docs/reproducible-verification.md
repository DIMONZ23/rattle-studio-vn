# Tái lập kiểm chứng và nghiệm thu bản đóng gói

## Định danh nguồn

Mỗi proof và runtime test băm byte mã nguồn thực tế, không bỏ qua CRLF/LF. Git có thể thay đổi kết thúc dòng trong checkout Windows; vì vậy các fixture được nhúng trong hợp đồng Rattle/JS/Python/C# dùng LF bắt buộc. File C# chứa raw string harness được áp dụng cùng quy tắc để SHA harness không phụ thuộc CRLF/LF của checkout. `tests/source_identity_smoke.py` so sánh 19 file với nội dung Git index và xuất riêng từng file qua hai cấu hình core.autocrlf=true/false, tổng 57 kiểm tra. Người dùng vẫn có thể sửa source của mình; thay đổi byte bất kỳ tiếp tục làm thay đổi bằng chứng.

Không khẳng định ZIP giống từng byte qua hai máy. Bằng chứng chỉ có thể tái lập khi các định danh source, proof, compiler, harness, output và runtime tương ứng giống nhau.

## Chạy full regression

Chuẩn bị .NET SDK theo global.json, Node, Python, JDK/Maven (biến RATTLE_STUDIO_MAVEN_HOME, RATTLE_STUDIO_MAVEN_REPOSITORY), Cypress binary đúng phiên bản đã cài và Chrome. Cấu hình Rattle final và AnTT bằng biến phiên chạy theo [hướng dẫn engine](../packaging/ENGINE-README.md). Chỉ chạy trên checkout của Studio, không trỏ vào source nghiệp vụ.

    .\scripts\Test-FullRegression.ps1

Runner không cài SDK/engine/Cypress binary toàn hệ thống. Nó chỉ chạy npm ci trong fixture và frontend của checkout, các test local tách biệt, thêm thư mục artifacts mới cho mỗi lượt. Cổng Chrome được chọn tự động, không sử dụng app đang chạy của người dùng; không tái sử dụng server. Điểm chặn: thiếu toolchain, số kiểm tra không khớp, exit khác 0, Chrome skip/flaky, thiếu bằng chứng mới. Hồi quy hiện có 476 kiểm tra: 57 định danh + 419 regression (gồm 54 kiểm tra CLI và portable API, 14 kiểm tra đa runtime và 25 kiểm tra phân bổ). summary.json ghi commit và dirty flag; kết quả dirty checkout chỉ là nghiệm thu phát triển.

## Nghiệm thu candidate từ commit sạch

    .\scripts\Test-ReleaseCandidate.ps1 -Version 0.2.0-rc.4 -EngineArchive <engine.tar.gz> -PreviousArchive <previous.zip>

Mỗi lần phải dùng version mới, không ghi đè artifact cũ. Runner bắt buộc checkout sạch, thực thi full regression, build ZIP từ đúng commit, xác minh checksum và cài vào thư mục cô lập, chạy proof thực trên app đã cài. Evidence ID từ JavaScript ở package phải giống ID do lần chạy source cùng commit tạo ra; runtime Python và C# cũng chạy thật. Kiểm tra mutant và model thay đổi, nâng cấp/khởi động lại từ bản trước. Kỳ vọng hiện tại 73 package (gồm kiểm tra CLI và batch đa runtime) và 16 upgrade. acceptance.json chỉ được tạo khi đầy đủ tất cả điều kiện. Không tự publish lên GitHub.

Nếu công bố bản này, chỉ công bố artifact và checksum từ commit đã nghiệm thu, không công bố raw log, workspace, source nghiệp vụ, đường dẫn cá nhân hay token. Không mặc định Windows sạch trên máy thứ hai đã được thử.
