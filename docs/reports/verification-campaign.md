# Báo cáo Verification Campaign - RC13 (31/12/2026)

Commit ứng dụng được nghiệm thu: `d165b92ef6caa2b3d3bb79b04c9d503fea2b35ac`. Candidate cục bộ, chưa phát hành.

## Chức năng

- CLI campaign nhận manifest tối đa 32 KiB, 1–8 workspace khác nhau, chỉ các hợp đồng đã hỗ trợ. Kiểm tra cấu trúc, field trùng/lạ, tên workspace và định danh kỳ vọng trước khi kết nối API loopback.
- Chạy tuần tự proof Rattle mới và ba runtime độc lập cho mỗi hợp đồng. Không thay proof bằng cache evidence. Có thể cung cấp expectedBatchId để replay.
- Report gồm từng trạng thái, envelope hợp lệ (nếu có) và counterexample thực tế; không ghi đè file. Exit 0 tất cả đạt, 3 có sai lệch, 4 chưa thiết lập kết quả nếu không có sai lệch, 5 file không hợp lệ hoặc lỗi ghi. Một mục khác chưa kết luận không làm mất sai lệch đã biết.
- Chuẩn hóa LF chỉ cho ba fixture phân bổ có sẵn, giữ nguyên SHA-256 của byte mã người dùng. Sau khi checkout Windows, cả ba ID khôi phục đúng RC11, không thay đổi mô hình toán học.

## Nghiệm thu thực tế

| Phạm vi | Kết quả |
| --- | ---: |
| CLI/API evidence + campaign | 71/71 PASS |
| Chrome E2E | 19/19 PASS |
| Hồi quy đầy đủ | **493/493 PASS** |
| Package Windows RC13 | **75/75 PASS** |
| Nâng cấp RC2 → RC13, restart | **16/16 PASS** |

Exit 0, checkout sạch, ZIP gồm 354 file đã kiểm tra. Một campaign chạy 4 hợp đồng, 3 runtime/hợp đồng, 65.536 cặp đầu vào/runtime (786.432 lượt đối chiếu); xác nhận đủ 12 identities và digest độc lập, không sai lệch. Fresh replay hai hợp đồng khớp; thử đồng thời đổi byte không đổi hành vi (Different), mutant có phản ví dụ (RuntimeMismatch) và model sai (ReferenceModelMismatch) đều được phân loại đúng, không tạo evidence thành công giả. Trên package thật, campaign replay hai hợp đồng và khớp toàn bộ envelope CLI. Nhóm kiểm thử trùng nhau không cộng thành tổng test độc lập.

## Định danh

| Hợp đồng / runtime | Evidence ID |
| --- | --- |
| Cộng u8 / JS | `82d8c77f768d46d96a65f84c9a88f498db76997cd3841a1ed35b4132d5d5785c` |
| Chia Euclid / JS | `70a4214dc3edb46f666d7927b2172355a750ae80e36d314c70e603dfca3162b1` |
| Giao khoảng / JS | `dceaa94aa82b8d1d559e5785c5bdbd4b7f7c1903ae52b07638007c145491a3e6` |
| Phân bổ / JS | `54634c73981e9fa86263e04d8a076f020dda48ef93905a3dc15827c66359225e` |
| Phân bổ / Python | `e213c17d41dcd5055f027363380166bf2ea370b96d60af88b8f527db89430805` |
| Phân bổ / C# | `e43c07e0caccfe3719d87810d97eae3e74709e1915820e27eb2095c6c1212a7d` |

- SHA-256 ZIP RC13: `c895b54f01b7a94308cc5946b1111d227a2e197e0ebdbe284d975430f66b460e`.
- SHA-256 engine: `75a086f4d4827c12ae14dde523a6d45aa8c84d0e0a7b840efb9acbf757bb8e01`.

Giới hạn: mỗi mục là proof của model Rattle và đối chiếu runtime trên miền hữu hạn, không phải proof cho toàn bộ chương trình bên ngoài. Campaign không phải snapshot nguyên tử của nhiều workspace, không bảo đảm các file vẫn giữ nguyên sau khi chạy. Thử trên máy phát triển, chưa có Windows sạch thứ hai, chưa xác minh GitHub-hosted workflow. [Hướng dẫn chạy campaign](../cli-evidence.md).
