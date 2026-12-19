import secrets

from flask import Blueprint, current_app, flash, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from . import security, services as sv
from .db import tx
from .web_helpers import HOME_BY_ROLE, db

bp = Blueprint('public', __name__)


def _authenticate(username, password):
    u = db().execute(
        'SELECT u.*, c.password_hash FROM users u JOIN demo_credentials c ON c.user_id = u.user_id '
        'WHERE u.username = ?',
        (username.strip(),),
    ).fetchone()
    if u and check_password_hash(u['password_hash'], password):
        return u
    return None


@bp.route('/')
def index():
    if g.user:
        return redirect(url_for(HOME_BY_ROLE[g.user['role']]))
    return render_template('public/home.html', base=sv.FEE_BASE, extra=sv.FEE_EXTRA, shop_province=current_app.config['SHOP_PROVINCE'])


@bp.route('/health')
def health():
    return jsonify(status='ok')


@bp.route('/register', methods=['GET', 'POST'])
def register():
    """Trang dang ky tai khoan danh cho KHACH HANG."""
    if g.user:
        return redirect(url_for(HOME_BY_ROLE[g.user['role']]))
    form_data = {}
    if request.method == 'POST':
        f = request.form
        form_data = {
            'username': f.get('username', '').strip(),
            'full_name': f.get('full_name', '').strip(),
            'phone': f.get('phone', '').strip(),
            'email': f.get('email', '').strip(),
        }
        c = db()
        try:
            with tx(c):
                uname = sv.register_customer(
                    c,
                    f.get('username'),
                    f.get('full_name'),
                    f.get('phone'),
                    f.get('email'),
                    f.get('password'),
                    f.get('confirm_password'),
                )
            flash('Đăng ký tài khoản thành công! Vui lòng đăng nhập.', 'ok')
            return redirect(url_for('public.customer_login', u=uname))
        except sv.RuleError as e:
            flash(str(e), 'error')
        except c.IntegrityError:
            flash('Tên đăng nhập đã tồn tại, vui lòng chọn tên khác.', 'error')
    return render_template('public/register.html', form=form_data)


@bp.route('/login', methods=['GET', 'POST'])
def customer_login():
    """Trang dang nhap danh rieng cho KHACH HANG (CUSTOMER)."""
    if g.user and g.user['role'] == 'CUSTOMER':
        return redirect(url_for(HOME_BY_ROLE['CUSTOMER']))
    # dang dang nhap bang tai khoan noi bo: van hien form khach hang, dang nhap xong se thay the phien cu
    prefill_u = (request.args.get('u') or '').strip()
    if request.method == 'POST':
        prefill_u = request.form.get('username', '').strip()
        u = _authenticate(prefill_u, request.form.get('password', ''))
        if not u:
            flash('Sai tên đăng nhập hoặc mật khẩu.', 'error')
        elif u['role'] != 'CUSTOMER':
            flash('Tài khoản này không thuộc cổng Khách hàng.', 'error')
        else:
            security.start_session(u['user_id'])
            nxt = request.args.get('next', '')
            if nxt.startswith('/customer/') and not nxt.startswith('//'):
                return redirect(nxt)
            return redirect(url_for('customer.orders'))
    return render_template('public/login_customer.html', prefill_u=prefill_u)


@bp.route('/staff/login', methods=['GET', 'POST'])
def staff_login():
    """Trang dang nhap noi bo danh rieng cho NHAN VIEN KHO & QUAN TRI VIEN."""
    if g.user and g.user['role'] in ('WAREHOUSE', 'ADMIN'):
        return redirect(url_for(HOME_BY_ROLE[g.user['role']]))
    # dang dang nhap bang tai khoan khach hang: van hien form noi bo, dang nhap xong se thay the phien cu
    if request.method == 'POST':
        u = _authenticate(request.form.get('username', ''), request.form.get('password', ''))
        if not u:
            flash('Sai tên đăng nhập hoặc mật khẩu.', 'error')
        elif u['role'] not in ('WAREHOUSE', 'ADMIN'):
            flash('Tài khoản khách hàng không có quyền truy cập hệ thống nội bộ.', 'error')
        else:
            security.start_session(u['user_id'])
            nxt = request.args.get('next', '')
            if (nxt.startswith('/warehouse/') or nxt.startswith('/admin/')) and not nxt.startswith('//'):
                return redirect(nxt)
            return redirect(url_for(HOME_BY_ROLE[u['role']]))
    return render_template('public/login_staff.html')


@bp.route('/logout', methods=['POST'])
def logout():
    was_staff = bool(g.user and g.user['role'] in ('WAREHOUSE', 'ADMIN'))
    security.start_session()
    return redirect(url_for('public.staff_login' if was_staff else 'public.customer_login'))


@bp.route('/track')
def track_public():
    """Trang tra cuu cong khai danh cho khach vang lai chua dang nhap."""
    code = (request.args.get('code') or '').strip().upper()
    if g.user:
        if g.user['role'] == 'CUSTOMER':
            return redirect(url_for('customer.track', code=code) if code else url_for('customer.track'))
        if g.user['role'] == 'WAREHOUSE':
            return redirect(url_for('warehouse.shipments', q=code) if code else url_for('warehouse.shipments'))
        if g.user['role'] == 'ADMIN':
            return redirect(url_for('admin.shipments', q=code) if code else url_for('admin.shipments'))

    ctx = dict(code=code, v=None, blocked=False)
    if code:
        ip = request.remote_addr or '?'
        if security.lookup_blocked(ip):
            ctx['blocked'] = True
        else:
            v = sv.tracking_view(db(), code, None, current_app.config['SHOP_PROVINCE'])
            if v is None:
                security.record_failed_lookup(ip)
                flash('Không tìm thấy vận đơn với mã đã nhập.', 'error')
            ctx['v'] = v
    return render_template('public/track_public.html', **ctx)
