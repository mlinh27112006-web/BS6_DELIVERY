-- BS6 (SPX) - bản SQLite của 02_bs6_schema.sql; bảng Users/Customers/Orders là giả lập BS1/BS3
CREATE TABLE Users(user_id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE,
  full_name TEXT NOT NULL, password_hash TEXT NOT NULL DEFAULT '', role TEXT NOT NULL CHECK(role IN('CUSTOMER','WAREHOUSE','ADMIN')));
CREATE TABLE Customers(customer_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INT NOT NULL UNIQUE REFERENCES Users(user_id),
  full_name TEXT NOT NULL, phone TEXT, email TEXT);
CREATE TABLE Orders(order_id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id INT NOT NULL REFERENCES Customers(customer_id),
  receiver_name TEXT NOT NULL, receiver_phone TEXT NOT NULL, ship_street TEXT NOT NULL, ship_ward TEXT NOT NULL,
  ship_province TEXT NOT NULL, shipping_service TEXT NOT NULL, total_amount INT NOT NULL, shipping_fee INT NOT NULL,
  grand_total INT NOT NULL, payment_method TEXT NOT NULL CHECK(payment_method IN('COD','ONLINE')),
  order_status TEXT NOT NULL DEFAULT 'CONFIRMED' CHECK(order_status IN('CONFIRMED','SHIPPING','COMPLETED','RETURNED','CANCELLED')),
  CHECK(grand_total = total_amount + shipping_fee));

CREATE TABLE Books(book_id INTEGER PRIMARY KEY AUTOINCREMENT, isbn TEXT NOT NULL UNIQUE, title TEXT NOT NULL, author TEXT NOT NULL, price INT NOT NULL);
CREATE TABLE OrderItems(order_item_id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INT NOT NULL REFERENCES Orders(order_id),
  book_id INT NOT NULL REFERENCES Books(book_id), quantity INT NOT NULL CHECK(quantity>0), unit_price INT NOT NULL);

CREATE TABLE Shipments(
  shipment_id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INT NOT NULL UNIQUE REFERENCES Orders(order_id),
  tracking_code TEXT NOT NULL UNIQUE,
  carrier_tracking_no TEXT UNIQUE,
  service TEXT NOT NULL,
  receiver_name TEXT NOT NULL, receiver_phone TEXT NOT NULL,
  ship_street TEXT NOT NULL, ship_ward TEXT NOT NULL, ship_province TEXT NOT NULL,
  payment_method TEXT NOT NULL CHECK(payment_method IN('COD','ONLINE')),
  shipping_fee INT NOT NULL CHECK(shipping_fee >= 0),
  cod_amount INT NOT NULL DEFAULT 0,
  cod_collected INT NOT NULL DEFAULT 0, cod_remitted INT NOT NULL DEFAULT 0,
  remitted_amount INT, remitted_at TEXT,
  status TEXT NOT NULL DEFAULT 'PREPARING' CHECK(status IN('PREPARING','SHIPPING','DELIVERED','FAILED','RETURNED','CANCELLED')),
  attempt_count INT NOT NULL DEFAULT 0 CHECK(attempt_count BETWEEN 0 AND 3),
  carrier_fee INT, fee_settlement TEXT NOT NULL DEFAULT 'MONTHLY_TRANSFER' CHECK(fee_settlement IN('NET_FROM_COD','MONTHLY_TRANSFER')),
  fee_status TEXT NOT NULL DEFAULT 'UNPAID' CHECK(fee_status IN('UNPAID','NETTED','PAID')),
  received_by TEXT, created_by INT NOT NULL REFERENCES Users(user_id),
  created_at TEXT NOT NULL, handed_over_at TEXT, delivered_at TEXT, returned_at TEXT, last_update_at TEXT NOT NULL,
  CHECK(tracking_code GLOB 'BS6-[A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9]'),
  CHECK(receiver_phone GLOB '0[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'),
  CHECK((payment_method='COD' AND cod_amount>0) OR (payment_method='ONLINE' AND cod_amount=0)),
  CHECK(cod_collected=0 OR (payment_method='COD' AND status='DELIVERED')),
  CHECK(cod_remitted=0 OR cod_collected=1),
  CHECK((cod_remitted=0 AND remitted_amount IS NULL AND remitted_at IS NULL)
     OR (cod_remitted=1 AND remitted_amount BETWEEN 0 AND cod_amount AND remitted_at IS NOT NULL)),
  CHECK(carrier_fee IS NULL OR carrier_fee>=0), CHECK(fee_status='UNPAID' OR carrier_fee IS NOT NULL),
  CHECK(fee_status<>'NETTED' OR (fee_settlement='NET_FROM_COD' AND cod_collected=1)),
  CHECK(payment_method='COD' OR fee_settlement='MONTHLY_TRANSFER'), CHECK(status<>'RETURNED' OR fee_settlement='MONTHLY_TRANSFER'),
  CHECK(status<>'DELIVERED' OR (delivered_at IS NOT NULL AND received_by IS NOT NULL)),
  CHECK(status<>'RETURNED' OR returned_at IS NOT NULL),
  CHECK(status IN('PREPARING','CANCELLED') OR (handed_over_at IS NOT NULL AND carrier_tracking_no IS NOT NULL)));
CREATE INDEX idx_ship_status ON Shipments(status, last_update_at);

CREATE TABLE ShipmentLogs(
  log_id INTEGER PRIMARY KEY AUTOINCREMENT, shipment_id INT NOT NULL REFERENCES Shipments(shipment_id),
  status TEXT NOT NULL CHECK(status IN('PREPARING','SHIPPING','DELIVERED','FAILED','RETURNED','CANCELLED')),
  visibility TEXT NOT NULL DEFAULT 'PUBLIC' CHECK(visibility IN('PUBLIC','INTERNAL')),
  location TEXT NOT NULL DEFAULT 'Kho', note TEXT, carrier_status TEXT NOT NULL DEFAULT '',
  event_at TEXT NOT NULL, changed_by INT NOT NULL REFERENCES Users(user_id),
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
  CHECK(status NOT IN('FAILED','CANCELLED') OR length(trim(coalesce(note,'')))>0));
-- Chống ghi trùng chỉ áp cho mốc do SPX báo (carrier_status không rỗng); ghi chú/mốc của cửa hàng cùng giây vẫn hợp lệ
CREATE UNIQUE INDEX uq_log_event ON ShipmentLogs(shipment_id, event_at, carrier_status) WHERE carrier_status<>'';
CREATE TRIGGER trg_logs_no_update BEFORE UPDATE ON ShipmentLogs BEGIN SELECT RAISE(ABORT,'ShipmentLogs khong duoc sua'); END;
CREATE TRIGGER trg_logs_no_delete BEFORE DELETE ON ShipmentLogs BEGIN SELECT RAISE(ABORT,'ShipmentLogs khong duoc xoa'); END;

CREATE TABLE Notifications(notification_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INT NOT NULL REFERENCES Users(user_id),
  shipment_id INT NOT NULL REFERENCES Shipments(shipment_id), status TEXT NOT NULL, message TEXT NOT NULL,
  is_read INT NOT NULL DEFAULT 0 CHECK(is_read IN(0,1)), created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')));

CREATE TABLE EmailOutbox(email_id INTEGER PRIMARY KEY AUTOINCREMENT, to_addr TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'PENDING' CHECK(status IN('PENDING','SENT','SIMULATED','FAILED')), error TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')), sent_at TEXT);

-- Đối soát COD và cước SPX (tương đương view v_cod_reconcile của MySQL)
CREATE VIEW v_cod_reconcile AS
SELECT x.*,
  CASE WHEN payment_method='ONLINE' THEN 'NOT_COD' WHEN cod_collected=0 THEN 'NOT_COLLECTED' WHEN cod_remitted=0 THEN 'WAITING'
       WHEN diff=0 THEN 'OK' ELSE 'CHECK' END AS cod_state,
  CASE WHEN carrier_fee IS NULL THEN 'NO_BILL' WHEN fee_status='NETTED' THEN 'NETTED' WHEN fee_status='PAID' THEN 'PAID'
       WHEN fee_settlement='MONTHLY_TRANSFER' THEN 'TO_PAY_MONTHLY' ELSE 'TO_NET' END AS fee_state
FROM (SELECT shipment_id, tracking_code, status, payment_method, cod_amount, cod_collected, cod_remitted, carrier_fee, fee_settlement, fee_status,
  CASE WHEN payment_method='COD' THEN cod_amount - CASE WHEN fee_status='NETTED' THEN carrier_fee ELSE 0 END END AS expected_remit,
  remitted_amount, remitted_at,
  CASE WHEN payment_method='COD' THEN remitted_amount - (cod_amount - CASE WHEN fee_status='NETTED' THEN carrier_fee ELSE 0 END) END AS diff
  FROM Shipments) x;
