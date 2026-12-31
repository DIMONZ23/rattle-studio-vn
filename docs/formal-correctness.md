# Kiểm chứng tính đúng đắn — Rattle Studio VN

## Mục tiêu

Chứng minh tính chất được phát biểu chính xác trên **mã Rattle thật**, thay vì dựa vào vài đầu vào mẫu. Giữ nguyên cú pháp Rattle/AnTT. Đối với các framework bên ngoài, phân biệt proof của mô hình với test của chương trình triển khai. Không tự động chuyển test PASS thành proof PASS.

## Ví dụ công thức

| Hàm | Miền đầu vào | Hậu điều kiện | Điều cần loại trừ |
| --- | --- | --- | --- |
| remaining_capacity | capacity, used thuộc [0,255]; used ≤ capacity | result + used = capacity; result ≤ capacity | Trừ dưới 0, trả sai giá trị |
| bounded_sum | left, right thuộc [0,255]; left + right ≤ 255 | result = left + right | Tràn kiểu u8 |

Cả hai hàm dùng `#[total]`; lời gọi chỉ có bảo đảm trong miền tiền điều kiện. Tiền điều kiện của Rattle là nghĩa vụ chứng minh của caller, **không phải kiểm tra runtime tự động**. Các hàm ở [fixture đúng](../tests/fixtures/correctness-good/src/lib.rt) là chương trình Rattle được đưa vào compiler, không phải một bản mô phỏng C#.

Hai mutant độc lập: [trả sai kết quả](../tests/fixtures/correctness-wrong/src/lib.rt) và [bỏ điều kiện chống tràn](../tests/fixtures/correctness-overflow/src/lib.rt). Checker phải từ chối vì phản ví dụ thực sự thuộc mục tiêu, không phải do lỗi môi trường.

## Bằng chứng và phạm vi

- API proof tạo một bản sao UTF-8 LF của src (.rt), specs/proofs/lemmas (.antt), giới hạn file, kích thước và đường dẫn; không chạy BUILD từ workspace.
- Mỗi file được băm SHA-256. SHA tổng là SHA-256 của danh sách đã sắp xếp theo đường dẫn, mỗi dòng là `<sha256>  <relative path>\n`. Kết quả proof trả snapshot đã thực thi, không đọc lại file để gán SHA giả sau khi chạy.
- Kết quả chứa SHA compiler, upstream pin khi có bằng chứng engine, SHA theorem và typing khi checker thành công. Bản ghi thiếu bằng chứng, timeout hay lỗi cú pháp không đồng nghĩa với phản ví dụ.
- API `GET /api/rattle/source?workspace=...` đọc manifest hiện tại trong workspace đã cấp quyền (không trả nội dung file). UI đối chiếu ngay sau chạy proof, khi lưu thay đổi trong editor của Studio và khi người dùng chọn Đối chiếu mã nguồn. Chỉ là so sánh **tại thời điểm đó**, không giám sát liên tục các thay đổi bên ngoài Studio. Người dùng có thể xuất JSON (schemaVersion 1) chứa proof, SHA manifest và trạng thái lần đối chiếu.
- Chưa có chữ ký chứng nhận độc lập từ bên thứ ba. Tin cậy engine đã ghim, OS, Bazel, thư viện logic và các giả định của proof. Proof không chứng minh bản thân compiler, không chứng minh mọi executable bên ngoài hoặc tính đúng nghiệp vụ khi công thức sai/chưa đủ. Điều kiện không thể thỏa mãn cũng có thể tạo kết quả vacuous; phải review miền đầu vào, giả định và đặc tả.

## Chạy kiểm tra

Sau khi cấu hình compiler thật theo [hướng dẫn engine](../packaging/ENGINE-README.md), build API ở Release và chạy:

    python tests/formal_correctness_smoke.py

Kiểm thử gồm proof đúng, mutant sai/tràn số, lỗi cú pháp, manifest tính độc lập, bảo vệ API, thay đổi file proof/source và khôi phục byte chính xác. Kiểm thử Chrome thực tế xác nhận hiển thị hash và đối chiếu lại sau sửa file.

## Hướng phát triển đến 08/01/2027

1. Hợp đồng, bất biến vòng lặp, termination và phản ví dụ; kiểm tra cả miền giá trị biên.
2. Kết nối proof với luồng developer workspace, phân loại phạm vi, xuất bản ghi bằng chứng có hash; đối chiếu khi code đổi.
3. Mở rộng adapter đa framework, dùng kiểm tra đối chiếu triển khai thực với đặc tả; chỉ công bố chứng minh khi có chứng cứ machine-checked thích hợp cho ngôn ngữ/triển khai đó.
4. Regression, package chạy cài thực tế, review độ đúng và các giả định trước phát hành. Không đánh đổi kiểm chứng để rút ngắn thời gian.
