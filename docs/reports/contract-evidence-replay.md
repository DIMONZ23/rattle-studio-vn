# Báo cáo module Contract Evidence Replay – 31/12/2026

Base dev ae3ef3fca21b409aac4c4b4378e819f7cc4bcd9f, feature/contract-evidence-replay. Kiểm thử trên PC09 với engine đã cài riêng và cache chuẩn bị; không thay đổi engine upstream.

## Kết quả thực tế

- Mô hình Rattle: CheckedLibrary, scope whole-library; source 75f26a0228c11752bbe32a1ec4a79400f3b89f0266d470920490c0e4ec0bb346.
- Compiler final: f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0, pin 3237c1496bb7566637d2bacf51c67d8c984d4e56.
- Theorem: c5f82a2b12981cab2a98c8fed4d00ab4fb858b2f41af3bbf4c13e56bff7c5b14.
- Typing: b40094dcc5415c432b5ed9a6afdd21a037f717e68f6f015926066f3af829f4f7.
- JS Node v22.23.5: 65.536 cặp, 0 sai trong lượt kết hợp mẫu. Implementation SHA 2aa0a6a118ad1a6fb959327ec1293ebbdd1c311759d364a15f4bd37a1f129f01; output SHA 41b13ab919ff0cb222b4e59ab76c61c15e64f5432e559fde16734e2cadf83edc.
- Evidence ID: ca57699102fdcb79a878b0ac9ecc96acc72eabe0985f15094b052b8c9763ea59. Một lượt proof mới với target khác và cùng kết quả runtime tái tạo đúng ID, oracle Python độc lập cũng tính đúng digest.

| Tình huống | Kết quả |
| --- | --- |
| Chạy lại cùng snapshot | Matched |
| Thêm comment, hành vi đúng | Different |
| Xóa bước tăng result | RuntimeMismatch; (0,1), mong đợi 1, thực tế 0; 32.640 sai |
| Exit 0 nhưng không có output hợp lệ | RuntimeNotEstablished; không có ID |
| Sửa source trong lúc proof thực | SourcesChanged; không chạy runtime, không có ID |
| Mô hình không còn giống template | ReferenceModelMismatch |
| Yêu cầu tổng hợp đồng thời | Busy |

## Hồi quy đầy đủ

| Nhóm | Đạt/tổng |
| --- | ---: |
| Core | 57/57 |
| VSTest | 2/2 |
| HTTP nền tảng | 17/17 |
| Workspace | 24/24 |
| Cypress/Vitest | 11/11 |
| Adapter readiness | 2/2 |
| Maven | 5/5 |
| AnTT integration | 8/8 |
| AnTT HTTP | 10/10 |
| Rattle HTTP | 9/9 |
| Formal correctness HTTP | 27/27 |
| Loop và template HTTP | 36/36 |
| Framework conformance HTTP | 35/35 |
| Contract evidence HTTP | 17/17 |
| Chrome E2E thật | 14/14 |
| **Tổng** | **274/274** |

API Release build 0 lỗi/0 cảnh báo, TypeScript, Vite và publish thành công, script full regression exit 0. Chrome kiểm tra workflow tạo template, proof + runtime, replay, JSON, phát hiện thay đổi mô hình và khôi phục. VSTest cố ý có fixture sai, kết quả test phân loại đúng. Không cộng lượt retest trung gian hoặc số cặp runtime vào regression. C# và Python chạy thực tế trong suite conformance riêng. Scope không phải proof implementation bên ngoài Rattle.

Xem [hướng dẫn và giới hạn](../contract-evidence.md). Chưa build gói Windows từ commit module này; chưa kiểm tra Windows sạch trên máy thứ hai.
