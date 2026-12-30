# Release & Installer — candidate report (30/12/2026)

## Phần đã triển khai
- Nâng Studio C# từ .NET 8 (hết hỗ trợ 10/11/2026) lên .NET 10 LTS, SDK 10.0.405 và runtime 10.0.16. SDK được tải từ Microsoft và kiểm SHA512 theo release metadata, cài riêng cho Rattle, không đổi PATH hệ thống hay repo NAM.
- Đóng ZIP self-contained Windows x64; manifest bind exact Git commit, version, RID, runtime, per-file SHA256+size, engineBundled=false và ZIP SHA256 sidecar.
- Cài version riêng theo người dùng, giữ workspaces/history tách ra; từ chối ghi đè version cũ và kiểm manifest trước/sau copy. Không thêm registry, PATH hay cần admin. Launcher localhost có cổng chọn được.
- Tệp ZIP chỉ chứa app/installer/hướng dẫn, không đưa workspace, history, credentials hoặc upstream toolchain chưa kiểm chứng lên repo.

## Candidate đã thử
- Commit chương trình và installer: `993478fe60567b06f14f27c1c05bc54d8177ea66`.
- File `RattleStudioVN-0.2.0-preview.1-win-x64.zip` 50,392,089 bytes; SHA256 `04cf55ecc73e67098a43c1f224bbd33886ce6aee2c4877f845911b6135187700`; 352 file trong manifest.
- **108/108** regression trên SDK 10.0.405, bao gồm VSTest fixture net10, framework thật, HTTP và Chrome.
- **19/19** package smoke: ZIP digest; manifest; extra/tampered file từ chối; version install và reinstall không ghi đè; launcher chạy với PATH không có SDK; UI/API thật; không tự báo engine sẵn sàng; thiếu Node được báo Blocked; tạo project/file tiếng Việt, bảo vệ session, restart giữ file/revision/history/job.
- Đây là kiểm thử cài tách biệt trên PC09, **không phải clean Windows OS**. Không được suy ra offline install hay hỗ trợ máy chưa có runtime adapter.
- .NET self-contained không bao gồm WSL/Ubuntu/AnTT/Rattle hay Node/Python/JDK/Maven. Chỉ chạy kiểm thử với dependency framework phù hợp trên máy.

## Gate còn lại
1. Engine phải thật sự proof positive/wrong postcondition, bootstrap Stage4/5 bằng nhau, xác minh final engine SHA/pin và tích hợp cùng phiên bản Studio cuối.
2. Build candidate **từ đúng commit đã tích hợp**, chạy lại full regression và 19 package smoke (thêm engine artifact/real proof smoke). Kiểm trên Windows sạch được hỗ trợ, không SDK/Studio cũ; nếu không có máy sạch, ghi rõ giới hạn và không tự gọi final gate đã qua.
3. Chỉ ngày 05/01 sau gate mới merge/tag version chính xác vào main, không tạo tag tự động từ default branch. Nếu dùng GitHub CLI, tạo tag trên commit đã test, xác minh remote tag, dùng `--verify-tag` khi tạo release. Đối chiếu digest asset hoặc tải lại từ repo riêng đã autorizied để hash. Không coi draft/prerelease là latest full release.
4. Candidate hiện chưa phải release cuối và không công bố thêm tag hoặc asset công khai.

Nguồn: [Microsoft .NET support policy](https://dotnet.microsoft.com/en-us/platform/support/policy), [SDK 10 download](https://dotnet.microsoft.com/en-us/download/dotnet/10.0), [GitHub CLI release create](https://cli.github.com/manual/gh_release_create).


## Kiểm tra bổ sung mức sẵn sàng trên máy đích (30/12)
- README bộ cài phân biệt Studio self-contained và dependency runtime/runner riêng của 6 adapter; .NET VSTest single-project được xác minh, không khẳng định MTP. Cypress package không đồng nghĩa có binary; version thử thực tế 15.8.1 + Electron 37.6.0.
- Smoke mới: package Cypress 15.8.1 có sẵn, cache rỗng riêng không có executable. API nhận kết quả Blocked, lý do "Cypress executable not found", không có tổng/fail assertion. 2/2 kiểm tra PASS trên build nội bộ engine ở commit 39b2230; không sửa cache chính.
- Chạy lại ZIP preview.2 đã phát hành nội bộ (dev 08477c3, SHA256 a23ce7e0fa73d1f6b1412b51f26c56078a78c58d5cc9b87d52775790a7f07b8f): 20/20 package checks PASS (19 trước + SDK thiếu báo Blocked). Không thay đổi ZIP cũ; kiểm tra lại từ commit cuối khi dựng candidate mới.
- Vẫn chưa kiểm tra clean Windows OS, chưa xác nhận final compiler hay MTP. Không cộng các lượt chạy trùng vào tổng regression.


## Kiểm tra Unicode đường dẫn và log trên Windows (30/12)
- Bản preview.2 08477c3 tái hiện lỗi CP932: Node thực sự chạy thành công trong thư mục Bản thử Studio / Dự án mẫu, nhưng log UTF-8 bị biến thành ký tự sai. Đây là lỗi hiển thị log, không phải lỗi assertion hay lỗi tên thư mục.
- ProcessRunner đặt encoding UTF-8 rõ ràng cho cả stdout/stderr; Python unittest chạy với -X utf8; Maven launcher đã có -Dfile.encoding=UTF-8. Giữ nguyên chuỗi chẩn đoán gốc; không dịch hoặc thay đổi mã nguồn Rattle, không đổi code page toàn máy.
- Core 53/53 PASS, trong đó có child process phát byte UTF-8 riêng cho từng luồng. ZIP test nội bộ 0.2.0-test.utf8 commit 39e257157d933c5c190a224b9c3980420e5aca3f, SHA256 7819fed87acf7a853d6714ece1fa74c6cfb9336a7cc063300782e7b6ee2f01aa: **25/25** package checks PASS, gồm đường dẫn Unicode, Node PASS/FAIL và hai sentinel tiếng Việt/Nhật giữ nguyên qua API (TAP thu cả hai thành output). Không thay thế preview.2. Chrome headless kiểm tra thêm 1/1 PASS trên frontend của chính gói test, hiển thị nguyên văn hai sentinel và trạng thái Việt hóa. Kiểm tra Windows sạch và bằng final compiler vẫn chưa hoàn tất.
