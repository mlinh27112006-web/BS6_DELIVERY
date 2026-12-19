-- BS6 Giao hàng (bản đơn giản) - BẢNG GIẢ LẬP của BS1 và BS3, CHỈ DÙNG CHO DEMO (MySQL 8.0.16 trở lên, InnoDB)
-- Khi tích hợp thật, dùng bảng của các module đó và bỏ tệp này.
-- Thứ tự chạy: 01_bs6_stub.sql -> 02_bs6_schema.sql -> 03_bs6_seed.sql -> 04_bs6_tests.sql
-- CẢNH BÁO: tệp này XÓA rồi tạo lại CSDL bookshop. Chỉ chạy trên CSDL demo/trống.
-- Địa chỉ và người nhận thuộc về đơn hàng của BS3 (khách chọn khi đặt hàng); BS6 không có sổ địa chỉ riêng,
-- chỉ nhận thông tin này từ BS3 và lưu bản sao vào vận đơn khi tạo vận đơn.

DROP DATABASE IF EXISTS bookshop;
CREATE DATABASE bookshop DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE bookshop;
SET NAMES utf8mb4;

CREATE TABLE Users (
  user_id   INT AUTO_INCREMENT PRIMARY KEY,
  username  VARCHAR(50)  NOT NULL UNIQUE,
  full_name VARCHAR(100) NOT NULL,
  role      ENUM('CUSTOMER','WAREHOUSE','ADMIN') NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE Customers (
  customer_id INT AUTO_INCREMENT PRIMARY KEY,
  user_id     INT NOT NULL UNIQUE,
  full_name   VARCHAR(100) NOT NULL,
  phone       VARCHAR(10),
  email       VARCHAR(100),
  CONSTRAINT fk_cust_user FOREIGN KEY (user_id) REFERENCES Users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE Books (
  book_id   INT AUTO_INCREMENT PRIMARY KEY,
  isbn      VARCHAR(20)  NOT NULL UNIQUE,
  title     VARCHAR(200) NOT NULL,
  author    VARCHAR(100) NOT NULL,
  price     DECIMAL(10,0) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Người nhận, địa chỉ, shipping_service, shipping_fee và grand_total do module đặt hàng (BS3) chọn và chốt; BS6 chỉ sao chép vào vận đơn.
CREATE TABLE Orders (
  order_id         INT AUTO_INCREMENT PRIMARY KEY,
  customer_id      INT NOT NULL,
  receiver_name    VARCHAR(100) NOT NULL,
  receiver_phone   VARCHAR(10)  NOT NULL,
  ship_street      VARCHAR(200) NOT NULL,
  ship_ward        VARCHAR(100) NOT NULL,
  ship_province    VARCHAR(100) NOT NULL,
  shipping_service VARCHAR(30) NOT NULL,
  total_amount     DECIMAL(12,0) NOT NULL,
  shipping_fee     DECIMAL(10,0) NOT NULL,
  grand_total      DECIMAL(12,0) NOT NULL,
  payment_method   ENUM('COD','ONLINE') NOT NULL,
  payment_status   ENUM('PENDING','PAID','REFUNDED') NOT NULL DEFAULT 'PENDING',
  order_status     ENUM('CONFIRMED','SHIPPING','COMPLETED','RETURNED','CANCELLED') NOT NULL DEFAULT 'CONFIRMED',
  created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT ck_order_total CHECK (grand_total = total_amount + shipping_fee),
  CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES Customers(customer_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE OrderItems (
  order_item_id INT AUTO_INCREMENT PRIMARY KEY,
  order_id      INT NOT NULL,
  book_id       INT NOT NULL,
  quantity      INT NOT NULL,
  unit_price    DECIMAL(10,0) NOT NULL,
  CONSTRAINT ck_item_qty CHECK (quantity > 0),
  CONSTRAINT fk_item_order FOREIGN KEY (order_id) REFERENCES Orders(order_id),
  CONSTRAINT fk_item_book  FOREIGN KEY (book_id)  REFERENCES Books(book_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

INSERT INTO Users(username, full_name, role) VALUES
('an','Nguyễn Văn An','CUSTOMER'),
('hoa','Lê Thị Hoa','CUSTOMER'),
('kho1','Nguyễn Minh Khoa','WAREHOUSE'),
('admin','Quản trị viên','ADMIN');

INSERT INTO Customers(user_id, full_name, phone, email) VALUES
(1,'Nguyễn Văn An','0901234567','an@mail.com'),
(2,'Lê Thị Hoa','0987654321','hoa@mail.com');

INSERT INTO Books(isbn,title,author,price) VALUES
('978-604-0000-001','Nhà giả kim','Paulo Coelho',79000),
('978-604-0000-002','Đắc nhân tâm','Dale Carnegie',86000),
('978-604-0000-007','Mắt biếc','Nguyễn Nhật Ánh',110000),
('978-604-0000-003','Clean Code','Robert C. Martin',320000),
('978-604-0000-004','Dế Mèn phiêu lưu ký','Tô Hoài',65000);

-- Đơn hàng mẫu (dữ liệu giả lập của BS3)
INSERT INTO Orders(customer_id,receiver_name,receiver_phone,ship_street,ship_ward,ship_province,shipping_service,total_amount,shipping_fee,grand_total,payment_method,payment_status,order_status,created_at) VALUES
(1,'Nguyễn Văn An','0901234567','12 Lê Lợi','P. Bến Thành','TP.HCM','Tiêu chuẩn',275000,22000,297000,'COD','PENDING','SHIPPING','2026-10-01 08:00:00'),
(2,'Lê Thị Hoa','0987654321','25 Lê Duẩn','P. Hải Châu','Đà Nẵng','Tiêu chuẩn',165000,18000,183000,'ONLINE','PAID','CONFIRMED','2026-10-02 09:00:00'),
(1,'Nguyễn Văn An','0901234567','45 Nguyễn Huệ','P. Sài Gòn','TP.HCM','Nhanh',450000,35000,485000,'COD','PENDING','CONFIRMED','2026-10-02 10:00:00'),
(2,'Lê Thị Hoa','0987654321','25 Lê Duẩn','P. Hải Châu','Đà Nẵng','Tiêu chuẩn',110000,18000,128000,'COD','PENDING','COMPLETED','2026-09-28 07:30:00');
INSERT INTO OrderItems(order_id,book_id,quantity,unit_price) VALUES
(1,1,1,79000),(1,2,1,86000),(1,3,1,110000),
(2,1,1,79000),(2,2,1,86000),
(3,4,1,320000),(3,5,2,65000),
(4,3,1,110000);
