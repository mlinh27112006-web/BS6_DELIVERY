INSERT INTO Users(username,full_name,role) VALUES('an','Nguyễn Văn An','CUSTOMER'),('hoa','Lê Thị Hoa','CUSTOMER'),
 ('kho1','Nguyễn Minh Khoa','WAREHOUSE'),('admin','Quản trị viên','ADMIN');
INSERT INTO Customers(user_id,full_name,phone,email) VALUES(1,'Nguyễn Văn An','0901234567','an@mail.com'),(2,'Lê Thị Hoa','0987654321','hoa@mail.com');
INSERT INTO Orders(customer_id,receiver_name,receiver_phone,ship_street,ship_ward,ship_province,shipping_service,total_amount,shipping_fee,grand_total,payment_method,order_status) VALUES
(1,'Nguyễn Văn An','0901234567','12 Lê Lợi','P. Bến Thành','TP.HCM','Tiêu chuẩn',275000,22000,297000,'COD','SHIPPING'),
(2,'Lê Thị Hoa','0987654321','25 Lê Duẩn','P. Hải Châu','Đà Nẵng','Tiêu chuẩn',165000,18000,183000,'ONLINE','CONFIRMED'),
(1,'Nguyễn Văn An','0901234567','45 Nguyễn Huệ','P. Sài Gòn','TP.HCM','Nhanh',450000,35000,485000,'COD','CONFIRMED'),
(2,'Lê Thị Hoa','0987654321','25 Lê Duẩn','P. Hải Châu','Đà Nẵng','Tiêu chuẩn',110000,18000,128000,'COD','COMPLETED');
INSERT INTO Shipments(carrier_fee,fee_settlement,order_id,tracking_code,carrier_tracking_no,service,receiver_name,receiver_phone,ship_street,ship_ward,ship_province,payment_method,shipping_fee,cod_amount,cod_collected,status,attempt_count,received_by,created_by,created_at,handed_over_at,delivered_at,last_update_at) VALUES
(NULL,'NET_FROM_COD',1,'BS6-K7M2Q9X4TP','SPXVN-DEMO-0001','Tiêu chuẩn','Nguyễn Văn An','0901234567','12 Lê Lợi','P. Bến Thành','TP.HCM','COD',22000,297000,0,'SHIPPING',0,NULL,3,'2026-10-01 08:30:00','2026-10-01 09:00:00',NULL,'2026-10-01 14:00:00'),
(17000,'NET_FROM_COD',4,'BS6-R5T8W2N6ZD','SPXVN-DEMO-0002','Tiêu chuẩn','Lê Thị Hoa','0987654321','25 Lê Duẩn','P. Hải Châu','Đà Nẵng','COD',18000,128000,1,'DELIVERED',1,'Lê Thị Hoa',3,'2026-09-28 08:00:00','2026-09-28 09:00:00','2026-09-29 14:30:00','2026-09-29 14:40:00');
INSERT INTO ShipmentLogs(shipment_id,status,visibility,location,note,carrier_status,event_at,changed_by) VALUES
(1,'PREPARING','PUBLIC','Kho','Đã tạo vận đơn','','2026-10-01 08:30:00',3),
(1,'SHIPPING','PUBLIC','Kho','Đã bàn giao cho SPX','','2026-10-01 09:00:00',3),
(2,'PREPARING','PUBLIC','Kho','Đã tạo vận đơn','','2026-09-28 08:00:00',3),
(2,'SHIPPING','PUBLIC','Kho','Đã bàn giao cho SPX','','2026-09-28 09:00:00',3),
(2,'FAILED','PUBLIC','Địa chỉ nhận','Khách vắng nhà','Giao không thành công','2026-09-28 15:00:00',3),
(2,'SHIPPING','PUBLIC','SPX','SPX giao lại','Đang giao','2026-09-29 08:00:00',3),
(2,'DELIVERED','PUBLIC','Địa chỉ nhận','Đã giao','Giao thành công','2026-09-29 14:30:00',3);
INSERT INTO Notifications(user_id,shipment_id,status,message) VALUES(1,1,'SHIPPING','Đơn #1 đã bàn giao cho Shopee Express.');

INSERT INTO Books(isbn,title,author,price) VALUES('978-604-0000-001','Nhà giả kim','Paulo Coelho',79000),('978-604-0000-002','Đắc nhân tâm','Dale Carnegie',86000),
 ('978-604-0000-007','Mắt biếc','Nguyễn Nhật Ánh',110000),('978-604-0000-003','Clean Code','Robert C. Martin',320000),('978-604-0000-004','Dế Mèn phiêu lưu ký','Tô Hoài',65000);
INSERT INTO OrderItems(order_id,book_id,quantity,unit_price) VALUES(1,1,1,79000),(1,2,1,86000),(1,3,1,110000),(2,1,1,79000),(2,2,1,86000),(3,4,1,320000),(3,5,2,65000),(4,3,1,110000);
