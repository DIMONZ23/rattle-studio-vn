# Báo cáo module kiểm chứng giao khoảng và nghiệm thu RC8 – 31/12/2026

Commit ứng dụng đã kiểm thử: `533368039f993a5d87138540e16c7771246cc658`, checkout sạch. RC8 là candidate cục bộ, chưa phát hành.

## Hợp đồng toán học

Hai byte biểu diễn hai khoảng nửa mở [s,e) với s = byte / 16 (chia nguyên) và e = byte % 16. Điều kiện hợp lệ: s ≤ e. Độ dài giao = max(0, min(e1,e2) − max(s1,s2)). Mô hình Rattle chứng minh các trường hợp giao, hai trường hợp không giao, giới hạn độ dài và tính đối xứng, cùng hai ví dụ kiểm chứng biên chạm nhau. Kiểm thử runtime độc lập đếm vị trí nguyên, đối chiếu oracle công thức trên. Trong 65.536 cặp đầu vào có 18.496 hợp lệ và 47.040 không hợp lệ (runtime trả null/None theo hợp đồng); điều kiện tiền đề của proof chỉ bao gồm các khoảng hợp lệ.

| Phạm vi | Kết quả |
| --- | ---: |
| Source identity (trong hồi quy) | 57/57 |
| Interval contract (trong hồi quy) | 24/24 |
| Chrome E2E (trong hồi quy) | 16/16 |
| Hồi quy đầy đủ | **405/405 PASS** |
| Package Windows RC8 | **60/60 PASS** |
| Nâng cấp RC2 → RC8, restart | **16/16 PASS** |

Exit 0. JavaScript, Python và C# đều kiểm tra 65.536 cặp, 0 sai lệch mỗi ngôn ngữ. Các test negative kiểm tra model sai bị checker từ chối, không mượn proof của hợp đồng khác, mutant điểm cuối bao gồm sai (0,1), mutant khoảng đảo đầu/cuối, sai identity khi replay và thay đổi nguồn.

## Định danh và tái lập

- SHA-256 nguồn model: `e1c128deedc39e5ff88f0495ff875748329a47d734cd41cec3a6806880ae0bb1`
- SHA-256 theorem: `3cdf94e33192c7e50c6184351f4a69eb1abafd646caa225c2f39256f8cd6bee2`
- SHA-256 typing: `479960f72ff069ad9756b843db857e6c8f2a8f4afa48a7ddc48dcc21526c8ea6`

| Hợp đồng / runtime | Evidence ID |
| --- | --- |
| Cộng u8 / JS (giữ nguyên RC6) | `82d8c77f768d46d96a65f84c9a88f498db76997cd3841a1ed35b4132d5d5785c` |
| Chia Euclid u8 / JS (giữ nguyên RC6) | `70a4214dc3edb46f666d7927b2172355a750ae80e36d314c70e603dfca3162b1` |
| Giao khoảng / JS (source và package khớp) | `dceaa94aa82b8d1d559e5785c5bdbd4b7f7c1903ae52b07638007c145491a3e6` |
| Giao khoảng / Python (source) | `97caedda687510afd2d78ac31987e8b81c465f1940a8f26c472a84b7ac194abf` |
| Giao khoảng / C# (source) | `c14db77e33d9f9bfa2d6c30dcf5ef7ad4035482585317a156e723019ee690b5e` |

CLI verify/replay chạy lại proof và runtime cho khoảng thời gian trên bản cài; source/package tái lập cùng identity. Không cộng các nhóm kiểm thử trùng nhau hoặc số input vào số hồi quy.

## Nghiệm thu bản cài

RC7 có 405/405 hồi quy, các assertion chức năng package chạy đúng, nhưng dọn fixture bị Windows khóa DLL (WinError 5), exit 1; không chấp nhận candidate này và chưa chạy upgrade. RC8 chỉ bổ sung retry cleanup PermissionError tối đa 15 giây, không bỏ qua khóa vĩnh viễn hoặc thay đổi assertion. Ba kiểm tra riêng (thành công ngay, phục hồi khóa tạm thời, lỗi vĩnh viễn) đều PASS. Nghiệm thu lại toàn bộ RC8 hoàn tất exit 0.

- SHA-256 ZIP RattleStudioVN-0.2.0-rc.8-win-x64.zip: `1130910fdbcc3911518c6aac9d754825a039fd934dce6c49aa0b2f930d6df85a`.
- SHA-256 engine: `75a086f4d4827c12ae14dde523a6d45aa8c84d0e0a7b840efb9acbf757bb8e01`.

Phạm vi: máy phát triển, chưa nghiệm thu Windows OS sạch thứ hai; chưa phát hành bộ cài. Proof tham chiếu và kiểm tra hữu hạn không chứng minh tương đương mọi chương trình ngoài Rattle, không bao quát khoảng có endpoint ngoài miền 0–15. Báo cáo thêm sau nghiệm thu, khi phát hành cần build lại commit chốt. [Hướng dẫn hợp đồng](../interval-contract.md).
