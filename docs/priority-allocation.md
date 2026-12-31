# Hợp đồng phân bổ ưu tiên

Mô hình tổng quát nhỏ: a là lượng tài nguyên có sẵn trong 0–255; byte b mang hai nhu cầu p = b / 16, q = b % 16 (chia nguyên). Cấp ưu tiên p trước q. Mỗi nhu cầu thuộc 0–15. Tất cả 65.536 cặp byte hợp lệ.

- x = min(a,p); y = min(a-x,q); r = a-x-y.
- 0 ≤ x ≤ p, 0 ≤ y ≤ q, x+y+r = a. Nếu x < p thì y=r=0; nếu y < q thì r=0.
- Model Rattle trả bộ ba (x,y,r) và có postcondition bảo toàn, giới hạn, đủ nhu cầu khi có tài nguyên và ưu tiên. Oracle độc lập tính min; runtime mẫu thực hiện cấp từng đơn vị.
- Runtime trả số nguyên x×65536 + y×256 + r. Mã hóa duy nhất vì x,y,r đều nhỏ hơn 256.

Ví dụ a=15, b=0xc8 (12,8) → (12,3,0). a=255, b=255 (15,15) → (15,15,225).

Chọn template allocation trong Workspace Editor; chọn priority-allocation-u8-v1 ở hai panel kiểm chứng. Có thể kiểm thử riêng hoặc batch cả 3 runtime.

    RattleStudio.Api.exe --cli batch --workspace allocation-demo --contract priority-allocation-u8-v1 --out allocation.json
    RattleStudio.Api.exe --cli batch-replay --workspace allocation-demo --evidence allocation.json

Không suy rộng ra miền số nguyên tùy ý, hàng đợi nhiều nhu cầu hoặc concurrency; không chứng minh implementation ngoài Rattle bằng proof model. Hãy tạo workspace tin cậy và giữ checksum của nguồn.
