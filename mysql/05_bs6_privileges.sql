-- BS6 Giao hàng - PHÂN QUYỀN CSDL cho tài khoản ứng dụng (chạy bằng tài khoản quản trị, sau 02).
-- Trigger không chặn được TRUNCATE/DROP, nên tài khoản ứng dụng không được cấp các quyền đó.
-- Chỉ cấp trên các bảng/view thực sự có trong 02_bs6_schema.sql (Shipments, ShipmentLogs, Notifications, v_cod_reconcile).
-- Đổi mật khẩu trước khi dùng thật; không đưa mật khẩu thật vào kho mã nguồn.

USE bookshop;
CREATE USER IF NOT EXISTS 'bs6_app'@'%' IDENTIFIED BY 'CHANGE_ME_BEFORE_USE';

-- Bảng của module khác (Orders, Users, Customers...): chỉ đọc
GRANT SELECT ON bookshop.Users     TO 'bs6_app'@'%';
GRANT SELECT ON bookshop.Customers TO 'bs6_app'@'%';
GRANT SELECT ON bookshop.Orders    TO 'bs6_app'@'%';
GRANT SELECT ON bookshop.OrderItems TO 'bs6_app'@'%';
GRANT SELECT ON bookshop.Books     TO 'bs6_app'@'%';

-- Vận đơn: tạo và cập nhật, không xóa
GRANT SELECT, INSERT, UPDATE ON bookshop.Shipments     TO 'bs6_app'@'%';
-- Hành trình: chỉ thêm (bổ sung cho trigger trg_logs_no_update / trg_logs_no_delete)
GRANT SELECT, INSERT         ON bookshop.ShipmentLogs  TO 'bs6_app'@'%';
-- Thông báo: tạo và đánh dấu đã đọc
GRANT SELECT, INSERT, UPDATE ON bookshop.Notifications TO 'bs6_app'@'%';
-- View đối soát COD
GRANT SELECT ON bookshop.v_cod_reconcile TO 'bs6_app'@'%';

-- Không cấp: DELETE, TRUNCATE/DROP/ALTER, quyền trên mysql.*
FLUSH PRIVILEGES;
