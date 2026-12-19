# BS6 Module 6 — Ghi Chú Nâng Cấp & Phạm Vi Thiết Kế (Shop Sách Nhỏ + ĐVVC Bên Thứ 3)

## 1. Xác định rõ phạm vi Module 6 (Giao hàng)
Trong **Project 1: Book Shop (7 module)**, nhóm chỉ xây dựng **Module 6 — Giao hàng**, hướng tới mô hình **shop sách nhỏ ít nhân lực, không có shipper riêng** mà bàn giao kiện hàng cho đơn vị vận chuyển bên thứ 3 (**SPX Express**):
- **Không ôm đồm việc của nhóm khác:** Phân quyền (BS1), Quản lý sách (BS2), Đặt hàng (BS3), Thanh toán (BS4), Tìm kiếm (BS5), Chăm sóc KH (BS7) chỉ dùng dữ liệu/giao diện giả lập tối thiểu để BS6 chạy độc lập khi demo.
- **Tập trung trọn vẹn vào vận hành giao hàng qua ĐVVC bên thứ 3:** báo phí theo cân nặng & vùng (`GET /api/shipping/quote`), tạo vận đơn hàng loạt, in phiếu gửi A6 có mã vạch, gửi đơn hàng loạt sang SPX lấy mã vận đơn tự động, biên bản bàn giao bưu tá cuối ngày, nhận webhook HMAC-SHA256 cập nhật hành trình, xử lý giao lỗi / hoàn hàng, đối soát COD & khiếu nại bồi thường sự cố.

## 2. Các hạng mục đã cải thiện (Bản hoàn thiện cuối kỳ)
1. **Dọn sạch 37 file cũ & 3 thư mục thừa:** gỡ bỏ bản SQLite cũ (`app/app.py`, `app/bs6.db`, 23 template không sử dụng), `.idea/`, `.venv/` hỏng, `web-demo/` và file Word trùng để cấu trúc repo gọn gàng, chỉ còn duy nhất ứng dụng Flask + Blueprints chính thức.
2. **Nâng cấp quy trình Kho cho shop ít người:**
   - **Gửi hàng loạt cho SPX (`POST /warehouse/shipments/handover-batch`):** tick nhiều kiện `PREPARING` → gửi API đăng đơn sang SPX 1 lần duy nhất.
   - **Phiếu gửi hàng A6 có mã vạch SVG (`GET /warehouse/shipments/<id>/label` & `GET /warehouse/labels`):** hỗ trợ in lẻ và in hàng loạt nhiều phiếu A6 cùng lúc, tự sinh mã vạch không phụ thuộc thư viện ngoài.
   - **Biên bản bàn giao bưu tá SPX (`GET /warehouse/manifest`):** gom danh sách kiện đã gửi trong ngày, tổng số kiện, tổng COD và khung ký xác nhận giữa Thủ kho & Bưu tá SPX.
3. **Nâng cấp giao diện trực quan & UX:**
   - **Admin Dashboard (`/admin/dashboard`):** bổ sung biểu đồ thanh xếp chồng (stacked bar) phân bổ trạng thái vận đơn, thanh tiến độ tỷ lệ giao thành công và banner phạm vi tích hợp ĐVVC bên thứ 3.
   - **Trang đặt hàng giả lập BS3 (`/customer/checkout`):** thêm danh sách gợi ý 63 tỉnh/thành (`<datalist>`) tránh gõ sai chính tả khi tính cước nội tỉnh/liên tỉnh, kèm hiển thị thời gian giao dự kiến (ETA).
   - **SPX giả lập (`/spx/`):** thêm thanh tiến trình 4 bước trực quan trên từng kiện và hiển thị chú thích giao thức webhook ký `HMAC-SHA256`.
4. **Đồng bộ kiểm thử tự động:** khắc phục xung đột cũ giữa `tests/test_label.py` và `tests/test_warehouse_pages.py`, bổ sung test cho gửi hàng loạt, in phiếu A6 và biên bản bàn giao.
