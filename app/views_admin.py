import csv
import io
import math
from datetime import date

from flask import Blueprint, Response, abort, flash, g, redirect, render_template, request, url_for

from . import security, services as sv
from .db import tx
from .web_helpers import db, run_tx

bp = Blueprint('admin', __name__, url_prefix='/admin')


def _csv_cell(v):
    """Chong chen cong thuc Excel (CSV injection) doi voi cac o van ban."""
    if isinstance(v, str) and v and v[0] in ('=', '+', '-', '@', '\t', '\r'):
        return "'" + v
    return v


def _cod_redirect_url():
    f = (request.form.get('f') or '').strip()
    q = (request.form.get('q') or '').strip()
    params = {}
    if f in sv.COD_MODES and f:
        params['f'] = f
    if q:
        params['q'] = q
    return url_for('admin.cod', **params)


def _load_cod_context(c, mode, q):
    mode = mode if mode in sv.COD_MODES else ''
    all_cod = sv.cod_rows(c)
    all_other = sv.other_fee_rows(c)
    counts = {k: len(sv.cod_filter(all_cod, k, q)) for k in ('', 'pending', 'overdue', 'diff', 'done', 'unpaid_fee')}
    other_rows = sv.search_rows(all_other, q)
    counts['other_fees'] = len(other_rows)
    if mode == 'other_fees':
        rows = []
        total = sv.cod_summary(sv.search_rows(all_cod, q))
        other_total = sv.fee_summary(other_rows)
    else:
        rows = sv.cod_filter(all_cod, mode, q)
        total = sv.cod_summary(rows)
        other_total = sv.fee_summary(other_rows)
    return dict(
        rows=rows,
        other_rows=other_rows,
        mode=mode,
        q=q,
        counts=counts,
        total=total,
        other_total=other_total,
        all_cod_count=len(all_cod),
        FEE_VI=sv.FEE_STATUS_VI,
        SET_VI=sv.SETTLEMENT_VI,
        today=date.today().isoformat(),
        overdue_days=sv.COD_REMIT_DAYS,
    )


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
    rec = sv.cod_for_shipment(c, sid) if (s['payment_method'] == 'COD' and s['status'] == 'DELIVERED') else None
    return render_template('admin/shipment_detail.html', s=s, logs=logs, items=items, max_attempts=sv.MAX_ATTEMPTS,
                           incidents=sv.shipment_incidents(c, sid), rec=rec)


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
    mode = (request.args.get('f') or '').strip()
    q = (request.args.get('q') or '').strip()
    ctx = _load_cod_context(db(), mode, q)
    return render_template('admin/cod.html', **ctx)


@bp.route('/cod/print')
@security.login_required('ADMIN')
def cod_print():
    """Bien ban doi soat COD & phi SPX (de in hoac luu PDF doi chieu sao ke)."""
    mode = (request.args.get('f') or '').strip()
    q = (request.args.get('q') or '').strip()
    ctx = _load_cod_context(db(), mode, q)
    mode_labels = {
        '': 'Tất cả vận đơn COD đã giao',
        'pending': 'Vận đơn COD chờ SPX chuyển tiền',
        'overdue': f'Vận đơn COD quá hạn > {sv.COD_REMIT_DAYS} ngày',
        'diff': 'Vận đơn COD SPX chuyển lệch tiền',
        'done': 'Vận đơn COD đã đối soát khớp',
        'unpaid_fee': 'Vận đơn COD chưa xong phí SPX',
        'other_fees': 'Phí SPX đơn Online & Hoàn trả',
    }
    return render_template('admin/cod_print.html', mode_label=mode_labels.get(ctx['mode'], ''), **ctx)


@bp.route('/cod.csv')
@security.login_required('ADMIN')
def cod_csv():
    """Xuat bang doi soat COD hoac phi don khac ra CSV (mo duoc bang Excel)."""
    mode = (request.args.get('f') or '').strip()
    mode = mode if mode in sv.COD_MODES else ''
    q = (request.args.get('q') or '').strip()
    c = db()
    out = io.StringIO()
    w = csv.writer(out)
    if mode == 'other_fees':
        rows = sv.search_rows(sv.other_fee_rows(c), q)
        w.writerow(['Ma van don', 'Ma SPX', 'Don hang', 'Nguoi nhan', 'Tinh/thanh', 'Thanh toan',
                    'Trang thai', 'Phi thu khach', 'Phi SPX', 'Chenh lech cuoc', 'Cach thanh toan phi', 'Trang thai phi'])
        for r in rows:
            w.writerow([
                _csv_cell(r['tracking_code']),
                _csv_cell(r['carrier_tracking_no'] or ''),
                r['order_id'],
                _csv_cell(r['receiver_name']),
                _csv_cell(r['ship_province']),
                _csv_cell(r['payment_method']),
                _csv_cell(sv.STATUS_VI.get(r['status'], r['status'])),
                r['shipping_fee'],
                r['carrier_fee'] if r['carrier_fee'] is not None else '',
                r['fee_gap'] if r['fee_gap'] is not None else '',
                _csv_cell(sv.SETTLEMENT_VI.get(r['fee_settlement'], '')),
                _csv_cell(sv.FEE_STATUS_VI.get(r['fee_status'], '')),
            ])
        fname = 'phi-spx-don-khac.csv'
    else:
        rows = sv.cod_filter(sv.cod_rows(c), mode, q)
        w.writerow(['Ma van don', 'Ma SPX', 'Don hang', 'Nguoi nhan', 'Tinh/thanh', 'Ngay giao',
                    'Thu ho COD', 'Phi thu khach', 'Phi SPX', 'Chenh lech cuoc', 'SPX phai chuyen',
                    'SPX da chuyen', 'Ngay nhan tien', 'Chenh lech COD', 'Cach thanh toan phi',
                    'Trang thai phi', 'So ngay cho', 'Qua han doi soat'])
        for r in rows:
            w.writerow([
                _csv_cell(r['tracking_code']),
                _csv_cell(r['carrier_tracking_no'] or ''),
                r['order_id'],
                _csv_cell(r['receiver_name']),
                _csv_cell(r['ship_province']),
                str(r['delivered_at'] or '')[:10],
                r['cod_amount'],
                r['shipping_fee'],
                r['carrier_fee'] if r['carrier_fee'] is not None else '',
                r['fee_gap'] if r['fee_gap'] is not None else '',
                r['expected_remit'],
                r['remitted_amount'] if r['cod_remitted'] else '',
                r['remitted_at'] or '',
                r['difference'] if r['difference'] is not None else '',
                _csv_cell(sv.SETTLEMENT_VI.get(r['fee_settlement'], '')),
                _csv_cell(sv.FEE_STATUS_VI.get(r['fee_status'], '')),
                r['days_waiting'],
                'Co' if r.get('is_overdue') else 'Khong',
            ])
        fname = 'doi-soat-cod.csv'
    # BOM de Excel hien dung tieng Viet
    return Response('\ufeff' + out.getvalue(), mimetype='text/csv; charset=utf-8',
                    headers={'Content-Disposition': f'attachment; filename={fname}'})


@bp.route('/cod/remit-batch', methods=['POST'])
@security.login_required('ADMIN')
def remit_batch():
    """Ghi nhan SPX chuyen du (expected_remit) cho nhieu van don COD cung ngay sao ke."""
    ids = [int(x) for x in request.form.getlist('sid') if x.isdigit()]
    remitted_at = (request.form.get('remitted_at') or '').strip()
    back = _cod_redirect_url()
    if not ids:
        flash('Hãy chọn ít nhất một vận đơn COD để ghi nhận chuyển tiền.', 'error')
        return redirect(back)
    c, ok, bad = db(), 0, []
    for sid in ids[:50]:
        rec = sv.cod_for_shipment(c, sid)
        if not rec:
            bad.append(f'Vận đơn #{sid}: không thuộc danh sách đối soát COD đã giao.')
            continue
        try:
            with tx(c):
                sv.record_remit(c, g.user, sid, str(rec['expected_remit']), remitted_at)
            ok += 1
        except sv.RuleError as e:
            bad.append(f"{rec['tracking_code']}: {e}")
    if ok:
        flash(f'Đã ghi nhận SPX chuyển tiền cho {ok} vận đơn (ngày {remitted_at}).' + (f' Có {len(bad)} vận đơn bỏ qua.' if bad else ''), 'ok')
    for msg in bad:
        flash(msg, 'error')
    return redirect(back)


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
