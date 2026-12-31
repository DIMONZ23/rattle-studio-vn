# Báo cáo bằng chứng portable giữa Studio và CLI - RC12 (31/12/2026)

Commit ứng dụng được nghiệm thu: `2c17eac59868c22ce5e88ae8d6d91619de083da8`. Candidate cục bộ, chưa phát hành.

## Phạm vi

- Studio và CLI dùng chung codec evidence v1 cho một runtime hoặc cả ba runtime; chỉ tạo envelope khi proof mới và đối chiếu toàn miền đầu vào đã hoàn tất.
- Import JSON nguyên byte (tối đa 64 KiB), từ chối trường lạ, thiếu, trùng hoặc digest không khớp. Inspect xác nhận tính nhất quán dữ liệu, không xác thực người phát hành, không chạy proof và không tin kết quả từ file.
- Replay chỉ chạy khi người dùng chủ động chọn workspace tin cậy. Kiểm chứng lại proof và runtime, so sánh định danh mới và snapshot hiện tại; phân biệt Matched, Different và NotEstablished. Không tự chạy mã theo đường dẫn trong file import.
- File chẩn đoán JSON cũ vẫn có thể xuất riêng. File portable thành công đọc được bằng CLI; không sinh envelope giả cho mutant hoặc kết quả không hoàn tất.

## Nghiệm thu thực tế

| Phạm vi | Kết quả |
| --- | ---: |
| CLI/API evidence (bao gồm import và replay) | 54/54 PASS |
| Chrome E2E | 19/19 PASS |
| Hồi quy đầy đủ | **476/476 PASS** |
| Package Windows RC12 | **73/73 PASS** |
| Nâng cấp RC2 → RC12, restart | **16/16 PASS** |

Exit 0, checkout sạch, ZIP có 354 file đã kiểm tra. Chrome thực hiện tải xuống, import, replay mới với source khớp và bị thay đổi; API và CLI tạo evidence cùng nội dung. Kiểm tra package thực thi cả single và batch. Các nhóm có test trùng, không cộng thành tổng độc lập.

## Định danh và khả năng tái lập

| Hợp đồng / runtime | Evidence ID tại lần nghiệm thu này |
| --- | --- |
| Cộng u8 / JS | `82d8c77f768d46d96a65f84c9a88f498db76997cd3841a1ed35b4132d5d5785c` |
| Chia Euclid / JS | `70a4214dc3edb46f666d7927b2172355a750ae80e36d314c70e603dfca3162b1` |
| Giao khoảng / JS | `dceaa94aa82b8d1d559e5785c5bdbd4b7f7c1903ae52b07638007c145491a3e6` |
| Giao khoảng / Python | `97caedda687510afd2d78ac31987e8b81c465f1940a8f26c472a84b7ac194abf` |
| Giao khoảng / C# | `c14db77e33d9f9bfa2d6c30dcf5ef7ad4035482585317a156e723019ee690b5e` |
| Phân bổ / JS | `ea765929abac2c8d5d2d735ffd7613b1afc0633b59bcab40bc1ab19d2af37cce` |
| Phân bổ / Python | `078f8275fc2917b088e178d9c3d818b00b25f3ab6f556056af805c60f5c42a8d` |
| Phân bổ / C# | `d3f0c6dda6b741288e5d9beb02efc0e0706fa672750e3dfe32773b060a13977c` |

Ba ID phân bổ khác RC11 vì checkout Windows chuyển LF thành CRLF cho đúng ba file runtime mẫu. Đối chiếu byte xác nhận khi chuyển CRLF về LF thì SHA-256 của từng file trùng RC11; model, theorem, typing, harness, runtime version và output digest giữ nguyên. Đây là hành vi binding byte chính xác, không phải sai kết quả toán học. Replay trên đúng byte hiện tại vẫn Matched. Cần chuẩn hóa LF cho fixture đóng gói ở module tiếp theo, không chuẩn hóa hoặc bỏ qua byte của mã người dùng khi tạo evidence.

- SHA-256 ZIP RC12: `f171a404a0723c51ce815294e55cfb8205819790e745596b454c18616f7ecf57`.
- SHA-256 engine: `75a086f4d4827c12ae14dde523a6d45aa8c84d0e0a7b840efb9acbf757bb8e01`.

Giới hạn: proof của model Rattle và kiểm tra toàn miền hữu hạn của runtime không phải chứng minh toàn bộ chương trình bên ngoài. Inspect không phải chữ ký, không chứng minh tính xác thực. Chỉ nghiệm thu trên máy phát triển; chưa có Windows sạch thứ hai, chưa xác minh workflow GitHub-hosted. [Hướng dẫn CLI](../cli-evidence.md).
