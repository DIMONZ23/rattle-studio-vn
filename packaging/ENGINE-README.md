# Rattle Studio VN — Engine Linux x64 / WSL2

Đây là gói engine riêng, gồm Rattle compiler Stage5 và AnTT checker đã build, không phải Windows executable. Compiler Stage4/Stage5 đã được so sánh giống nhau từng byte; thư viện mẫu đúng/sai đã kiểm chứng thực tế. Không phải chứng nhận compiler hay cả chương trình.

## Điều kiện
- Linux x86-64 có AVX2; trên Windows dùng WSL2 với Ubuntu 24.04 (đã thử), user thường, systemd user session, Python3, Git, GNU coreutils, flock và Bazel 9.3.1.
- Chạy proof trong filesystem Linux; không tự thay đổi giới hạn WSL, RAM, PATH, registry hay bảo mật máy. Proof lõi lần đầu cần thời gian và tài nguyên (scope hard cap 9 GiB, 1 GiB swap, CPU 250%).
- Gói Windows Studio riêng có thể mở không cần SDK; khởi tạo Linux/Bazel là dependency của engine. Gói engine không chứa WSL, Bazel, cache proof, source checkout hoặc dữ liệu người dùng; lần đầu Bazel có thể tải dependency mạng.

## Cài bản engine đã kiểm chứng
1. Tải engine archive và file .sha256 từ release riêng của dự án, đối chiếu SHA256 với giá trị công bố tin cậy; kiểm tra trước khi giải nén. Trong Linux:
   sha256sum -c RattleEngineVN-linux-x64.tar.gz.sha256
   mkdir rattle-engine-bundle
   tar -xzf RattleEngineVN-linux-x64.tar.gz -C rattle-engine-bundle
2. Tạo checkout riêng từ upstream chính thức (không dùng checkout đang làm việc):
   git clone https://github.com/anthropics/rattle.git ~/rattle-studio-upstream
   git -C ~/rattle-studio-upstream checkout --detach 3237c1496bb7566637d2bacf51c67d8c984d4e56
3. Chạy bash rattle-engine-bundle/install-engine.sh "$HOME/rattle-studio-upstream".
   Installer kiểm hash, upstream pin sạch, không ghi đè binary khác hoặc đường dẫn liên kết. Giữ nguyên thư mục gói và các license/notice đi kèm.
4. Cài Bazel tương thích theo tài liệu https://bazel.build/install/ubuntu, kiểm Bazel bằng bazel --version. Dùng executable tuyệt đối. Không chạy bootstrap.sh nếu chỉ cần dùng binary đã kiểm chứng.

## Cấu hình Studio trong phiên PowerShell (đường dẫn ví dụ, đổi user và Bazel theo máy)
    $env:RATTLE_STUDIO_RATTLE_ROOT='/home/<user>/rattle-studio-upstream/rattle'
    $env:RATTLE_STUDIO_BAZEL_EXECUTABLE='/home/<user>/.local/bin/bazel'
    $env:RATTLE_STUDIO_RATTLE_SHA256='f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0'
    $env:RATTLE_STUDIO_RATTLE_STAGE='final'
    $env:RATTLE_STUDIO_RATTLE_BAZEL_CACHE='/home/<user>/.cache/rattle-studio-proof'
    $env:RATTLE_STUDIO_ANTT_EXECUTABLE='/home/<user>/rattle-studio-upstream/rattle/build/cargo/release/antt'
    $env:RATTLE_STUDIO_ANTT_WSL_DISTRO='Ubuntu-24.04'
    $env:RATTLE_STUDIO_ANTT_WSL_USER='<user>'

Sau đó mở Studio trong cùng PowerShell bằng Start-Studio.ps1. Không đặt các biến vào cấu hình toàn hệ thống. Trên Linux native không đặt WSL distro/user, dùng đường dẫn Linux tuyệt đối. Chọn workspace Rattle gồm src/lib.rt và proof sources (UTF-8 LF, cú pháp gốc). Trạng thái compiler đã cấu hình chỉ xác nhận công cụ; chỉ khi có theorem/typing thật thì thư viện được xác nhận.

Nguồn: https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56. Attribution nguyên gốc trong licenses/upstream, licenses/crates, licenses/rust. Các lockfile build thực tế ở provenance; manifest ghi SHA các file và phiên bản dependency. SHA là kiểm tra toàn vẹn, không phải chữ ký hoặc chứng nhận compiler.
