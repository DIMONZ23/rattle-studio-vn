# Hợp đồng giao hai khoảng nửa mở

## Mô hình toán học

Cho hai khoảng nửa mở [s₁,e₁), [s₂,e₂) với sᵢ ≤ eᵢ. Độ dài phần giao là max(0,min(e₁,e₂)−max(s₁,s₂)). Khoảng rỗng và hai khoảng chỉ chạm đầu mút đều có độ dài giao bằng 0. Mô hình Rattle chứng minh bốn trường hợp giao dương và hai trường hợp rời nhau, cận trên theo độ dài từng khoảng, đối xứng và hai witness. Không dùng số âm hoặc phép trừ có underflow trong thân hàm.

Để kiểm tra hữu hạn bằng runtime, mỗi byte x mã hóa một khoảng: s = floor(x/16), e = x mod 16. Có 136 khoảng hợp lệ, 18.496 cặp hợp lệ và 47.040 cặp có đầu > cuối, tổng 65.536 cặp. Với input sai, implementation trả null/None; model chỉ có tiền điều kiện cho khoảng hợp lệ. Oracle C# dùng công thức min/max, còn implementation JS, Python và C# độc lập đếm vị trí nguyên trong giao. Ví dụ 0x16, 0x39 biểu diễn [1,6), [3,9), giao dài 3; [1,6), [6,9) chạm nhau, dài 0.

## Thử nghiệm

Tạo workspace bằng mẫu **Giao khoảng C#/JS/Python + proof Rattle**. Chọn **Giao hai khoảng nửa mở** ở panel đối chiếu và panel bằng chứng tổng hợp. Runtime entrypoint: `overlapPacked(a,b)` (JS), `overlap_packed(a,b)` (Python), `Implementation.OverlapPacked(int a,int b)` (C#). Chạy proof + runtime, sau đó replay bằng evidence ID.

CLI: `--cli verify --workspace interval --language javascript --contract interval-overlap-nibble-v1 --port 7215 --out interval-evidence.json`, tiếp theo `--cli replay --workspace interval --evidence interval-evidence.json --port 7215`.

Test âm: implementation tính nhầm điểm cuối bao gồm, khoảng đảo trả 0 thay vì null, model thay đổi, proof sai, chọn nhầm hợp đồng hoặc runtime. Proof áp dụng model Rattle, không chứng minh toàn bộ chương trình ngoài Rattle. Chỉ chạy mã local tin cậy. Xem [CLI](cli-evidence.md).
