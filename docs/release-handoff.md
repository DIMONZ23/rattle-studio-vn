# Hướng dẫn bàn giao bản phát hành

## Ba cách lấy dự án (không thay thế cho nhau)

1. **Cài ứng dụng**: Khi có bản phát hành, tải đúng asset Windows `RattleStudioVN-<version>-win-x64.zip` và engine riêng `RattleEngineVN-linux-x64.tar.gz` trong [GitHub Releases](https://github.com/DIMONZ23/rattle-studio-vn/releases). So sánh SHA-256 với `SHA256SUMS`; xem [cài đặt Windows](../packaging/README.md) và [engine Linux/WSL](../packaging/ENGINE-README.md). Engine và Windows ZIP không phải một file.
2. **Đọc mã nguồn**: GitHub tạo thêm "Source code (zip)" và "Source code (tar.gz)" cho tag. Đây là snapshot mã nguồn; không có lịch sử Git, không phải bộ cài.
3. **Tái lập nghiệm thu**: Dùng Git clone sạch tại đầy đủ commit được ghi trong release notes. Không dùng source snapshot để chạy gate cần Git.

## Chuẩn bị môi trường tái lập

- Windows x64, PowerShell 7, Git, .NET SDK từ [global.json](../global.json), .NET 10 runtime mục tiêu 10.0.16, Node.js 22/npm, Python 3.12, Chrome, Java/Maven cho fixture tương ứng.
- Linux x86-64 có AVX2 hoặc WSL2, engine Rattle/AnTT đã xác minh chính xác SHA và upstream pin; thiết lập theo [engine guide](../packaging/ENGINE-README.md). Thiết lập biến môi trường **chỉ trong phiên terminal**, bao gồm các biến RATTLE_STUDIO_ANTT_EXECUTABLE, RATTLE_STUDIO_RATTLE_ROOT, RATTLE_STUDIO_BAZEL_EXECUTABLE, RATTLE_STUDIO_RATTLE_SHA256, RATTLE_STUDIO_RATTLE_STAGE, RATTLE_STUDIO_MAVEN_HOME, RATTLE_STUDIO_MAVEN_REPOSITORY; khi dùng WSL/cached toolchain, đặt thêm tên distro, user và cache theo tài liệu engine. Không chạy song song nhiều proof.
- Tải dependency theo lockfile; cung cấp một Windows archive phiên bản trước đã xác minh để thử nâng cấp, không dùng dữ liệu người dùng làm fixture. Tài nguyên, version engine và OS cần được ghi rõ trong nghiệm thu.

```powershell
git clone https://github.com/DIMONZ23/rattle-studio-vn.git
cd rattle-studio-vn
git checkout --detach <FULL_TESTED_COMMIT>
git status --porcelain
# Dùng giá trị thực tế, không nhập nguyên placeholder.
.\scripts\Test-ReleaseCandidate.ps1 -Version '<candidate-version>' -EngineArchive '<verified-engine-archive>' -PreviousArchive '<verified-prior-windows-archive>'
```

Gate chạy hồi quy, build bộ cài, thử proof thật và upgrade/restart. Nó yêu cầu checkout sạch, package mới chưa tồn tại và đầy đủ engine/dependency. Kết quả và manifest nằm trong thư mục artifacts của lần chạy. Nếu thiếu công cụ hoặc gate thất bại, không phát hành.

## Handoff tự kiểm tra (không publish)

`Test-ReleaseCandidate.ps1` gọi công cụ local sau khi các gate thành công. Có thể kiểm tra lại độc lập từ cùng checkout sạch:

```powershell
python scripts/prepare-release-handoff.py --acceptance-dir '<acceptance-folder>' --windows-zip '<windows-zip>' --engine-archive '<engine-tar.gz>' --out '<new-output-directory>'
```

Công cụ không tạo tag, không upload và không chạy lại proof. Nó đối chiếu HEAD sạch, schema/count/nhóm test, package và upgrade log, evidence ID thực tế, file inventory/byte SHA của ZIP, manifest/engine reference và engine archive (bao gồm pinned binary/attribution). Hai archive phải có sidecar .sha256 hợp lệ. Báo cáo xuất ra (không ghi đè) gồm:

- SHA256SUMS: hai digest của asset chính.
- RELEASE-NOTES.md: hướng dẫn dùng và tái lập, commit cố định, số liệu gate, giới hạn nghiệm thu.
- release-handoff.json: metadata đã kiểm tra; không bao gồm đường dẫn local, token hoặc log gốc.

Handoff là kiểm tra nhất quán của dữ liệu nghiệm thu local, **không phải chữ ký mật mã hoặc chứng nhận nguồn gốc**. Test giả lập giúp phát hiện tamper và lỗi cấu trúc; gate thật vẫn bắt buộc. Proof Rattle của model và đối chiếu miền hữu hạn 3 runtime không chứng minh toàn bộ mã ngoại ngữ.

## Trước khi công bố bản phát hành

1. Chốt nội dung README/tài liệu và source trước gate. Nếu đổi source sau gate, build và nghiệm thu lại exact commit. Không dùng tag của commit báo cáo ứng viên khi manifest ghi commit khác.
2. Chỉ tạo tag dự kiến trong handoff trỏ đúng commit đã nghiệm thu. Đối chiếu tag resolved commit, manifest, acceptance/handoff commit. Không force-push hoặc đổi tag cũ.
3. Kiểm tra danh sách upload: Windows ZIP, engine archive, SHA256SUMS; nếu cần release-handoff.json đã xem nội dung. Dùng RELEASE-NOTES.md trên release page. Không upload log gốc, workspace, file config người dùng, token, dữ liệu công ty hoặc cache.
4. Sau upload, kiểm lại digest asset thực sự tải xuống và commit của remote tag. Kiểm tra trang release mở được từ ngoài. Hướng dẫn phải dùng link commit cố định.
5. Ghi số liệu/giới hạn thực tế trong release notes, không sửa source sau khi đã chốt tag. Hiện nghiệm thu trên máy phát triển, chưa kiểm tra Windows sạch thứ hai hoặc GitHub-hosted workflow. Không tuyên bố đã kiểm chứng toàn bộ chương trình.

Nguồn tham khảo: [GitHub source code archives](https://docs.github.com/en/repositories/working-with-files/using-files/downloading-source-code-archives), [permanent links](https://docs.github.com/en/repositories/working-with-files/using-files/getting-permanent-links-to-files).
