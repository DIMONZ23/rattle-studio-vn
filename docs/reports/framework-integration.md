# Framework Integration — báo cáo module

## Phạm vi
Studio hỗ trợ 6 adapter kiểm thử local: Node.js built-in test, Python unittest, .NET VSTest, Vue/Vitest, Cypress E2E và Java Maven/Surefire. Đây là kiểm thử phần mềm, không phải formal proof. Không tự cài package của workspace người dùng; hãy cài dependency đã khóa theo project.

### Adapter mới
- **Vitest:** chạy CLI từ dependency của workspace, `run --reporter=json --outputFile=<file mới duy nhất> --passWithNoTests --maxWorkers=2`. Đọc JSON mới và đối chiếu số assertion + các trạng thái thực tế. Không dùng file báo cáo cũ, không đánh PASS khi không có test; ghi tên test và đường dẫn artifact local. Thử với Vitest 5.1.2, Vue 3.5.48, Vue Test Utils 2.6.0, jsdom 31.3.0 và Node 22.23.5.
- **Cypress:** gọi Cypress Node Module API với `testingType=e2e`, local headless, `record:false`. Dùng số lượng structured results, phân biệt spec error/startup, không có spec, assertion failure, pending/skipped. Lưu summary JSON mới với native spec/title/state; không sao chép toàn bộ config/env. Thử Cypress 15.8.1 + Electron 37.6.0 (binary cache 15.21.1 có manifest thiếu nên không dùng hoặc sửa cache đó).
- **Maven:** chạy Maven Surefire single-module, phân loại từ aggregate của **lần chạy hiện tại**, không đọc XML report cũ để quyết định PASS. Report suffix riêng mỗi job; giữ native XML tại target/surefire-reports. Không suy tổng multi-module từ một summary. Thử Maven 3.10.3 (SHA512 kiểm từ Apache), JDK 11.0.16.1, Surefire 3.5.2, JUnit Jupiter 5.11.4. Chạy launcher Java với argument list, không nội suy command shell.
- Timeout local: `RATTLE_STUDIO_TEST_TIMEOUT_SECONDS` mặc định 120, từ 30 đến 1800 giây; hai worker scheduler như trước. Vitest giới hạn 2 worker mỗi job. Không chạy song song những test cùng workspace có side effect không an toàn.

## Kết quả mong đợi / oracle
- Positive: Passed với count dương, exit 0; assertion sai: Failed và count failed dương; skip/pending: Incomplete; empty: NoEvidence, kể cả exit 0; startup: Blocked.
- Vitest và Maven stale-green probe dùng report PASS thật cũ và không được báo PASS sau lỗi startup.
- Không báo xanh dựa vào exit code đơn lẻ, output bị cắt, report trùng hoặc tổng đếm mâu thuẫn. Native ids và artifact path nằm trong log, không phải kết quả formal proof.

## Cấu hình Maven
Windows: đặt `RATTLE_STUDIO_MAVEN_HOME` thành đường dẫn tuyệt đối của bản Maven đã cài, JDK trên PATH. Có thể đặt `RATTLE_STUDIO_MAVEN_SETTINGS` và `RATTLE_STUDIO_MAVEN_REPOSITORY` cho settings/repository riêng. Linux có thể dùng `mvn` trên PATH. Runner trực tiếp không hỗ trợ tùy chỉnh JVM launcher từ wrapper hoặc .mvn/jvm.config; multi-module chưa có tổng hợp. Fixture dùng settings rỗng và repo riêng, không truy cập NAM.

## Kiểm thử release module
- Core 44 (32 regression + 12 classification).
- VSTest 2; HTTP nền tảng 17; Workspace HTTP 24.
- Cypress/Vitest HTTP 11; Maven HTTP 5.
- Chrome UI 5 (4 hồi quy, 1 chọn adapter và runner thiếu).
- Tổng **108/108 PASS**, 0 FAIL, 0 skipped trước merge ngày 30/12/2026. Build .NET, TypeScript typecheck, Vue build và diff check.
- Đã phát hiện và chỉnh lỗi phân loại Cypress empty từ Node API trả “Could not find Cypress test run results” nhưng runner báo không có spec; không đổi oracle phụ thuộc kết quả lỗi.

## Nguồn chính thức
- [Cypress Module API](https://docs.cypress.io/app/references/module-api)
- [Vitest reporters](https://vitest.dev/guide/reporters)
- [Apache Maven download](https://maven.apache.org/download.cgi)
- [Maven Surefire test parameters](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)

## Chạy riêng
```powershell
cd tests/fixtures/framework-js
npm ci
cd ../../..
dotnet build src/RattleStudio.Api -c Release
python tests/framework_smoke.py
# Cấu hình RATTLE_STUDIO_MAVEN_HOME / REPOSITORY theo máy local, prewarm Maven fixture nếu cần.
python tests/maven_smoke.py
```
Không dùng dữ liệu công ty. Output tạm thời local được tạo dưới artifacts và system temp; không commit log hay artifact của người dùng. Release installer và formal Rattle Engine là module riêng.
