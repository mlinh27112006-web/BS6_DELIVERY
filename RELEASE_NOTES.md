# Release Notes: Module 6 – Giao hàng (Book shop)

Bài cuối kỳ môn Công nghệ phần mềm: xây dựng mô-đun thương mại điện tử. Phiên bản nộp: **1.0**.

## 1. Thông tin nhóm

| STT | Thành viên | MSSV | % đóng góp | Phần Requirement & Design | Source Code, Unit Test, Release Notes |
|---|---|---|---|---|---|
| 1 | Tô Thị Mai Linh | 3120224088 | 28% | Mục 6: sơ đồ CSDL (sinh từ script) và từ điển dữ liệu; mục 7: script, dữ liệu mẫu, kiểm thử CSDL; mục 5.4: giao tiếp với các module khác | CSDL PostgreSQL, tích hợp SPX giả lập (webhook), khung ứng dụng, phân quyền đăng nhập, CI |
| 2 | Trương Hồng Ngọc | 3120224101 | 24% | Mục 2.4 và 5.1: sơ đồ và bảng chuyển trạng thái vận đơn (gồm ý nghĩa trạng thái); mục 5.6: sơ đồ tuần tự; mục 4: đặc tả F04 đến F06 | F04 tra cứu và thông báo, F05 hủy đơn và đổi địa chỉ, F06 giám sát và đối soát COD |
| 3 | Thái Nguyên An | 3120224001 | 24% | Mục 3: User Story, tiêu chí chấp nhận và truy vết; mục 4: đặc tả F01 đến F03; mục 5.2, 5.3, 5.5 | F01 tạo vận đơn, F02 bàn giao SPX, F03 cập nhật trạng thái, F07 báo phí giao hàng |
| 4 | Trần Thị Bảo Ngân | 3120224098 | 24% | Mục 1, 2.1 đến 2.3 (gồm Hình 1: use case); mục 5.7: wireframe; Phụ lục A; định dạng, mục lục, soát lỗi chính tả, tổng hợp và đặt tên file nộp | Giao diện chung, F08 sự cố vận chuyển, README, Release Notes, tài liệu |
| | **Tổng** | | **100%** | | |


Trưởng nhóm: Tô Thị Mai Linh. Link GitHub: https://github.com/mlinh27112006-web/BS6_DELIVERY

## 2. Phạm vi module

Module 6 trong dự án Book shop gồm 7 module (1 Phân quyền, 2 Quản lí, 3 Đặt hàng, 4 Thanh toán, 5 Tìm kiếm, **6 Giao hàng**, 7 Chăm sóc KH). Nhóm chỉ làm module 6; các module khác do nhóm khác đảm nhiệm. Giao hàng cho shop nhỏ, **không có shipper riêng**: shop bàn giao đơn cho đơn vị vận chuyển bên thứ ba là SPX Express.

Chức năng đã làm:
- F01 Tạo vận đơn cho đơn đã xác nhận; phí giao tính theo cân nặng và vùng (API `/api/shipping/quote`).
- F02 Gửi đơn cho SPX qua API, nhận mã vận đơn SPX (nhập tay chỉ là phương án dự phòng).
- F03 Cập nhật trạng thái và hành trình (nhân viên kho hoặc webhook của SPX có chữ ký HMAC-SHA256).
- F04 Tra cứu vận đơn công khai và thông báo cho khách; khách chỉ thấy một mã vận đơn.
- F05 Hủy đơn hoặc đổi địa chỉ khi chưa bàn giao.
- F06 Giám sát vận đơn, đối soát tiền thu hộ COD và phí SPX (lọc, xuất CSV).
- Sự cố vận chuyển: báo thất lạc/hư hỏng, theo dõi yêu cầu bồi thường SPX.

Phần mô phỏng thay cho module khác (chỉ để chạy thử, nhóm khác sẽ thay khi ghép): đăng nhập/phân quyền, danh mục sách, trang đặt hàng và thanh toán. **SPX Express** cũng được giả lập ngay trong web (trang `/spx/`, chỉ ở chế độ demo), không phải SPX thật.

## 3. Cách chạy mã nguồn (Windows, PowerShell)

Yêu cầu: Python 3.12+, PostgreSQL 16+. Hướng dẫn chi tiết từng bước: `docs/HUONG_DAN_CAI_DAT.md`.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env        # rồi sửa DATABASE_URL (mật khẩu PostgreSQL) và SECRET_KEY
python manage.py initdb       # tạo bảng, nạp dữ liệu mẫu (thêm --demo để có dữ liệu demo phong phú)
python run.py                 # shop http://127.0.0.1:5000, SPX giả lập http://127.0.0.1:5000/spx/
```

Tài khoản demo (mật khẩu `demo123`): `an`, `hoa` (khách), `kho1` (nhân viên kho), `admin` (quản trị viên).

Kịch bản demo ngắn: xem `SPX_SIMULATOR_GUIDE.md`.

## 4. Chạy Unit Test

```powershell
python -m unittest discover -s tests -t .
```

87 test chạy bằng SQLite trong bộ nhớ tạm nên không cần PostgreSQL. Kiểm tra trên PostgreSQL thật: `python scripts/pg_check.py`. Test bao gồm: luồng vận đơn, luật chuyển trạng thái, webhook (chữ ký, trùng sự kiện), phân quyền theo vai trò, tính phí, sự cố, đối soát COD, gửi đơn cho SPX qua API và tra cứu bằng một mã vận đơn. Kết quả chi tiết từng ca nằm ở `docs/BAO_CAO_UNIT_TEST.md`.

Kiểm thử tầng cơ sở dữ liệu MySQL (mục 7.7 của báo cáo): chạy lần lượt trong MySQL Workbench các tệp `mysql/01_bs6_stub.sql`, `02_bs6_schema.sql`, `03_bs6_seed.sql`, rồi `04_bs6_tests.sql` (75 ca T01 đến T75) và `06_bs6_incidents.sql` (bảng Incidents và 10 ca T76 đến T85). Mỗi tệp kiểm thử in dòng tổng kết `dat / khong_dat / tong`.

## 5. Hạn chế đã biết
- SPX giả lập không phải SPX Sandbox chính thức; khi có tài liệu API thật cần viết lại phần gửi/nhận theo đặc tả.
- Bảng phí giao hàng là giá giả định, cấu hình ở `FEE_BASE`, `FEE_EXTRA` trong `app/services/fees.py`.
- Chỉ hỗ trợ một đơn vị vận chuyển (SPX).
- Thông báo chỉ hiển thị trong tài khoản, chưa gửi email hay tin nhắn.
