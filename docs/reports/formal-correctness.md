# Báo cáo module kiểm chứng công thức toán học – 31/12/2026

## Kết quả kiểm chứng

Nhánh `feature/formal-correctness`, bắt đầu từ dev `b632838c24bca8c647370ad1dde44a8d4a828e30`. Engine thực tế: Rattle/AnTT đã ghim upstream `3237c1496bb7566637d2bacf51c67d8c984d4e56`; compiler final SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`.

| Fixture thực tế | Kết quả checker | Chi tiết |
| --- | --- | --- |
| correctness-good | CheckedLibrary, exit 0, 10.182 s | remaining_capacity: used ≤ capacity ⇒ result + used = capacity và result ≤ capacity. bounded_sum: left + right ≤ 255 ⇒ result = left + right. Cả hai hàm total. |
| correctness-wrong | Rejected, exit 1, 9.644 s | Trả capacity thay cho capacity − used. Phản ví dụ capacity=1, used=1. |
| correctness-overflow | Rejected, exit 1, 9.812 s | Bỏ điều kiện chống tràn; phản ví dụ left=255, right=1. |
| correctness-invalid | Indeterminate, 7.997 s | Cú pháp không hợp lệ, không giả định là phản ví dụ hay proof. |

SHA-256 của ảnh chụp library đúng:

- Source: `7af31638993ce28e9537f6d9ed946cb3a8649eb2d326886fcdd96ae4cd5620f9`
- Theorem: `afcb0d9b4b69a234954117c43997d6f58fa5152294f9849299927cc1785ba7ea`
- Typing: `768fb2c606fe957bd4b05f1c02dbbc948a78e0943a7e8871dbd75eb8130718df`

Thời gian đo trên PC09, có cache phụ thuộc đã chuẩn bị; không phải benchmark cold-start hoặc cam kết hiệu năng máy khác.

## Thay đổi sản phẩm

- Bằng chứng chứa danh sách đường dẫn và SHA-256 từng file của snapshot đã chạy. GET manifest hiện tại để đối chiếu; không trả nội dung file.
- So sánh manifest sau proof, khi lưu ở editor và theo yêu cầu. Nếu mã đổi thì báo không còn khớp. Nếu không đọc được thì báo chưa xác nhận.
- Export JSON schemaVersion 1 chứa workspace, snapshot, compiler, upstream pin, theorem/typing, verdict, chi tiết và lần đối chiếu; không phải chứng thư có chữ ký. Chọn workspace khác sẽ bỏ kết quả cũ khỏi màn hình.
- Giữ test framework riêng biệt, không quy test PASS thành chứng minh hình thức.

## Regression cuối module

| Nhóm | Đạt / tổng |
| --- | ---: |
| Core | 57/57 |
| VSTest integration (positive/negative) | 2/2 |
| HTTP nền tảng | 17/17 |
| Workspace | 24/24 |
| Cypress/Vitest | 11/11 |
| Adapter readiness | 2/2 |
| Maven | 5/5 |
| AnTT integration | 8/8 |
| AnTT HTTP | 10/10 |
| Rattle HTTP | 9/9 |
| Formal correctness HTTP mới | 27/27 |
| Chrome E2E thật | 11/11 |
| **Tổng** | **183/183** |

API build, TypeScript typecheck, Vite build và publish đều thành công. Chrome xác nhận tải JSON thành công, kiểm tra cấu trúc evidence, cảnh báo file sửa ngoài Studio sau đối chiếu thủ công, cả lưu và khôi phục file qua editor tự động đối chiếu. Các fixture cố ý sai được phân loại đúng, không phải lỗi regression. Không cộng lại các vòng test trung gian.

## Giới hạn và bước tiếp theo

Scope chỉ là thư viện Rattle và hợp đồng đã phát biểu, trong miền đầu vào của chúng. Không chứng minh toàn bộ executable C#/JS/Python, bản thân compiler, đặc tả nghiệp vụ hay OS. Chưa có kiểm thử trên Windows sạch thứ hai. Các thay đổi file bên ngoài Studio không được theo dõi liên tục; cần đối chiếu lại. Bước tiếp theo là invariant/termination của vòng lặp, kiểm tra miền không rỗng và liên kết mô hình với triển khai framework đúng phạm vi. Xem [tài liệu formal correctness](../formal-correctness.md).
