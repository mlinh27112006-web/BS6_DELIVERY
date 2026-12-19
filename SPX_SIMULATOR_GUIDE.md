# Hướng dẫn SPX giả lập – Module 6

## Mục đích
Trang `/spx/` đóng vai bưu cục của SPX Express để trình diễn tích hợp API và webhook. Nó **không** phải SPX Sandbox chính thức và không gửi dữ liệu tới SPX thật. Chỉ bật khi `DEMO_MODE=1`.

## Chạy
Chỉ cần `python run.py`. Đăng nhập nhân viên kho (`kho1`) rồi bấm **SPX giả lập** trên menu, hoặc mở http://127.0.0.1:5000/spx/ (không cần đăng nhập vì SPX là bên ngoài).

## Luồng của một kiện
1. Kho (`kho1`): tạo vận đơn rồi bấm **Gửi đơn cho SPX**. Hệ thống gọi API đăng đơn của SPX và nhận về mã vận đơn (không phải gõ mã).
2. Trang SPX: kiện hiện ra ở trạng thái *SPX đã nhận kiện*. Mỗi kiện chỉ có nút của bước tiếp theo:

| Trạng thái ở SPX | Nút có thể bấm |
|---|---|
| SPX đã nhận kiện | Chuyển đến trung tâm khai thác |
| Đang trung chuyển | Đưa đi giao |
| Đang đi giao | Giao thành công, hoặc Giao thất bại (chọn lý do) |
| Giao thất bại | Giao lại, hoặc Hoàn hàng về shop (sau 3 lần lỗi chỉ còn Hoàn hàng) |

3. Quay lại kho, trang tra cứu và thông báo của khách để thấy trạng thái và hành trình cập nhật theo.
4. Kho báo sự cố ở kiện đang giao; quản trị viên (`admin`) vào mục **Sự cố** để gửi yêu cầu bồi thường và ghi nhận kết quả.
5. Quản trị viên: **Đối soát COD**, ghi nhận tiền SPX chuyển, tải CSV.

## Cách hoạt động kỹ thuật
- **Đăng đơn**: shop gửi `client_order_code` (mã đơn của shop), người nhận và tiền thu hộ tới `POST /spx/api/v1/orders` (có chữ ký HMAC-SHA256) và nhận lại `tracking_no`. Gửi lại cùng đơn thì nhận lại đúng mã cũ, giống GHN và GHTK.
- **Cập nhật trạng thái**: mỗi nút bấm là một yêu cầu `POST /api/spx/webhook` ký HMAC-SHA256 (`tracking_no`, `carrier_status`, `location`, `note`, `event_at`, `received_by` khi giao xong). Cổng webhook xác thực chữ ký, tìm vận đơn theo `carrier_tracking_no`, rồi gọi nghiệp vụ `add_event` (ghi hành trình, đổi trạng thái theo luật, tạo thông báo). Sự kiện trùng được bỏ qua.
- Người ký nhận khi giao thành công là người nhận của đơn; địa điểm là bưu cục SPX của tỉnh nhận hàng.

## Lỗi thường gặp
- `/spx/` báo 404: `DEMO_MODE` đang tắt.
- Danh sách trống: chưa có vận đơn nào được gửi cho SPX.
- "Bước này không hợp lệ": kiện đã đổi trạng thái ở nơi khác (tải lại trang).
