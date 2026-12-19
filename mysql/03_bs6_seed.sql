-- BS6 Giao hàng - DỮ LIỆU MẪU (chạy sau 01_bs6_stub.sql và 02_bs6_schema.sql)
-- Mã vận đơn SPX (SPXVN-DEMO-xxxx) là mã mẫu, không phải mã thật.
-- Phí giao (22.000, 18.000, 35.000 đồng) là SỐ GIẢ ĐỊNH do nhóm đặt; phí thật do module đặt hàng (BS3) tính.

USE bookshop;
SET NAMES utf8mb4;

-- Đơn hàng mẫu (người nhận, địa chỉ, phí) đã được tạo ở 01_bs6_stub.sql như dữ liệu giả lập của BS3.
-- Vận đơn: #1 đang giao; #4 đã giao sau một lần thất bại, SPX báo đã thu tiền nhưng chưa chuyển cho cửa hàng.
-- Trigger trg_ship_insert chỉ cho TẠO vận đơn ở PREPARING, nên mỗi vận đơn được tạo rồi chuyển trạng thái bằng UPDATE hợp lệ.
INSERT INTO Shipments(order_id,tracking_code,service,receiver_name,receiver_phone,ship_street,ship_ward,ship_province,
  payment_method,shipping_fee,cod_amount,fee_settlement,created_by,created_at,last_update_at) VALUES
(1,'BS6-K7M2Q9X4TP','Tiêu chuẩn','Nguyễn Văn An','0901234567','12 Lê Lợi','P. Bến Thành','TP.HCM',
  'COD',22000,297000,'NET_FROM_COD',3,'2026-10-01 08:30:00','2026-10-01 08:30:00'),
(4,'BS6-R5T8W2N6ZD','Tiêu chuẩn','Lê Thị Hoa','0987654321','25 Lê Duẩn','P. Hải Châu','Đà Nẵng',
  'COD',18000,128000,'NET_FROM_COD',3,'2026-09-28 08:00:00','2026-09-28 08:00:00');
UPDATE Shipments SET status='SHIPPING', carrier_tracking_no='SPXVN-DEMO-0001', handed_over_at='2026-10-01 09:00:00',
  last_update_at='2026-10-01 14:00:00' WHERE shipment_id = 1;
UPDATE Shipments SET status='SHIPPING', carrier_tracking_no='SPXVN-DEMO-0002', handed_over_at='2026-09-28 09:00:00',
  last_update_at='2026-09-28 09:00:00' WHERE shipment_id = 2;
UPDATE Shipments SET status='FAILED', attempt_count=1, last_update_at='2026-09-28 15:00:00' WHERE shipment_id = 2;
UPDATE Shipments SET status='SHIPPING', last_update_at='2026-09-29 08:00:00' WHERE shipment_id = 2;
UPDATE Shipments SET status='DELIVERED', received_by='Lê Thị Hoa', delivered_at='2026-09-29 14:30:00',
  cod_collected=1, carrier_fee=17000, last_update_at='2026-09-29 14:40:00' WHERE shipment_id = 2;

INSERT INTO ShipmentLogs(shipment_id,visibility,status,location,note,carrier_status,event_at,changed_by,created_at) VALUES
(1,'PUBLIC','PREPARING','Kho','Đã tạo vận đơn cho 3 cuốn sách','','2026-10-01 08:30:00',3,'2026-10-01 08:30:00'),
(1,'PUBLIC','SHIPPING','Kho','Đã bàn giao cho SPX, mã vận đơn SPXVN-DEMO-0001','','2026-10-01 09:00:00',3,'2026-10-01 09:00:00'),
(1,'PUBLIC','SHIPPING','Bưu cục SPX','SPX đã lấy hàng','Đã lấy hàng','2026-10-01 14:00:00',3,'2026-10-01 14:05:00'),
(2,'PUBLIC','PREPARING','Kho','Đã tạo vận đơn cho 1 cuốn sách','','2026-09-28 08:00:00',3,'2026-09-28 08:00:00'),
(2,'PUBLIC','SHIPPING','Kho','Đã bàn giao cho SPX, mã vận đơn SPXVN-DEMO-0002','','2026-09-28 09:00:00',3,'2026-09-28 09:00:00'),
(2,'PUBLIC','FAILED','Địa chỉ nhận hàng','Khách vắng nhà','Giao hàng không thành công','2026-09-28 15:00:00',3,'2026-09-28 15:10:00'),
(2,'PUBLIC','SHIPPING','Trên đường giao','SPX giao lại lần 2','Đang giao hàng','2026-09-29 08:00:00',3,'2026-09-29 08:10:00'),
(2,'PUBLIC','DELIVERED','Địa chỉ nhận hàng','Đã giao, thu 128.000 đ','Giao hàng thành công','2026-09-29 14:30:00',3,'2026-09-29 14:40:00'),
(2,'INTERNAL','DELIVERED','Kho','Đã đối chiếu trang tra cứu SPX, khớp','','2026-09-29 15:00:00',3,'2026-09-29 15:00:00');

INSERT INTO Notifications(user_id,shipment_id,status,message,channel,is_read) VALUES
(1,1,'SHIPPING','Đơn #1 đã bàn giao cho Shopee Express, dự kiến giao trong 4 ngày.','WEB',0),
(2,2,'FAILED','Đơn #4 giao chưa thành công: Khách vắng nhà.','WEB',1),
(2,2,'DELIVERED','Đơn #4 đã giao thành công.','WEB',1);

-- Truy vấn mẫu 1 (F04, khách tra cứu): chỉ các mốc PUBLIC, sắp theo thời điểm sự kiện (event_at)
SELECT l.event_at, l.status, l.location, l.note
  FROM ShipmentLogs l JOIN Shipments s ON s.shipment_id = l.shipment_id
 WHERE s.tracking_code = 'BS6-K7M2Q9X4TP' AND l.visibility = 'PUBLIC' ORDER BY l.event_at;

-- Truy vấn mẫu 2 (F06, cảnh báo): vận đơn đang giao hoặc giao thất bại, quá 3 ngày chưa cập nhật
SELECT shipment_id, tracking_code, carrier_tracking_no, status, last_update_at
  FROM Shipments WHERE status IN ('SHIPPING','FAILED') AND last_update_at < NOW() - INTERVAL 3 DAY;

-- Truy vấn mẫu 3 (F06.2, tiền thu hộ): đơn COD SPX đã thu nhưng chưa chuyển (WAITING), hoặc đã chuyển nhưng lệch số dự kiến (CHECK)
SELECT shipment_id, tracking_code, cod_amount, carrier_fee, expected_remit, remitted_amount, diff, cod_state
  FROM v_cod_reconcile WHERE cod_state IN ('WAITING','CHECK');

-- Truy vấn mẫu 4 (F06.2, cước): cước đã có bảng kê nhưng chưa quyết toán (chờ cấn trừ vào COD hoặc phải trả theo bảng kê tháng)
SELECT shipment_id, tracking_code, status, carrier_fee, fee_state
  FROM v_cod_reconcile WHERE fee_state IN ('TO_NET','TO_PAY_MONTHLY');
