# Hợp đồng phép chia Euclid

Với hai số nguyên không dấu 8 bit `a,b ∈ [0,255]` và `b > 0`, mô hình Rattle trả thương và số dư `(q,r)`:

    a = q × b + r
    0 ≤ r < b
    q = floor(a/b), r = a mod b

Mô hình trực tiếp dùng phép chia và modulo; bảo đảm tính đúng bằng proof machine-checked, chứng minh cả hai kết quả, với witness 17÷5 và 255÷1. Trường hợp b=0 nằm ngoài tiền điều kiện proof; API runtime có quy ước rõ trả null/None thay vì chia cho 0.

Để tương thích oracle số nguyên hiện tại, implementation trả mã `256×q+r` (q,r trong 0..255 nên mã hóa đơn trị), hoặc null/None. Khi có phản ví dụ, dễ giải mã số mong đợi bằng thương/dư của phép chia mã cho 256. Ví dụ 17÷5 cho mã 770, q=3 và r=2. JavaScript, Python, C# mẫu dùng phép trừ lặp; oracle dùng phép chia/modulo độc lập trên 65.536 cặp, trong đó 65.280 cặp b>0 và 256 cặp b=0. Không suy diễn proof của model thành proof code JS/Python/C#.

## Sử dụng

1. Tạo workspace mẫu **Phép chia Euclid C#/JS/Python + proof Rattle**.
2. Chọn workspace và hợp đồng **Chia Euclid u8** ở panel Đối chiếu hoặc Bằng chứng tổng hợp.
3. Chạy runtime hoặc proof + runtime, đối chiếu lại ID, xuất JSON. Không chọn hợp đồng cộng cho model chia: hệ thống sẽ từ chối tổng hợp trước khi thực thi.
4. Tệp implementation.mjs dùng hàm dividePacked(a,b), Python divide_packed(a,b), C# Implementation.DividePacked(int a,int b). Chỉ chạy source local tin cậy.

API `POST /api/contracts/check` và `POST /api/conformance/check` bổ sung trường tùy chọn `contract` = `euclidean-divrem-u8-v1`; nếu bỏ qua vẫn là `iterative-add-u8-v1`. GET nguồn nhận cùng tham số. Hợp đồng không được hỗ trợ trả 400. Evidence ID bao gồm mã hợp đồng, source và runtime identities; không dùng chung ID giữa hai hợp đồng. Mã hóa kết quả là quy ước đối chiếu, không phải proof tương đương ngôn ngữ.

Proof riêng được kiểm tra bằng Rattle thực; test negative làm hỏng thương, chia 0, thay model, chọn nhầm hợp đồng hoặc replay khác runtime. Xem runner hồi quy và báo cáo.
