# Rattle Engine – triển khai đang thực hiện
Nhánh lớn: feature/rattle-engine, từ dev 7ca0f2b. Chưa merge dev: compiler Rattle stages 1–5 chưa hoàn tất.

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
