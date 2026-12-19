import hashlib
import hmac
import json
import math
import secrets

from flask import (Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template, request, session, url_for)
from werkzeug.security import check_password_hash

from . import security, services as sv
from .db import tx

bp = Blueprint('web', __name__)
HOME = {'CUSTOMER': 'web.my_orders', 'WAREHOUSE': 'web.staff_dashboard', 'ADMIN': 'web.staff_dashboard'}
SPX_MAP = {'DELIVERED': 'DELIVERED', 'DELIVERY_FAILED': 'FAILED', 'RETURNED': 'RETURNED'}
SERVICE_FEE = {'Tiêu chuẩn': 25000, 'Nhanh': 47000}     # BS3 tinh phi that; day chi la gia lap de demo


def db():
    return current_app.get_db()


@bp.before_request
def before():
    g.user = None
    uid = session.get('uid')
    if uid:
        g.user = db().execute('SELECT * FROM users WHERE user_id = ?', (uid,)).fetchone()
    session.setdefault('csrf', secrets.token_hex(16))
    if request.method == 'POST' and request.endpoint != 'web.spx_webhook' and not security.csrf_ok():
        abort(400, 'Thiếu hoặc sai mã CSRF.')


@bp.app_context_processor
def unread():
    n = 0
    if g.get('user') and g.user['role'] == 'CUSTOMER':
        n = sv.unread_count(db(), g.user)
    return dict(unread=n)


def run(action, back, ok='Đã lưu.'):
    """Chay thao tac ghi trong giao dich; loi nghiep vu hoac vi pham rang buoc thi hoan tac va bao loi."""
    c = db()
    try:
        with tx(c):
            msg = action(c)
        flash(msg if isinstance(msg, str) and msg not in ('changed', 'logged') else ok, 'ok')
    except sv.RuleError as e:
        flash(str(e), 'error')
    except c.IntegrityError:
        flash('Dữ liệu bị từ chối vì vi phạm ràng buộc (có thể do thao tác trùng).', 'error')
    return redirect(back)


@bp.app_errorhandler(403)
def e403(_e):
    return render_template('error.html', code=403, msg='Bạn không có quyền truy cập chức năng này.'), 403


@bp.app_errorhandler(404)
def e404(_e):
    return render_template('error.html', code=404, msg='Không tìm thấy trang hoặc dữ liệu.'), 404


@bp.app_errorhandler(400)
def e400(e):
    return render_template('error.html', code=400, msg=getattr(e, 'description', 'Yêu cầu không hợp lệ.')), 400


# ------------------------------------------------------------ dang nhap
@bp.route('/')
def index():
    return redirect(url_for(HOME[g.user['role']])) if g.user else redirect(url_for('web.login'))


@bp.route('/health')
def health():
    return jsonify(status='ok')


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        u = db().execute('SELECT u.*, c.password_hash FROM users u JOIN demo_credentials c ON c.user_id = u.user_id '
                         'WHERE u.username = ?', (request.form.get('username', '').strip(),)).fetchone()
        if u and check_password_hash(u['password_hash'], request.form.get('password', '')):
            session.clear()
            session['uid'], session['csrf'] = u['user_id'], secrets.token_hex(16)
            nxt = request.args.get('next', '')
            return redirect(nxt if nxt.startswith('/') and not nxt.startswith('//') else url_for('web.index'))
        flash('Sai tên đăng nhập hoặc mật khẩu.', 'error')
    return render_template('login_staff.html')


@bp.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return redirect(url_for('web.login'))


# ------------------------------------------------------------ F04: tra cuu cong khai, thong bao
@bp.route('/track')
def track():
    code = (request.args.get('code') or '').strip().upper()
    ctx = dict(code=code, v=None, blocked=False)
    if code:
        ip = request.remote_addr or '?'
        if security.lookup_blocked(ip):
            ctx['blocked'] = True
        else:
            v = sv.tracking_view(db(), code, g.user)
            if v is None:
                security.record_failed_lookup(ip)
                flash('Không tìm thấy vận đơn với mã đã nhập.', 'error')
            ctx['v'] = v
    return render_template('track.html', **ctx)


@bp.route('/notifications')
@security.login_required('CUSTOMER')
def notifications():
    page = max(request.args.get('page', 1, type=int), 1)
    c = db()
    total = c.execute('SELECT COUNT(*) AS n FROM notifications WHERE user_id = ?', (g.user['user_id'],)).fetchone()['n']
    rows = c.execute('SELECT n.*, s.tracking_code FROM notifications n JOIN shipments s ON s.shipment_id = n.shipment_id '
                     'WHERE n.user_id = ? ORDER BY n.created_at DESC, n.notification_id DESC LIMIT 10 OFFSET ?',
                     (g.user['user_id'], (page - 1) * 10)).fetchall()
    return render_template('notifications.html', rows=rows, page=page, pages=max(math.ceil(total / 10), 1))


@bp.route('/notifications/<int:nid>/open', methods=['POST'])
@security.login_required('CUSTOMER')
def notification_open(nid):
    c = db()
    n = c.execute('SELECT n.*, s.tracking_code FROM notifications n JOIN shipments s ON s.shipment_id = n.shipment_id '
                  'WHERE n.notification_id = ? AND n.user_id = ?', (nid, g.user['user_id'])).fetchone()
    if not n:
        abort(404)
    c.execute('UPDATE notifications SET is_read = 1 WHERE notification_id = ?', (nid,))
    return redirect(url_for('web.track', code=n['tracking_code']))


# ------------------------------------------------------------ khach hang (trang BS3 gia lap + F05)
@bp.route('/my/orders')
@security.login_required('CUSTOMER')
def my_orders():
    rows = db().execute('SELECT o.*, s.shipment_id, s.tracking_code, s.status AS ship_status FROM orders o '
                        'JOIN customers c ON c.customer_id = o.customer_id LEFT JOIN shipments s ON s.order_id = o.order_id '
                        'WHERE c.user_id = ? ORDER BY o.order_id DESC', (g.user['user_id'],)).fetchall()
    return render_template('my_orders.html', rows=rows)


@bp.route('/my/orders/<int:oid>/cancel', methods=['POST'])
@security.login_required('CUSTOMER')
def my_cancel(oid):
    def action(c):
        s = c.execute('SELECT shipment_id FROM shipments WHERE order_id = ?', (oid,)).fetchone()
        reason = request.form.get('reason', '')
        if s:
            sv.cancel_shipment(c, g.user, s['shipment_id'], reason)
        else:
            sv.cancel_order_without_shipment(c, g.user, oid, reason)
        return 'Đã hủy đơn.'
    return run(action, url_for('web.my_orders'))


@bp.route('/my/shipments/<int:sid>/address', methods=['POST'])
@security.login_required('CUSTOMER')
def my_address(sid):
    f = request.form
    return run(lambda c: (sv.change_address(c, g.user, sid, f.get('name'), f.get('phone'), f.get('street'), f.get('ward'),
                                            f.get('province')), 'Đã đổi thông tin nhận hàng.')[1], url_for('web.my_orders'))


@bp.route('/checkout', methods=['GET', 'POST'])
@security.login_required('CUSTOMER')
def checkout():
    c = db()
    books = c.execute('SELECT * FROM books ORDER BY book_id').fetchall()
    if request.method == 'POST':
        f = request.form

        def action(cn):
            items = [(int(k[4:]), int(v)) for k, v in f.items() if k.startswith('qty_') and v.strip().isdigit() and int(v) > 0]
            if not items:
                raise sv.RuleError('Giỏ hàng trống.')
            name, phone = sv.clean(f.get('name'), 100, 'Tên người nhận'), (f.get('phone') or '').strip()
            if not sv.PHONE_RE.match(phone):
                raise sv.RuleError('Số điện thoại phải gồm đúng 10 chữ số và bắt đầu bằng 0.')
            st, wd, pv = sv.clean(f.get('street'), 200, 'Số nhà và đường'), sv.clean(f.get('ward'), 100, 'Xã/phường'), sv.clean(f.get('province'), 100, 'Tỉnh/thành phố')
            service, pay = f.get('service'), f.get('payment_method')
            if service not in SERVICE_FEE or pay not in ('COD', 'ONLINE'):
                raise sv.RuleError('Hãy chọn gói giao hàng và hình thức thanh toán.')
            cust = cn.execute('SELECT customer_id FROM customers WHERE user_id = ?', (g.user['user_id'],)).fetchone()
            total, lines = 0, []
            for bid, q in items:
                b = cn.execute('SELECT * FROM books WHERE book_id = ?', (bid,)).fetchone()
                if not b:
                    raise sv.RuleError('Có sách không tồn tại.')
                total += b['price'] * q
                lines.append((bid, q, b['price']))
            fee = SERVICE_FEE[service]
            oid = cn.insert('INSERT INTO orders(customer_id, order_status, receiver_name, receiver_phone, ship_street, ship_ward, ship_province, '
                            'service, payment_method, shipping_fee, total_amount, grand_total) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                            (cust['customer_id'], 'CONFIRMED', name, phone, st, wd, pv, service, pay, fee, total, total + fee), 'order_id')
            for bid, q, price in lines:
                cn.execute('INSERT INTO orderitems(order_id, book_id, quantity, unit_price) VALUES (?,?,?,?)', (oid, bid, q, price))
            return f'Đã đặt đơn #{oid}. Tổng thanh toán {sv.money(total + fee)}.'
        return run(action, url_for('web.my_orders'))
    return render_template('checkout.html', books=books, services=SERVICE_FEE)


# ------------------------------------------------------------ nhan vien kho, quan tri
@bp.route('/staff')
@security.login_required('WAREHOUSE', 'ADMIN')
def staff_dashboard():
    return render_template('staff_dashboard.html', m=sv.monitoring(db()), pending=sv.pending_orders(db()), statuses=sv.STATUSES)


@bp.route('/staff/shipments')
@security.login_required('WAREHOUSE', 'ADMIN')
def shipments():
    status, q = request.args.get('status', ''), (request.args.get('q') or '').strip()
    page = max(request.args.get('page', 1, type=int), 1)
    where, args = [], []
    if status in sv.STATUSES:
        where.append('status = ?')
        args.append(status)
    if q:
        where.append('(UPPER(tracking_code) LIKE ? OR UPPER(COALESCE(carrier_tracking_no, \'\')) LIKE ? OR order_id = ? OR LOWER(receiver_name) LIKE ?)')
        args += [f'%{q.upper()}%', f'%{q.upper()}%', int(q) if q.isdigit() else -1, f'%{q.lower()}%']
    w = ('WHERE ' + ' AND '.join(where)) if where else ''
    c = db()
    total = c.execute(f'SELECT COUNT(*) AS n FROM shipments {w}', args).fetchone()['n']
    rows = c.execute(f'SELECT * FROM shipments {w} ORDER BY last_update_at DESC, shipment_id DESC LIMIT 20 OFFSET ?',
                     args + [(page - 1) * 20]).fetchall()
    return render_template('shipments.html', rows=rows, status=status, q=q, page=page, pages=max(math.ceil(total / 20), 1),
                           statuses=sv.STATUSES)


@bp.route('/staff/orders/<int:oid>/create', methods=['POST'])
@security.login_required('WAREHOUSE')
def create_shipment(oid):
    box = {}

    def action(c):
        box['sid'] = sv.create_shipment(c, g.user, oid, net_from_cod=bool(request.form.get('net_from_cod')))
        return 'Đã tạo vận đơn.'
    r = run(action, url_for('web.staff_dashboard'))
    return redirect(url_for('web.shipment_detail', sid=box['sid'])) if 'sid' in box else r


@bp.route('/staff/shipments/<int:sid>')
@security.login_required('WAREHOUSE', 'ADMIN')
def shipment_detail(sid):
    c = db()
    s = c.execute('SELECT * FROM shipments WHERE shipment_id = ?', (sid,)).fetchone()
    if not s:
        abort(404)
    logs = c.execute('SELECT l.*, u.full_name FROM shipmentlogs l JOIN users u ON u.user_id = l.changed_by WHERE shipment_id = ? '
                     'ORDER BY event_at DESC, log_id DESC', (sid,)).fetchall()
    items = c.execute('SELECT b.title, i.quantity, i.unit_price FROM orderitems i JOIN books b ON b.book_id = i.book_id WHERE i.order_id = ?',
                      (s['order_id'],)).fetchall()
    return render_template('shipment_detail.html', s=s, logs=logs, items=items, max_attempts=sv.MAX_ATTEMPTS)


def _post(sid, fn, ok):
    return run(lambda c: (fn(c), ok)[1], url_for('web.shipment_detail', sid=sid))


@bp.route('/staff/shipments/<int:sid>/handover', methods=['POST'])
@security.login_required('WAREHOUSE')
def handover(sid):
    return _post(sid, lambda c: sv.handover(c, g.user, sid, request.form.get('carrier_tracking_no')), 'Đã bàn giao cho SPX.')


@bp.route('/staff/shipments/<int:sid>/event', methods=['POST'])
@security.login_required('WAREHOUSE')
def event(sid):
    f = request.form
    to = f.get('to') or None
    return _post(sid, lambda c: sv.add_event(c, g.user, sid, f.get('carrier_status'), f.get('location', ''), f.get('note', ''),
                                             f.get('event_at') or None, to, f.get('received_by', '')), 'Đã ghi sự kiện từ SPX.')


@bp.route('/staff/shipments/<int:sid>/cancel', methods=['POST'])
@security.login_required('WAREHOUSE', 'ADMIN')
def cancel(sid):
    return _post(sid, lambda c: sv.cancel_shipment(c, g.user, sid, request.form.get('reason', '')), 'Đã hủy vận đơn.')


@bp.route('/staff/shipments/<int:sid>/address', methods=['POST'])
@security.login_required('WAREHOUSE', 'ADMIN')
def address(sid):
    f = request.form
    return _post(sid, lambda c: sv.change_address(c, g.user, sid, f.get('name'), f.get('phone'), f.get('street'), f.get('ward'),
                                                  f.get('province')), 'Đã đổi thông tin nhận hàng.')


@bp.route('/admin/cod')
@security.login_required('WAREHOUSE', 'ADMIN')
def cod():
    return render_template('cod.html', rows=sv.cod_rows(db()))


@bp.route('/admin/shipments/<int:sid>/remit', methods=['POST'])
@security.login_required('ADMIN')
def remit(sid):
    return run(lambda c: (sv.record_remit(c, g.user, sid, request.form.get('amount', ''), request.form.get('remitted_at', '')),
                          'Đã ghi nhận tiền SPX chuyển.')[1], url_for('web.cod'))


@bp.route('/admin/shipments/<int:sid>/fee', methods=['POST'])
@security.login_required('ADMIN')
def fee(sid):
    return run(lambda c: (sv.set_carrier_fee(c, g.user, sid, request.form.get('fee', '')), 'Đã lưu phí SPX.')[1], url_for('web.cod'))


@bp.route('/admin/shipments/<int:sid>/fee-paid', methods=['POST'])
@security.login_required('ADMIN')
def fee_paid(sid):
    return run(lambda c: (sv.mark_fee_paid(c, g.user, sid), 'Đã đánh dấu đã trả phí SPX.')[1], url_for('web.cod'))


# ------------------------------------------------------------ F03: webhook tu dong tu SPX (ky HMAC-SHA256)
@bp.route('/api/spx/webhook', methods=['POST'])
def spx_webhook():
    raw = request.get_data()
    expect = hmac.new(current_app.config['SPX_WEBHOOK_SECRET'].encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expect, request.headers.get('X-Signature', '')):
        return jsonify(error='Chữ ký không hợp lệ.'), 401
    try:
        d = json.loads(raw)
    except ValueError:
        return jsonify(error='Dữ liệu JSON không hợp lệ.'), 400
    c = db()
    s = c.execute('SELECT * FROM shipments WHERE carrier_tracking_no = ?', (str(d.get('tracking_no', '')).upper(),)).fetchone()
    if not s:
        return jsonify(error='Không tìm thấy vận đơn SPX.'), 404
    system = c.execute("SELECT * FROM users WHERE username = 'spx'").fetchone()
    cs = str(d.get('carrier_status', ''))
    to = d.get('status') if d.get('status') in sv.STATUSES else SPX_MAP.get(cs)
    if cs == 'OUT_FOR_DELIVERY' and s['status'] == 'FAILED':
        to = 'SHIPPING'
    try:
        with tx(c):
            r = sv.add_event(c, system, s['shipment_id'], cs, d.get('location', ''), d.get('note', ''), d.get('event_at'), to,
                             d.get('received_by', ''))
    except sv.RuleError as e:
        return jsonify(error=str(e)), 422
    return jsonify(result=r), 200
