import math

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from . import security, services as sv, spx_client
from .db import tx
from .web_helpers import db, run_tx

bp = Blueprint('warehouse', __name__, url_prefix='/warehouse')



@bp.route('/dashboard')
@security.login_required('WAREHOUSE')
def dashboard():
    c = db()
    return render_template(
        'warehouse/dashboard.html',
        ov=sv.warehouse_overview(c),
        pending=sv.pending_orders(c),
        statuses=sv.STATUSES,
    )


@bp.route('/orders/<int:oid>/create', methods=['POST'])
@security.login_required('WAREHOUSE')
def create_shipment(oid):
    box = {}

    def action(c):
        box['sid'] = sv.create_shipment(c, g.user, oid, net_from_cod=bool(request.form.get('net_from_cod')))
        return 'Đã tạo vận đơn mới.'

    r = run_tx(action, url_for('warehouse.dashboard'))
    return redirect(url_for('warehouse.shipment_detail', sid=box['sid'])) if 'sid' in box else r


@bp.route('/orders/create-batch', methods=['POST'])
@security.login_required('WAREHOUSE')
def create_batch():
    """Tạo vận đơn cho nhiều đơn đã chọn. Mỗi đơn chạy giao dịch riêng: đơn lỗi không làm hỏng các đơn còn lại."""
    ids = [int(x) for x in request.form.getlist('oid') if x.isdigit()]
    if not ids:
        flash('Hãy chọn ít nhất một đơn hàng.', 'error')
        return redirect(url_for('warehouse.dashboard'))
    net = bool(request.form.get('net_from_cod'))
    c, ok, bad = db(), [], []
    for oid in ids[:50]:
        try:
            with tx(c):
                ok.append(sv.create_shipment(c, g.user, oid, net_from_cod=net))
        except sv.RuleError as e:
            bad.append(f'#{oid}: {e}')
    if ok:
        flash(f'Đã tạo {len(ok)} vận đơn.' + (f' Có {len(bad)} đơn không tạo được.' if bad else ''), 'ok')
    for b in bad:
        flash(b, 'error')
    return redirect(url_for('warehouse.dashboard'))


@bp.route('/shipments')
@security.login_required('WAREHOUSE')
def shipments():
    status, q = request.args.get('status', ''), (request.args.get('q') or '').strip()
    page = max(request.args.get('page', 1, type=int), 1)
    where, args = [], []
    if status in sv.STATUSES:
        where.append('status = ?')
        args.append(status)
    if q:
        where.append(
            "(UPPER(tracking_code) LIKE ? OR UPPER(COALESCE(carrier_tracking_no, '')) LIKE ? OR order_id = ? OR LOWER(receiver_name) LIKE ?)"
        )
        args += [f'%{q.upper()}%', f'%{q.upper()}%', int(q) if q.isdigit() else -1, f'%{q.lower()}%']
    w = ('WHERE ' + ' AND '.join(where)) if where else ''
    c = db()
    total = c.execute(f'SELECT COUNT(*) AS n FROM shipments {w}', args).fetchone()['n']
    rows = c.execute(
        f'SELECT * FROM shipments {w} ORDER BY last_update_at DESC, shipment_id DESC LIMIT 20 OFFSET ?',
        args + [(page - 1) * 20],
    ).fetchall()
    return render_template(
        'warehouse/shipments.html',
        rows=rows,
        status=status,
        q=q,
        page=page,
        pages=max(math.ceil(total / 20), 1),
        statuses=sv.STATUSES,
    )


@bp.route('/shipments/<int:sid>')
@security.login_required('WAREHOUSE')
def shipment_detail(sid):
    c = db()
    s = c.execute('SELECT * FROM shipments WHERE shipment_id = ?', (sid,)).fetchone()
    if not s:
        abort(404)
    logs = c.execute(
        'SELECT l.*, u.full_name FROM shipmentlogs l JOIN users u ON u.user_id = l.changed_by WHERE shipment_id = ? '
        'ORDER BY event_at DESC, log_id DESC',
        (sid,),
    ).fetchall()
    items = c.execute(
        'SELECT b.title, i.quantity, i.unit_price FROM orderitems i JOIN books b ON b.book_id = i.book_id WHERE i.order_id = ?',
        (s['order_id'],),
    ).fetchall()
    return render_template('warehouse/shipment_detail.html', s=s, logs=logs, items=items, max_attempts=sv.MAX_ATTEMPTS, suggested_spx=sv.suggest_carrier_no(c),
                           incidents=sv.shipment_incidents(c, sid), kinds=sv.INCIDENT_KINDS, goods_total=c.execute('SELECT grand_total FROM orders WHERE order_id = ?', (s['order_id'],)).fetchone()['grand_total'])


def _post_detail(sid, fn, ok):
    return run_tx(lambda c: (fn(c), ok)[1], url_for('warehouse.shipment_detail', sid=sid))


@bp.route('/shipments/<int:sid>/handover', methods=['POST'])
@security.login_required('WAREHOUSE')
def handover(sid):
    manual = (request.form.get('carrier_tracking_no') or '').strip()

    def act(c):
        no = manual or spx_client.create_order(sv.get_shipment(c, sid))     # khong nhap tay: dang don len SPX, SPX tra ma
        sv.handover(c, g.user, sid, no)
        return f'Đã gửi đơn cho SPX. Mã vận đơn: {no.upper()}.'

    return run_tx(act, url_for('warehouse.shipment_detail', sid=sid))


@bp.route('/shipments/handover-batch', methods=['POST'])
@security.login_required('WAREHOUSE')
def handover_batch():
    """Gửi nhiều vận đơn PREPARING sang SPX trong 1 lần bấm. Mỗi kiện chạy transaction riêng."""
    ids = [int(x) for x in request.form.getlist('sid') if x.isdigit()]
    if not ids:
        flash('Hãy chọn ít nhất một vận đơn để gửi cho SPX.', 'error')
        return redirect(url_for('warehouse.dashboard'))
    c, ok, bad = db(), [], []
    for sid in ids[:50]:
        try:
            with tx(c):
                s = sv.get_shipment(c, sid)
                no = spx_client.create_order(s)
                sv.handover(c, g.user, sid, no)
                ok.append(no.upper())
        except sv.RuleError as e:
            bad.append(f'Vận đơn #{sid}: {e}')
    if ok:
        flash(f'Đã gửi {len(ok)} vận đơn cho SPX.' + (f' Có {len(bad)} kiện không gửi được.' if bad else ''), 'ok')
    for b in bad:
        flash(b, 'error')
    return redirect(url_for('warehouse.dashboard'))


def _label_payload(c, s):
    items = c.execute(
        'SELECT b.title, b.weight_g, i.quantity, i.unit_price FROM orderitems i '
        'JOIN books b ON b.book_id = i.book_id WHERE i.order_id = ? ORDER BY i.order_item_id',
        (s['order_id'],),
    ).fetchall()
    weight = sum(int(i['weight_g']) * int(i['quantity']) for i in items)
    return dict(s=s, items=items, weight=weight)


@bp.route('/shipments/<int:sid>/label')
@security.login_required('WAREHOUSE')
def label(sid):
    c = db()
    s = c.execute('SELECT * FROM shipments WHERE shipment_id = ?', (sid,)).fetchone()
    if not s:
        abort(404)
    return render_template(
        'warehouse/label.html',
        labels=[_label_payload(c, s)],
        back=url_for('warehouse.shipment_detail', sid=sid),
    )


@bp.route('/labels')
@security.login_required('WAREHOUSE')
def labels():
    """In hàng loạt phiếu gửi hàng A6 cho các vận đơn được chọn (?ids=1,2,3) hoặc các kiện đang chuẩn bị / vừa gửi SPX."""
    c = db()
    raw_ids = [x.strip() for x in (request.args.get('ids') or '').split(',') if x.strip().isdigit()]
    if raw_ids:
        placeholders = ','.join('?' for _ in raw_ids[:50])
        rows = c.execute(
            f'SELECT * FROM shipments WHERE shipment_id IN ({placeholders}) ORDER BY shipment_id DESC',
            [int(x) for x in raw_ids[:50]],
        ).fetchall()
    else:
        rows = c.execute(
            "SELECT * FROM shipments WHERE status IN ('PREPARING', 'SHIPPING') ORDER BY created_at DESC LIMIT 30"
        ).fetchall()
    return render_template(
        'warehouse/label.html',
        labels=[_label_payload(c, s) for s in rows],
        back=url_for('warehouse.dashboard'),
    )


@bp.route('/manifest')
@security.login_required('WAREHOUSE')
def manifest():
    """Biên bản bàn giao kiện hàng cho bưu tá SPX đến lấy tại kho (thực tế shop nhỏ gom đơn 1 lần/ngày)."""
    c = db()
    scope = request.args.get('scope', 'today')
    if scope == 'all':
        rows = c.execute(
            "SELECT * FROM shipments WHERE carrier_tracking_no IS NOT NULL AND status IN ('SHIPPING', 'FAILED') "
            'ORDER BY handed_over_at DESC LIMIT 100'
        ).fetchall()
    else:
        scope = 'today'
        rows = c.execute(
            "SELECT * FROM shipments WHERE carrier_tracking_no IS NOT NULL AND handed_over_at LIKE ? "
            'ORDER BY handed_over_at DESC',
            (sv.now()[:10] + '%',),
        ).fetchall()
        if not rows:
            rows = c.execute(
                "SELECT * FROM shipments WHERE carrier_tracking_no IS NOT NULL AND status = 'SHIPPING' "
                'ORDER BY handed_over_at DESC LIMIT 30'
            ).fetchall()
    total_cod = sum(int(r['cod_amount'] or 0) for r in rows)
    return render_template(
        'warehouse/manifest.html',
        rows=rows,
        scope=scope,
        total_cod=total_cod,
        today=sv.now()[:10],
    )


@bp.route('/shipments/<int:sid>/event', methods=['POST'])
@security.login_required('WAREHOUSE')
def event(sid):
    f = request.form
    to = f.get('to') or None
    return _post_detail(
        sid,
        lambda c: sv.add_event(
            c,
            g.user,
            sid,
            f.get('carrier_status'),
            f.get('location', ''),
            f.get('note', ''),
            f.get('event_at') or None,
            to,
            f.get('received_by', ''),
        ),
        'Đã ghi nhận sự kiện từ SPX.',
    )


@bp.route('/shipments/<int:sid>/cancel', methods=['POST'])
@security.login_required('WAREHOUSE')
def cancel(sid):
    return _post_detail(
        sid,
        lambda c: sv.cancel_shipment(c, g.user, sid, request.form.get('reason', '')),
        'Đã hủy vận đơn.',
    )


@bp.route('/shipments/<int:sid>/address', methods=['POST'])
@security.login_required('WAREHOUSE')
def address(sid):
    f = request.form
    return _post_detail(
        sid,
        lambda c: sv.change_address(
            c, g.user, sid, f.get('name'), f.get('phone'), f.get('street'), f.get('ward'), f.get('province')
        ),
        'Đã cập nhật thông tin nhận hàng.',
    )
