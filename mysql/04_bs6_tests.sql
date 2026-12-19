-- BS6 Giao hàng - KIỂM THỬ TẦNG CSDL (chạy sau 01, 02, 03). MySQL 8.0.16 trở lên.
-- Mỗi ca ghi kết quả vào bảng tạm test_result; mọi thay đổi dữ liệu được ROLLBACK ở cuối.
-- Kết quả cuối là một dòng tổng kết (dat, khong_dat, tong) và danh sách ca không đạt (nếu có).
-- Mã lỗi mong đợi: 3819 = vi phạm CHECK, 1062 = trùng UNIQUE, 1452/1451 = vi phạm khóa ngoại, 1644 = trigger SIGNAL.
-- Các ca ở tầng ứng dụng (quyền, che số điện thoại, thông báo...) nằm ở mục 7.6 của báo cáo.

USE bookshop;
SET NAMES utf8mb4;
-- MySQL Workbench bật chế độ an toàn (lỗi 1175) chặn UPDATE/DELETE không có khóa trong WHERE; tắt cho phiên này.
SET SQL_SAFE_UPDATES = 0;
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION';

DROP TEMPORARY TABLE IF EXISTS test_result;
CREATE TEMPORARY TABLE test_result (test_id VARCHAR(8) PRIMARY KEY, passed TINYINT NOT NULL, detail VARCHAR(200)) ENGINE=MEMORY;

DROP PROCEDURE IF EXISTS expect_fail;
DROP PROCEDURE IF EXISTS expect_ok;
DROP PROCEDURE IF EXISTS expect_true;
DELIMITER $$
-- Câu lệnh phải thất bại với đúng mã lỗi p_errno
CREATE PROCEDURE expect_fail(IN p_id VARCHAR(8), IN p_sql TEXT, IN p_errno INT)
BEGIN
  DECLARE v_err INT DEFAULT 0;
  DECLARE CONTINUE HANDLER FOR SQLEXCEPTION
  BEGIN GET DIAGNOSTICS CONDITION 1 v_err = MYSQL_ERRNO; END;
  -- Lỗi 1265 (ENUM sai giá trị, strict mode) có SQLSTATE 01000 nên không thuộc SQLEXCEPTION; bắt riêng theo mã lỗi.
  DECLARE CONTINUE HANDLER FOR 1265
  BEGIN GET DIAGNOSTICS CONDITION 1 v_err = MYSQL_ERRNO; END;
  SET @stmt = p_sql;
  PREPARE st FROM @stmt;
  EXECUTE st;
  DEALLOCATE PREPARE st;
  INSERT INTO test_result VALUES (p_id, v_err = p_errno, CONCAT('mong doi ', p_errno, ', nhan ', v_err));
END$$
-- Câu lệnh phải chạy được
CREATE PROCEDURE expect_ok(IN p_id VARCHAR(8), IN p_sql TEXT)
BEGIN
  DECLARE v_err INT DEFAULT 0;
  DECLARE CONTINUE HANDLER FOR SQLEXCEPTION
  BEGIN GET DIAGNOSTICS CONDITION 1 v_err = MYSQL_ERRNO; END;
  SET @stmt = p_sql;
  PREPARE st FROM @stmt;
  EXECUTE st;
  DEALLOCATE PREPARE st;
  INSERT INTO test_result VALUES (p_id, v_err = 0, CONCAT('loi ', v_err));
END$$
-- Biểu thức điều kiện phải đúng (trả 1)
CREATE PROCEDURE expect_true(IN p_id VARCHAR(8), IN p_cond TEXT)
BEGIN
  DECLARE v_err INT DEFAULT 0;
  DECLARE CONTINUE HANDLER FOR SQLEXCEPTION
  BEGIN GET DIAGNOSTICS CONDITION 1 v_err = MYSQL_ERRNO; END;
  SET @r = 0;
  SET @stmt = CONCAT('SELECT (', p_cond, ') INTO @r');
  PREPARE st FROM @stmt;
  EXECUTE st;
  DEALLOCATE PREPARE st;
  INSERT INTO test_result VALUES (p_id, v_err = 0 AND @r = 1, CONCAT('loi ', v_err, ', ket qua ', IFNULL(@r,'NULL')));
END$$
DELIMITER ;

SET @ins = 'INSERT INTO Shipments(order_id,tracking_code,carrier_tracking_no,service,receiver_name,receiver_phone,ship_street,ship_ward,ship_province,payment_method,shipping_fee,cod_amount,cod_collected,cod_remitted,status,delivered_at,created_by) VALUES (';
START TRANSACTION;


-- ===== F01 Tạo vận đơn: ràng buộc dữ liệu =====
CALL expect_fail('T01', CONCAT(@ins, '2,"BS6-AAAAAAAAA1",NULL,"Tiêu chuẩn","A","0901234567","s","w","p","COD",18000,0,0,0,"PREPARING",NULL,3)'), 3819);
CALL expect_fail('T02', CONCAT(@ins, '2,"BS6-AAAAAAAAA2",NULL,"Tiêu chuẩn","A","0901234567","s","w","p","ONLINE",18000,5000,0,0,"PREPARING",NULL,3)'), 3819);
CALL expect_fail('T03', CONCAT(@ins, '2,"BS6-AAAAAAAAA3",NULL,"Tiêu chuẩn","A","12345","s","w","p","ONLINE",18000,0,0,0,"PREPARING",NULL,3)'), 3819);
CALL expect_fail('T04', CONCAT(@ins, '2,"bs6-aaaaaaaaa4",NULL,"Tiêu chuẩn","A","0901234567","s","w","p","ONLINE",18000,0,0,0,"PREPARING",NULL,3)'), 3819);
CALL expect_fail('T05', CONCAT(@ins, '2,"BS6-AAAAAAAAA5",NULL,"Tiêu chuẩn","A","0901234567","s","w","p","ONLINE",18000,0,0,0,"SHIPPING",NULL,3)'), 1644);
CALL expect_fail('T06', CONCAT(@ins, '2,"BS6-AAAAAAAAA6","SPXVN-T-1","Tiêu chuẩn","A","0901234567","s","w","p","ONLINE",18000,0,0,0,"DELIVERED",NULL,3)'), 1644);
CALL expect_fail('T07', CONCAT(@ins, '2,"BS6-AAAAAAAAA7",NULL,"Tiêu chuẩn","A","0901234567","s","w","p","ONLINE",18000,0,1,0,"PREPARING",NULL,3)'), 3819);
CALL expect_fail('T08', CONCAT(@ins, '3,"BS6-AAAAAAAAA8",NULL,"Nhanh","A","0901234567","s","w","p","COD",35000,485000,0,1,"PREPARING",NULL,3)'), 3819);
CALL expect_fail('T09', CONCAT(@ins, '1,"BS6-AAAAAAAAA9",NULL,"Tiêu chuẩn","A","0901234567","s","w","p","COD",22000,297000,0,0,"PREPARING",NULL,3)'), 1062);
CALL expect_fail('T10', CONCAT(@ins, '3,"BS6-K7M2Q9X4TP",NULL,"Nhanh","A","0901234567","s","w","p","COD",35000,485000,0,0,"PREPARING",NULL,3)'), 1062);
CALL expect_fail('T11', CONCAT(@ins, '3,"BS6-AAAAAAAAB1","SPXVN-DEMO-0001","Nhanh","A","0901234567","s","w","p","COD",35000,485000,0,0,"PREPARING",NULL,3)'), 1062);
CALL expect_fail('T12', CONCAT(@ins, '99,"BS6-AAAAAAAAB2",NULL,"Tiêu chuẩn","A","0901234567","s","w","p","ONLINE",18000,0,0,0,"PREPARING",NULL,3)'), 1452);
CALL expect_fail('T13', CONCAT(@ins, '2,"BS6-AAAAAAAAC1","SPXVN-T-9","Tiêu chuẩn","A","0901234567","s","w","p","ONLINE",18000,0,0,0,"CANCELLED",NULL,3)'), 1644);

-- ===== Máy trạng thái (mục 5.1) =====
CALL expect_ok  ('T14', CONCAT(@ins, '2,"BS6-TESTSHIP01",NULL,"Tiêu chuẩn","Lê Thị Hoa","0987654321","25 Lê Duẩn","P. Hải Châu","Đà Nẵng","ONLINE",18000,0,0,0,"PREPARING",NULL,3)'));
CALL expect_ok  ('T15', CONCAT(@ins, '3,"BS6-TESTSHIP02",NULL,"Nhanh","Nguyễn Văn An","0901234567","45 Nguyễn Huệ","P. Sài Gòn","TP.HCM","COD",35000,485000,0,0,"PREPARING",NULL,3)'));
CALL expect_fail('T16', 'UPDATE Shipments SET status = "DELIVERED", delivered_at = NOW(), carrier_tracking_no = "SPXVN-T-1" WHERE tracking_code = "BS6-TESTSHIP01"', 1644);
CALL expect_fail('T17', 'UPDATE Shipments SET status = "SHIPPING" WHERE tracking_code = "BS6-TESTSHIP01"', 3819);
CALL expect_ok  ('T18', 'UPDATE Shipments SET status = "SHIPPING", carrier_tracking_no = "SPXVN-T-1", handed_over_at = NOW() WHERE tracking_code = "BS6-TESTSHIP01"');
CALL expect_fail('T19', 'UPDATE Shipments SET status = "RETURNED" WHERE tracking_code = "BS6-TESTSHIP01"', 3819);
CALL expect_ok  ('T20', 'UPDATE Shipments SET status = "RETURNED", returned_at = NOW() WHERE tracking_code = "BS6-TESTSHIP01"');
CALL expect_fail('T21', 'UPDATE Shipments SET status = "SHIPPING" WHERE tracking_code = "BS6-TESTSHIP01"', 1644);
CALL expect_fail('T22', 'UPDATE Shipments SET status = "SHIPPING" WHERE shipment_id = 2', 1644);
CALL expect_fail('T23', 'UPDATE Shipments SET status = "CANCELLED" WHERE shipment_id = 1', 1644);
CALL expect_ok  ('T24', 'UPDATE Shipments SET status = "CANCELLED" WHERE tracking_code = "BS6-TESTSHIP02"');

-- ===== F05 Đổi địa chỉ (BS3 đã chấp thuận) =====
CALL expect_ok  ('T25', 'INSERT INTO Orders(customer_id,receiver_name,receiver_phone,ship_street,ship_ward,ship_province,shipping_service,total_amount,shipping_fee,grand_total,payment_method) VALUES (1,"Nguyễn Văn An","0901234567","45 Nguyễn Huệ","P. Sài Gòn","TP.HCM","Tiêu chuẩn",100000,22000,122000,"COD")');
CALL expect_ok  ('T26', CONCAT(@ins, '5,"BS6-TESTSHIP03",NULL,"Tiêu chuẩn","Nguyễn Văn An","0901234567","45 Nguyễn Huệ","P. Sài Gòn","TP.HCM","COD",22000,122000,0,0,"PREPARING",NULL,3)'));
CALL expect_ok  ('T27', 'UPDATE Shipments SET ship_street = "12 Lê Lợi", ship_ward = "P. Bến Thành" WHERE tracking_code = "BS6-TESTSHIP03"');
CALL expect_fail('T28', 'UPDATE Shipments SET ship_province = "Hà Nội" WHERE tracking_code = "BS6-TESTSHIP03"', 1644);
CALL expect_fail('T29', 'UPDATE Shipments SET ship_street = "x" WHERE shipment_id = 1', 1644);

-- ===== Hành trình bất biến, mức hiển thị =====
CALL expect_fail('T30', 'UPDATE ShipmentLogs SET note = "sua" WHERE log_id = 1', 1644);
CALL expect_fail('T31', 'DELETE FROM ShipmentLogs WHERE log_id = 1', 1644);
CALL expect_fail('T32', 'INSERT INTO ShipmentLogs(shipment_id,status,carrier_status,event_at,changed_by) VALUES (1,"SHIPPING","Đã lấy hàng","2026-10-01 14:00:00",3)', 1062);
CALL expect_ok  ('T33', 'INSERT INTO ShipmentLogs(shipment_id,status,visibility,note,changed_by) VALUES (1,"SHIPPING","INTERNAL","Đã gọi SPX hỏi tiến độ",3)');
CALL expect_fail('T34', 'INSERT INTO ShipmentLogs(shipment_id,status,changed_by) VALUES (99,"SHIPPING",3)', 1452);
CALL expect_true('T35', '(SELECT COUNT(*) FROM ShipmentLogs WHERE shipment_id = 2 AND visibility = "PUBLIC") = 5 AND (SELECT COUNT(*) FROM ShipmentLogs WHERE shipment_id = 2) = 6');

-- ===== F04 Thông báo =====
CALL expect_ok  ('T36', 'INSERT INTO Notifications(user_id,shipment_id,status,message) VALUES (1,1,"SHIPPING","Đơn #1 đang trên đường giao")');
CALL expect_fail('T37', 'INSERT INTO Notifications(user_id,shipment_id,status,message) VALUES (1,99,"SHIPPING","x")', 1452);
CALL expect_fail('T38', 'INSERT INTO Notifications(user_id,shipment_id,status,message) VALUES (1,1,"LOST","x")', 1265);

-- ===== F06 Tiền thu hộ và cước SPX =====
CALL expect_ok  ('T39', 'UPDATE Shipments SET cod_remitted = 1, remitted_amount = 111000, remitted_at = "2026-11-02", fee_status = "NETTED" WHERE shipment_id = 2');
CALL expect_fail('T40', 'UPDATE Shipments SET cod_remitted = 1 WHERE shipment_id = 1', 3819);
CALL expect_true('T41', '(SELECT cod_state FROM v_cod_reconcile WHERE shipment_id = 2) = "OK" AND (SELECT expected_remit FROM v_cod_reconcile WHERE shipment_id = 2) = 111000');
CALL expect_ok  ('T42', 'UPDATE Shipments SET remitted_amount = 100000 WHERE shipment_id = 2');
CALL expect_true('T43', '(SELECT cod_state FROM v_cod_reconcile WHERE shipment_id = 2) = "CHECK" AND (SELECT diff FROM v_cod_reconcile WHERE shipment_id = 2) = -11000');
CALL expect_fail('T44', 'UPDATE Shipments SET remitted_amount = 999999 WHERE shipment_id = 2', 3819);
CALL expect_fail('T45', 'UPDATE Shipments SET fee_status = "PAID" WHERE shipment_id = 1', 3819);
CALL expect_fail('T46', 'UPDATE Shipments SET fee_settlement = "MONTHLY_TRANSFER" WHERE shipment_id = 2', 3819);
CALL expect_fail('T47', 'UPDATE Shipments SET carrier_fee = -1 WHERE shipment_id = 1', 3819);
CALL expect_fail('T48', 'UPDATE Shipments SET fee_settlement = "NET_FROM_COD" WHERE tracking_code = "BS6-TESTSHIP01"', 3819);

-- ===== Điều kiện giao nhận, lý do thất bại, số lần giao thất bại và điều kiện T8 =====
CALL expect_fail('T49', 'UPDATE Shipments SET status = "DELIVERED", delivered_at = NOW() WHERE shipment_id = 1', 3819);
CALL expect_fail('T50', 'INSERT INTO ShipmentLogs(shipment_id,status,changed_by) VALUES (1,"FAILED",3)', 3819);
CALL expect_ok  ('T51', 'INSERT INTO ShipmentLogs(shipment_id,status,note,event_at,changed_by) VALUES (1,"FAILED","Khách vắng nhà","2026-10-02 10:00:00",3)');
CALL expect_fail('T52', 'UPDATE Shipments SET attempt_count = 4 WHERE shipment_id = 2', 1644);
CALL expect_ok  ('T53', 'UPDATE Shipments SET status = "SHIPPING", carrier_tracking_no = "SPXVN-T-3", handed_over_at = NOW() WHERE tracking_code = "BS6-TESTSHIP03"');
CALL expect_fail('T54', 'UPDATE Shipments SET status = "FAILED", attempt_count = 3 WHERE tracking_code = "BS6-TESTSHIP03"', 1644);
CALL expect_ok  ('T55', 'UPDATE Shipments SET status = "FAILED", attempt_count = 1 WHERE tracking_code = "BS6-TESTSHIP03"');
CALL expect_ok  ('T56', 'UPDATE Shipments SET status = "SHIPPING" WHERE tracking_code = "BS6-TESTSHIP03"');
CALL expect_fail('T57', 'UPDATE Shipments SET status = "RETURNED", returned_at = NOW() WHERE tracking_code = "BS6-TESTSHIP03"', 1644);
CALL expect_ok  ('T58', 'UPDATE Shipments SET status = "FAILED", attempt_count = 2 WHERE tracking_code = "BS6-TESTSHIP03"');
CALL expect_ok  ('T59', 'UPDATE Shipments SET status = "SHIPPING" WHERE tracking_code = "BS6-TESTSHIP03"');
CALL expect_ok  ('T60', 'UPDATE Shipments SET status = "FAILED", attempt_count = 3 WHERE tracking_code = "BS6-TESTSHIP03"');
CALL expect_fail('T61', 'UPDATE Shipments SET status = "SHIPPING" WHERE tracking_code = "BS6-TESTSHIP03"', 1644);
CALL expect_ok  ('T62', 'UPDATE Shipments SET status = "RETURNED", returned_at = NOW() WHERE tracking_code = "BS6-TESTSHIP03"');
CALL expect_fail('T63', 'UPDATE Shipments SET cod_collected = 1 WHERE shipment_id = 1', 3819);
CALL expect_fail('T64', 'UPDATE Shipments SET fee_settlement = "NET_FROM_COD" WHERE tracking_code = "BS6-TESTSHIP03"', 3819);
CALL expect_fail('T65', 'UPDATE Shipments SET fee_status = "NETTED", carrier_fee = 10000 WHERE shipment_id = 1', 3819);

-- ===== Các tình trạng hiển thị của view đối soát: COD chưa thu, đang chờ chuyển, cước theo bảng kê tháng, đơn hoàn, đơn online =====
CALL expect_true('T66', '(SELECT cod_state FROM v_cod_reconcile WHERE shipment_id = 1) = "NOT_COLLECTED" AND (SELECT fee_state FROM v_cod_reconcile WHERE shipment_id = 1) = "NO_BILL"');
CALL expect_ok  ('T67', 'UPDATE Shipments SET carrier_fee = 30000 WHERE tracking_code = "BS6-TESTSHIP03"');
CALL expect_true('T68', '(SELECT cod_state FROM v_cod_reconcile WHERE tracking_code = "BS6-TESTSHIP03") = "NOT_COLLECTED" AND (SELECT fee_state FROM v_cod_reconcile WHERE tracking_code = "BS6-TESTSHIP03") = "TO_PAY_MONTHLY"');
CALL expect_ok  ('T69', 'UPDATE Shipments SET fee_status = "PAID" WHERE tracking_code = "BS6-TESTSHIP03"');
CALL expect_true('T70', '(SELECT fee_state FROM v_cod_reconcile WHERE tracking_code = "BS6-TESTSHIP03") = "PAID"');
CALL expect_true('T71', '(SELECT cod_state FROM v_cod_reconcile WHERE tracking_code = "BS6-TESTSHIP01") = "NOT_COD" AND (SELECT expected_remit FROM v_cod_reconcile WHERE tracking_code = "BS6-TESTSHIP01") IS NULL');
CALL expect_ok  ('T72', 'UPDATE Shipments SET cod_remitted = 0, remitted_amount = NULL, remitted_at = NULL, fee_status = "UNPAID" WHERE shipment_id = 2');
CALL expect_true('T73', '(SELECT cod_state FROM v_cod_reconcile WHERE shipment_id = 2) = "WAITING" AND (SELECT fee_state FROM v_cod_reconcile WHERE shipment_id = 2) = "TO_NET"');

-- ===== Mốc CANCELLED bắt buộc có lý do hủy ở ghi chú (ck_log_reason) =====
CALL expect_fail('T74', 'INSERT INTO ShipmentLogs(shipment_id,status,note,event_at,changed_by) VALUES (1,"CANCELLED",NULL,"2026-10-05 10:00:00",3)', 3819);
CALL expect_ok  ('T75', 'INSERT INTO ShipmentLogs(shipment_id,status,note,event_at,changed_by) VALUES (1,"CANCELLED","Khách đổi ý, không cần nhận hàng","2026-10-05 10:00:00",3)');

ROLLBACK;

DROP PROCEDURE expect_fail;
DROP PROCEDURE expect_ok;
DROP PROCEDURE expect_true;

SELECT SUM(passed) AS dat, SUM(1 - passed) AS khong_dat, COUNT(*) AS tong FROM test_result;
SELECT test_id, detail FROM test_result WHERE passed = 0 ORDER BY test_id;
SELECT VERSION() AS mysql_version;
