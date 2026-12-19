# BS6 Module 6 – UI Redesign Notes

## Phạm vi

Bản này làm mới trải nghiệm dành riêng cho nhân viên kho tại Module 6 (giao hàng). Các trang khách hàng, đặt hàng, thanh toán, quản lý sách và quản trị ngoài phạm vi giao hàng được giữ nguyên.

## Các màn hình đã thiết kế lại

- `/warehouse/dashboard`: workspace tổng quan, KPI theo trạng thái, đơn chờ tạo vận đơn, đơn chờ bàn giao và đơn cần xử lý.
- `/warehouse/shipments`: bảng vận đơn, tìm kiếm, lọc trạng thái và truy cập chi tiết.
- `/warehouse/shipments/<id>`: chi tiết người nhận, địa chỉ, mã vận đơn đối tác, COD, thao tác nghiệp vụ, danh sách sách và lịch sử sự kiện.
- `base_warehouse.html`: sidebar, topbar, điều hướng và responsive layout riêng cho nhân viên kho.

## Lưu ý nghiệp vụ / SPX

- Nút tạo mã SPX giả chỉ hiện khi `DEMO_MODE=1`. Ở chế độ thật, nhân viên chỉ ghi nhận mã đối tác đã được cấp.
- Trong source gốc, các thao tác handover và event vẫn là luồng thủ công. Bản UI này không tuyên bố đã kết nối API SPX.
- Chưa có tài liệu API và credentials chính thức nên không tự suy đoán endpoint, chữ ký hoặc payload SPX.
- Khi có quyền API, tích hợp adapter phải được triển khai và kiểm thử riêng trước khi bật ở production.

## Chạy dự án

1. Giải nén ZIP.
2. Tạo môi trường Python và cài `requirements.txt`.
3. Sao chép `.env.example` thành `.env`, điền `DATABASE_URL` và `SECRET_KEY` của môi trường của bạn.
4. Khởi tạo database theo README gốc nếu là database mới.
5. Chạy `python run.py`.

## Kiểm tra trong môi trường đóng gói

- Đã kiểm tra cú pháp Python bằng `compileall`.
- Bộ unittest chưa chạy được trong môi trường đóng gói hiện tại do môi trường thực thi không có Flask và không thể tải dependency từ mạng. Hãy chạy lại lệnh unittest sau khi cài `requirements.txt` trên máy của bạn.

## Cập nhật tháng 12/2026
- Admin: tổng quan có chỉ số tiền COD/phí/sự cố, đối soát COD có lọc và xuất CSV, mục Sự cố & bồi thường.
- Kho: báo sự cố ở chi tiết vận đơn. Khách: phí giao tính theo cân nặng và tỉnh ngay trên trang đặt hàng.
- SPX giả lập nằm trong web (`/spx/`, menu kho): lấy thẳng vận đơn đã bàn giao, gửi webhook có chữ ký như SPX thật.
