# Báo cáo module Runtime Conformance – 31/12/2026

Base dev 267368e4851d534ff3a91a428d7d1487dbe1c836, nhánh feature/framework-conformance.

## Mô hình được kiểm chứng thực tế

CheckedLibrary, compiler final SHA-256 f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0, pin upstream 3237c1496bb7566637d2bacf51c67d8c984d4e56, kiểm chứng lại thư viện loop của template, 9.152 s trên PC09 cache chuẩn bị.

- Source: 75f26a0228c11752bbe32a1ec4a79400f3b89f0266d470920490c0e4ec0bb346
- Theorem: c5f82a2b12981cab2a98c8fed4d00ab4fb858b2f41af3bbf4c13e56bff7c5b14
- Typing: b40094dcc5415c432b5ed9a6afdd21a037f717e68f6f015926066f3af829f4f7

## Runtime conformance thực tế

| Runtime PC09 | Cặp kiểm tra | Sai | Verdict |
| --- | ---: | ---: | --- |
| Node.js v22.23.5 | 65.536 | 0 | MatchedFiniteDomain |
| Python 3.12.6 | 65.536 | 0 | MatchedFiniteDomain |
| .NET 10.0.16 | 65.536 | 0 | MatchedFiniteDomain |
| Tổng lượt đối chiếu cặp của ba implementation đúng | 196.608 | 0 | Không cộng vào tổng regression |

SHA-256 ghi nhận từ lần chạy cuối:

| Ngôn ngữ | Source SHA | Harness SHA | Output SHA |
| --- | --- | --- | --- |
| JS | aa795580a2e1b8cb247d0f81a3c5aeb6782c3c5c97e30101837f21f4cad415b1 | 8dde475127f3a85c24c65919a99ce4e4987015a63409d2721e7fee2fa94d66a9 | 41b13ab919ff0cb222b4e59ab76c61c15e64f5432e559fde16734e2cadf83edc |
| Python | 25beb27d06aeca58c7c512a3fde045f9df4fe7b39a435d04abae4d21860b39e7 | ba9eb49a7d15c3d7df3ad1c4a32731b99cb3872944fe9b57137388afe58cb04d | a6568bbe1b0093601a72b8fbb3972fe098fc41866ae558c461bd7c8bed01b752 |
| C# | 298fa3867cd203c271cf9a4fd5c33ab287d77886e8531343d5ac512e74f302f8 | 1628569ddffc0d7dd48c20c6276e46883db7da4fa459aac80ab15a96576947de | 4441cdcf57c896d53f5b115b664194ee1ad2c351e797d2345228cf8f4464cf0e |

Thời gian triển khai đúng lần chạy cuối: JS 0.101 s, Python 0.131 s, C# 1.238 s (có build). Đây là một lần đo, không so sánh tốc độ công bằng giữa ngôn ngữ.

Mutant xóa tăng result bị phát hiện ở cả ba ngôn ngữ, 32.640 kết quả sai mỗi runtime; ví dụ a=0,b=1, mong đợi 1, thực tế 0. Mutant JS trả tổng cả khi vượt 255 bị phát hiện ở 32.640 cặp, phản ví dụ a=1,b=255, mong đợi null, trả 256. Exit 0 nhưng không có dữ liệu: NoEvidence. Ngoại lệ thực thi: ExecutionFailed. Chỉ runtime test trên miền được khai báo, không thay thế proof của Rattle.

## Regression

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
| Chrome E2E thật | 13/13 |
| **Tổng** | **256/256** |

API build, TypeScript, Vite, publish đều thành công; script exit 0. Chrome tạo template và thực chạy JS/Python/C#, chỉnh source, phát hiện mismatch, restore và tải JSON. Không cộng lượt chạy 35/35 trung gian hoặc từng cặp vào tổng regression. Scope và giới hạn chi tiết tại [hướng dẫn conformance](../framework-conformance.md).

Chưa phát hành latest; chưa kiểm chứng trên Windows sạch thứ hai.
