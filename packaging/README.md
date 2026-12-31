# Rattle Studio VN — bản cài Windows local (candidate)

Bộ cài self-contained cho Windows x64; không cần cài .NET SDK để mở Studio.
Đây là **bản candidate**, không phải bản release cuối cùng, không chứa Rattle/AnTT WSL toolchain.
Các adapter cần runtime/dependency riêng của dự án: Node.js/npm, Python, .NET SDK,
Cypress binary, Vitest và JDK/Maven. Formal engine chỉ được đánh dấu sẵn sàng sau khi được cấu hình và kiểm chứng.

Nếu manifest.json có engineArtifact, bộ cài này tham chiếu gói engine Linux x64 riêng đã xác minh SHA-256 (compiler/AnTT/upstream pin). Đọc ENGINE-README.md và lấy đúng archive + sidecar theo thông tin manifest. Studio vẫn không tự cài WSL hoặc Bazel; không nhầm gói tham chiếu với engine nhúng sẵn.

## Mức sẵn sàng kiểm thử trên từng máy

Mở được Studio không đồng nghĩa với chạy được test của mọi framework. Bộ cài chỉ chứa ứng dụng; không cài hoặc tự thay đổi dependency của workspace. Chọn adapter, chuẩn bị toolchain theo lockfile của dự án rồi chạy một test thực tế. Môi trường kiểm chứng dưới đây là PC09, không phải cam kết hỗ trợ mọi phiên bản.

| Adapter có trong Studio | Cần chuẩn bị trên máy đích | Phạm vi đã kiểm chứng |
| --- | --- | --- |
| Node test | Node.js tương thích, dependency của workspace | Node 22, native node:test |
| Python unittest | Python tương thích, dependency dự án | Python unittest discover |
| .NET VSTest | SDK mà global.json chọn, restore package trước khi chạy | xUnit/VSTest trên .NET 10, một project; không xác nhận Microsoft.Testing.Platform (MTP) hoặc tổng hợp nhiều project |
| Vue/Vitest | Node/npm và dependency dự án, bao gồm Vitest | Vue 3.5.48, Vitest 5.1.2, Node 22.23.5 |
| Cypress E2E | Node/npm, package Cypress **và binary đúng phiên bản**, trình duyệt tương thích | Cypress 15.8.1 + Electron 37.6.0; không xác nhận cache 15.21.1 |
| Java Maven | JDK phù hợp, Maven và dependency đã restore | Maven 3.10.3 + JDK 11, Surefire single-module |

Cypress: kiểm tra bằng lệnh CLI của package đã cài trong workspace, ví dụ trên Windows: node_modules\.bin\cypress.cmd version và node_modules\.bin\cypress.cmd verify. Phát hiện package không chứng minh binary tồn tại; lỗi khởi động/missing binary không phải là assertion sai. Không xóa cache đang dùng hoặc cài binary ngoài yêu cầu của dự án. [Tài liệu Cypress](https://docs.cypress.io/app/references/command-line).

.NET: kiểm tra dotnet --version từ workspace, SDK trong global.json và runner mà dự án thực sự chọn. Adapter hiện dùng dotnet test theo VSTest, không tự đổi global.json để chuyển từ MTP sang VSTest. [Tài liệu dotnet test](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-test).

Log gốc được đọc theo UTF-8 để giữ tiếng Việt/Nhật. Với công cụ bên ngoài, cấu hình đầu ra UTF-8 theo tài liệu của công cụ; không đổi code page toàn máy. Studio không dịch đè lên log gốc.

Chỉ gọi **Passed** khi đã có kết quả kiểm thử thực tế và số đếm hợp lệ. Thiếu toolchain/khởi động không thành công phải xem log và coi là chưa có kết quả test; không chuyển sang PASS hoặc kết luận assertion lỗi chỉ vì exit code khác 0. MTP, multi-module chưa hỗ trợ đầy đủ là ngoài phạm vi kiểm chứng. Test phần mềm không phải formal proof.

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

## CLI kiểm chứng (không cần mở trình duyệt)

Sau khi mở server Studio với engine đã cấu hình, chạy executable của phiên bản cài trong terminal khác:

    .\app\RattleStudio.Api.exe --cli help
    .\app\RattleStudio.Api.exe --cli verify --workspace division --language javascript --contract euclidean-divrem-u8-v1 --port 7215 --out division-evidence.json
    .\app\RattleStudio.Api.exe --cli replay --workspace division --evidence division-evidence.json --port 7215

Chỉ dùng workspace tin cậy có model và implementation hợp lệ. Client không cần SDK, server vẫn cần toolchain đúng. Verify/replay exit 0 khi kết quả đã xác lập và khớp; inspect chỉ kiểm tra toàn vẹn JSON. Không ghi đè evidence, không chứa token hoặc đường dẫn log tạm.

## Nâng cấp và sao lưu
Các version nằm riêng dưới versions; dữ liệu dự án, revision và lịch sử job nằm trong workspaces của cùng InstallRoot. Trước khi mở version mới, dừng Studio cũ và sao lưu nguyên thư mục workspaces (bao gồm các thư mục metadata ẩn) sang vị trí khác. Không dùng đồng thời hai version cùng một store; bản rollback là cả version cũ và bản sao dữ liệu trước nâng cấp, không chỉ file executable. Nếu preview dùng WorkspaceRoot riêng, bản cài mới chỉ đọc lại dữ liệu đó khi chọn đúng đường dẫn WorkspaceRoot hoặc sao chép nguyên thư mục vào store mới khi Studio đã dừng.

Lịch sử chỉ lưu job đã kết thúc. Nếu Studio bị tắt đột ngột, job đang chạy không được phục hồi thành PASS/FAIL hoặc tự chạy lại; hãy chạy lại và xác nhận kết quả mới. Dữ liệu proof đang xử lý không phải kết quả đã chứng minh.
