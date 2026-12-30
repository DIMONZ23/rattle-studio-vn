# Rattle Engine – triển khai đang thực hiện
Nhánh lớn: feature/rattle-engine, từ dev 7ca0f2b. Compiler đã bootstrap đủ Stage 0–5; tích hợp Studio đang kiểm thử, chưa merge dev.

## Upstream và môi trường
- Rattle/AnTT: anthropics/rattle, commit 3237c1496bb7566637d2bacf51c67d8c984d4e56. Giữ nguyên cú pháp .antt/.rt, bắt buộc LF.
- Ubuntu 24.04.5 LTS WSL2, x86-64 + AVX2, 20 logical CPUs, guest RAM 15 GiB, swap 4 GiB. Tài khoản rattle-build non-root.
- Rust nightly-2026-08-15 và target x86_64-unknown-linux-musl; Bazel 9.3.1.
- Stage 0 build_antt thật: 14m48s, exit 0; SHA-256 40a8837327537ea2c6ab5de2de92b5df1790169a48843c0b8b4e0515f44d6425.
- Stage 1 đang chạy riêng với upstream helpers, JOBS=2, CPU affinity 0-3, nice 15, CPUQuota 250%, MemoryHigh 7 GiB, MemoryMax 9 GiB, MemorySwapMax 1 GiB, timeout 90 phút. Không tăng giới hạn WSL toàn hệ thống.
- Stage 1 intermediate compiler, kể cả khi thành công, không phải full bootstrap hoặc proof chương trình người dùng.

## Tích hợp AnTT
Operator cấu hình đường dẫn checker tin cậy (native hoặc WSL). Ví dụ Windows:
    $env:RATTLE_STUDIO_ANTT_EXECUTABLE='/home/rattle-build/rattle-upstream/rattle/build/cargo/release/antt'
    $env:RATTLE_STUDIO_ANTT_WSL_DISTRO='Ubuntu-24.04'
    $env:RATTLE_STUDIO_ANTT_WSL_USER='rattle-build'
Native Linux: dùng executable absolute, không set distro.
- GET /api/engine: probe AnTT --version thực tế; RattleCompilerReady vẫn false.
- POST /api/proofs/check: workspace + đường dẫn tương đối .antt; dùng antt report --no-cache --process-memory 2GiB. Kiểm tra đường dẫn, 1 proof job đồng thời, timeout 2 phút. Native executable chỉ nhận từ config môi trường của operator, không từ HTTP client.
- AcceptedClean chỉ khi exit 0, verdict accepted, trust clean, khai báo có kernel check (không reused), không hole hoặc rejection.
- AcceptedWithTrust, Incomplete, Rejected, Indeterminate, Unavailable, Busy, TimedOut, Cancelled phân biệt rõ. Exit 0 mà thiếu JSON hoặc output bị truncate không thể PASS.
- UI Proof AnTT: trạng thái checker, verdict, counts, diagnostics dòng/cột, counters và peak bytes từ JSON thực. Không đánh dấu Rattle full verification ready.
- Scope trusted module/file only, không sandbox mã đối nghịch. Project descriptors có thể chứa mounts và native extensions; trust vẫn được báo rõ, không coi có giả định là chứng minh thuần.

## Kiểm thử thực tế – mốc nội bộ
- checker CLI không cache: identity đúng exit 0 (1 admitted); sai TypeMismatch exit 1, hole bị từ chối.
- 8/8 AnTT integration gồm invalid project NoModule, path traversal, unavailable và exit 0 thiếu bằng chứng.
- 10/10 AnTT HTTP integration: probe thật, đúng/sai/hole, source diagnostic, metrics, unauthorized, traversal, non-.antt.
- 2/2 UI proof E2E Chrome thật; 3 E2E framework regression.
- E2E ban đầu phát hiện CRLF làm NoModule; sửa chuẩn hóa LF và .gitattributes. Fixture sai ban đầu chưa được khai báo mod nên NoModule; thay bằng project riêng hợp lệ chứa định nghĩa sai, giữ expected TypeMismatch. Retest cả hai PASS. Không thay oracle để hợp thức hóa lỗi.
- Không công bố số toàn module cho đến khi chạy regression cuối cùng và compiler hoàn tất.

## Benchmark AnTT thật (synthetic, không phải benchmark Rattle compiler)
Lệnh: scripts/benchmark-antt.py, checker stage 0, 1000 declaration identity, 5 repeats alternating no-cache/warm, Linux WSL CPU affinity 4. Cache riêng tạm thời, không dùng chung Stage1.
- cold cache: 148.926 ms.
- no-cache median: 93.464 ms (93.56, 92.345, 88.416, 93.464, 95.764).
- warm-cache median: 69.236 ms (69.236, 67.06, 66.087, 83.921, 76.28), khoảng 25.9% thấp hơn median no-cache trên fixture này.
- Chỉnh 1 định nghĩa sai: checker cached vẫn từ chối (71.818 ms); khôi phục đúng lại được chấp nhận (74.220 ms). Không hạ mức kiểm chứng. Cache có trust boundary; Studio mặc định no-cache. Benchmark không phải đảm bảo tăng tốc mọi project.

## Còn lại
Full bootstrap Rattle, proof Rattle code thực tế, integration compiler, benchmark compiler/verification mode, test full major module. Không merge dev khi release gate chưa đạt.


## Kết quả bootstrap và proof Rattle thực tế — 30/12/2026
- Pin upstream 3237c1496bb7566637d2bacf51c67d8c984d4e56 giữ nguyên, không sửa upstream.
- Stage1 exit0, SHA256 afa2ab2610a69e38f57c0628b600283de3cd6e138a14242dfe8e93715982b764. Stage2 exit0, 133769472 bytes, SHA256 3afba12bb911d5190573d1c0f68495464d0339aaf7f8f4f2093ca90cd20c286c. Stage3 exit0, 108797104 bytes, SHA256 3766975e477db29a75ae4b765d91fe4ec3094f4bcc62986fa131cce1e2accda5, 209 objects, 7m05s.
- Stage4 và Stage5 đều exit0 với O3 + profile chính thức; lần lượt 4m11s và 3m01s. Chính xác 209 objects ở mỗi stage. diff --recursive --brief và cmp installed binary đều exit0. SHA256 Stage4, Stage5 và build/rattle: f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0. Kích thước 111869920 bytes, giảm 16,37% so với Stage2. Không chứng minh compiler; equality là kiểm tra bootstrap byte-for-byte.
- Stage2 chạy proof 75 phút không hoàn tất (20/22, exit124), không kết luận PASS hoặc FAIL. Stage5 thử lại với action cache mới, dùng lại repository dependency cache; ngưỡng mềm 7 GiB gây reclaim cao và được điều chỉnh riêng scope lên 8 GiB, hard cap 9 GiB, swap 1 GiB, CPU 250% và WSL cap giữ nguyên.
- Stage5 positive toàn bộ thư viện correct identity: exit0, 22/22 actions, 935 giây; theorem 1385623 bytes SHA e9210178ca9bfb37ed5bfd4de56fc1ba12727bbd15cc1b22666c532b68ca5b19 và typing 1565730 bytes SHA 6a14cd4423434885f7ad5bb950e3bbd3d41f2c7a48f8736dcd21f376a228bcf8.
- Stage5 wrong postcondition: exit1, 11 giây (13 action cache hits từ dependency đã kiểm chứng). Checker báo error: identity has goals that its tactic doesn't prove, phản ví dụ x=1 cho result ≡ 0. Không đánh đồng lỗi startup hoặc lỗi theorem dependency với lỗi proof của thư viện.
- Tối ưu thời gian được đo trên fixture trên, không suy ra mức tăng tốc chính xác từ Stage2 timeout. Studio không bỏ theorem, không gửi proof tới remote cache. API giới hạn snapshot src/lib.rt, src/specs/proofs/lemmas, UTF-8 LF, SHA source, không chạy BUILD của workspace. Tạo rule proved=True/proves_on_build=True. Kiểm tra output thực tế và fingerprint compiler/source, cả hai file theorem/typing có nội dung; chỉ từ chối đúng diagnostic phản ví dụ của target được tạo. Label toàn thư viện, không phải chứng nhận executable.
- API kiểm thử probe fingerprint SHA final, bảo vệ session, path traversal, missing source: 4/4 PASS. Kết quả 2 proof HTTP chưa kết luận tại thời điểm ghi báo cáo.
- Core 57/57, VSTest 2/2, HTTP nền tảng 17/17, Workspace 24/24, Cypress/Vitest 11/11, adapter readiness 2/2, Maven 5/5 PASS sau sửa classifier/UTF-8. Chrome proof Rattle cần chạy thực tế, package/clean OS final vẫn đang chờ.


## Tích hợp Studio hoàn thành — 30/12/2026
- Rattle HTTP thật: 9/9 PASS. Probe đúng compiler/pin/stage. Positive CheckedLibrary, exit0, 9m38.214s, source SHA ac431f8126a7fd3be0e614a90eebd42781b6befe2aa4c1755768e10e7468cf29; theorem SHA 6f6329905496a68a3dac5236ba0d994a1bf7a97cc1b5886866f29452ee264ec5 và typing SHA 2cc2ad6138df5652b7ef40c132550119cf089ccb139a6948b85a7d268b58ba35 đối chiếu trực tiếp với artifact. Negative Rejected, exit1, 10.427s, source SHA bddb40ebe0c080a098735ba9fbcc244e050defc9da872b403786bce3cce13d73; phản ví dụ x=1 đúng target. Không chạy proof song song; API no remote cache/executor/disk cache.
- AnTT thực tế 8/8 integration + 10/10 HTTP PASS. Không cache AnTT mặc định.
- Chrome vòng đầu 9/10 PASS, lỗi race tạo project khiến danh sách workspace cũ ghi đè mới. Sửa refresh danh sách độc lập, bỏ response cũ theo request sequence, chọn select qua v-model có guard. Test giữ bản nháp xung đột và test delay chính response API cũ thật: 2/2 targeted PASS. Rerun toàn bộ Chrome 11/11 PASS, không skip, bao gồm 2 proof Rattle thật với theorem/typing hash và phản ví dụ, 2 proof AnTT, tiếng Việt/Nhật, tạo file/cạnh tranh revision.
- Tất cả 156/156 kiểm tra module sau sửa (57 core + 2 VSTest + 17 API + 24 workspace + 11 Cypress/Vitest + 2 readiness + 5 Maven + 8 AnTT integration + 10 AnTT HTTP + 9 Rattle HTTP + 11 Chrome). Các lượt targeted/retest trùng không cộng thêm. Bootstrap/proof CLI riêng đã ghi phía trên.
- Gate module Engine đạt; release cuối còn gói cài theo đúng commit đã merge, toolchain phân phối cùng license/notice và kiểm tra trên clean Windows OS. Chưa phát hành bản latest.
