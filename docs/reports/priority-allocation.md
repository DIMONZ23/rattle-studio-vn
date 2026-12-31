# Báo cáo hợp đồng phân bổ ưu tiên - RC11 (31/12/2026)

Commit ứng dụng đã nghiệm thu: `a00e5c41aa0c2bed543efa0ecc57256848f495c2`. Candidate cục bộ, chưa phát hành.

## Phạm vi toán học

Với lượng tài nguyên a ∈ [0,255], byte thứ hai b mã hóa hai nhu cầu p = b / 16 (chia nguyên) và q = b % 16. Cấp p trước q. Model Rattle trả bộ ba (x,y,r) với:

- x = min(a,p), y = min(a-x,q), r = a-x-y.
- 0 ≤ x ≤ p, 0 ≤ y ≤ q, x+y+r = a.
- Nếu x < p, y=r=0; nếu y < q, r=0.

13 postcondition kiểm tra giới hạn, bảo toàn, ưu tiên; thêm hai witness. Kiểm thử runtime độc lập cấp từng đơn vị, oracle tính min. Số nguyên trả về mã hóa 65536×x+256×y+r. Tất cả 65.536 cặp hợp lệ: 1.920 thiếu cho nhu cầu ưu tiên, 1.920 đủ nhu cầu đầu nhưng thiếu nhu cầu thứ hai, 61.696 đủ cả hai. Ví dụ a=15, b=0xc8 → (12,3,0); a=255, b=255 → (15,15,225).

## Nghiệm thu

| Phạm vi | Kết quả |
| --- | ---: |
| Hợp đồng phân bổ | 25/25 PASS |
| Chrome E2E | 18/18 PASS |
| Hồi quy đầy đủ | **463/463 PASS** |
| Package Windows RC11 | **70/70 PASS** |
| Nâng cấp RC2 → RC11, restart | **16/16 PASS** |

Exit 0. JavaScript, Python, C# đều kiểm tra 65.536 cặp mỗi runtime, không sai lệch. Model sai bị Rattle từ chối; mutant bỏ phân bổ ưu tiên cho phản ví dụ và không được cấp evidence. Batch dùng cùng một proof mới, cả 3 ID khớp; package CLI batch replay khớp. Không cộng các nhóm test trùng nhau.

## Định danh và tái lập

- SHA-256 model: `e480c468618ef575a6326dfa8a8fbee1b4cd51e4eb7c084618c5d83a271575af`.
- SHA-256 theorem: `1f78434f1dbddbc71b44aa6a962b9a1ec6ab55169b39bc30a78015c70e0f169c`.
- SHA-256 typing: `580f5bdbcb6d80ab7058c5b4027ea320ef85412f70500010fef89f48c3f084db`.

| Runtime / hợp đồng | Evidence ID |
| --- | --- |
| Cộng u8 / JS (giữ nguyên) | `82d8c77f768d46d96a65f84c9a88f498db76997cd3841a1ed35b4132d5d5785c` |
| Chia Euclid / JS (giữ nguyên) | `70a4214dc3edb46f666d7927b2172355a750ae80e36d314c70e603dfca3162b1` |
| Giao khoảng / JS (giữ nguyên) | `dceaa94aa82b8d1d559e5785c5bdbd4b7f7c1903ae52b07638007c145491a3e6` |
| Phân bổ / JS | `54634c73981e9fa86263e04d8a076f020dda48ef93905a3dc15827c66359225e` |
| Phân bổ / Python | `e213c17d41dcd5055f027363380166bf2ea370b96d60af88b8f527db89430805` |
| Phân bổ / C# | `e43c07e0caccfe3719d87810d97eae3e74709e1915820e27eb2095c6c1212a7d` |

- SHA-256 ZIP RC11: `1d525b5a2c0cebe4050cdc324b184e3f142ddee1d9259ff45eb6a04aa77629ce`.
- SHA-256 engine: `75a086f4d4827c12ae14dde523a6d45aa8c84d0e0a7b840efb9acbf757bb8e01`.

Giới hạn: proof model + finite conformance, không chứng minh mọi chương trình ngoài Rattle, không mở rộng tự động đến nhiều nhu cầu, concurrency hay số nguyên tùy ý. Chưa thử trên Windows sạch máy thứ hai; CLI tương thích CI nhưng mới nghiệm thu local, chưa xác minh GitHub-hosted workflow. Khi phát hành cần build lại commit chốt. [Hướng dẫn](../priority-allocation.md).
