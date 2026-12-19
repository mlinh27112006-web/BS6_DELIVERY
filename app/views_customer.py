import math

from flask import Blueprint, current_app, abort, flash, g, redirect, render_template, request, url_for

from . import security, services as sv
from .web_helpers import db, run_tx

bp = Blueprint('customer', __name__, url_prefix='/customer')


@bp.route('/orders')
@security.login_required('CUSTOMER')
def orders():
    rows = db().execute(
        'SELECT o.*, s.shipment_id, s.tracking_code, s.carrier_tracking_no, s.status AS ship_status FROM orders o '
        'JOIN customers c ON c.customer_id = o.customer_id LEFT JOIN shipments s ON s.order_id = o.order_id '
        'WHERE c.user_id = ? ORDER BY o.order_id DESC',
        (g.user['user_id'],),
    ).fetchall()
    return render_template('customer/orders.html', rows=rows, cancel_reasons=CANCEL_REASONS)


CANCEL_REASONS = [
    'Đổi ý, không muốn mua nữa',
    'Muốn thay đổi địa chỉ / số điện thoại nhận hàng',
    'Muốn thay đổi sản phẩm / số lượng sách',
    'Đặt trùng đơn hàng',
    'Thời gian giao hàng dự kiến quá lâu',
]


@bp.route('/orders/<int:oid>/cancel', methods=['POST'])
@security.login_required('CUSTOMER')
def cancel_order(oid):
    def action(c):
        s = c.execute('SELECT shipment_id FROM shipments WHERE order_id = ?', (oid,)).fetchone()
        choice = (request.form.get('reason_choice') or '').strip()
        custom = (request.form.get('reason') or '').strip()
        reason = choice if (choice and choice != 'OTHER') else custom
        if s:
            sv.cancel_shipment(c, g.user, s['shipment_id'], reason)
        else:
            sv.cancel_order_without_shipment(c, g.user, oid, reason)
        return 'Đã hủy đơn hàng.'
    return run_tx(action, url_for('customer.orders'))


@bp.route('/shipments/<int:sid>/address', methods=['POST'])
@security.login_required('CUSTOMER')
def change_address(sid):
    f = request.form
    return run_tx(
        lambda c: (
            sv.change_address(
                c, g.user, sid, f.get('name'), f.get('phone'), f.get('street'), f.get('ward'), f.get('province')
            ),
            'Đã đổi thông tin nhận hàng.',
        )[1],
        url_for('customer.orders'),
    )


@bp.route('/checkout', methods=['GET', 'POST'])
@security.login_required('CUSTOMER')
def checkout():
    c = db()
    books = c.execute('SELECT * FROM books ORDER BY book_id').fetchall()
    if request.method == 'POST':
        f = request.form

        def action(cn):
            items = [
                (int(k[4:]), int(v))
                for k, v in f.items()
                if k.startswith('qty_') and v.strip().isdigit() and int(v) > 0
            ]
            if not items:
                raise sv.RuleError('Giỏ hàng trống.')
            name = sv.clean(f.get('name'), 100, 'Tên người nhận')
            phone = (f.get('phone') or '').strip()
            if not sv.PHONE_RE.match(phone):
                raise sv.RuleError('Số điện thoại phải gồm đúng 10 chữ số và bắt đầu bằng 0.')
            st = sv.clean(f.get('street'), 200, 'Số nhà và đường')
            wd = sv.clean(f.get('ward'), 100, 'Xã/phường')
            pv = sv.clean(f.get('province'), 100, 'Tỉnh/thành phố')
            service, pay = f.get('service'), f.get('payment_method')
            if service not in sv.SERVICES or pay not in ('COD', 'ONLINE'):
                raise sv.RuleError('Hãy chọn gói giao hàng và hình thức thanh toán.')
            cust = cn.execute('SELECT customer_id FROM customers WHERE user_id = ?', (g.user['user_id'],)).fetchone()
            total, lines, weight = 0, [], 0
            for bid, q in items:
                b = cn.execute('SELECT * FROM books WHERE book_id = ?', (bid,)).fetchone()
                if not b:
                    raise sv.RuleError('Có sách không tồn tại.')
                total += b['price'] * q
                weight += b['weight_g'] * q
                lines.append((bid, q, b['price']))
            fee = sv.quote_fee(service, pv, weight, current_app.config['SHOP_PROVINCE'])
            oid = cn.insert(
                'INSERT INTO orders(customer_id, order_status, receiver_name, receiver_phone, ship_street, ship_ward, ship_province, '
                'service, payment_method, shipping_fee, total_amount, grand_total) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                (cust['customer_id'], 'CONFIRMED', name, phone, st, wd, pv, service, pay, fee, total, total + fee),
                'order_id',
            )
            for bid, q, price in lines:
                cn.execute(
                    'INSERT INTO orderitems(order_id, book_id, quantity, unit_price) VALUES (?,?,?,?)',
                    (oid, bid, q, price),
                )
            return f'Đã đặt đơn #{oid}. Tổng thanh toán {sv.money(total + fee)}.'

        return run_tx(action, url_for('customer.orders'))
    return render_template('customer/checkout.html', books=books, services=sv.SERVICES)


@bp.route('/track')
@security.login_required('CUSTOMER')
def track():
    code = (request.args.get('code') or '').strip().upper()
    ctx = dict(code=code, v=None, blocked=False)
    if code:
        ip = request.remote_addr or '?'
        if security.lookup_blocked(ip):
            ctx['blocked'] = True
        else:
            v = sv.tracking_view(db(), code, g.user, current_app.config['SHOP_PROVINCE'])
            if v is None:
                security.record_failed_lookup(ip)
                flash('Không tìm thấy vận đơn với mã đã nhập.', 'error')
            ctx['v'] = v
    return render_template('customer/track.html', **ctx)


@bp.route('/notifications')
@security.login_required('CUSTOMER')
def notifications():
    page = max(request.args.get('page', 1, type=int), 1)
    c = db()
    total = c.execute('SELECT COUNT(*) AS n FROM notifications WHERE user_id = ?', (g.user['user_id'],)).fetchone()['n']
    rows = c.execute(
        'SELECT n.*, s.tracking_code, s.carrier_tracking_no FROM notifications n JOIN shipments s ON s.shipment_id = n.shipment_id '
        'WHERE n.user_id = ? ORDER BY n.created_at DESC, n.notification_id DESC LIMIT 10 OFFSET ?',
        (g.user['user_id'], (page - 1) * 10),
    ).fetchall()
    return render_template('customer/notifications.html', rows=rows, page=page, pages=max(math.ceil(total / 10), 1))


@bp.route('/notifications/<int:nid>/open', methods=['POST'])
@security.login_required('CUSTOMER')
def notification_open(nid):
    c = db()
    n = c.execute(
        'SELECT n.*, s.tracking_code FROM notifications n JOIN shipments s ON s.shipment_id = n.shipment_id '
        'WHERE n.notification_id = ? AND n.user_id = ?',
        (nid, g.user['user_id']),
    ).fetchone()
    if not n:
        abort(404)
    c.execute('UPDATE notifications SET is_read = 1 WHERE notification_id = ?', (nid,))
    return redirect(url_for('customer.track', code=n['tracking_code']))
