# Hướng dẫn từng bước: cài đặt và chạy web Giao hàng BS6 (Python + PostgreSQL + VS Code + GitHub)

Hướng dẫn viết cho **Windows 10/11** (có ghi chú cho macOS/Linux). Làm lần lượt từ Bước 1 đến Bước 12.
Web này thực hiện đúng báo cáo BS6: tạo vận đơn, bàn giao cho SPX, cập nhật trạng thái và hành trình,
tra cứu và thông báo, hủy đơn hoặc đổi địa chỉ khi chưa bàn giao, giám sát vận đơn và tiền thu hộ COD.

## Bước 1. Cài Python
1. Vào https://www.python.org/downloads/ tải **Python 3.12** (hoặc mới hơn).
2. Khi cài, **tick ô "Add python.exe to PATH"** rồi bấm Install Now.
3. Mở PowerShell, kiểm tra: `python --version` (phải ra Python 3.12.x).

## Bước 2. Cài PostgreSQL
1. Vào https://www.postgresql.org/download/windows/ tải bộ cài (EDB) **PostgreSQL 16**.
2. Cài với các lựa chọn mặc định (có pgAdmin 4 và Command Line Tools). Khi được hỏi:
   - **Password cho user `postgres`**: đặt và **ghi nhớ** (ví dụ `Postgres@123`).
   - Port để nguyên **5432**.
3. Kiểm tra trong PowerShell mới: `psql --version`. Nếu báo không nhận lệnh, thêm thư mục
   `C:\Program Files\PostgreSQL\16\bin` vào biến môi trường **Path** rồi mở lại PowerShell.
   (macOS: `brew install postgresql@16`; Ubuntu: `sudo apt install postgresql`.)

## Bước 3. Cài VS Code và tiện ích
1. Tải VS Code: https://code.visualstudio.com/ và cài đặt.
2. Mở VS Code, vào mục Extensions (Ctrl+Shift+X), cài: **Python**, **Pylance**, **PostgreSQL** (của cweijan, để xem bảng ngay trong VS Code), **GitLens** (tùy chọn).
   Khi mở thư mục dự án, VS Code sẽ tự gợi ý các tiện ích này (file `.vscode/extensions.json`).

## Bước 4. Cài Git và tạo tài khoản GitHub
1. Tải Git: https://git-scm.com/download/win, cài với mặc định.
2. Tạo tài khoản tại https://github.com (nếu chưa có).
3. Khai báo danh tính (chạy một lần):
   ```
   git config --global user.name "Tên của bạn"
   git config --global user.email "email-dung-de-dang-ky-github@example.com"
   ```

## Bước 5. Lấy mã nguồn và mở trong VS Code
1. Giải nén file `bs6web_giaohang.zip` vào một thư mục không có dấu, ví dụ `D:\bs6web`.
2. VS Code: **File > Open Folder** và chọn thư mục `bs6web`.
3. Mở Terminal trong VS Code: **Terminal > New Terminal** (mặc định là PowerShell, đã đứng đúng thư mục dự án).

## Bước 6. Tạo môi trường ảo và cài thư viện
Trong Terminal của VS Code:
```
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```
- Nếu PowerShell báo lỗi "running scripts is disabled": chạy `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, chọn Y, rồi kích hoạt lại.
- Đầu dòng lệnh có `(.venv)` là đã kích hoạt. (macOS/Linux: `python3 -m venv .venv` và `source .venv/bin/activate`.)
- Chọn trình thông dịch cho VS Code: **Ctrl+Shift+P** > `Python: Select Interpreter` > chọn mục có `.venv`.

## Bước 7. Tạo cơ sở dữ liệu PostgreSQL
Trong Terminal (nhập mật khẩu `postgres` khi được hỏi):
```
psql -U postgres -h localhost -c "CREATE DATABASE bookshop_bs6;"
```
Kiểm tra: `psql -U postgres -h localhost -l` thấy `bookshop_bs6` trong danh sách. (Có thể làm trong pgAdmin: chuột phải Databases > Create > Database.)

## Bước 8. Cấu hình kết nối
1. Sao chép file mẫu: `copy .env.example .env` (macOS/Linux: `cp .env.example .env`).
2. Mở `.env` và sửa **mật khẩu** trong `DATABASE_URL` cho đúng mật khẩu bạn đặt ở Bước 2:
   ```
   DATABASE_URL=postgresql://postgres:Postgres@123@localhost:5432/bookshop_bs6
   ```
   Nếu mật khẩu có ký tự đặc biệt (`@`, `:`, `/`, `#`), hãy mã hóa: `@` thành `%40`, `:` thành `%3A`, `/` thành `%2F`, `#` thành `%23`
   (ví dụ `Postgres@123` thành `Postgres%40123`).
3. Đổi `SECRET_KEY` và `SPX_WEBHOOK_SECRET` thành chuỗi ngẫu nhiên của bạn.

## Bước 9. Tạo bảng và nạp dữ liệu mẫu
```
python manage.py initdb
```
Lệnh này chạy lần lượt `sql/pg/01_stub.sql` (bảng giả lập của nhóm khác), `02_schema.sql` (3 bảng BS6, trigger, view đối soát COD), `03_seed.sql` (dữ liệu mẫu),
rồi tạo tài khoản demo. **Lệnh xóa và tạo lại bảng demo**, chỉ chạy trên CSDL dành cho demo.

Kiểm tra kỹ trên PostgreSQL thật (trigger, ràng buộc, view):
```
python scripts/pg_check.py
```
Cuối phải ra dòng `Tong: ... dat, 0 loi`.

## Bước 10. Chạy web
- Cách 1: `python run.py`, mở trình duyệt vào http://127.0.0.1:5000
- Cách 2 (debug): trong VS Code bấm **F5**, chọn cấu hình **"BS6: chạy web (Flask)"**; đặt điểm dừng (breakpoint) trong `app/services.py` để xem từng bước.

Tài khoản demo (mật khẩu **demo123**): `an`, `hoa` (khách hàng), `kho1` (nhân viên kho), `admin` (quản trị).

Kịch bản thử 5 phút (đơn #3, thu hộ 497.000 đ):
1. Đăng nhập `kho1`: ở Tổng quan, bấm **Tạo vận đơn** cho đơn #3.
2. Vào chi tiết vận đơn, nhập mã SPX (ví dụ `SPXVN99887766`), bấm **Bàn giao cho SPX**.
3. Ghi sự kiện: mã `DELIVERY_FAILED`, chọn "Giao thất bại", ghi chú "Vắng nhà"; rồi `OUT_FOR_DELIVERY` chọn "Giao lại"; rồi `DELIVERED` chọn "Đã giao", nhập người nhận.
4. Đăng nhập `an`: xem **Thông báo** và **Tra cứu** bằng mã `BS6-...`; thử tra cứu khi chưa đăng nhập (thông tin bị che).
5. Đăng nhập `admin`: vào **Tiền thu hộ COD**, nhập phí SPX và ghi nhận tiền SPX chuyển về.

Thử webhook của SPX (PowerShell, thay mã SPX và chữ ký cho đúng bí mật trong `.env`): tài liệu mẫu ở mục "Webhook" của README.

## Bước 11. Chạy kiểm thử
```
python -m unittest discover -s tests -t . -v
```
Phải ra `Ran 36 tests ... OK`. (Bộ test chạy trên SQLite tạm, không đụng CSDL PostgreSQL của bạn.)

## Bước 12. Đưa code lên GitHub
**Cách A: dùng lệnh**
1. Trên GitHub: **New repository**, đặt tên `bs6-giao-hang`, chọn Public hoặc Private,
   **không** tick "Add a README" (vì đã có sẵn), bấm Create repository.
2. Trong Terminal của VS Code (đang ở thư mục dự án):
   ```
   git init
   git add .
   git commit -m "Web giao hang BS6: Flask + PostgreSQL"
   git branch -M main
   git remote add origin https://github.com/TEN-CUA-BAN/bs6-giao-hang.git
   git push -u origin main
   ```
3. Lần đầu GitHub sẽ mở trình duyệt để đăng nhập. Nếu hỏi mật khẩu trong terminal, hãy dùng **Personal Access Token**
   (GitHub > Settings > Developer settings > Personal access tokens, quyền `repo`) thay cho mật khẩu.
4. Kiểm tra: mở trang repository trên GitHub, thấy đủ file. **File `.env` không được đưa lên** (đã nằm trong `.gitignore`).

**Cách B: dùng giao diện VS Code**: biểu tượng Source Control (Ctrl+Shift+G) > **Initialize Repository** > nhập thông điệp > **Commit** > **Publish Branch** (VS Code tự tạo repository trên GitHub).

**Lần sau sửa code:** `git add .` rồi `git commit -m "mô tả"` rồi `git push`.

**CI tự động (GitHub Actions):** mỗi lần push, file `.github/workflows/ci.yml` tự cài PostgreSQL, chạy 36 test và `scripts/pg_check.py`.
Xem kết quả ở tab **Actions** của repository: dấu tích xanh là đạt.

## Bản đồ từ báo cáo sang code
| Chức năng (báo cáo) | Hàm trong `app/services/` (chia theo chức năng) | Cổng / Trang web riêng theo vai trò |
|---|---|---|
| F01 Tạo vận đơn từ đơn đã xác nhận | `create_shipment` | **Nhân viên kho:** `/warehouse/dashboard` > Tạo vận đơn |
| F02 Bàn giao cho SPX | `handover` | **Nhân viên kho:** `/warehouse/shipments/<id>` > Bàn giao cho SPX |
| F03 Cập nhật trạng thái và hành trình | `add_event` (+ webhook `/api/spx/webhook`) | **Nhân viên kho:** `/warehouse/shipments/<id>` > Ghi sự kiện SPX |
| F04 Tra cứu và thông báo | `tracking_view`, `notify` | **Công khai:** `/track` · **Khách hàng:** `/customer/track`, `/customer/notifications` |
| F05 Hủy đơn, đổi địa chỉ khi chưa bàn giao | `cancel_shipment`, `change_address` | **Khách hàng:** `/customer/orders` · **Kho:** `/warehouse/shipments/<id>` · **Admin:** `/admin/shipments/<id>` |
| F06 Giám sát vận đơn và tiền thu hộ COD | `monitoring`, `record_remit`, `set_carrier_fee` | **Quản trị viên:** `/admin/dashboard`, `/admin/cod` |

Luật chuyển trạng thái nằm ở **hai nơi, cùng nội dung**: hàm `add_event`/`cancel_shipment`... (kiểm tra sớm, báo lỗi dễ hiểu) và trigger `trg_ship_rules`
trong `sql/pg/02_schema.sql` (chặn cứng ở CSDL kể cả khi ai đó sửa thẳng bằng SQL).

## Lỗi thường gặp
| Triệu chứng | Cách xử lý |
|---|---|
| `psql` không nhận lệnh | Thêm `C:\Program Files\PostgreSQL\16\bin` vào Path, mở lại terminal |
| `password authentication failed for user "postgres"` | Mật khẩu trong `.env` sai; kiểm tra mã hóa ký tự đặc biệt (Bước 8) |
| `database "bookshop_bs6" does not exist` | Chưa tạo CSDL: làm Bước 7 |
| `connection refused` / không kết nối được | Dịch vụ PostgreSQL chưa chạy: mở Services, bật `postgresql-x64-16`; kiểm tra port 5432 |
| `ModuleNotFoundError: flask` hoặc `psycopg2` | Chưa kích hoạt `.venv` hoặc chưa `pip install -r requirements.txt` |
| `pip install psycopg2-binary` lỗi | Cập nhật pip, dùng Python 3.12 64-bit; không dùng bản `psycopg2` (không binary) |
| Đăng nhập báo sai mật khẩu | Chưa chạy `python manage.py initdb`; mật khẩu demo là `demo123` |
| Trang báo 500 sau khi lấy mã nguồn mới | Chạy `python manage.py upgradedb` (thêm bảng còn thiếu, không mất dữ liệu) rồi tải lại trang |
| Bị văng khỏi tài khoản, báo "Thiếu hoặc sai mã CSRF" | Xóa cookie của `127.0.0.1` một lần (bản mới dùng cookie riêng `bs6_session` nên không còn đụng ứng dụng Flask khác) |
| Cổng 5000 đang bận | Đóng chương trình đang dùng cổng, hoặc đổi `app.run(port=5001)` trong `run.py` |
| `git push` bị từ chối | Dùng Personal Access Token thay mật khẩu; kiểm tra tên repository trong `git remote -v` |

## Lưu ý quan trọng
- Bảng `users`, `customers`, `books`, `orders`, `orderitems` trong `01_stub.sql` là **bản giả lập** của các nhóm BS1, BS2, BS3. Khi ghép thật, bỏ file này và dùng bảng của nhóm kia.
- Phí giao hàng do module đặt hàng (BS3) tính; trang "Đặt hàng" ở đây chỉ dùng bảng giá giả lập để tạo đơn mẫu.
- Mật khẩu `demo123` và bảng `demo_credentials` chỉ dành cho demo; hệ thống thật dùng đăng nhập của BS1.
- Máy chủ chưa dùng HTTPS: khi đưa lên mạng thật cần đặt sau Nginx/Caddy có HTTPS và đổi `SECRET_KEY`, `SPX_WEBHOOK_SECRET`.
