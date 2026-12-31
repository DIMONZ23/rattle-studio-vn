# Báo cáo module CLI và nghiệm thu RC6 — 31/12/2026

Commit ứng dụng đã kiểm thử: `2d800761d71e1d0826529bc9decf678ec4398810`, checkout sạch. RC6 là bản candidate cục bộ, chưa phát hành.

## Kết quả

| Phạm vi | Kết quả |
| --- | ---: |
| CLI thực tế (nằm trong hồi quy) | 25/25 |
| Chrome E2E (trong hồi quy) | 15/15 |
| Hồi quy đầy đủ | **365/365** |
| Package Windows RC6 | **54/54** |
| Nâng cấp RC2 → RC6 và restart | **16/16** |

Exit 0. CLI verify qua local API thực thi proof Rattle và runtime độc lập, xuất envelope JSON xác minh được. Replay chạy lại proof và runtime mới. Inspect chỉ kiểm tra toàn vẹn, không khẳng định đã chạy proof. Test negative gồm no API, redirect, tamper, thiếu miền dữ liệu, ghi đè file, thay nguồn, sai model và mutant có phản ví dụ thực tế. Client self-contained chạy không cần SDK trong PATH; server vẫn cần toolchain đúng.

## Định danh tái lập

| Hợp đồng | Evidence ID (source, package và RC5 khớp) |
| --- | --- |
| Cộng u8 (JS) | `82d8c77f768d46d96a65f84c9a88f498db76997cd3841a1ed35b4132d5d5785c` |
| Chia Euclid u8 (JS) | `70a4214dc3edb46f666d7927b2172355a750ae80e36d314c70e603dfca3162b1` |

CLI trên bộ cài tái tạo ID Euclid, kiểm tra integrity và sai lệch trả exit code khác 0. Cả hai ID giữ nguyên dù chuyển sang kiểu dữ liệu identity dùng chung.
- SHA-256 ZIP RattleStudioVN-0.2.0-rc.6-win-x64.zip: 4859139f649d4971e6dfbb06db1792bfeff297bf83517abef42acfe23c7a26f8.
- SHA-256 engine: 75a086f4d4827c12ae14dde523a6d45aa8c84d0e0a7b840efb9acbf757bb8e01.

Chỉ xác nhận trên máy phát triển, chưa nghiệm thu Windows sạch thứ hai. Không cộng các kiểm tra thành phần hoặc số input vào tổng hồi quy. Proof tham chiếu không phải chứng minh tương đương mọi chương trình ngoài Rattle. Báo cáo được bổ sung sau nghiệm thu; khi phát hành cần build lại commit chốt. [Hướng dẫn CLI](../cli-evidence.md).
