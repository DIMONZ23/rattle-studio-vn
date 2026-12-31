# Báo cáo bàn giao bản phát hành RC14 (31/12/2026)

Commit ứng dụng đã nghiệm thu: `36d30c6bff292e78eadb270096f34fdf249f1bd9`. Candidate cục bộ, chưa phát hành.

## Module Release Handoff

- Kiểm tra checkout sạch, commit chính xác và kết quả gate trước khi tạo bàn giao.
- Đối chiếu SHA-256 của hai artifact, manifest 354 file trong ZIP Windows, phiên bản và commit; xác minh engine, compiler, AnTT và ghi nhận nguồn.
- Kiểm tra liên kết bốn evidence ID với kết quả proof, runtime và snapshot nguồn; từ chối nếu dữ liệu thiếu hoặc không nhất quán.
- Sinh RELEASE-NOTES.md, SHA256SUMS và release-handoff.json, không ghi đè, không tự tạo tag hay upload.

## Nghiệm thu trên máy phát triển Windows / WSL

| Phạm vi | Kết quả |
| --- | ---: |
| Test handoff (dữ liệu giả lập và trường hợp sai) | 15/15 PASS |
| Hồi quy đầy đủ, gồm 19 Chrome E2E và 15 test handoff | **508/508 PASS** |
| Package Windows RC14 | **75/75 PASS** |
| Nâng cấp RC2 → RC14 và restart | **16/16 PASS** |
| Handoff trên artifact thật | PASS, exit 0 |

Kiểm tra checksum sai, commit sai, dữ liệu gate thiếu, byte nguồn thay đổi, đường dẫn ZIP không hợp lệ và từ chối ghi đè. Đã thử tương thích riêng với artifact RC13; sau đó chạy gate thực tế RC14. Các nhóm có phạm vi giao nhau, không cộng thành số test độc lập.

## Artifact đã xác minh

| File | SHA-256 |
| --- | --- |
| RattleStudioVN-0.2.0-rc.14-win-x64.zip | `598eda105bac779aa6ceebe8cc13cefe6a72d03317d7cf69ad4607db44bb64bf` |
| RattleEngineVN-linux-x64.tar.gz | `75a086f4d4827c12ae14dde523a6d45aa8c84d0e0a7b840efb9acbf757bb8e01` |

Bốn định danh evidence JS (cộng u8, Euclid, giao khoảng, phân bổ) khớp RC13. Handoff không phải chữ ký số hay proof mới. Proof xác minh mô hình Rattle, còn đối chiếu runtime chỉ bao phủ miền hữu hạn đã ghi. Chưa kiểm tra Windows sạch thứ hai hoặc workflow hosted GitHub. Chưa tạo release/tag. Xem [quy trình bàn giao và tái lập](../release-handoff.md).
