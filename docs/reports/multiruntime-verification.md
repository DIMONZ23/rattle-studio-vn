# Báo cáo module kiểm chứng đa runtime - RC9 (31/12/2026)

Commit ứng dụng đã nghiệm thu: `d59844c23395d55ad4c817fbb3d8e74d8e5570e4`. Candidate cục bộ, chưa phát hành.

## Thay đổi

Một batch dùng chung **một proof mới**, cùng model/theorem/typing, thay vì ba proof riêng. JavaScript, Python và C# vẫn chạy độc lập đủ 65.536 cặp đầu vào mỗi runtime; tất cả nguồn được fingerprint trước và kiểm tra lại sau khi chạy. Không tái sử dụng kết quả proof từ lần trước. Nếu bất kỳ runtime sai, nguồn thay đổi hoặc proof không thành công, không cấp evidence ID cho cả batch. Quy trình verify/replay đơn lẻ không thay đổi.

## Đo hiệu năng

Hợp đồng interval-overlap-nibble-v1, cùng máy, cùng API, dependency cache đã warm, 5 cặp đo xen kẽ thứ tự. Mỗi phép đo chạy proof target mới và kiểm tra 3 runtime.

| Lần | Thứ tự | 3 proof riêng (ms) | Batch 1 proof (ms) |
| --- | --- | ---: | ---: |
| 1 | Serial trước | 33107.423 | 12235.542 |
| 2 | Batch trước | 32730.236 | 11875.140 |
| 3 | Serial trước | 33540.518 | 12654.217 |
| 4 | Batch trước | 32523.389 | 12069.011 |
| 5 | Serial trước | 33305.888 | 11909.260 |
| Median | | 33107.423 | 12069.011 |

Giảm **63,5459%** thời gian end-to-end, nhanh **2,743 lần** trong phép đo này. Đây là tối ưu quy trình, không phải tăng tốc compiler; không suy rộng sang cold cache hay workload thực tế khác. Cả ba identity của 5 cặp đều khớp.

## Nghiệm thu

| Phạm vi | Kết quả |
| --- | ---: |
| API batch (trong hồi quy) | 14/14 PASS |
| Chrome E2E (trong hồi quy) | 17/17 PASS |
| Hồi quy đầy đủ | 420/420 PASS |
| Package Windows RC9 | 63/63 PASS |
| Nâng cấp RC2 → RC9, restart | 16/16 PASS |

Exit 0. Negative tests: mutant runtime, sai model, thiếu nguồn, unauthorized, concurrent busy, sửa nguồn trong lúc proof; không cấp evidence nếu thất bại. Không cộng các nhóm test trùng nhau.

## Evidence và checksum

| Hợp đồng / runtime | Evidence ID |
| --- | --- |
| Cộng u8 / JS | `82d8c77f768d46d96a65f84c9a88f498db76997cd3841a1ed35b4132d5d5785c` |
| Chia Euclid u8 / JS | `70a4214dc3edb46f666d7927b2172355a750ae80e36d314c70e603dfca3162b1` |
| Giao khoảng / JS | `dceaa94aa82b8d1d559e5785c5bdbd4b7f7c1903ae52b07638007c145491a3e6` |
| Giao khoảng / Python | `97caedda687510afd2d78ac31987e8b81c465f1940a8f26c472a84b7ac194abf` |
| Giao khoảng / C# | `c14db77e33d9f9bfa2d6c30dcf5ef7ad4035482585317a156e723019ee690b5e` |

- SHA-256 ZIP RC9: `5a3d6eb591ee19cee8d33d5e1b311ccfab3078a772793470ec07adb2d27d4a49`.
- SHA-256 engine: `75a086f4d4827c12ae14dde523a6d45aa8c84d0e0a7b840efb9acbf757bb8e01`.

Giới hạn: proof model và exhaustive test trên miền hữu hạn, không tuyên bố chứng minh mọi chương trình ngoài Rattle. Chưa thử trên Windows sạch của máy thứ hai. Báo cáo thêm sau nghiệm thu, cần build lại commit chốt khi phát hành. [Hướng dẫn](../multiruntime-verification.md).
