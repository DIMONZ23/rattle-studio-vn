# Rattle Studio VN

**Trung tâm kiểm thử và kiểm chứng mã nguồn trên máy cá nhân.**

Rattle Studio VN là ứng dụng desktop-local có giao diện tiếng Việt chạy trong trình duyệt. Dự án tập trung vào một quy trình thống nhất: mở workspace, soạn thảo mã nguồn, chạy kiểm thử theo framework, kiểm chứng bằng proof engine, xem bằng chứng và lưu lịch sử trên máy. Người dùng giữ quyền kiểm soát mã nguồn và môi trường thực thi.

## Tính năng

| Module | Chức năng |
| --- | --- |
| Developer Workspace | Tạo project và file văn bản, chỉnh sửa UTF-8, lưu revision, lịch sử chỉnh sửa, phát hiện xung đột khi file thay đổi. |
| Framework Integration | Chạy test thật với Node.js, Python unittest, Vue/Vitest, Cypress E2E, .NET VSTest và Java Maven/JUnit. |
| Job Scheduler | Hàng đợi, tối đa hai job test đồng thời, timeout, hủy tác vụ, log có giới hạn và phân loại kết quả dựa trên bằng chứng. |
| Rattle Engine | Chứng minh thư viện Rattle với theorem và typing thực tế; kiểm chứng AnTT riêng; hiển thị fingerprint và phản ví dụ gốc. |
| Release & Installer | Bản Windows x64 self-contained, gói engine Linux x64/WSL riêng, kiểm checksum, cài theo phiên bản và nâng cấp không ghi đè workspace. |

Studio phân biệt **đạt**, **không đạt**, **bị chặn**, **chưa hoàn tất**, **hết thời gian** và **đã hủy**. Test đạt không đồng nghĩa với chương trình đã được chứng minh hình thức. Compiler đã cấu hình cũng không đồng nghĩa với proof đã thành công.

- [Kiểm chứng công thức toán học và bằng chứng](docs/formal-correctness.md)
- [Báo cáo module kiểm chứng công thức](docs/reports/formal-correctness.md)
- [Thuật toán vòng lặp và mẫu dự án](docs/formal-algorithms.md)
- [Báo cáo module thuật toán](docs/reports/formal-algorithms.md)
- [Đối chiếu công thức C#/JS/Python](docs/framework-conformance.md)
- [Báo cáo Runtime Conformance](docs/reports/framework-conformance.md)
- [Bằng chứng tổng hợp và replay](docs/contract-evidence.md)
- [Báo cáo Contract Evidence Replay](docs/reports/contract-evidence-replay.md)
- [Tái lập kiểm chứng và nghiệm thu bản đóng gói](docs/reproducible-verification.md)
- [Báo cáo nghiệm thu RC4](docs/reports/reproducible-verification.md)
- [Hợp đồng phép chia Euclid](docs/euclidean-contract.md)
- [Báo cáo nghiệm thu RC5 (31/12/2026)](docs/reports/euclidean-contract.md)
- [CLI kiểm chứng và replay](docs/cli-evidence.md)
- [Hợp đồng giao hai khoảng nửa mở](docs/interval-contract.md)
- [Kiểm chứng đa runtime và benchmark](docs/multiruntime-verification.md)
- [Hợp đồng phân bổ tài nguyên ưu tiên](docs/priority-allocation.md)
- [Báo cáo nghiệm thu RC6](docs/reports/cli-evidence.md)

## Kiến trúc

    Trình duyệt (Vue 3 / Vite / TypeScript)
                 │ HTTP localhost
    RattleStudio.Api (ASP.NET Core / .NET 10)
                 │
    RattleStudio.Core
        ├─ Workspace Editor / Revision History
        ├─ Job Scheduler / Framework Adapters
        ├─ AnTT Proof Engine
        └─ Rattle Proof Engine (Linux / WSL2)
                 │
    File, log và kết quả lưu trên máy

API chỉ bind loopback, kiểm tra Host/Origin và session riêng. Workspace được giới hạn trong thư mục tin cậy đã chọn. Không có dịch vụ cloud bắt buộc để chạy Studio; framework và Bazel có thể cần mạng để tải dependency lần đầu. Studio không phải sandbox thực thi mã không tin cậy.

## Cài đặt và sử dụng

### Bản Windows

**Tải và tái lập:** [GitHub Releases](https://github.com/DIMONZ23/rattle-studio-vn/releases) là nơi tải Windows ZIP và engine archive đã phát hành, kèm checksum. Nếu chưa có asset, sử dụng hướng dẫn phát triển từ mã nguồn phía dưới. Hai link "Source code (zip/tar.gz)" tự sinh của GitHub chỉ là snapshot nguồn, không phải bộ cài và không thay thế Git clone khi nghiệm thu. Để chạy lại gate, clone sạch tại commit đầy đủ đã được nghiệm thu; xem [quy trình bàn giao và tái lập](docs/release-handoff.md).

1. Lấy bộ cài đúng phiên bản và file SHA-256 đi kèm.
2. Giải nén vào thư mục riêng, đối chiếu checksum trước khi chạy.
3. Mở PowerShell trong thư mục đã giải nén:

       .\Verify-Package.ps1 -PackageRoot .
       .\Install.ps1

4. Chạy đường dẫn Start-Studio.ps1 mà installer in ra, hoặc chạy portable trực tiếp:

       .\Start-Studio.ps1 -Port 7215

5. Mở http://127.0.0.1:7215, tạo hoặc chọn project tin cậy, chọn adapter phù hợp và chạy test.

Không cần .NET SDK để mở bản Windows self-contained. Các adapter vẫn cần toolchain/dependency của project. Gói chứng minh Rattle/AnTT chạy riêng qua Linux x86-64 có AVX2 hoặc WSL2; không nhúng WSL, Bazel hoặc cache proof vào bộ cài Windows.

- [Hướng dẫn Windows, yêu cầu từng adapter và nâng cấp](packaging/README.md)
- [Hướng dẫn cài và cấu hình engine Rattle/AnTT](packaging/ENGINE-README.md)

### Phát triển từ mã nguồn

Yêu cầu: Git, .NET SDK theo [global.json](global.json), Node.js 22 và npm. Cài dependency theo lockfile của repository. Chưa cần engine để phát triển UI hoặc chạy các adapter framework.

    .\scripts\build-studio.ps1

Sau khi build, mở một phiên PowerShell mới, chọn thư mục workspace dành riêng cho dự án và dùng cổng chưa bị chiếm:

    $env:RATTLE_STUDIO_WORKSPACE_ROOT = (New-Item -ItemType Directory -Force .\artifacts\local-workspaces).FullName
    $env:RATTLE_STUDIO_PORT = '7215'
    dotnet .\artifacts\studio\RattleStudio.Api.dll

Nếu cổng 7215 đang được dùng, chọn cổng khác và mở URL tương ứng. Dừng bằng Ctrl+C. Không dùng hai phiên Studio cùng một workspace store. Để thử nghiệm, tạo workspace mẫu phép chia Euclid có sẵn trong Studio ([hướng dẫn](docs/euclidean-contract.md)); chỉ chép mã vào workspace từ nguồn tin cậy.

## Cấu trúc repository

| Thư mục | Nội dung |
| --- | --- |
| [frontend/](frontend/) | Giao diện Vue, trình soạn thảo, dashboard, E2E Chrome. |
| [src/RattleStudio.Api/](src/RattleStudio.Api/) | Local HTTP API và các endpoint kiểm thử/kiểm chứng. |
| [src/RattleStudio.Core/](src/RattleStudio.Core/) | Workspace, runner, scheduler, adapter, proof engine. |
| [tests/](tests/) | Unit, integration, HTTP, fixture độc lập, package và upgrade smoke. |
| [scripts/](scripts/) | Build, kiểm thử, benchmark và công cụ tạo/xác minh artifact. |
| [packaging/](packaging/) | Installer, launcher, hướng dẫn Windows và engine Linux. |
| [docs/](docs/) | Roadmap, tài liệu kỹ thuật và báo cáo kiểm tra theo module. |

## Kiểm thử và chất lượng

Chạy kiểm tra core và VSTest:

    .\scripts\test.ps1
    .\scripts\test-vstest.ps1

Các bài kiểm tra tích hợp thực tế và điều kiện môi trường được mô tả tại:

- [Framework Integration](docs/reports/framework-integration.md)
- [Rattle Engine](docs/rattle-engine.md)
- [Portable Toolchain Release](docs/reports/portable-toolchain-release.md)

[Báo cáo nghiệm thu RC13 ngày 31/12/2026](docs/reports/verification-campaign.md):

| Phạm vi | Kết quả |
| --- | ---: |
| Hồi quy đầy đủ (gồm 19 Chrome E2E) | 493/493 PASS |
| Package Windows RC13 | 75/75 PASS |
| Nâng cấp RC2 → RC13, restart | 16/16 PASS |

Các nhóm nghiệm thu có kiểm tra lặp lại, không cộng thành số test duy nhất. Candidate đã kiểm tra trên máy phát triển; chưa kiểm tra Windows OS sạch trên máy khác và chưa phát hành bộ cài. Chưa tuyên bố Microsoft.Testing.Platform, mọi phiên bản framework hoặc thực thi toàn bộ chương trình là đã được kiểm chứng.

## Quy trình phát triển

- Tạo nhánh feature từ dev mới nhất cho mỗi module lớn, giữ các nhánh đã hoàn thành.
- Kiểm thử thực tế và viết báo cáo trước khi merge vào dev.
- Bản phát hành chốt theo commit được kiểm chứng, checksum và ghi chú giới hạn hỗ trợ.

Xem [Roadmap](docs/ROADMAP.md) và [báo cáo các module](docs/reports/).

## Thành phần bên ngoài và ghi nhận

Phần ứng dụng, API, Workspace, bộ điều phối, adapter, UI và installer được triển khai trong repository Rattle Studio VN. Engine chứng minh sử dụng compiler Rattle và checker AnTT từ nguồn upstream đã ghim tại commit [3237c1496bb7566637d2bacf51c67d8c984d4e56](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56), giữ nguyên cú pháp ngôn ngữ gốc.

Engine được build và đối chiếu Stage4/Stage5, đóng gói độc lập cùng giấy phép và thông báo bản quyền gốc trong artifact. Không nhận là sở hữu compiler upstream. Rattle vẫn là công cụ nghiên cứu; kết quả proof có phạm vi cụ thể, không phải chứng nhận toàn bộ chương trình hoặc bảo mật của compiler.
