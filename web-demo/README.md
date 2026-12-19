# Module BS6 – Quản lý Giao hàng (BookShop × Shopee Express)
**Học phần:** Công nghệ phần mềm (31231016) – Khoa Toán - Tin, Trường Đại học Sư phạm - Đại học Đà Nẵng  
**Nhóm thực hiện:** Nhóm 08 (Tô Thị Mai Linh, Trương Hồng Ngọc, Thái Nguyên An, Trần Thị Bảo Ngân)

## Cách 1: Mở trực tiếp trên trình duyệt (Không cần cài đặt)
1. Giải nén thư mục ZIP.
2. Nhấp đúp mở file **`standalone_demo.html`** bằng Chrome, Edge hoặc Cốc Cốc.
3. Sử dụng thanh chuyển đổi **4 vai trò** ở góc trên bên phải (*NV Kho*, *Quản trị viên*, *KH: Nguyễn Văn An*, *Khách vãng lai*) để kiểm thử toàn bộ 7 màn hình nghiệp vụ (`F01` đến `F06`).

## Cách 2: Chạy dự án React + Vite + Tailwind CSS chuẩn
```bash
npm install
npm run dev
```
Truy cập địa chỉ `http://localhost:5173`.

## Cấu trúc thư mục
- `standalone_demo.html`: Phiên bản giao diện web chạy độc lập ngay trên trình duyệt.
- `src/App.jsx`: Mã nguồn React hoàn chỉnh tích hợp toàn bộ quy tắc máy trạng thái `T1–T8`, đối soát `v_cod_reconcile` và bảo mật tra cứu `NFR02/NFR03`.
- `database/02_bs6_schema.sql`: Script tạo bảng `Shipments`, `ShipmentLogs`, `Notifications`, các ràng buộc `CHECK`, `TRIGGER` và `VIEW v_cod_reconcile` chuẩn MySQL 8.0.16+.
