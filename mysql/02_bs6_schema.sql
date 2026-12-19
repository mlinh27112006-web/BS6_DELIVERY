-- BS6 Giao hàng - LƯỢC ĐỒ các bảng thuộc BS6 (MySQL 8.0.16 trở lên, InnoDB, utf8mb4)
-- Cửa hàng không tự giao hàng: hàng do Shopee Express (SPX) giao. BS6 chỉ quản lý vận đơn và hành trình.
-- Phí giao do BS3 tính và chốt; BS6 chỉ lưu bản sao.
-- Thứ tự chạy: 01_bs6_stub.sql -> 02_bs6_schema.sql -> 03_bs6_seed.sql -> 04_bs6_tests.sql
-- CẢNH BÁO: tệp này XÓA các bảng BS6 (DROP TABLE). Chỉ chạy trên CSDL demo/trống.
-- Cần MySQL 8.0.16 trở lên vì từ phiên bản này CHECK mới được kiểm tra thật.
-- BS6 chỉ phụ thuộc vào bảng của module khác (Orders, Users), không có bảng nào của module khác trỏ ngược lại BS6.
-- Người nhận và địa chỉ giao do BS3 cung cấp; BS6 lưu bản sao trong Shipments, không có sổ địa chỉ riêng.

USE bookshop;
SET NAMES utf8mb4;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS Notifications, ShipmentLogs, Shipments;
SET FOREIGN_KEY_CHECKS = 1;

-- 1. Vận đơn (F01 đến F06). Một đơn tối đa một vận đơn; người nhận và địa chỉ là bản sao lấy từ đơn của BS3 lúc tạo.
-- carrier_tracking_no là mã vận đơn do SPX cấp; tracking_code là mã tra cứu của cửa hàng (đưa cho khách).
CREATE TABLE Shipments (
  shipment_id         INT AUTO_INCREMENT PRIMARY KEY,
  order_id            INT NOT NULL UNIQUE,
  tracking_code       VARCHAR(20) NOT NULL UNIQUE,
  carrier_tracking_no VARCHAR(30) NULL UNIQUE,
  carrier             VARCHAR(30) NOT NULL DEFAULT 'SPX',
  service             VARCHAR(30) NOT NULL,
  receiver_name       VARCHAR(100) NOT NULL,
  receiver_phone      VARCHAR(10)  NOT NULL,
  ship_street         VARCHAR(200) NOT NULL,
  ship_ward           VARCHAR(100) NOT NULL,
  ship_province       VARCHAR(100) NOT NULL,
  payment_method      ENUM('COD','ONLINE') NOT NULL,
  shipping_fee        DECIMAL(10,0) NOT NULL,
  cod_amount          DECIMAL(12,0) NOT NULL DEFAULT 0,
  cod_collected       TINYINT(1) NOT NULL DEFAULT 0,   -- SPX báo đã thu tiền của khách
  cod_remitted        TINYINT(1) NOT NULL DEFAULT 0,   -- SPX đã chuyển tiền thu hộ cho cửa hàng
  remitted_amount     DECIMAL(12,0) NULL,              -- số tiền SPX thực chuyển (đã trừ cước nếu cấn trừ)
  remitted_at         DATE NULL,                       -- ngày SPX đối soát và chuyển tiền
  carrier_fee         DECIMAL(10,0) NULL,              -- cước SPX tính thực tế (kể cả cước hoàn); NULL = chưa có bảng kê
  fee_settlement      ENUM('NET_FROM_COD','MONTHLY_TRANSFER') NOT NULL DEFAULT 'MONTHLY_TRANSFER', -- cách trả cước cho SPX (chỉ đơn COD mới cấn trừ được)
  fee_status          ENUM('UNPAID','NETTED','PAID') NOT NULL DEFAULT 'UNPAID',               -- NETTED: SPX đã cấn trừ vào COD
  status              ENUM('PREPARING','SHIPPING','DELIVERED','FAILED','RETURNED','CANCELLED') NOT NULL DEFAULT 'PREPARING',
  attempt_count       TINYINT NOT NULL DEFAULT 0,
  received_by         VARCHAR(100) NULL,
  created_by          INT NOT NULL,
  created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  handed_over_at      DATETIME NULL,                   -- thời điểm bàn giao cho SPX
  delivered_at        DATETIME NULL,
  returned_at         DATETIME NULL,                   -- thời điểm nhân viên kho xác nhận hàng đã hoàn về cửa hàng
  last_update_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,  -- lần gần nhất nhân viên cập nhật trạng thái theo SPX
  CONSTRAINT ck_ship_attempt   CHECK (attempt_count BETWEEN 0 AND 3),
  CONSTRAINT ck_ship_code      CHECK (REGEXP_LIKE(tracking_code, '^BS6-[A-Z0-9]{10}$', 'c')),
  CONSTRAINT ck_ship_phone     CHECK (REGEXP_LIKE(receiver_phone, '^0[0-9]{9}$')),
  CONSTRAINT ck_ship_fee       CHECK (shipping_fee >= 0),
  CONSTRAINT ck_ship_cod       CHECK ((payment_method = 'COD' AND cod_amount > 0)
                                   OR (payment_method = 'ONLINE' AND cod_amount = 0)),
  CONSTRAINT ck_ship_cod_flags CHECK (cod_collected IN (0,1) AND cod_remitted IN (0,1)
                                   AND (cod_collected = 0 OR (payment_method = 'COD' AND status = 'DELIVERED'))
                                   AND (cod_remitted = 0 OR cod_collected = 1)),
  CONSTRAINT ck_ship_remit     CHECK ((cod_remitted = 0 AND remitted_amount IS NULL AND remitted_at IS NULL)
                                   OR (cod_remitted = 1 AND remitted_amount IS NOT NULL AND remitted_amount >= 0 AND remitted_amount <= cod_amount
                                       AND remitted_at IS NOT NULL)),
  CONSTRAINT ck_ship_carrier_fee CHECK ((carrier_fee IS NULL OR carrier_fee >= 0)
                                   AND (fee_status = 'UNPAID' OR carrier_fee IS NOT NULL)
                                   AND (fee_status <> 'NETTED' OR fee_settlement = 'NET_FROM_COD')),
  CONSTRAINT ck_ship_fee_online CHECK (payment_method = 'COD' OR fee_settlement = 'MONTHLY_TRANSFER'),
  -- Cước chỉ được cấn trừ vào tiền thu hộ của chính vận đơn đó: phải đã thu COD, và đơn hoàn về trả cước theo bảng kê tháng.
  CONSTRAINT ck_ship_fee_net   CHECK (fee_status <> 'NETTED' OR cod_collected = 1),
  CONSTRAINT ck_ship_fee_return CHECK (status <> 'RETURNED' OR fee_settlement = 'MONTHLY_TRANSFER'),
  CONSTRAINT ck_ship_delivered CHECK (status <> 'DELIVERED' OR (delivered_at IS NOT NULL AND received_by IS NOT NULL)),
  CONSTRAINT ck_ship_returned  CHECK (status <> 'RETURNED' OR returned_at IS NOT NULL),
  CONSTRAINT ck_ship_handover  CHECK (status IN ('PREPARING','CANCELLED') OR handed_over_at IS NOT NULL),
  CONSTRAINT ck_ship_carrier   CHECK (status IN ('PREPARING','CANCELLED') OR carrier_tracking_no IS NOT NULL),
  CONSTRAINT fk_ship_order   FOREIGN KEY (order_id)   REFERENCES Orders(order_id),
  CONSTRAINT fk_ship_creator FOREIGN KEY (created_by) REFERENCES Users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE INDEX idx_shipments_status ON Shipments(status, last_update_at);

-- 2. Hành trình vận đơn (F03, F04). Chỉ được thêm, không sửa, không xóa; không chứa dữ liệu cá nhân.
-- visibility: PUBLIC hiển thị cho khách; INTERNAL (ví dụ "đã gọi SPX") chỉ nhân viên và quản trị viên thấy.
-- event_at (thời điểm sự kiện theo SPX, mặc định là lúc ghi) và carrier_status (rỗng nếu mốc do cửa hàng ghi) đều NOT NULL.
-- Chống ghi trùng CHỈ áp cho mốc do SPX báo (carrier_status khác rỗng), qua cột sinh event_key: rỗng thì NULL, và MySQL cho phép
-- nhiều NULL trong UNIQUE. Nếu UNIQUE đặt thẳng lên (shipment_id, event_at, carrier_status) thì hai mốc của cửa hàng trong cùng
-- một giây (vd. ghi chú nội bộ ngay sau khi tạo vận đơn) sẽ bị từ chối oan.
-- Mốc FAILED và CANCELLED bắt buộc có ghi chú (lý do giao thất bại, lý do hủy).
CREATE TABLE ShipmentLogs (
  log_id         INT AUTO_INCREMENT PRIMARY KEY,
  shipment_id    INT NOT NULL,
  status         ENUM('PREPARING','SHIPPING','DELIVERED','FAILED','RETURNED','CANCELLED') NOT NULL,
  visibility     ENUM('PUBLIC','INTERNAL') NOT NULL DEFAULT 'PUBLIC',
  location       VARCHAR(100) NOT NULL DEFAULT 'Kho',
  note           VARCHAR(255) NULL,
  carrier_status VARCHAR(100) NOT NULL DEFAULT '',
  event_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  changed_by     INT NOT NULL,
  created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  event_key      VARCHAR(140) GENERATED ALWAYS AS
                 (IF(carrier_status = '', NULL, CONCAT(DATE_FORMAT(event_at, '%Y-%m-%d %H:%i:%s'), '|', carrier_status))) STORED,
  CONSTRAINT uq_log_event UNIQUE (shipment_id, event_key),
  CONSTRAINT ck_log_reason CHECK (status NOT IN ('FAILED','CANCELLED') OR CHAR_LENGTH(TRIM(COALESCE(note, ''))) > 0),
  CONSTRAINT fk_log_shipment FOREIGN KEY (shipment_id) REFERENCES Shipments(shipment_id),
  CONSTRAINT fk_log_user     FOREIGN KEY (changed_by)  REFERENCES Users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE INDEX idx_logs_shipment ON ShipmentLogs(shipment_id, created_at);

-- Nhật ký chỉ được thêm (SIGNAL SQLSTATE '45000' làm câu lệnh bị từ chối, mã lỗi MySQL 1644).
-- Trigger không chặn được TRUNCATE/DROP: ứng dụng không dùng tài khoản có các quyền đó.
CREATE TRIGGER trg_logs_no_update BEFORE UPDATE ON ShipmentLogs
  FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'ShipmentLogs khong duoc sua';
CREATE TRIGGER trg_logs_no_delete BEFORE DELETE ON ShipmentLogs
  FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'ShipmentLogs khong duoc xoa';

-- 3. Thông báo cho khách (F04). Email chỉ mô phỏng ở bản đồ án.
CREATE TABLE Notifications (
  notification_id INT AUTO_INCREMENT PRIMARY KEY,
  user_id         INT NOT NULL,
  shipment_id     INT NOT NULL,
  status          ENUM('PREPARING','SHIPPING','DELIVERED','FAILED','RETURNED','CANCELLED') NOT NULL,
  message         VARCHAR(500) NOT NULL,
  channel         ENUM('WEB','EMAIL') NOT NULL DEFAULT 'WEB',
  is_read         TINYINT(1) NOT NULL DEFAULT 0,
  created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT ck_notif_read CHECK (is_read IN (0,1)),
  CONSTRAINT fk_notif_user     FOREIGN KEY (user_id)     REFERENCES Users(user_id),
  CONSTRAINT fk_notif_shipment FOREIGN KEY (shipment_id) REFERENCES Shipments(shipment_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE INDEX idx_notif_user ON Notifications(user_id, is_read, created_at);

-- ====== Trigger nghiệp vụ ======
DELIMITER $$
-- Vận đơn chỉ được TẠO ở trạng thái PREPARING (F01); các trạng thái sau đó chỉ đạt được bằng UPDATE đi qua trg_ship_rules.
CREATE TRIGGER trg_ship_insert BEFORE INSERT ON Shipments
FOR EACH ROW
BEGIN
  IF NEW.status <> 'PREPARING' OR NEW.attempt_count <> 0
     OR NEW.handed_over_at IS NOT NULL OR NEW.delivered_at IS NOT NULL OR NEW.returned_at IS NOT NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Van don moi chi duoc tao o trang thai PREPARING';
  END IF;
END$$

-- Máy trạng thái vận đơn (mục 5.1), số lần giao thất bại và quy tắc đổi địa chỉ (F05): chỉ khi PREPARING và trong cùng tỉnh/thành.
CREATE TRIGGER trg_ship_rules BEFORE UPDATE ON Shipments
FOR EACH ROW
BEGIN
  IF NEW.status <> OLD.status THEN
    IF NOT (
         (OLD.status = 'PREPARING' AND NEW.status IN ('SHIPPING','CANCELLED'))
      OR (OLD.status = 'SHIPPING'  AND NEW.status IN ('DELIVERED','FAILED','RETURNED'))
      OR (OLD.status = 'FAILED'    AND NEW.status IN ('SHIPPING','RETURNED'))
    ) THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Chuyen trang thai van don khong hop le';
    END IF;
  END IF;
  IF NEW.attempt_count <> OLD.attempt_count + IF(NEW.status = 'FAILED' AND OLD.status <> 'FAILED', 1, 0) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'attempt_count chi tang 1 moi lan chuyen sang FAILED';
  END IF;
  IF OLD.status = 'SHIPPING' AND NEW.status = 'RETURNED' AND OLD.attempt_count > 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Da co lan giao that bai: chuyen FAILED roi moi RETURNED';
  END IF;
  IF OLD.status = 'FAILED' AND NEW.status = 'SHIPPING' AND OLD.attempt_count >= 3 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Da giao that bai 3 lan: chi duoc hoan hang';
  END IF;
  IF NEW.ship_street <> OLD.ship_street OR NEW.ship_ward <> OLD.ship_ward OR NEW.ship_province <> OLD.ship_province
     OR NEW.receiver_name <> OLD.receiver_name OR NEW.receiver_phone <> OLD.receiver_phone THEN
    IF OLD.status <> 'PREPARING' THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Chi doi dia chi khi van don con PREPARING';
    END IF;
    IF NEW.ship_province <> OLD.ship_province THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Khong doi sang tinh/thanh khac: huy va dat lai';
    END IF;
  END IF;
END$$
DELIMITER ;

-- ====== View đối soát tiền thu hộ và cước (F06.2) ======
-- Theo hợp đồng SPX: tiền thu hộ được chuyển khi đối soát; cước được cấn trừ vào tiền thu hộ của CHÍNH vận đơn đó
-- hoặc trả theo bảng kê tháng (đơn hoàn về, đơn online, hoặc khi cửa hàng chọn chuyển khoản).
-- cod_state (tiền hàng): NOT_COD (đơn online) | NOT_COLLECTED (COD, SPX chưa thu) | WAITING (đã thu, chưa chuyển)
--                         | OK (đã chuyển đủ số dự kiến) | CHECK (đã chuyển nhưng lệch số dự kiến)
-- fee_state (cước SPX): NO_BILL (chưa có bảng kê) | TO_NET (chờ cấn trừ vào COD) | TO_PAY_MONTHLY (phải trả theo bảng kê tháng)
--                        | NETTED (đã cấn trừ) | PAID (đã trả)
-- expected_remit = cod_amount - cước đã cấn trừ; diff = số SPX thực chuyển - số dự kiến (NULL nếu chưa chuyển hoặc đơn online).
CREATE VIEW v_cod_reconcile AS
SELECT x.*,
       CASE WHEN payment_method = 'ONLINE' THEN 'NOT_COD'
            WHEN cod_collected = 0 THEN 'NOT_COLLECTED'
            WHEN cod_remitted = 0  THEN 'WAITING'
            WHEN diff = 0 THEN 'OK'
            ELSE 'CHECK' END AS cod_state,
       CASE WHEN carrier_fee IS NULL THEN 'NO_BILL'
            WHEN fee_status = 'NETTED' THEN 'NETTED'
            WHEN fee_status = 'PAID' THEN 'PAID'
            WHEN fee_settlement = 'MONTHLY_TRANSFER' THEN 'TO_PAY_MONTHLY'
            ELSE 'TO_NET' END AS fee_state
  FROM (SELECT shipment_id, tracking_code, status, payment_method, cod_amount, cod_collected, cod_remitted,
               carrier_fee, fee_settlement, fee_status,
               IF(payment_method = 'COD', cod_amount - IF(fee_status = 'NETTED', carrier_fee, 0), NULL) AS expected_remit,
               remitted_amount, remitted_at,
               IF(payment_method = 'COD', remitted_amount - (cod_amount - IF(fee_status = 'NETTED', carrier_fee, 0)), NULL) AS diff
          FROM Shipments) x;
