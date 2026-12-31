# Báo cáo CLI đa runtime và CI - RC10 (31/12/2026)

Commit ứng dụng đã nghiệm thu: `f93f156d83afd4cb6319527a3a0a43bcb2bd4787`. Candidate cục bộ, chưa phát hành.

## Tính năng

- `batch`: một proof mới của model Rattle cố định, kiểm tra độc lập đủ 65.536 cặp đầu vào cho mỗi runtime JavaScript, Python, C#; chỉ xuất envelope khi cả ba đạt.
- `batch-inspect`: kiểm tra offline cấu trúc đầy đủ, ba identity theo thứ tự cố định, cùng identity proof và checksum; không xác thực nguồn gốc hay chạy proof.
- `batch-replay`: chạy lại proof và ba runtime, so sánh định danh tổng hợp; thay đổi một file dù hành vi không đổi sẽ làm ID khác.
- Dùng API localhost, không chuyển hướng, không ghi đè evidence, không ghi token hay đường dẫn máy. CI cần kiểm tra exit code; không coi inspect là proof đã chạy.

## Nghiệm thu

| Phạm vi | Kết quả |
| --- | ---: |
| CLI đơn và đa runtime | 42/42 PASS (17 mới) |
| Chrome E2E | 17/17 PASS |
| Hồi quy đầy đủ | **437/437 PASS** |
| Package Windows RC10 (354 file checksum) | **66/66 PASS** |
| Nâng cấp RC2 → RC10, restart | **16/16 PASS** |

Exit 0. Case âm: artifact thiếu runtime, thứ tự sai, proof identity không đồng nhất dù tính lại checksum, duplicate key, runtime Python bị sửa sai, thay đổi source, ghi đè file; không cấp partial evidence. Source và package đều chạy proof thật. Các nhóm test có phần giao nhau, không cộng thành số test duy nhất.

## Định danh tái lập

| Hợp đồng / runtime | Evidence ID |
| --- | --- |
| Cộng u8 / JS | `82d8c77f768d46d96a65f84c9a88f498db76997cd3841a1ed35b4132d5d5785c` |
| Chia Euclid u8 / JS | `70a4214dc3edb46f666d7927b2172355a750ae80e36d314c70e603dfca3162b1` |
| Giao khoảng / JS | `dceaa94aa82b8d1d559e5785c5bdbd4b7f7c1903ae52b07638007c145491a3e6` |
| Giao khoảng / Python | `97caedda687510afd2d78ac31987e8b81c465f1940a8f26c472a84b7ac194abf` |
| Giao khoảng / C# | `c14db77e33d9f9bfa2d6c30dcf5ef7ad4035482585317a156e723019ee690b5e` |

Batch ID tính độc lập từ ba ID giao khoảng theo quy tắc định danh: `a80574d65725dfbc43e3676be1b3edaaa9cdd2828ab1ffa6c3e8ec1dd3f32711`. Package test kiểm tra cả ba ID khớp source và replay khớp batch ID.

- SHA-256 ZIP RC10: `9ddf42934d1731dbba6bf3f9f37a893ebc76f843dd2af1520219aa927278431b`.
- SHA-256 engine: `75a086f4d4827c12ae14dde523a6d45aa8c84d0e0a7b840efb9acbf757bb8e01`.

Phạm vi: proof model Rattle và conformance hữu hạn, không chứng minh tương đương mọi chương trình ngoài Rattle. Chưa nghiệm thu trên máy Windows sạch thứ hai. Báo cáo thêm sau nghiệm thu; khi phát hành cần build lại commit chốt. [Hướng dẫn CLI](../cli-evidence.md).
