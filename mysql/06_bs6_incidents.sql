-- BS6 Giao hàng - BẢNG INCIDENTS (F08, mục 7.8 của báo cáo) VÀ KIỂM THỬ TẦNG CSDL T76-T85.
-- Chạy sau 01, 02, 03 (cần Shipments có ít nhất 2 vận đơn mẫu và Users có user_id = 3). MySQL 8.0.16 trở lên.
-- Chạy lại nhiều lần được: bảng Incidents được tạo lại. Các ca ghi kết quả vào bảng tạm test_result và ROLLBACK.
-- Mã lỗi mong đợi: 3819 = vi phạm CHECK, 1062 = trùng UNIQUE, 1452 = vi phạm khóa ngoại, 1265 = giá trị ENUM sai.

USE bookshop;
SET NAMES utf8mb4;
SET SQL_SAFE_UPDATES = 0;
SET SESSION sql_mode = 'STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION';

DROP TABLE IF EXISTS Incidents;
-- Sự cố vận chuyển và yêu cầu bồi thường SPX (F08).
CREATE TABLE Incidents (
  incident_id      INT AUTO_INCREMENT PRIMARY KEY,
  shipment_id      INT NOT NULL,
  kind             ENUM('LOST','DAMAGED','WRONG','OTHER') NOT NULL,
  description      VARCHAR(500) NOT NULL,
  claim_amount     DECIMAL(12,0) NOT NULL DEFAULT 0,
  status           ENUM('OPEN','CLAIMED','RESOLVED','REJECTED') NOT NULL DEFAULT 'OPEN',
  compensation     DECIMAL(12,0) NULL,
  resolution_note  VARCHAR(255) NULL,
  reported_by      INT NOT NULL,
  created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  claimed_at       DATETIME NULL,
  resolved_at      DATETIME NULL,
  open_shipment_id INT GENERATED ALWAYS AS
    (CASE WHEN status IN ('OPEN','CLAIMED') THEN shipment_id ELSE NULL END) STORED,
  CONSTRAINT ck_inc_claim CHECK (claim_amount >= 0),
  CONSTRAINT ck_inc_comp  CHECK ((status = 'RESOLVED' AND compensation IS NOT NULL AND compensation >= 0)
                              OR (status <> 'RESOLVED' AND compensation IS NULL)),
  CONSTRAINT ck_inc_done  CHECK ((status IN ('RESOLVED','REJECTED') AND resolved_at IS NOT NULL)
                              OR (status IN ('OPEN','CLAIMED') AND resolved_at IS NULL)),
  CONSTRAINT uq_inc_open UNIQUE (open_shipment_id),
  CONSTRAINT fk_inc_shipment FOREIGN KEY (shipment_id) REFERENCES Shipments(shipment_id),
  CONSTRAINT fk_inc_user FOREIGN KEY (reported_by) REFERENCES Users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE INDEX idx_incidents_status ON Incidents(status, created_at);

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

SET @inc = 'INSERT INTO Incidents(shipment_id,kind,description,claim_amount,status,compensation,resolved_at,reported_by) VALUES (';
START TRANSACTION;

-- ===== F08 Sự cố vận chuyển: ràng buộc dữ liệu =====
CALL expect_ok  ('T76', CONCAT(@inc, '1,"LOST","Mất kiện tại bưu cục",100000,"OPEN",NULL,NULL,3)'));
CALL expect_fail('T77', CONCAT(@inc, '1,"DAMAGED","Báo thêm khi còn sự cố chưa xử lý",50000,"OPEN",NULL,NULL,3)'), 1062);
CALL expect_fail('T78', CONCAT(@inc, '2,"LOST","Giá trị yêu cầu âm",-1,"OPEN",NULL,NULL,3)'), 3819);
CALL expect_fail('T79', CONCAT(@inc, '2,"LOST","RESOLVED nhưng thiếu số tiền bồi thường",100000,"RESOLVED",NULL,NOW(),3)'), 3819);
CALL expect_fail('T80', CONCAT(@inc, '2,"LOST","OPEN nhưng đã có tiền bồi thường",100000,"OPEN",5000,NULL,3)'), 3819);
CALL expect_fail('T81', CONCAT(@inc, '2,"LOST","RESOLVED nhưng thiếu thời điểm xử lý",100000,"RESOLVED",5000,NULL,3)'), 3819);
CALL expect_ok  ('T82', 'UPDATE Incidents SET status = "RESOLVED", compensation = 80000, resolved_at = NOW() WHERE shipment_id = 1 AND status = "OPEN"');
CALL expect_ok  ('T83', CONCAT(@inc, '1,"DAMAGED","Sự cố mới sau khi sự cố cũ đã xử lý xong",40000,"OPEN",NULL,NULL,3)'));
CALL expect_fail('T84', CONCAT(@inc, '999999,"LOST","Vận đơn không tồn tại",1000,"OPEN",NULL,NULL,3)'), 1452);
CALL expect_fail('T85', CONCAT(@inc, '2,"KHONG_CO","Loại sự cố sai",1000,"OPEN",NULL,NULL,3)'), 1265);

ROLLBACK;

DROP PROCEDURE expect_fail;
DROP PROCEDURE expect_ok;
DROP PROCEDURE expect_true;

SELECT SUM(passed) AS dat, SUM(1 - passed) AS khong_dat, COUNT(*) AS tong FROM test_result;
SELECT test_id, detail FROM test_result WHERE passed = 0 ORDER BY test_id;
SELECT VERSION() AS mysql_version;

-- Nếu đã chạy 05_bs6_privileges.sql, cấp thêm quyền cho tài khoản ứng dụng (chạy bằng tài khoản quản trị):
-- GRANT SELECT, INSERT, UPDATE ON bookshop.Incidents TO 'bs6_app'@'%';
-- FLUSH PRIVILEGES;
