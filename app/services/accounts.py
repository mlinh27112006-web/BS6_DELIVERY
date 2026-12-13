"""Dang ky tai khoan khach hang (phan thay the cho BS1 Phan quyen)."""
import re
from .common import PHONE_RE, RuleError, clean


USERNAME_RE = re.compile(r'^[a-zA-Z0-9_]{3,30}$')
EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def register_customer(db, username, full_name, phone, email, password, confirm_password):
    """Dang ky tai khoan khach hang moi: tao dong thoi users, customers va mat khau."""
    from werkzeug.security import generate_password_hash

    uname = (username or '').strip()
    if not USERNAME_RE.match(uname):
        raise RuleError('Tên đăng nhập gồm 3–30 ký tự chữ, số hoặc dấu gạch dưới (_), không chứa dấu cách.')
    fname = clean(full_name, 100, 'Họ và tên')
    ph = (phone or '').strip()
    if not PHONE_RE.match(ph):
        raise RuleError('Số điện thoại phải gồm đúng 10 chữ số và bắt đầu bằng 0.')
    em = (email or '').strip()
    if em:
        if len(em) > 100 or not EMAIL_RE.match(em):
            raise RuleError('Địa chỉ email không hợp lệ.')
    pw = password or ''
    if len(pw) < 6:
        raise RuleError('Mật khẩu phải có ít nhất 6 ký tự.')
    if pw != (confirm_password or ''):
        raise RuleError('Mật khẩu xác nhận không khớp.')
    if db.execute('SELECT 1 FROM users WHERE LOWER(username) = LOWER(?)', (uname,)).fetchone():
        raise RuleError('Tên đăng nhập này đã có người sử dụng, vui lòng chọn tên khác.')

    uid = db.insert(
        "INSERT INTO users(username, full_name, role) VALUES (?, ?, 'CUSTOMER')",
        (uname, fname),
        'user_id',
    )
    db.execute(
        'INSERT INTO customers(user_id, full_name, phone, email) VALUES (?, ?, ?, ?)',
        (uid, fname, ph, em or None),
    )
    db.execute(
        'INSERT INTO demo_credentials(user_id, password_hash) VALUES (?, ?)',
        (uid, generate_password_hash(pw)),
    )
    return uname
