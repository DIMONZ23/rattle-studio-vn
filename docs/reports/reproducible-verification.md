# Báo cáo tái lập bằng chứng và nghiệm thu RC4 – 31/12/2026

## Kết quả

Commit mã nguồn được đóng gói và kiểm thử: `dd177ea40de37ef92d4e79171dfd6f1b60ce0c7a`. Checkout sạch; nhánh feature/reproducible-verification.

| Nhóm | Đạt |
| --- | ---: |
| Định danh byte 9 file × 3 kiểm tra (index, checkout autocrlf true/false) | 27/27 |
| Hồi quy nền tảng, proof, framework và UI thật trước đó (gồm 14 Chrome không skip) | 274/274 |
| **Hồi quy đầy đủ** | **301/301** |
| Nghiệm thu gói Windows RC4 | 44/44 |
| Nâng cấp RC2 → RC4, restart và bảo toàn dữ liệu | 16/16 |
| **Nghiệm thu package + upgrade** | **60/60** |

Full regression và acceptance chạy đúng commit sạch, exit 0. Bộ cài xác minh 354 file, thực thi AnTT/Rattle đúng và sai, runtime JS/Python/C# thật, fresh replay, phát hiện source đổi hoặc mutant. Giữ bản cũ trong test nâng cấp. Không cộng 65.536 cặp runtime vào số test hồi quy, không cộng các nhóm nghiệm thu khác nhau để tuyên bố số test duy nhất.

## Tái lập bằng chứng

Lượt source và bản đóng gói đều thực thi proof của mô hình tham chiếu và JS trên 65.536 cặp, 0 sai, Node v22.23.5. Evidence ID giống nhau: `82d8c77f768d46d96a65f84c9a88f498db76997cd3841a1ed35b4132d5d5785c`.

- SHA source JS: aa795580a2e1b8cb247d0f81a3c5aeb6782c3c5c97e30101837f21f4cad415b1
- SHA harness JS: 8dde475127f3a85c24c65919a99ce4e4987015a63409d2721e7fee2fa94d66a9
- SHA mô hình: 75f26a0228c11752bbe32a1ec4a79400f3b89f0266d470920490c0e4ec0bb346
- SHA theorem: c5f82a2b12981cab2a98c8fed4d00ab4fb858b2f41af3bbf4c13e56bff7c5b14
- SHA typing: b40094dcc5415c432b5ed9a6afdd21a037f717e68f6f015926066f3af829f4f7

Đã khóa line ending LF cho fixture và cả file chứa raw string harness. Giữ cơ chế băm nguồn thực tế, không chuẩn hóa hoặc bỏ qua chỉnh sửa của người dùng. ID khác nếu các định danh đã nêu thay đổi; không đảm bảo cùng ID trên mọi toolchain/OS. Đây không phải proof của implementation ngoài Rattle.

## Artifact

- RattleStudioVN-0.2.0-rc.4-win-x64.zip: SHA-256 39f2ddc0c1cd346679da28ef5ebb046a5780f5869cc413be144ba6d51589cbbf.
- Engine archive Linux x64: SHA-256 75a086f4d4827c12ae14dde523a6d45aa8c84d0e0a7b840efb9acbf757bb8e01.
- RC3 trước đó đã đạt 298/298 và 60/60 nhưng được thay bằng RC4 để chuẩn hóa thêm raw harness.

Đây là candidate đã kiểm tra trên máy phát triển, không phải bản phát hành chính thức. Chưa nghiệm thu trên Windows sạch thứ hai. Report này được bổ sung sau khi nghiệm thu, chỉ thay đổi tài liệu. Khi phát hành, build và nghiệm thu đúng commit mới nhất. Xem [quy trình](../reproducible-verification.md).
