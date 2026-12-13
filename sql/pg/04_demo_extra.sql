-- Du lieu demo phong phu (tuy chon): python manage.py initdb --demo   (chay sau 03_seed.sql)
-- Gom: giao loi, hoan hang, SPX chuyen tien COD lech, don tre, su co that lac dang doi SPX boi thuong, su co da duoc boi thuong.
INSERT INTO orders(customer_id, order_status, receiver_name, receiver_phone, ship_street, ship_ward, ship_province,
                   service, payment_method, shipping_fee, total_amount, grand_total, created_at) VALUES
 (1,'RETURNED','Nguyễn Văn An','0901234567','12 Lê Lợi','P. Bến Thành','TP.HCM','Tiêu chuẩn','COD',22000,86000,108000,'2026-11-10 09:00:00'),
 (2,'COMPLETED','Lê Thị Hoa','0987654321','8 Trần Phú','P. Hoàn Kiếm','Hà Nội','Nhanh','COD',47000,320000,367000,'2026-11-12 10:00:00'),
 (1,'SHIPPING','Nguyễn Văn An','0901234567','77 Pasteur','P. Võ Thị Sáu','TP.HCM','Tiêu chuẩn','COD',18000,110000,128000,'2026-12-04 08:00:00'),
 (2,'SHIPPING','Lê Thị Hoa','0987654321','25 Lê Duẩn','P. Hải Châu','Đà Nẵng','Tiêu chuẩn','ONLINE',25000,79000,104000,'2026-11-20 08:00:00'),
 (1,'SHIPPING','Nguyễn Văn An','0901234567','5 Hai Bà Trưng','P. Bến Nghé','TP.HCM','Nhanh','ONLINE',32000,195000,227000,'2026-11-25 08:00:00'),
 (2,'COMPLETED','Lê Thị Hoa','0987654321','25 Lê Duẩn','P. Hải Châu','Đà Nẵng','Tiêu chuẩn','COD',29000,65000,94000,'2026-11-18 08:00:00');
INSERT INTO orderitems(order_id, book_id, quantity, unit_price) VALUES
 (6,2,1,86000),(7,4,1,320000),(8,3,1,110000),(9,1,1,79000),(10,5,3,65000),(11,5,1,65000);
UPDATE orders SET total_amount = 195000, grand_total = 227000 WHERE order_id = 10;

-- 6 hoan hang sau 2 lan giao that bai | 7 da giao, SPX chuyen tien COD thieu 5.000 | 8 giao loi lan 1 | 9 dang giao qua han
-- 10 that lac, da gui yeu cau boi thuong cho SPX | 11 da giao, SPX da boi thuong hu hong
INSERT INTO shipments(order_id, tracking_code, carrier_tracking_no, service, receiver_name, receiver_phone, ship_street, ship_ward, ship_province,
    payment_method, shipping_fee, cod_amount, cod_collected, cod_remitted, remitted_amount, remitted_at, carrier_fee, fee_settlement, fee_status,
    status, attempt_count, received_by, created_by, created_at, handed_over_at, delivered_at, returned_at, last_update_at) VALUES
 (6,'BS6-HM3K8P2Q7R','SPXVN11110006','Tiêu chuẩn','Nguyễn Văn An','0901234567','12 Lê Lợi','P. Bến Thành','TP.HCM','COD',22000,108000,0,0,NULL,NULL,NULL,'MONTHLY_TRANSFER','UNPAID',
  'RETURNED',2,NULL,3,'2026-11-10 09:30:00','2026-11-10 10:00:00',NULL,'2026-11-14 16:00:00','2026-11-14 16:00:00'),
 (7,'BS6-HN7V4X9C2B','SPXVN11110007','Nhanh','Lê Thị Hoa','0987654321','8 Trần Phú','P. Hoàn Kiếm','Hà Nội','COD',47000,367000,1,1,342000,'2026-11-20',20000,'NET_FROM_COD','NETTED',
  'DELIVERED',0,'Lê Thị Hoa',3,'2026-11-12 10:30:00','2026-11-12 11:00:00','2026-11-14 15:20:00',NULL,'2026-11-20 09:00:00'),
 (8,'BS6-GL5D9M3T6W','SPXVN11110008','Tiêu chuẩn','Nguyễn Văn An','0901234567','77 Pasteur','P. Võ Thị Sáu','TP.HCM','COD',18000,128000,0,0,NULL,NULL,NULL,'MONTHLY_TRANSFER','UNPAID',
  'FAILED',1,NULL,3,'2026-12-04 08:30:00','2026-12-04 09:00:00',NULL,NULL,'2026-12-06 14:00:00'),
 (9,'BS6-TR2H6Y8N4K','SPXVN11110009','Tiêu chuẩn','Lê Thị Hoa','0987654321','25 Lê Duẩn','P. Hải Châu','Đà Nẵng','ONLINE',25000,0,0,0,NULL,NULL,NULL,'MONTHLY_TRANSFER','UNPAID',
  'SHIPPING',0,NULL,3,'2026-11-20 08:30:00','2026-11-20 09:00:00',NULL,NULL,'2026-11-21 09:00:00'),
 (10,'BS6-LS8Q3F5J7Z','SPXVN11110010','Nhanh','Nguyễn Văn An','0901234567','5 Hai Bà Trưng','P. Bến Nghé','TP.HCM','ONLINE',32000,0,0,0,NULL,NULL,NULL,'MONTHLY_TRANSFER','UNPAID',
  'SHIPPING',0,NULL,3,'2026-11-25 08:30:00','2026-11-25 09:00:00',NULL,NULL,'2026-11-26 10:00:00'),
 (11,'BS6-DM4B7R9G3S','SPXVN11110011','Tiêu chuẩn','Lê Thị Hoa','0987654321','25 Lê Duẩn','P. Hải Châu','Đà Nẵng','COD',29000,94000,1,0,NULL,NULL,NULL,'MONTHLY_TRANSFER','UNPAID',
  'DELIVERED',0,'Lê Thị Hoa',3,'2026-11-18 08:30:00','2026-11-18 09:00:00','2026-11-20 11:00:00',NULL,'2026-11-20 11:00:00');

INSERT INTO shipmentlogs(shipment_id, status, visibility, location, note, carrier_status, event_at, changed_by, created_at)
SELECT shipment_id, 'PREPARING', 'PUBLIC', 'Kho', 'Đã tạo vận đơn', '', created_at, 3, created_at FROM shipments WHERE order_id BETWEEN 6 AND 11;
INSERT INTO shipmentlogs(shipment_id, status, visibility, location, note, carrier_status, event_at, changed_by, created_at)
SELECT shipment_id, 'SHIPPING', 'PUBLIC', 'Kho', 'Đã bàn giao cho SPX', 'HANDOVER', handed_over_at, 3, handed_over_at FROM shipments WHERE order_id BETWEEN 6 AND 11;
INSERT INTO shipmentlogs(shipment_id, status, visibility, location, note, carrier_status, event_at, changed_by, created_at)
SELECT shipment_id, 'FAILED', 'PUBLIC', 'TP.HCM', 'Khách vắng nhà', 'DELIVERY_FAILED', '2026-11-12 15:00:00', 3, '2026-11-12 15:00:00' FROM shipments WHERE order_id = 6;
INSERT INTO shipmentlogs(shipment_id, status, visibility, location, note, carrier_status, event_at, changed_by, created_at)
SELECT shipment_id, 'SHIPPING', 'PUBLIC', 'TP.HCM', 'Giao lại lần 2', 'OUT_FOR_DELIVERY', '2026-11-13 08:00:00', 3, '2026-11-13 08:00:00' FROM shipments WHERE order_id = 6;
INSERT INTO shipmentlogs(shipment_id, status, visibility, location, note, carrier_status, event_at, changed_by, created_at)
SELECT shipment_id, 'FAILED', 'PUBLIC', 'TP.HCM', 'Số điện thoại không liên lạc được', 'DELIVERY_FAILED', '2026-11-13 14:00:00', 3, '2026-11-13 14:00:00' FROM shipments WHERE order_id = 6;
INSERT INTO shipmentlogs(shipment_id, status, visibility, location, note, carrier_status, event_at, changed_by, created_at)
SELECT shipment_id, 'RETURNED', 'PUBLIC', 'TP.HCM', 'Hoàn về kho người gửi', 'RETURNED', '2026-11-14 16:00:00', 3, '2026-11-14 16:00:00' FROM shipments WHERE order_id = 6;
INSERT INTO shipmentlogs(shipment_id, status, visibility, location, note, carrier_status, event_at, changed_by, created_at)
SELECT shipment_id, 'DELIVERED', 'PUBLIC', 'Hà Nội', 'Đã giao thành công', 'DELIVERED', '2026-11-14 15:20:00', 3, '2026-11-14 15:20:00' FROM shipments WHERE order_id = 7;
INSERT INTO shipmentlogs(shipment_id, status, visibility, location, note, carrier_status, event_at, changed_by, created_at)
SELECT shipment_id, 'FAILED', 'PUBLIC', 'TP.HCM', 'Khách vắng nhà', 'DELIVERY_FAILED', '2026-12-06 14:00:00', 3, '2026-12-06 14:00:00' FROM shipments WHERE order_id = 8;
INSERT INTO shipmentlogs(shipment_id, status, visibility, location, note, carrier_status, event_at, changed_by, created_at)
SELECT shipment_id, 'SHIPPING', 'PUBLIC', 'Đà Nẵng', 'Đang trung chuyển', 'IN_TRANSIT', '2026-11-21 09:00:00', 3, '2026-11-21 09:00:00' FROM shipments WHERE order_id = 9;
INSERT INTO shipmentlogs(shipment_id, status, visibility, location, note, carrier_status, event_at, changed_by, created_at)
SELECT shipment_id, 'SHIPPING', 'PUBLIC', 'TP.HCM', 'Đang trung chuyển', 'IN_TRANSIT', '2026-11-26 10:00:00', 3, '2026-11-26 10:00:00' FROM shipments WHERE order_id = 10;
INSERT INTO shipmentlogs(shipment_id, status, visibility, location, note, carrier_status, event_at, changed_by, created_at)
SELECT shipment_id, 'DELIVERED', 'PUBLIC', 'Đà Nẵng', 'Đã giao thành công', 'DELIVERED', '2026-11-20 11:00:00', 3, '2026-11-20 11:00:00' FROM shipments WHERE order_id = 11;

INSERT INTO incidents(shipment_id, kind, description, claim_amount, status, compensation, resolution_note, reported_by, created_at, claimed_at, resolved_at)
SELECT shipment_id, 'LOST', 'SPX báo thất lạc kiện tại bưu cục, hơn 10 ngày không có cập nhật', 227000, 'CLAIMED', NULL, NULL, 3, '2026-12-01 09:00:00', '2026-12-01 10:00:00', NULL FROM shipments WHERE order_id = 10;
INSERT INTO incidents(shipment_id, kind, description, claim_amount, status, compensation, resolution_note, reported_by, created_at, claimed_at, resolved_at)
SELECT shipment_id, 'DAMAGED', 'Khách báo bìa sách rách do thùng bị ướt khi vận chuyển', 94000, 'RESOLVED', 80000, 'SPX bồi thường 80.000 đ do đã trừ phần không thuộc diện bảo hiểm', 3, '2026-11-22 09:00:00', '2026-11-22 10:00:00', '2026-11-28 10:00:00' FROM shipments WHERE order_id = 11;
