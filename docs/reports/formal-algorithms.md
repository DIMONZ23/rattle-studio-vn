# Báo cáo module thuật toán và mẫu formal – 31/12/2026

Base dev `c50e00807723974429effffa0eb4051699e075ab`, nhánh `feature/formal-algorithms`. Compiler final SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, upstream pin `3237c1496bb7566637d2bacf51c67d8c984d4e56`.

## Proof thật

| Case | Kết quả | Bằng chứng |
| --- | --- | --- |
| Loop template từ API | CheckedLibrary, exit 0, 10.456 s | Tiền điều kiện tổng ≤255; bất biến bảo toàn tổng và giới hạn u8; measure giảm; total; witness 0+255, 255+0. |
| Loop sai | Rejected, exit 1, 9.458 s | Nghĩa vụ loop-remaining-preserved không đúng: base=0, delta=1, remaining giảm 1→0 nhưng result không tăng. |
| Loop không tiến triển | Rejected, exit 1, 9.432 s | Nghĩa vụ loop-remaining-smaller không đúng: base=0, delta=1, remaining giữ nguyên 1. |
| Cú pháp sai | Indeterminate, 7.560 s | Không gọi là proof hoặc phản ví dụ khi lỗi cú pháp. |

Ảnh chụp loop được tạo từ template, khớp độc lập với byte fixture:

- Source: `75f26a0228c11752bbe32a1ec4a79400f3b89f0266d470920490c0e4ec0bb346`
- Theorem: `c5f82a2b12981cab2a98c8fed4d00ab4fb858b2f41af3bbf4c13e56bff7c5b14`
- Typing: `b40094dcc5415c432b5ed9a6afdd21a037f717e68f6f015926066f3af829f4f7`

Thời gian trên PC09 với dependency cache đã chuẩn bị. Không chạy mutant vô hạn trực tiếp, chỉ chứng minh nghĩa vụ giảm thất bại. Miền u8 được kiểm chứng theo contract; không suy ra chứng minh mọi ứng dụng khác.

## Cập nhật Studio

Hai template Arithmetic và Loop dùng resource nhúng chính byte fixture đã kiểm chứng. Người dùng tạo workspace, mở source/proof, chỉnh sửa và chạy engine. Tạo mới không ghi đè; template lạ, traversal và yêu cầu thiếu session bị từ chối. Test HTTP kiểm tra hash độc lập; Chrome thực tế tạo template loop và kiểm chứng theorem, hiển thị manifest Invariants.antt.

## Regression cuối

| Nhóm | Đạt / tổng |
| --- | ---: |
| Core | 57/57 |
| VSTest integration | 2/2 |
| HTTP nền tảng | 17/17 |
| Workspace | 24/24 |
| Cypress/Vitest | 11/11 |
| Adapter readiness | 2/2 |
| Maven | 5/5 |
| AnTT integration | 8/8 |
| AnTT HTTP | 10/10 |
| Rattle HTTP | 9/9 |
| Formal correctness HTTP | 27/27 |
| Loop proof và template HTTP | 36/36 |
| Chrome E2E thật | 12/12 |
| **Tổng** | **220/220** |

Build API, TypeScript, Vite và publish đều thành công, script exit 0. Không cộng lại 27 kiểm tra loop trung gian. Test cố ý sai được xác nhận là sai theo kỳ vọng.

## Tiếp theo

Liên kết contract được kiểm chứng với byte code triển khai framework khác, chạy conformance trên miền hữu hạn và ghi bằng chứng phân biệt proof Rattle với actual runtime test. Không gọi test C#/JS/Python là chứng minh hình thức. Chưa phát hành bản latest hoặc xác nhận máy Windows sạch thứ hai. Xem [hướng dẫn sử dụng mẫu](../formal-algorithms.md).
