-- Du lieu mau (chay sau 02_schema.sql)
INSERT INTO users(username, full_name, role) VALUES
 ('an','Nguyễn Văn An','CUSTOMER'),('hoa','Lê Thị Hoa','CUSTOMER'),
 ('kho1','Nguyễn Minh Khoa','WAREHOUSE'),('admin','Quản trị viên','ADMIN'),
 ('spx','SPX (webhook tự động)','WAREHOUSE');
INSERT INTO customers(user_id, full_name, phone, email) VALUES
 (1,'Nguyễn Văn An','0901234567','an@mail.com'),(2,'Lê Thị Hoa','0987654321','hoa@mail.com');
INSERT INTO books(title, author, price, weight_g) VALUES
 ('Nhà giả kim','Paulo Coelho',79000,220),('Đắc nhân tâm','Dale Carnegie',86000,300),
 ('Mắt biếc','Nguyễn Nhật Ánh',110000,320),('Clean Code','Robert C. Martin',320000,700),
 ('Dế Mèn phiêu lưu ký','Tô Hoài',65000,250);
-- #1 dang giao (COD) | #2 online cho tao van don | #3 COD cho tao van don | #4 da giao (COD, chua doi soat) | #5 online cho tao van don
INSERT INTO orders(customer_id, order_status, receiver_name, receiver_phone, ship_street, ship_ward, ship_province,
                   service, payment_method, shipping_fee, total_amount, grand_total) VALUES
 (1,'SHIPPING','Nguyễn Văn An','0901234567','12 Lê Lợi','P. Bến Thành','TP.HCM','Tiêu chuẩn','COD',25000,275000,300000),
 (2,'CONFIRMED','Lê Thị Hoa','0987654321','25 Lê Duẩn','P. Hải Châu','Đà Nẵng','Tiêu chuẩn','ONLINE',25000,165000,190000),
 (1,'CONFIRMED','Nguyễn Văn An','0901234567','45 Nguyễn Huệ','P. Sài Gòn','TP.HCM','Nhanh','COD',47000,450000,497000),
 (2,'COMPLETED','Lê Thị Hoa','0987654321','25 Lê Duẩn','P. Hải Châu','Đà Nẵng','Tiêu chuẩn','COD',22500,110000,132500),
 (1,'CONFIRMED','Nguyễn Văn An','0901234567','12 Lê Lợi','P. Bến Thành','TP.HCM','Tiêu chuẩn','ONLINE',25000,79000,104000);
INSERT INTO orderitems(order_id, book_id, quantity, unit_price) VALUES
 (1,1,1,79000),(1,2,1,86000),(1,3,1,110000),(2,1,1,79000),(2,2,1,86000),
 (3,4,1,320000),(3,5,2,65000),(4,3,1,110000),(5,1,1,79000);
INSERT INTO shipments(order_id, tracking_code, carrier_tracking_no, service, receiver_name, receiver_phone,
    ship_street, ship_ward, ship_province, payment_method, shipping_fee, cod_amount, cod_collected, status,
    attempt_count, received_by, created_by, created_at, handed_over_at, delivered_at, last_update_at) VALUES
 (1,'BS6-K7M2Q9X4TP','SPXVN01234567','Tiêu chuẩn','Nguyễn Văn An','0901234567','12 Lê Lợi','P. Bến Thành','TP.HCM',
  'COD',25000,300000,0,'SHIPPING',0,NULL,3,'2026-10-01 08:30:00','2026-10-01 09:00:00',NULL,'2026-10-01 09:00:00'),
 (4,'BS6-R5T8W2N6ZD','SPXVN07654321','Tiêu chuẩn','Lê Thị Hoa','0987654321','25 Lê Duẩn','P. Hải Châu','Đà Nẵng',
  'COD',22500,132500,1,'DELIVERED',1,'Lê Thị Hoa',3,'2026-09-28 08:00:00','2026-09-28 09:00:00','2026-09-29 14:30:00','2026-09-29 14:30:00');
INSERT INTO shipmentlogs(shipment_id, status, visibility, location, note, carrier_status, event_at, changed_by, created_at) VALUES
 (1,'PREPARING','PUBLIC','Kho','Đã tạo vận đơn','', '2026-10-01 08:30:00',3,'2026-10-01 08:30:00'),
 (1,'SHIPPING','PUBLIC','Kho','Đã bàn giao cho SPX','HANDOVER','2026-10-01 09:00:00',3,'2026-10-01 09:00:00'),
 (2,'PREPARING','PUBLIC','Kho','Đã tạo vận đơn','', '2026-09-28 08:00:00',3,'2026-09-28 08:00:00'),
 (2,'SHIPPING','PUBLIC','Kho','Đã bàn giao cho SPX','HANDOVER','2026-09-28 09:00:00',3,'2026-09-28 09:00:00'),
 (2,'FAILED','PUBLIC','Đà Nẵng','Khách vắng nhà','DELIVERY_FAILED','2026-09-28 15:00:00',3,'2026-09-28 15:00:00'),
 (2,'SHIPPING','PUBLIC','Đà Nẵng','Giao lại lần 2','OUT_FOR_DELIVERY','2026-09-29 08:00:00',3,'2026-09-29 08:00:00'),
 (2,'DELIVERED','PUBLIC','Đà Nẵng','Đã giao thành công','DELIVERED','2026-09-29 14:30:00',3,'2026-09-29 14:30:00');
INSERT INTO notifications(user_id, shipment_id, status, message, channel, is_read, created_at) VALUES
 (1,1,'SHIPPING','Đơn #1 đã bàn giao cho SPX. Mã vận đơn SPX: SPXVN01234567.','WEB',0,'2026-10-01 09:00:30'),
 (2,2,'DELIVERED','Đơn #4 đã giao thành công.','WEB',1,'2026-09-29 14:30:30');
-- Dat lai bo dem tu tang sau khi nap id co dinh
SELECT setval(pg_get_serial_sequence('users','user_id'), (SELECT MAX(user_id) FROM users));
SELECT setval(pg_get_serial_sequence('customers','customer_id'), (SELECT MAX(customer_id) FROM customers));
SELECT setval(pg_get_serial_sequence('books','book_id'), (SELECT MAX(book_id) FROM books));
SELECT setval(pg_get_serial_sequence('orders','order_id'), (SELECT MAX(order_id) FROM orders));
SELECT setval(pg_get_serial_sequence('orderitems','order_item_id'), (SELECT MAX(order_item_id) FROM orderitems));
SELECT setval(pg_get_serial_sequence('shipments','shipment_id'), (SELECT MAX(shipment_id) FROM shipments));
SELECT setval(pg_get_serial_sequence('shipmentlogs','log_id'), (SELECT MAX(log_id) FROM shipmentlogs));
SELECT setval(pg_get_serial_sequence('notifications','notification_id'), (SELECT MAX(notification_id) FROM notifications));
