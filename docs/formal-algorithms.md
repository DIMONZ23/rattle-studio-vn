# Chứng minh thuật toán vòng lặp và tạo dự án mẫu

## Thuật toán đã kiểm chứng

Trong [mẫu iterative_add](../tests/fixtures/loop-good/src/lib.rt), đầu vào `base` và `delta` là số không dấu 8 bit. Tiền điều kiện: `base + delta ≤ 255`. Hậu điều kiện: `result = base + delta`.

Thuật toán tăng result từ base và giảm remaining từ delta:

- Khởi tạo: result + remaining = base + delta.
- Bất biến: result + remaining = base + delta và result + remaining ≤ 255.
- Mỗi bước có remaining > 0. Hai thay đổi +1 và −1 giữ tổng không đổi; không tràn kiểu u8.
- Hàm giảm: remaining thuộc số tự nhiên và giảm nghiêm ngặt sau từng vòng; tổng số vòng là delta, vì vậy có kết thúc.
- Khi remaining = 0, bất biến suy ra result = base + delta.
- `#[total]` yêu cầu chứng minh kết thúc và không panic. Hai hàm witness gọi với (base, delta) = (0, 255) và (255, 0), chứng minh có các lời gọi hợp lệ ở biên và trả 255. Đây không phải chứng minh tính đầy đủ của mọi đặc tả nghiệp vụ.

Bất biến/measure được viết trong [Invariants.antt](../tests/fixtures/loop-good/proofs/Invariants.antt). Bản [sai kết quả](../tests/fixtures/loop-wrong/src/lib.rt) làm mất bất biến khi bỏ tăng result. Bản [không tiến triển](../tests/fixtures/loop-nontermination/src/lib.rt) không làm giảm measure. Checker phải phản bác các nghĩa vụ tương ứng; không chạy vòng lặp vô hạn để kết luận.

## Sử dụng trong Studio

1. Trong Developer Workspace, chọn Mẫu dự án (Công thức số học Rattle hoặc Bất biến vòng lặp Rattle), nhập tên dự án mới rồi tạo.
2. Mở file `src/lib.rt` hoặc `proofs/Invariants.antt`. Các file được tạo là bản sao byte chính xác từ fixture đã kiểm chứng, nguyên cú pháp Rattle/AnTT. Tạo mẫu không tự động chứng minh project mới.
3. Chọn workspace đó tại mục Rattle, tiến hành kiểm chứng thực tế. So sánh SHA, xem nghĩa vụ và phản ví dụ khi code sai. Xuất JSON bằng chứng nếu cần.
4. Nếu chỉnh sửa, Studio đối chiếu snapshot; chạy proof lại để xác nhận mã mới. Những mẫu này không chứng nhận code bên ngoài Rattle.

Mẫu được nhúng cùng assembly từ các fixture gốc. API chỉ chấp nhận các ID mẫu cố định; chỉ tạo tên workspace mới trong trusted root, không ghi đè workspace tồn tại; dữ liệu được chuẩn bị tại staging riêng và công bố bằng rename thư mục cùng root. Không chép source dự án khác. Scope proof tiếp tục là thư viện Rattle đã chạy, không phải mọi executable.

## Cách kiểm tra

Cấu hình compiler thật theo [hướng dẫn engine](../packaging/ENGINE-README.md), build Release API rồi chạy:

    python tests/loop_proof_smoke.py

Kiểm tra bao gồm proof thực của mẫu tạo từ API, phản ví dụ bảo toàn bất biến và giảm nghiêm ngặt, cú pháp lỗi, exact manifest, quyền truy cập, tên mẫu sai, xung đột tên, và thay đổi tệp. Test Chrome mở Studio, tạo project loop và chạy checker thật.

Xem [kiểm chứng công thức](formal-correctness.md) để biết phạm vi, trust boundary và định dạng evidence.
