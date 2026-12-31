# Module Portable Toolchain Release — 30/12/2026
Nhánh feature/portable-toolchain-release từ dev 7786bc2 sau khi Engine đã qua 156/156 test và merge. Mục tiêu: cài độc lập trên máy khác, không bắt buộc rebuild compiler.

## Engine artifact
- Rattle Stage5 Linux x86-64 static ELF 111869920 bytes, SHA f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0; AnTT static ELF 60913456 bytes, SHA 40a8837327537ea2c6ab5de2de92b5df1790169a48843c0b8b4e0515f44d6425.
- RattleEngineVN-linux-x64.tar.gz, 72952288 bytes, SHA256 75a086f4d4827c12ae14dde523a6d45aa8c84d0e0a7b840efb9acbf757bb8e01. 550 regular files, 498 thông báo bản quyền upstream nguyên gốc, 10 crate đã compile theo actual logs với SHA archive đúng Cargo.lock, thêm Rust library attribution/MIT/Apache và musl notice. Không bao gồm thư mục người dùng, cache, credential, workspaces hoặc source checkout.
- scripts/new-engine-bundle.py kiểm pin, stage4/stage5 equality, fingerprint và các proof gate, trích đúng license/notice, tạo manifest per-file và xác minh archive. scripts/verify-engine-bundle.py kiểm độc lập archive, digest và toàn bộ inventory trước khi gắn tham chiếu vào Windows package.
- Install-engine.sh chỉ cài vào upstream clone sạch đúng pin, từ chối binary cũ khác hash hoặc liên kết. Hướng dẫn Việt hóa ENGINE-README.md. Windows ZIP tham chiếu artifact engine riêng, engineBundled=false; không tuyên bố WSL/Bazel có sẵn hoặc máy đích hoàn toàn offline.

## Kiểm thử hiện tại
- 6/6 engine installer smoke trên fresh detached upstream checkout: kiểm tra archive tamper, không ghi đè binary khác, cài hash chính xác, reinstall idempotent, upstream tracked source không đổi, action cache mới chỉ prewarm dependency repository cache.
- AnTT từ binary vừa cài: 8/8 integration và 10/10 HTTP PASS.
- Rattle HTTP probe/session/traversal/missing source: 4/4 PASS, đang chờ chứng minh thư viện thật trên checkout mới.
- Gói Windows cuối phải xác minh tham chiếu fileName/SHA artifact và cài vào đường dẫn Unicode, chạy ngay cả khi PATH không SDK. Smoke mở rộng có thể bật kiểm chứng API thực tế với engine đã cài, giữ khác biệt giữa app mở được và engine sẵn sàng.

## Gate còn lại
Kết quả proof từ fresh checkout và app Windows đã cài, toàn bộ package smoke, merge/push đúng commit. Kiểm thử clean Windows OS vẫn là gate riêng (WSL checkout sạch trên PC09 không phải máy Windows sạch). Không tag latest nếu chưa đạt điều kiện.


## Nâng cấp từ preview.2 sang preview.3 (31/12)
12/12 PASS trên hai ZIP exact, cài riêng trong thư mục thử nghiệm Unicode. Preview.2 tạo project, lưu source/revision, chạy Node test thật; bản sao workspace nguyên vẹn. Preview.3 cài side-by-side không đổi binary cũ/dữ liệu, đọc revision, history và job/evidence cũ, lưu revision mới và chạy test mới thành công. Snapshot rollback giữ nguyên từng byte. Không kiểm tra dữ liệu live preview 7215/7216, không tự di chuyển workspace thật.
