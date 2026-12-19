"""F06 Giam sat van don va tien thu ho COD, cuoc SPX."""
from datetime import datetime, timedelta
from .common import COD_REMIT_DAYS, LATE_DAYS, RuleError, get_shipment, need_role, now


FEE_STATUS_VI = {'UNPAID': 'Chưa thanh toán', 'NETTED': 'Đã trừ vào tiền COD', 'PAID': 'Đã thanh toán'}
SETTLEMENT_VI = {'NET_FROM_COD': 'Trừ vào COD', 'MONTHLY_TRANSFER': 'Chuyển khoản hằng tháng'}
COD_MODES = ('', 'pending', 'overdue', 'diff', 'done', 'unpaid_fee', 'other_fees')


def _days_since(ts):
    if not ts:
        return 0
    try:
        dt = datetime.strptime(str(ts)[:19], '%Y-%m-%d %H:%M:%S')
        return max((datetime.now() - dt).days, 0)
    except ValueError:
        return 0


def _enrich_fee_gap(row):
    """Chenh lech cuoc = Phi thu khach - Phi SPX thuc te (>0: du/lai cuoc, <0: shop bu cuoc)."""
    row['fee_gap'] = (int(row['shipping_fee']) - int(row['carrier_fee'])) if row.get('carrier_fee') is not None else None


# ------------------------------------------------------------------ F06: tien thu ho COD va phi van chuyen
def cod_rows(db):
    rows = db.execute(
        'SELECT v.*, s.delivered_at, s.shipping_fee, s.receiver_name, s.ship_province, s.service '
        'FROM v_cod_reconcile v JOIN shipments s ON s.shipment_id = v.shipment_id '
        'WHERE v.cod_collected = 1 ORDER BY v.cod_remitted, s.delivered_at'
    ).fetchall()
    cod_cut = (datetime.now() - timedelta(days=COD_REMIT_DAYS)).strftime('%Y-%m-%d %H:%M:%S')
    for r in rows:
        waiting = not r['cod_remitted']
        r['is_overdue'] = bool(waiting and r['delivered_at'] and str(r['delivered_at'])[:19] <= cod_cut)
        r['days_waiting'] = _days_since(r['delivered_at']) if waiting else 0
        r['ready_for_remit'] = bool(waiting and (r['fee_settlement'] == 'MONTHLY_TRANSFER' or r['carrier_fee'] is not None))
        r['is_settled'] = bool(r['cod_remitted'] and r['fee_status'] != 'UNPAID')
        _enrich_fee_gap(r)
    return rows


def other_fee_rows(db):
    """Cac van don da ket thuc (ONLINE da giao, hoac don hoan tra) khong thu ho COD nhung van phat sinh phi SPX."""
    rows = db.execute(
        "SELECT shipment_id, order_id, tracking_code, carrier_tracking_no, receiver_name, ship_province, "
        "       payment_method, status, service, shipping_fee, carrier_fee, fee_settlement, fee_status, "
        "       handed_over_at, delivered_at, returned_at, last_update_at "
        "FROM shipments "
        "WHERE status IN ('DELIVERED', 'RETURNED') "
        "  AND NOT (payment_method = 'COD' AND status = 'DELIVERED' AND cod_collected = 1) "
        "ORDER BY (CASE WHEN carrier_fee IS NULL THEN 0 ELSE 1 END), "
        "         (CASE WHEN fee_status = 'UNPAID' THEN 0 ELSE 1 END), "
        "         last_update_at DESC, shipment_id DESC"
    ).fetchall()
    for r in rows:
        _enrich_fee_gap(r)
    return rows


def cod_for_shipment(db, sid):
    """Lay dong doi soat COD (tu v_cod_reconcile) cho 1 van don neu co."""
    r = db.execute(
        'SELECT v.*, s.delivered_at, s.shipping_fee FROM v_cod_reconcile v '
        'JOIN shipments s ON s.shipment_id = v.shipment_id WHERE v.shipment_id = ?',
        (sid,),
    ).fetchone()
    if r:
        cod_cut = (datetime.now() - timedelta(days=COD_REMIT_DAYS)).strftime('%Y-%m-%d %H:%M:%S')
        r['is_overdue'] = bool(not r['cod_remitted'] and r['delivered_at'] and str(r['delivered_at'])[:19] <= cod_cut)
        r['days_waiting'] = _days_since(r['delivered_at']) if not r['cod_remitted'] else 0
        _enrich_fee_gap(r)
    return r


def record_remit(db, user, sid, amount, remitted_at):
    need_role(user, 'ADMIN')
    s = get_shipment(db, sid)
    if s['payment_method'] != 'COD' or s['status'] != 'DELIVERED' or not s['cod_collected']:
        raise RuleError('Chỉ ghi nhận tiền SPX chuyển cho vận đơn COD đã giao và SPX đã thu tiền.')
    if s['cod_remitted']:
        raise RuleError('Vận đơn này đã ghi nhận tiền SPX chuyển.')
    amt = (str(amount) or '').strip()
    if not amt.isdigit():
        raise RuleError('Số tiền phải là số nguyên không âm.')
    amt = int(amt)
    if amt > s['cod_amount']:
        raise RuleError('Số tiền SPX chuyển không được vượt quá tiền thu hộ.')
    d = (remitted_at or '').strip()
    try:
        remit_date = datetime.strptime(d, '%Y-%m-%d').date()
    except ValueError:
        raise RuleError('Ngày nhận tiền không hợp lệ (năm-tháng-ngày).')
    if remit_date > datetime.now().date():
        raise RuleError('Ngày nhận tiền không được ở tương lai.')
    sets, args = ['cod_remitted = 1', 'remitted_amount = ?', 'remitted_at = ?', 'last_update_at = ?'], [amt, d, now()]
    if s['fee_settlement'] == 'NET_FROM_COD':
        if s['carrier_fee'] is None:
            raise RuleError('Vận đơn trừ phí vào tiền thu hộ: hãy nhập phí SPX trước khi ghi nhận tiền chuyển.')
        sets.append("fee_status = 'NETTED'")
    n = db.execute(f"UPDATE shipments SET {', '.join(sets)} WHERE shipment_id = ? AND cod_remitted = 0", args + [sid]).rowcount
    if n != 1:
        raise RuleError('Vận đơn vừa được thay đổi bởi thao tác khác.')


def set_carrier_fee(db, user, sid, fee):
    need_role(user, 'ADMIN')
    s = get_shipment(db, sid)
    f = (str(fee) or '').strip()
    if not f.isdigit():
        raise RuleError('Phí SPX phải là số nguyên không âm.')
    fee_val = int(f)
    if s['fee_status'] != 'UNPAID':
        raise RuleError('Phí SPX đã được thanh toán hoặc trừ vào tiền thu hộ, không sửa nữa.')
    if s['status'] == 'PREPARING':
        raise RuleError('Chưa bàn giao cho SPX nên chưa có phí.')
    if s['fee_settlement'] == 'NET_FROM_COD' and fee_val > s['cod_amount']:
        raise RuleError('Phí SPX không được vượt quá tiền thu hộ khi chọn trừ trực tiếp vào COD.')
    db.execute('UPDATE shipments SET carrier_fee = ?, last_update_at = ? WHERE shipment_id = ?', (fee_val, now(), sid))


def mark_fee_paid(db, user, sid):
    need_role(user, 'ADMIN')
    s = get_shipment(db, sid)
    if s['fee_settlement'] != 'MONTHLY_TRANSFER' or s['carrier_fee'] is None or s['fee_status'] != 'UNPAID':
        raise RuleError('Chỉ đánh dấu đã trả phí cho vận đơn chuyển khoản hằng tháng, đã có phí và chưa trả.')
    db.execute("UPDATE shipments SET fee_status = 'PAID', last_update_at = ? WHERE shipment_id = ?", (now(), sid))


def search_rows(rows, q):
    needle = (q or '').strip().lower()
    if not needle:
        return list(rows)
    out = []
    for r in rows:
        oid_match = needle.lstrip('#') == str(r.get('order_id', ''))
        hay = ' '.join([
            str(r.get('tracking_code') or ''),
            str(r.get('carrier_tracking_no') or ''),
            str(r.get('receiver_name') or ''),
            str(r.get('ship_province') or ''),
        ]).lower()
        if oid_match or needle in hay:
            out.append(r)
    return out


def cod_filter(rows, mode, q=''):
    """Loc danh sach doi soat: pending = chua chuyen, overdue = qua han > 7 ngay, diff = lech tien,
    done = da khop, unpaid_fee = chua nhap/chua tra phi SPX."""
    base = search_rows(rows, q)
    if mode == 'pending':
        return [r for r in base if not r['cod_remitted']]
    if mode == 'overdue':
        return [r for r in base if r.get('is_overdue')]
    if mode == 'diff':
        return [r for r in base if r['cod_remitted'] and r['difference'] != 0]
    if mode == 'done':
        return [r for r in base if r['cod_remitted'] and r['difference'] == 0]
    if mode == 'unpaid_fee':
        return [r for r in base if r['fee_status'] == 'UNPAID' or r['carrier_fee'] is None]
    return base


def cod_summary(rows):
    """Tong hop so lieu doi soat cho cac dong COD dang hien thi."""
    remitted = [r for r in rows if r['cod_remitted']]
    pending = [r for r in rows if not r['cod_remitted']]
    return dict(
        count=len(rows),
        cod=sum(int(r['cod_amount'] or 0) for r in rows),
        expected=sum(int(r['expected_remit'] or 0) for r in rows),
        got=sum(int(r['remitted_amount'] or 0) for r in remitted),
        wait=sum(int(r['expected_remit'] or 0) for r in pending),
        diff=sum(int(r['difference'] or 0) for r in remitted),
        diff_count=sum(1 for r in remitted if r['difference'] != 0),
        overdue_count=sum(1 for r in pending if r.get('is_overdue')),
        ready_count=sum(1 for r in pending if r.get('ready_for_remit')),
        fee_total=sum(int(r['carrier_fee'] or 0) for r in rows if r['carrier_fee'] is not None),
        fee_unpaid=sum(int(r['carrier_fee'] or 0) for r in rows if r['fee_status'] == 'UNPAID' and r['carrier_fee'] is not None),
        fee_missing=sum(1 for r in rows if r['carrier_fee'] is None),
    )


def fee_summary(rows):
    """Tong hop phi SPX cho tab don Online / Hoan tra."""
    return dict(
        count=len(rows),
        fee_total=sum(int(r['carrier_fee'] or 0) for r in rows if r['carrier_fee'] is not None),
        fee_unpaid=sum(int(r['carrier_fee'] or 0) for r in rows if r['fee_status'] == 'UNPAID' and r['carrier_fee'] is not None),
        fee_missing=sum(1 for r in rows if r['carrier_fee'] is None),
        shipping_charged=sum(int(r['shipping_fee'] or 0) for r in rows),
    )


def monitoring(db):
    counts = {r['status']: r['n'] for r in db.execute('SELECT status, COUNT(*) AS n FROM shipments GROUP BY status')}
    late_cut = (datetime.now() - timedelta(days=LATE_DAYS)).strftime('%Y-%m-%d %H:%M:%S')
    cod_cut = (datetime.now() - timedelta(days=COD_REMIT_DAYS)).strftime('%Y-%m-%d %H:%M:%S')
    late = db.execute("SELECT * FROM shipments WHERE status = 'SHIPPING' AND handed_over_at <= ? "
                      "AND NOT EXISTS (SELECT 1 FROM incidents i WHERE i.shipment_id = shipments.shipment_id AND i.kind = 'LOST') ORDER BY handed_over_at", (late_cut,)).fetchall()
    failed = db.execute("SELECT * FROM shipments WHERE status = 'FAILED' ORDER BY last_update_at").fetchall()
    cod_over = db.execute("SELECT * FROM shipments WHERE payment_method = 'COD' AND cod_collected = 1 AND cod_remitted = 0 "
                          "AND delivered_at <= ? ORDER BY delivered_at", (cod_cut,)).fetchall()
    cod_wait = db.execute("SELECT COALESCE(SUM(cod_amount), 0) AS t FROM shipments WHERE payment_method = 'COD' AND cod_collected = 1 "
                          "AND cod_remitted = 0").fetchone()['t']
    fee_unpaid = db.execute("SELECT COALESCE(SUM(carrier_fee), 0) AS t FROM shipments WHERE fee_status = 'UNPAID' AND carrier_fee IS NOT NULL").fetchone()['t']
    fee_missing = db.execute("SELECT COUNT(*) AS n FROM shipments WHERE status IN ('DELIVERED', 'RETURNED') AND carrier_fee IS NULL").fetchone()['n']
    cod_diff = db.execute('SELECT COUNT(*) AS n FROM v_cod_reconcile WHERE cod_remitted = 1 AND difference <> 0').fetchone()['n']
    done, back = counts.get('DELIVERED', 0), counts.get('RETURNED', 0)
    success_rate = round(done * 100 / (done + back)) if (done + back) else None   # ty le giao thanh cong tren cac don da ket thuc
    inc_open = db.execute("SELECT COUNT(*) AS n FROM incidents WHERE status IN ('OPEN', 'CLAIMED')").fetchone()['n']
    claim_wait = db.execute("SELECT COALESCE(SUM(claim_amount), 0) AS t FROM incidents WHERE status = 'CLAIMED'").fetchone()['t']
    return dict(counts=counts, late=late, failed=failed, cod_over=cod_over, cod_wait=cod_wait, inc_open=inc_open, claim_wait=claim_wait,
                fee_unpaid=fee_unpaid, fee_missing=fee_missing, cod_diff=cod_diff, success_rate=success_rate)
