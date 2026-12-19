import csv
import io
import math
from datetime import date

from flask import Blueprint, Response, abort, g, render_template, request, url_for

from . import security, services as sv
from .web_helpers import db, run_tx

bp = Blueprint('admin', __name__, url_prefix='/admin')


def _csv_cell(v):
    """Chong chen cong thuc Excel (CSV injection) doi voi cac o van ban."""
    if isinstance(v, str) and v and v[0] in ('=', '+', '-', '@', '\t', '\r'):
        return "'" + v
    return v


def _cod_redirect_url():
    f = (request.form.get('f') or '').strip()
    return url_for('admin.cod', f=f) if f in ('pending', 'diff', 'done') else url_for('admin.cod')


@bp.route('/dashboard')
@security.login_required('ADMIN')
def dashboard():
    c = db()
    return render_template(
        'admin/dashboard.html',
        m=sv.monitoring(c),
        pending=sv.pending_orders(c),
        statuses=sv.STATUSES,
    )


@bp.route('/shipments')
@security.login_required('ADMIN')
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
        'admin/shipments.html',
        rows=rows,
        status=status,
        q=q,
        page=page,
        pages=max(math.ceil(total / 20), 1),
        statuses=sv.STATUSES,
    )


@bp.route('/shipments/<int:sid>')
@security.login_required('ADMIN')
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
    return render_template('admin/shipment_detail.html', s=s, logs=logs, items=items, max_attempts=sv.MAX_ATTEMPTS,
                           incidents=sv.shipment_incidents(c, sid))


@bp.route('/shipments/<int:sid>/cancel', methods=['POST'])
@security.login_required('ADMIN')
def cancel(sid):
    return run_tx(
        lambda c: (sv.cancel_shipment(c, g.user, sid, request.form.get('reason', '')), 'Đã hủy vận đơn.')[1],
        url_for('admin.shipment_detail', sid=sid),
    )


@bp.route('/shipments/<int:sid>/address', methods=['POST'])
@security.login_required('ADMIN')
def address(sid):
    f = request.form
    return run_tx(
        lambda c: (
            sv.change_address(
                c, g.user, sid, f.get('name'), f.get('phone'), f.get('street'), f.get('ward'), f.get('province')
            ),
            'Đã cập nhật thông tin nhận hàng.',
        )[1],
        url_for('admin.shipment_detail', sid=sid),
    )


@bp.route('/cod')
@security.login_required('ADMIN')
def cod():
    allrows = sv.cod_rows(db())
    mode = request.args.get('f', '')
    mode = mode if mode in ('pending', 'diff', 'done') else ''
    counts = {k: len(sv.cod_filter(allrows, k)) for k in ('', 'pending', 'diff', 'done')}
    rows = sv.cod_filter(allrows, mode)
    total = dict(cod=sum(r['cod_amount'] for r in rows), expected=sum(r['expected_remit'] for r in rows),
                 got=sum(r['remitted_amount'] or 0 for r in rows if r['cod_remitted']))
    return render_template('admin/cod.html', rows=rows, mode=mode, counts=counts, total=total,
                           FEE_VI=sv.FEE_STATUS_VI, SET_VI=sv.SETTLEMENT_VI, today=date.today().isoformat(),
                           overdue_days=sv.COD_REMIT_DAYS)


@bp.route('/cod.csv')
@security.login_required('ADMIN')
def cod_csv():
    """Xuat bang doi soat COD ra CSV (mo duoc bang Excel) de gui ke toan hoac doi chieu voi sao ke SPX."""
    mode = request.args.get('f', '')
    rows = sv.cod_filter(sv.cod_rows(db()), mode if mode in ('pending', 'diff', 'done') else '')
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(['Ma van don', 'Ma SPX', 'Ngay giao', 'Thu ho COD', 'SPX phai chuyen', 'SPX da chuyen', 'Ngay nhan tien',
                'Chenh lech', 'Phi SPX', 'Cach thanh toan phi', 'Trang thai phi', 'Qua han doi soat'])
    for r in rows:
        w.writerow([
            _csv_cell(r['tracking_code']),
            _csv_cell(r['carrier_tracking_no']),
            str(r['delivered_at'] or '')[:10],
            r['cod_amount'],
            r['expected_remit'],
            r['remitted_amount'] if r['cod_remitted'] else '',
            r['remitted_at'] or '',
            r['difference'] if r['difference'] is not None else '',
            r['carrier_fee'] if r['carrier_fee'] is not None else '',
            _csv_cell(sv.SETTLEMENT_VI.get(r['fee_settlement'], '')),
            _csv_cell(sv.FEE_STATUS_VI.get(r['fee_status'], '')),
            'Co' if r.get('is_overdue') else 'Khong',
        ])
    # BOM de Excel hien dung tieng Viet
    return Response('\ufeff' + out.getvalue(), mimetype='text/csv; charset=utf-8',
                    headers={'Content-Disposition': 'attachment; filename=doi-soat-cod.csv'})


@bp.route('/shipments/<int:sid>/remit', methods=['POST'])
@security.login_required('ADMIN')
def remit(sid):
    return run_tx(
        lambda c: (
            sv.record_remit(c, g.user, sid, request.form.get('amount', ''), request.form.get('remitted_at', '')),
            'Đã ghi nhận tiền SPX chuyển.',
        )[1],
        _cod_redirect_url(),
    )


@bp.route('/shipments/<int:sid>/fee', methods=['POST'])
@security.login_required('ADMIN')
def fee(sid):
    return run_tx(
        lambda c: (sv.set_carrier_fee(c, g.user, sid, request.form.get('fee', '')), 'Đã lưu phí SPX.')[1],
        _cod_redirect_url(),
    )


@bp.route('/shipments/<int:sid>/fee-paid', methods=['POST'])
@security.login_required('ADMIN')
def fee_paid(sid):
    return run_tx(
        lambda c: (sv.mark_fee_paid(c, g.user, sid), 'Đã đánh dấu đã trả phí SPX.')[1],
        _cod_redirect_url(),
    )
