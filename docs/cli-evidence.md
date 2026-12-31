# CLI kiểm chứng và replay

CLI được tích hợp vào executable Studio, không cần cài thêm Python hoặc .NET SDK cho **client** khi dùng bản Windows self-contained. Server Studio phải đang chạy trong một phiên riêng, dùng workspace tin cậy và đã cấu hình Rattle/AnTT cùng runtime cần kiểm tra. Không cần mở trình duyệt.

Ví dụ với workspace mẫu tên `division`, đã tạo từ template phép chia Euclid. Chạy từ thư mục phiên bản đã cài:

    .\app\RattleStudio.Api.exe --cli verify --workspace division --language javascript --contract euclidean-divrem-u8-v1 --port 7215 --out division-evidence.json
    .\app\RattleStudio.Api.exe --cli inspect --evidence division-evidence.json
    .\app\RattleStudio.Api.exe --cli replay --workspace division --evidence division-evidence.json --port 7215

Từ source dùng `dotnet <đường-dẫn-RattleStudio.Api.dll> --cli ...` thay executable. Chọn đúng cổng của server. Hợp đồng cộng `iterative-add-u8-v1`, hợp đồng chia `euclidean-divrem-u8-v1`; runtime `javascript`, `python`, `csharp`. `--cli help` liệt kê tham số.

- Verify thực thi proof và test đủ miền giá trị qua local API, xuất JSON nhỏ chỉ khi kết quả đầy đủ; chỉ tạo file mới, không ghi đè.
- Inspect kiểm tra schema, miền giá trị và SHA-256 của identity, không chạy proof. IntegrityMatchedOnly không phải chứng nhận khoa học hoặc chữ ký.
- Replay đọc identity, tự chọn đúng contract/runtime, chạy lại proof + runtime mới, yêu cầu Evidence ID trùng. Nếu chỉ sửa comment nguồn vẫn có thể khác ID.
- CLI chỉ gọi IPv4 loopback, không proxy, không theo redirect, không nhận URL bên ngoài, không xuất session token hay đường dẫn tạm/log. Bản ghi chứa hash và định danh runtime; kiểm tra quyền chia sẻ trước khi gửi. Không chạy mã workspace không tin cậy.

## CI exit codes

| Code | Ý nghĩa |
| --- | --- |
| 0 | Verify: proof tham chiếu + runtime khớp; replay: Matched; inspect: chỉ toàn vẹn |
| 2 | Tham số không hợp lệ |
| 3 | Runtime mismatch hoặc replay khác ID |
| 4 | Chưa xác lập kết quả: thiếu server/engine, model không khớp, busy, nguồn thay đổi, hủy hoặc lỗi giao thức |
| 5 | File evidence không hợp lệ hoặc không ghi được output |

Các lệnh (ngoại trừ help) xuất một JSON gồm status, exitCode, evidenceId và counterexample nếu có. CI cần dùng exit code verify/replay, không dùng inspect để kết luận proof đã chạy. Proof chỉ áp dụng model Rattle, runtime ngoài Rattle là kiểm tra hữu hạn độc lập, không phải proof tương đương chương trình.

## Batch qua CLI / CI

Studio đang chạy ở loopback, workspace có đủ ba implementation JavaScript, Python và C#. CLI không nhận URL từ xa.

    RattleStudio.Api.exe --cli batch --workspace interval-demo --contract interval-overlap-nibble-v1 --port 7215 --out batch.json
    RattleStudio.Api.exe --cli batch-inspect --evidence batch.json
    RattleStudio.Api.exe --cli batch-replay --workspace interval-demo --evidence batch.json --port 7215

Batch chạy một proof mới, ba runtime đủ miền hữu hạn; chỉ xuất file khi tất cả đều đạt. File `batch.json` riêng biệt với evidence đơn, chứa đúng ba identity theo thứ tự javascript, python, csharp và cùng identity proof. Batch ID là SHA-256 của chuỗi UTF-8 gồm tag rattle-multi-runtime-v1, contract và ba evidence ID, cách nhau bởi LF. Không ghi token, đường dẫn máy hay log thô; không ghi đè file đã có. Dùng tên output riêng mỗi lần.

Inspect chỉ kiểm tra integrity và tính đầy đủ của envelope (không xác thực nguồn gốc, không chạy proof). Replay chạy proof và cả ba runtime mới, so sánh batch ID; thay đổi dù chỉ một implementation cũng không thể nhận Matched với ID cũ. Exit 3 khi mismatch hoặc identity khác, exit 4 khi chưa xác lập được kết quả, exit 5 khi file evidence không hợp lệ hoặc không ghi được. CI phải kiểm tra exit code; không coi inspect thành kết quả proof. Chỉ chạy code trong workspace tin cậy.

## Chuyển evidence giữa Studio và CLI

Trong panel Bằng chứng tổng hợp, chạy proof + runtime hoặc kiểm chứng cả 3 runtime, sau đó chọn “Xuất evidence portable”. Studio tải đúng envelope CLI; ID từng runtime và ID batch không đổi so với CLI cùng nguồn. Nếu nguồn đã thay đổi hoặc kết quả không đủ, không xuất file portable. Nút xuất JSON tổng hợp/batch cũ vẫn dành cho chẩn đoán cục bộ, không thay thế portable envelope.

Nhập JSON portable tối đa 64 KiB vào **Evidence portable (CLI / Studio)**. Hệ thống kiểm tra cấu trúc và digest, từ chối duplicate key, field lạ, batch thiếu hoặc proof identity khác nhau. Trạng thái IntegrityMatchedOnly không có nghĩa là đã chạy proof, không xác thực tác giả. Chọn workspace tin cậy và bấm “Chạy lại evidence đã nhập”. Matched chỉ khi proof mới, runtime mới và snapshot khớp mọi ID; Different nếu runtime sai hoặc ID khác; NotEstablished nếu không có kết quả đầy đủ. Không tự chạy khi nhập file. Nội dung nhập không tạo file ở server và không gửi dữ liệu ra ngoài localhost.

## Campaign: kiểm chứng nhiều hợp đồng theo một kế hoạch

Tạo sẵn các workspace từ mẫu tương ứng trong Studio, sau đó tạo file JSON nhỏ, ví dụ:

```json
{
  "schemaVersion": 1,
  "entries": [
    { "workspace": "division", "contract": "euclidean-divrem-u8-v1" },
    { "workspace": "interval", "contract": "interval-overlap-nibble-v1" },
    { "workspace": "allocation", "contract": "priority-allocation-u8-v1" }
  ]
}
```

    .\RattleStudio.Api.exe --cli campaign --manifest campaign.json --port 7215 --out campaign-result.json

Manifest có 1–8 workspace khác nhau, không chứa URL/đường dẫn tùy ý; chỉ nhập plan tự tạo hoặc đã kiểm tra. Toàn bộ manifest được xác nhận trước khi gọi API local. Mỗi mục chạy tuần tự một proof mới và ba runtime, không dùng evidence cũ thay cho thực thi. Có thể thêm `expectedBatchId` (64 ký tự hex viết thường) từ kết quả đã lưu cho từng mục để replay và so sánh định danh. Nếu kết quả đúng toán học nhưng byte mã khác, trạng thái là Different. File output là báo cáo các mục, không ghi đè file cũ; có thể đưa từng `evidence` thành file batch riêng để dùng batch-inspect hoặc batch-replay. Khi bị hủy hoặc không lấy được session thì command không tạo báo cáo hoàn chỉnh.

Exit 0: tất cả đạt; 3: ít nhất một sai lệch (kể cả khi mục khác chưa có kết luận); 4: ít nhất một mục chưa có kết luận và không có sai lệch đã xác định; 5: file manifest hoặc output không hợp lệ. Đọc cả số lượng `passed`, `mismatches`, `notEstablished` và từng trạng thái. Đây là đợt kiểm chứng các snapshot riêng theo thời gian, không phải snapshot nguyên tử của tất cả workspace hoặc chứng minh cho cả ứng dụng. Kiểm tra lại nếu file được sửa trong hoặc sau đợt chạy.
