# Đối chiếu công thức đa ngôn ngữ

## Mục tiêu và phạm vi

Rattle Studio tách hai bằng chứng: proof machine-checked của mô hình Rattle và đối chiếu runtime của một implementation cụ thể. Module này hỗ trợ hợp đồng cố định iterative-add-u8-v1:

- Miền đầu vào: a,b là hai số nguyên 0..255, 65.536 cặp có thứ tự.
- 32.896 cặp có tổng ≤255: trả đúng a+b.
- 32.640 cặp vượt giới hạn: API runtime phải trả null (C#/JS) hoặc None (Python). Đây là điều kiện bổ sung ở runtime; tiền điều kiện trong proof Rattle chỉ mô tả miền hợp lệ, không tự chứng minh chính sách từ chối bên ngoài miền.

Oracle độc lập của Studio tính tổng bằng số nguyên đủ rộng, kiểm từng phần tử theo thứ tự chuẩn a×256+b. Không dựa vào số PASS tự báo từ chương trình. Kết quả MatchedFiniteDomain chỉ xảy ra khi runtime trả đúng tất cả 65.536 phần tử và không lỗi. Thiếu/truncate output, lỗi build, timeout, ngoại lệ hoặc kết quả không hoàn chỉnh không được ghi là đúng.

## Sử dụng

1. Tạo workspace mới bằng mẫu **Đối chiếu C#/JS/Python với mô hình Rattle**. Studio tạo các file Rattle src/lib.rt, proofs/Lib.antt, proofs/Invariants.antt và ba file triển khai bên dưới. Không ghi đè workspace cũ.
2. Chọn workspace ở mục Rattle và chạy proof nếu muốn xác nhận mô hình thật. Mẫu loop có [hợp đồng, bất biến và measure](formal-algorithms.md).
3. Chọn workspace và ngôn ngữ tại mục Đối chiếu công thức đa ngôn ngữ, bấm **Đối chiếu 65.536 cặp**.

| Ngôn ngữ | Tệp gốc workspace | Giao diện cần triển khai |
| --- | --- | --- |
| JavaScript | implementation.mjs | export function iterativeAdd(a, b) |
| Python | implementation.py | def iterative_add(a, b): |
| C# | implementation.cs | public static class Implementation, public static int? IterativeAdd(int a, int b) |

Yêu cầu Node.js, Python, .NET SDK 10 tương ứng. Không có SDK thì không thể compile C#. Sử dụng module đơn file không có dependency bên ngoài; để kiểm tra logic nghiệp vụ của Vue/React/Angular, tách hàm thuần phù hợp vào file ứng viên. Các test framework tổng quát sẵn có vẫn là luồng riêng. Không tự động chứng minh framework, arbitrary source hoặc executable.

## Dữ liệu bằng chứng

- Tệp source được đọc từ workspace tin cậy, băm byte chính xác (source.sha256), copy vào thư mục tạm riêng và chạy harness cố định.
- Mỗi runtime trả toàn bộ mảng kết quả thực; oracle C# đối chiếu độc lập, ghi số cặp, số sai và phản ví dụ runtime đầu tiên. SHA kết quả là SHA-256 stdout đã giải mã UTF-8; harness SHA bao gồm tên/text wrapper và project C# khi có.
- Xuất JSON schemaVersion 1, evidenceType finite-runtime-conformance, runtime version, source/harness/output SHA, mã hợp đồng, SHA snapshot mô hình Rattle tham chiếu và lần so sánh hiện tại. Mô hình tham chiếu lấy từ loop fixture nhúng; proof Rattle phải chạy riêng và kiểm tra cùng SHA. Bản ghi không có chữ ký bên thứ ba.
- Khi chọn workspace/ngôn ngữ khác, kết quả cũ bị xóa khỏi panel; khi lưu source qua editor thì đối chiếu lại. Với thay đổi ngoài Studio, dùng nút Đối chiếu SHA hoặc chạy lại; chỉ xác nhận tại thời điểm đối chiếu.
- API GET /api/conformance/source?workspace=...&language=... và POST /api/conformance/check yêu cầu session. Không nhận arbitrary command. Thực thi mã người dùng local tin cậy, không phải sandbox an toàn với mã đối nghịch. C# có bước build; giới hạn thời gian và output để tránh treo. Không đảm bảo mọi môi trường máy khác giống hệt PC09.

## Kiểm tra

Build Release API, cấu hình compiler Rattle thật theo [engine README](../packaging/ENGINE-README.md), PATH chứa runtime/SDK:

    python tests/framework_conformance_smoke.py

Script chạy proof thật cho mô hình template, rồi runtime của cả ba ngôn ngữ, các mutant, lỗi ngoài miền và lỗi thực thi. Chrome kiểm tra tạo mẫu, chạy đủ ba runtime, chỉnh sửa, nhận mismatch/stale, khôi phục và xuất evidence. Xem [báo cáo](reports/framework-conformance.md).
