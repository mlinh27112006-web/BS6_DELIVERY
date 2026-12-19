# Phân công và cách đẩy mã lên GitHub (nhóm 4 người)

Mã nguồn đã được chia theo **file** để mỗi người sở hữu một phần riêng, không ai sửa file của người khác nên gần như không bị xung đột khi merge. Phần nghiệp vụ nằm trong `app/services/`, mỗi chức năng một file (xem docstring trong `app/services/__init__.py`).

## 1. Ai đẩy những gì

| Thành viên | Phần phụ trách | Các file đẩy lên |
|---|---|---|
| **Tô Thị Mai Linh** (trưởng nhóm tạo repo) | Cơ sở dữ liệu, tích hợp SPX, khung chạy | `.gitignore`, `.env.example`, `requirements.txt`, `run.py`, `manage.py`, `.github/`, `.vscode/extensions.json`, `.vscode/launch.json`, `sql/`, `scripts/`, `app/views_spx.py`, `app/templates/spx/`, `docs/HUONG_DAN_CAI_DAT.md`, `SPX_SIMULATOR_GUIDE.md`, `app/__init__.py`, `app/db.py`, `app/security.py`, `app/web_helpers.py`, `app/views_api.py`, `app/services/__init__.py`, `app/services/common.py`, `app/services/accounts.py`, `tests/__init__.py`, `tests/base.py`, `tests/test_spx_sim.py` |
| **Thái Nguyên An** | F01 tạo vận đơn, F02 bàn giao, F03 cập nhật trạng thái, F07 báo phí (cổng nhân viên kho) | `app/services/shipments.py`, `app/services/fees.py`, `app/views_warehouse.py`, `app/templates/warehouse/`, `app/templates/_ship_*.html`, `tests/test_flow.py`, `tests/test_warehouse_pages.py`, `tests/test_fees.py` |
| **Trương Hồng Ngọc** | F04 tra cứu và thông báo, F05 hủy đơn và đổi địa chỉ, F06 giám sát và đối soát COD (cổng khách và quản trị) | `app/services/tracking.py`, `app/services/order_changes.py`, `app/services/cod.py`, `app/views_public.py`, `app/views_customer.py`, `app/views_admin.py`, `app/templates/admin/` (trừ `incidents.html`), `app/templates/customer/orders.html`, `notifications.html`, `track.html`, `app/templates/_track_view.html`, `tests/test_more.py` |
| **Trần Thị Bảo Ngân** | Giao diện chung, F08 sự cố vận chuyển, tài liệu | `app/services/incidents.py`, `app/views_incidents.py`, `app/static/`, `app/templates/layout.html`, `_macros.html`, `_userbox.html`, `_incidents.html`, `app/templates/public/`, `app/templates/customer/base_customer.html`, `checkout.html`, `app/templates/admin/incidents.html`, `tests/test_incidents.py`, `tests/test_ui.py`, `README.md`, `RELEASE_NOTES.md`, `UI_REDESIGN_NOTES.md`, `docs/PHAN_CONG_GIT.md`, file Word Requirement & Design |

Mỗi file thuộc đúng một người. Không đẩy `.env` (có mật khẩu) và `.vscode/settings.json` (đã nằm trong `.gitignore`).

## 2. Thứ tự đẩy

1. **Linh** tạo repository trống trên GitHub, đẩy phần của mình thẳng lên nhánh `main` (commit đầu tiên).
2. **An, Ngọc, Ngân** clone repo, mỗi người tạo nhánh riêng, đẩy phần của mình và mở Pull Request vào `main`; Linh duyệt và merge lần lượt.
3. Chạy được toàn bộ và CI xanh **chỉ sau khi cả 4 phần đã merge**, vì các phần gọi lẫn nhau. Đây là bình thường, đừng sửa file của người khác để "cho chạy".

## 3. Cách đẩy (mỗi người có sẵn file push.ps1 trong zip của mình)

Mỗi zip là **một thư mục dự án sạch, đầy đủ** (chạy và test được ngay) kèm file `push.ps1`. Giải nén vào một thư mục **mới**, không đè lên thư mục cũ, nên không có file thừa nào phải xóa.

Yêu cầu một lần: cài Git và đặt tên, email (`git config --global user.name "Tên bạn"`, `git config --global user.email "email@..."`).

1. Mở PowerShell trong thư mục vừa giải nén.
2. (Không bắt buộc) chạy thử: `python -m venv .venv`, `.venv\Scripts\Activate.ps1`, `pip install -r requirements.txt`, `python -m unittest discover -s tests -t .` phải ra 87 test OK.
3. Chạy `.\push.ps1 -RepoUrl <link-repo>`. Script tự clone repo vào thư mục tạm, tạo nhánh của bạn, chép **đúng các file của bạn**, commit và push. Nếu PowerShell chặn script: `Set-ExecutionPolicy -Scope Process Bypass`.
4. Với An, Ngọc, Ngân: vào GitHub bấm **Compare & pull request** (base: `main`). Linh (người đẩy đầu tiên) đẩy thẳng lên `main`.

Muốn tự đẩy bằng tay thì mở `HUONG_DAN_PUSH.txt` trong zip, có sẵn lệnh `git add` cho đúng file của bạn.

## 4. Lưu ý về file thừa

Chỉ giải nén vào thư mục mới. Nếu vẫn dùng thư mục cũ thì các file đã bị loại (`services.py`, `02_schema.sql`, `app/services.py`, `app/views.py`, `tests/test_extra.py`, `.venv`, `.idea`) có thể còn nằm lại, và `push.ps1` cũng không đẩy chúng vì nó chỉ chép đúng danh sách file của bạn. Không đẩy `.env`, `.venv/`, `.idea/`.

## 5. Quy tắc để không xung đột

- Chỉ sửa file của mình. Cần đổi file của người khác thì nhắn người đó sửa.
- Commit nhỏ, thông điệp rõ (ví dụ `F06: thêm xuất CSV đối soát COD`), vì lịch sử commit thể hiện đóng góp của từng người.
- Trước khi push: `git pull origin main` và chạy `python -m unittest discover -s tests -t .`.
- Mỗi người phải đọc hiểu và giải thích được phần của mình khi bảo vệ. Phần trăm đóng góp trong Release Notes nên khớp với những gì từng người thực sự làm.
- Trưởng nhóm gửi link repo vào biểu mẫu của lớp trước hạn nộp.
