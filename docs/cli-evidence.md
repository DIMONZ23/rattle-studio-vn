# CLI kiểm chứng và replay

CLI được tích hợp vào executable Studio, không cần cài thêm Python hoặc .NET SDK cho **client** khi dùng bản Windows self-contained. Server Studio phải đang chạy trong một phiên riêng, dùng workspace tin cậy và đã cấu hình Rattle/AnTT cùng runtime cần kiểm tra. Không cần mở trình duyệt.

Ví dụ với workspace mẫu tên `division`, đã tạo từ template phép chia Euclid. Chạy từ thư mục phiên bản đã cài:

    .\app\RattleStudio.Api.exe --cli verify --workspace division --language javascript --contract euclidean-divrem-u8-v1 --port 7215 --out division-evidence.json
    .\app\RattleStudio.Api.exe --cli inspect --evidence division-evidence.json
    .\app\RattleStudio.Api.exe --cli replay --workspace division --evidence division-evidence.json --port 7215

Từ source dùng `dotnet <đường-dẫn-RattleStudio.Api.dll> --cli ...` thay executable. Chọn đúng cổng của server. Hợp đồng cộng `iterative-add-u8-v1`, hợp đồng chia `euclidean-divrem-u8-v1`; runtime `javascript`, `python`, `csharp`. `--cli help` liệt kê tham số.

- Verify thực thi proof và test đủ miền giá trị qua local API, xuất JSON nhỏ chỉ khi kết quả đầy đủ; chỉ tạo file mới, không ghi đè.
- Inspect kiểm tra schema, miền giá trị và SHA-256 của identity, không chạy proof. IntegrityMatchedOnly không phải chứng nhận khoa học hoặc chữ ký.
- Replay đọc identity, tự chọn đúng contract/runtime, chạy lại proof + runtime mới, yêu cầu Evidence ID trùng. Nếu chỉ sửa comment nguồn vẫn có thể khác ID.
- CLI chỉ gọi IPv4 loopback, không proxy, không theo redirect, không nhận URL bên ngoài, không xuất session token hay đường dẫn tạm/log. Bản ghi chứa hash và định danh runtime; kiểm tra quyền chia sẻ trước khi gửi. Không chạy mã workspace không tin cậy.

## CI exit codes

| Code | Ý nghĩa |
| --- | --- |
| 0 | Verify: proof tham chiếu + runtime khớp; replay: Matched; inspect: chỉ toàn vẹn |
| 2 | Tham số không hợp lệ |
| 3 | Runtime mismatch hoặc replay khác ID |
| 4 | Chưa xác lập kết quả: thiếu server/engine, model không khớp, busy, nguồn thay đổi, hủy hoặc lỗi giao thức |
| 5 | File evidence không hợp lệ hoặc không ghi được output |

Các lệnh (ngoại trừ help) xuất một JSON gồm status, exitCode, evidenceId và counterexample nếu có. CI cần dùng exit code verify/replay, không dùng inspect để kết luận proof đã chạy. Proof chỉ áp dụng model Rattle, runtime ngoài Rattle là kiểm tra hữu hạn độc lập, không phải proof tương đương chương trình.
