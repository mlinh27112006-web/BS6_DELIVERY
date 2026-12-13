# Hướng dẫn SPX giả lập – Module 6

## Mục đích
SPX giả lập là **ứng dụng riêng** (thư mục `spx_sim/`) đóng vai đơn vị vận chuyển bên thứ ba để trình diễn tích hợp API/webhook. Nó **không** phải SPX Sandbox chính thức và không gửi dữ liệu tới SPX thật.

## Chạy
1. Chạy `python run.py`: shop ở cổng 5000, SPX giả lập tự bật ở cổng 5001 (khi `DEMO_MODE=1`).
2. Nếu muốn chạy riêng: đặt `SPX_SIM_AUTOSTART=0`, rồi trong `spx_sim/` chạy `python server.py`. Bí mật webhook tự lấy từ `.env` của shop, hoặc đặt trong `spx_sim/.env`.

## Kịch bản demo (khoảng 5 phút)
1. SPX giả lập: **Cấp mã vận đơn mới** → ra mã `SPXVN…`.
2. Shop (`kho1`): tạo vận đơn, nhập mã đó vào **Bàn giao**.
3. SPX giả lập: **Chạy kịch bản** → *Giao lỗi 1 lần rồi giao lại* (hoặc gửi từng sự kiện).
4. Shop: chi tiết vận đơn / trang tra cứu / thông báo của khách cập nhật theo.
5. Shop (`kho1`): ở vận đơn đang giao bấm **Báo sự cố**; (`admin`): mục **Sự cố** → gửi yêu cầu → ghi nhận SPX bồi thường.
6. Shop (`admin`): **Đối soát COD** → ghi nhận tiền SPX chuyển, tải CSV.

## Cách hoạt động kỹ thuật
- SPX giả lập tạo payload JSON (`tracking_no`, `carrier_status`, `location`, `note`, `event_at`, `received_by` khi giao xong), ký HMAC-SHA256 bằng `SPX_WEBHOOK_SECRET`, gửi HTTP POST kèm header `X-Signature` tới `/api/spx/webhook`.
- Shop xác thực chữ ký, tìm vận đơn theo `carrier_tracking_no`, rồi gọi nghiệp vụ `add_event` (ghi hành trình, đổi trạng thái theo luật, tạo thông báo). Sự kiện gửi trùng được bỏ qua.
- SPX giả lập chỉ lưu danh sách kiện của riêng nó trong `spx_sim/data.json`.

## Lỗi thường gặp
- HTTP 401: hai bên khác `SPX_WEBHOOK_SECRET`. HTTP 404: mã SPX chưa được nhập vào bước Bàn giao. HTTP 422: vi phạm luật chuyển trạng thái (ví dụ giao lại khi chưa giao lỗi). Mã 0: shop chưa chạy.
- Không dán mã demo lên kiện thật; khi có tài liệu SPX chính thức cần viết lại phần gửi/nhận theo đúng đặc tả.
