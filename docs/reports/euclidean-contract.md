# Báo cáo hợp đồng phép chia Euclid — 31/12/2026

Commit nguồn được kiểm thử và đóng gói: `f26b8545f368baeb2cc23cf39e0ef68d473f2dcc` (checkout sạch).

## Chứng minh và kiểm tra runtime

Với a,b ∈ [0,255], b > 0, Rattle kiểm tra thư viện thật với hợp đồng a = q × b + r, 0 ≤ r < b, q = floor(a/b), r = a mod b. Hai witness: 17/5 = (3,2), 255/1 = (255,0).

- Kết quả proof: CheckedLibrary.
- SHA-256 nguồn model: f9abb607d777c2f2f307b6e178f9668657ee0a34f4ace8f4bb9be4694146c14f.
- SHA-256 theorem: dc7de16f147c36ef553fa2f7e0ec24450624b40a8cff1158621e512a8bb3c291.
- SHA-256 typing: 8b0bd330874321c2b7087ef5110eb386437074d1589c1f07627a96b53f597337.

JS, Python và C# dùng phép trừ lặp, oracle độc lập dùng phép chia/modulo. Mỗi runtime kiểm tra toàn bộ 65.536 cặp u8, gồm 65.280 cặp hợp lệ và 256 cặp chia cho 0 (null/None theo quy ước), 0 sai lệch. Mã sai thương phát hiện phản ví dụ (1,1); lỗi chia cho 0 phát hiện 256 sai lệch. Model sai bị checker thật từ chối; không dùng proof phép cộng cho phép chia.

| Runtime | Evidence ID |
| --- | --- |
| JS | `70a4214dc3edb46f666d7927b2172355a750ae80e36d314c70e603dfca3162b1` |
| Python | `69ba415778217c391ba236a30f390567c53625c2876a10487a0ff7431580c73b` |
| C# | `bec87f53387fe6007b376ed2b9e15ecd175f8c9c8650490d6e7fcd66473d5cc6` |

Evidence ID JS trùng giữa source và bản cài RC5; fresh replay khớp, chuyển runtime không khớp. Proof mô hình không phải proof hình thức của implementation JS/Python/C#.

## Nghiệm thu

| Phạm vi | Kết quả |
| --- | ---: |
| Định danh byte 14 file × 3 | 42/42 |
| Kiểm thử hợp đồng Euclid (nằm trong hồi quy) | 23/23 |
| Chrome E2E (nằm trong hồi quy, không skip) | 15/15 |
| **Hồi quy đầy đủ** | **340/340** |
| Package Windows RC5 | 48/48 |
| Nâng cấp RC2 → RC5 và restart | 16/16 |

Runner acceptance exit 0; hai hợp đồng đều giữ evidence ID giữa source và package. Không cộng số cặp đầu vào hoặc các kiểm tra thành phần vào tổng hồi quy.

- RattleStudioVN-0.2.0-rc.5-win-x64.zip: SHA-256 be9055e0f3eba25c5e990df4e92d3ab64cc59ec89fb71184ad124d03d21397f1.
- Engine Linux x64: SHA-256 75a086f4d4827c12ae14dde523a6d45aa8c84d0e0a7b840efb9acbf757bb8e01.

Candidate đã được kiểm tra trên máy phát triển, chưa phát hành công khai và chưa nghiệm thu trên Windows sạch thứ hai. Bản thử cũ và workspace người dùng không bị thay đổi. Báo cáo bổ sung sau acceptance; khi phát hành phải build và nghiệm thu lại commit chốt. Xem [hợp đồng Euclid](../euclidean-contract.md).
