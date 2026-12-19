# BS6 Giao hàng (Book Shop) — Phân trang tách biệt theo từng vai trò

Web quản lý giao hàng cho cửa hàng sách (Python 3.12 + Flask + PostgreSQL 14+), **tách biệt hoàn toàn giao diện và đường dẫn theo từng đối tượng người dùng** (không để chung trang):

- **Khách vãng lai (Chưa đăng nhập):** `/login`, `/track` (tra cứu công khai đã che thông tin cá nhân)
- **Khách hàng (`CUSTOMER` — `an`, `hoa`):** `/customer/orders`, `/customer/checkout`, `/customer/track`, `/customer/notifications`
- **Nhân viên kho (`WAREHOUSE` — `kho1`):** `/warehouse/dashboard`, `/warehouse/shipments`, `/warehouse/shipments/<id>` (tạo vận đơn F01, bàn giao SPX F02, cập nhật hành trình/trạng thái F03, hủy/đổi địa chỉ trước bàn giao F05)
- **Quản trị viên (`ADMIN` — `admin`):** `/admin/dashboard`, `/admin/shipments`, `/admin/shipments/<id>`, `/admin/cod` (có lọc và xuất CSV), `/admin/incidents` (sự cố & bồi thường) (giám sát toàn hệ thống & đối soát tiền thu hộ COD, phí vận chuyển SPX F06)

## Cài đặt & nạp SQL, dữ liệu mẫu nhanh
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env               # sửa mật khẩu PostgreSQL trong DATABASE_URL
psql -U postgres -h localhost -c "CREATE DATABASE bookshop_bs6;"
python manage.py initdb              # chạy 01_stub.sql -> 02_schema.sql -> 03_seed.sql + tạo tài khoản demo
python run.py                        # mở http://127.0.0.1:5000
```
Tài khoản demo (mật khẩu `demo123`): `an`, `hoa` (Khách hàng), `kho1` (Nhân viên kho), `admin` (Quản trị viên).

## Cấu hình & chế độ demo
Mọi cấu hình nằm trong `.env` (xem `.env.example`): `SHOP_PROVINCE` để ước tính ngày giao. Trang SPX giả lập bật theo mặc định; khi chạy thật đặt `DEMO_MODE=0` (trang `/spx/` trả 404). Bật chế độ debug bằng `FLASK_DEBUG=1`.

## Kho làm việc thế nào (shop nhỏ, SPX giao hộ)
Bảng điều khiển kho là hàng đợi việc: giao lỗi cần xử lý → chọn nhiều đơn, **Tạo vận đơn** một lần → **In phiếu gửi A6 (có mã vạch)** → **Gửi hàng loạt cho SPX** → in **Biên bản bàn giao** (`/warehouse/manifest`) khi bưu tá SPX tới gom hàng. Trạng thái giao hàng do SPX gửi qua webhook; ghi tay chỉ là phương án dự phòng.

## Kiểm thử
```powershell
python -m unittest discover -s tests -t . -v     # 93 test nghiệp vụ, phân quyền theo vai trò và tích hợp HTTP thật với SPX giả lập
python scripts/pg_check.py                        # kiểm tra trigger, ràng buộc, view trên PostgreSQL thật
```


## SPX giả lập (trong chính web này)

Ở chế độ demo (`DEMO_MODE=1`, mặc định), menu nhân viên kho có mục **SPX giả lập** (`/spx/`). Đây là màn hình bưu cục của SPX: **lấy thẳng các kiện shop đã gửi cho SPX**, mỗi kiện chỉ có đúng bước tiếp theo hợp lệ: nhận kiện → trung chuyển → đi giao → **giao thành công** hoặc **giao thất bại** (chọn lý do) → giao lại hoặc **hoàn hàng**. Mỗi bước là một yêu cầu `POST /api/spx/webhook` có chữ ký HMAC-SHA256 gửi về shop, đúng như SPX thật sẽ gọi. Xem `SPX_SIMULATOR_GUIDE.md`.

```powershell
python run.py        # một lệnh duy nhất: shop cổng 5000, SPX giả lập ở http://127.0.0.1:5000/spx/
```

## Cập nhật CSDL cũ
Khi lấy mã nguồn mới, ứng dụng tự thêm các bảng còn thiếu (ví dụ `incidents`) lúc khởi động, không mất dữ liệu. Chạy tay: `python manage.py upgradedb`. Muốn làm lại từ đầu: `python manage.py initdb` (xóa dữ liệu).

## Luồng làm việc với đơn vị vận chuyển (giống GHN, GHTK)
1. Kho tạo vận đơn (mã đơn của shop dạng `BS6-...`, gửi cho SPX làm mã tham chiếu).
2. Kho bấm **Gửi đơn cho SPX**: shop gọi API đăng đơn, SPX trả về **mã vận đơn**. Không phải gõ mã tay (vẫn có ô nhập thủ công dự phòng khi chưa kết nối được).
3. Kho giao kiện cho shipper SPX.
4. SPX báo trạng thái về qua webhook có chữ ký; khách tra cứu bằng **một mã vận đơn** (mã SPX sau khi gửi đơn, trước đó là mã đơn của shop; tra bằng mã nào cũng được).

## Phí giao hàng theo cân nặng và vùng
Phí do hệ thống tính (không tin giá trị trình duyệt gửi): phí cơ bản theo gói và vùng (cùng tỉnh với `SHOP_PROVINCE` hoặc khác tỉnh) cho kiện đến 500 g, cộng phụ phí cho mỗi 500 g tiếp theo; tối đa 20 kg/đơn. Bảng giá nằm ở `FEE_BASE`, `FEE_EXTRA` trong `app/services/fees.py`. Trang đặt hàng tính phí ngay khi khách chọn sách và nhập tỉnh/thành.

## Sự cố vận chuyển (thất lạc, hư hỏng)
Kho báo sự cố ở chi tiết vận đơn (đã bàn giao SPX) → khách nhận thông báo → quản trị viên vào mục **Sự cố**: *Đã gửi yêu cầu cho SPX* → ghi nhận kết quả (SPX bồi thường bao nhiêu hoặc từ chối). Mỗi vận đơn chỉ có một sự cố đang xử lý; vận đơn thất lạc không bị tính là "đang giao quá hạn".

## Dữ liệu demo phong phú
`python manage.py initdb --demo` nạp thêm các tình huống: hoàn hàng, giao lỗi, SPX chuyển tiền COD lệch, đơn trễ, sự cố thất lạc đang chờ SPX, sự cố đã được bồi thường.

## Tài liệu
- Báo cáo Requirement & Design (bản Word và PDF): `docs/08_BS6_requirement___design.docx`, `docs/08_BS6_requirement___design.pdf`
- Hướng dẫn cài đặt: `docs/HUONG_DAN_CAI_DAT.md`; phân công và cách đẩy Git: `docs/PHAN_CONG_GIT.md`
- Release Notes: `RELEASE_NOTES.md`
