# SPX giả lập (ứng dụng độc lập)

Đóng vai SPX Express: cấp mã vận đơn và gửi sự kiện (đang trung chuyển, đi giao, giao lỗi, đã giao, hoàn hàng)
tới web shop qua `POST /api/spx/webhook` có chữ ký HMAC-SHA256. Nó **không** dùng chung database hay đăng nhập với shop.

## Chạy
1. Chạy web shop: `python run.py` (cổng 5000).
2. Trong thư mục `spx_sim`: sao chép `.env.example` thành `.env`, điền **cùng** `SPX_WEBHOOK_SECRET` với `.env` của shop.
3. `python server.py` rồi mở http://127.0.0.1:5001

## Demo
1. Ở SPX: bấm **Cấp mã vận đơn mới** để lấy mã SPXVN…
2. Ở shop (đăng nhập `kho1`): tạo vận đơn, nhập mã SPX đó vào ô **Bàn giao**.
3. Ở SPX: chọn **Chạy kịch bản** (giao thành công / giao lỗi rồi giao lại / hoàn hàng) hoặc gửi từng sự kiện.
4. Ở shop: mở chi tiết vận đơn hoặc trang tra cứu của khách để xem trạng thái, hành trình và thông báo.

Chỉ dùng để học và demo, không phải SPX Sandbox chính thức. Ứng dụng chỉ nên chạy ở 127.0.0.1.
