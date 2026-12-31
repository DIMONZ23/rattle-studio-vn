# Kiểm chứng đa runtime

Khi cùng một hợp đồng có ba implementation JavaScript, Python và C#, không cần chứng minh lại cùng mô hình Rattle ba lần trong một lượt kiểm chứng. Studio chạy **một proof mới** trên snapshot của model tham chiếu, rồi thực thi từng runtime độc lập trên đầy đủ 65.536 cặp đầu vào. Cả ba ngôn ngữ phải khớp oracle và đúng snapshot. Đây là tối ưu quy trình, không thay đổi logic, compiler hay độ bao phủ runtime.

## Cách sử dụng

1. Trong Workspace Editor, tạo project mẫu kiểm chứng hữu hạn, chia Euclid hoặc giao khoảng.
2. Trong phần Bằng chứng tổng hợp, chọn workspace và hợp đồng tương ứng.
3. Bấm **Kiểm chứng cả 3 runtime**. Studio hiển thị số lần gọi proof, tổng thời gian, ba kết quả runtime, phản ví dụ nếu có.
4. Khi cả ba kết quả và định danh nguồn khớp, ba evidence ID bằng với ba lượt kiểm chứng độc lập tương ứng. Bấm Đối chiếu ba snapshot để kiểm tra lại file hiện tại; nút Xuất JSON batch lưu kết quả và trạng thái đối chiếu tại thời điểm xuất.

Cần engine Rattle đã cấu hình, Node.js, Python và .NET SDK để thí nghiệm cả ba runtime. Thiếu implementation hoặc runtime, proof không đạt, kết quả sai hoặc snapshot thay đổi sẽ không cấp bất kỳ evidence ID batch nào. Không sử dụng proof lưu từ lượt trước; mỗi lượt batch mới có target proof mới và chạy lại ba runtime. Replay từng ID theo luồng đơn vẫn chạy proof và runtime mới. Định danh chứng minh nội dung model, không chứng minh tương đương toàn bộ chương trình JS/Python/C#.

## API local

Gọi POST `/api/contracts/batch` với session local và JSON:

    {"workspace":"interval","contract":"interval-overlap-nibble-v1"}

Kết quả chứa status, contract, referenceModelSha, modelProof, proofInvocations, duration và runs (mỗi runtime có before, after, runtimeTest, evidenceId). Chỉ một batch hoặc lượt kiểm chứng đơn được chạy đồng thời. Các snapshot được so sánh ở những thời điểm xác định; không phải giám sát liên tục. JSON batch là báo cáo riêng, không phải envelope CLI replay.

## Đo hiệu năng

Sau khi build API Release và cấu hình toolchain đúng, chạy trong checkout Studio:

    python tests/multiruntime_smoke.py --benchmark 5 --output artifacts/multiruntime-benchmark.json

Script tạo workspace cách ly, chạy kiểm tra thật và đo năm cặp tuần tự trên cùng model giao khoảng, ba runtime và cùng nguồn. Sắp xếp luân phiên lượt đơn trước hoặc batch trước; không chạy proof đồng thời; cache phụ thuộc đã ấm nhưng mỗi lần proof tạo target mới. Tất cả evidence ID phải khớp giữa hai đường chạy. Đo wall-clock end-to-end từ HTTP client, tính median, không phải riêng thời gian compiler, không đại diện cold-cache hay hệ thống sản xuất. Không đưa raw log, đường dẫn cá nhân hoặc dữ liệu dự án khác vào báo cáo công khai.
