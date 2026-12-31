# Bằng chứng tổng hợp và chạy lại

## Phạm vi

Module nối hai lần kiểm tra thực tế cho hợp đồng `iterative-add-u8-v1`: proof machine-checked của thư viện Rattle tham chiếu cố định và kiểm tra kết quả của implementation JavaScript, Python hoặc C# trên toàn bộ 65.536 cặp đầu vào u8. Mô hình có tiền điều kiện a+b ≤ 255; runtime còn phải trả null/None nếu vượt giới hạn. Xem [hợp đồng và bất biến](formal-algorithms.md) và [oracle độc lập](framework-conformance.md).

Điều này không phải định lý tương đương giữa ngôn ngữ: proof của Rattle không tự chứng minh source C#/JS/Python, và kiểm tra hữu hạn không bảo đảm hành vi trong mọi môi trường, đầu vào ngoài miền hay mã đối nghịch.

## Sử dụng

1. Tạo workspace từ mẫu Đối chiếu C#/JS/Python với mô hình Rattle, chọn workspace và runtime ở mục **Bằng chứng tổng hợp**.
2. Bấm **Chạy proof + runtime**. Studio kiểm tra SHA của mô hình cố định, chạy proof thật, sau đó kiểm tra implementation bằng oracle độc lập.
3. Chỉ khi proof đầy đủ, cả hai snapshot khớp và không có sai lệch trong runtime mới có Evidence ID. Có thể xuất JSON tổng hợp.
4. Nhập ID đã lưu và bấm **Chạy lại và đối chiếu**. Studio thực sự chạy lại cả hai bước, không chấp nhận một ID do người dùng tự khai làm chứng minh.
5. Sau khi lưu file bằng editor, Studio đối chiếu lại SHA của cả mô hình và implementation. Với chỉnh sửa ngoài Studio, bấm Đối chiếu cả hai SHA. Đây là xác nhận tại thời điểm kiểm tra, không phải giám sát liên tục.

## Trạng thái

| Trạng thái | Ý nghĩa |
| --- | --- |
| ReferenceProofAndRuntimeMatch | Proof của mô hình cố định đã được kiểm chứng và runtime khớp toàn miền. |
| ReferenceModelMismatch | Mô hình khác snapshot cố định; không chạy proof/runtime tổng hợp. |
| ModelProofNotEstablished | Chưa có proof hoàn chỉnh của đúng mô hình. |
| RuntimeMismatch | Mô hình đúng nhưng implementation sai; có phản ví dụ. |
| RuntimeNotEstablished | Không đủ dữ liệu hoặc lỗi khi chạy implementation. |
| SourcesChanged | Snapshot không khớp tại các điểm kiểm tra; chạy lại. |
| Busy | Một lượt tổng hợp khác đang chạy. |

Không có Evidence ID hoàn chỉnh cho bất kỳ trạng thái nào ngoài ReferenceProofAndRuntimeMatch. Replay trả Matched, Different hoặc NoCompleteEvidence.

## Định danh và giới hạn

Evidence ID là SHA-256 của JSON UTF-8 với thứ tự trường cố định trong ComputeEvidenceId: schemaVersion, contract, language, scope, modelSourceSha, compilerSha, stage, pin, theoremSha, typingSha, implementationPath, implementationSha, harnessSha, runtimeVersion, outputSha, checkedPairs, mismatches. Không bao gồm thời gian, target tạm hoặc đường dẫn log. ID không phải chữ ký số hay chứng nhận độc lập. Thay đổi byte nguồn dù hành vi giống nhau vẫn tạo ID khác. Mã nguồn Rattle được băm theo manifest và implementation theo byte nguồn chính xác; bằng chứng gắn với các snapshot đã thực thi, không chứng nhận toàn bộ môi trường.

API có session: GET /api/contracts/source và POST /api/contracts/check. Chỉ dùng workspace local tin cậy. Yêu cầu engine Rattle và runtime phù hợp, không có môi trường thì không thể xác nhận. Tính toàn vẹn của hệ điều hành, toolchain và checker vẫn thuộc giả định tin cậy. JSON xuất ra chứa cả kết quả, thời điểm và lần so sánh nguồn.

## Kiểm tra

Chạy `python tests/contract_evidence_smoke.py` sau build và cấu hình engine đúng theo [hướng dẫn](../packaging/ENGINE-README.md). Chrome E2E chạy thật cả proof, runtime, replay, sửa nguồn và tải JSON. Xem [báo cáo nghiệm thu](reports/contract-evidence-replay.md).
