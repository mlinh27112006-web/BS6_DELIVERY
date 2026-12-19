"""F06 Giam sat van don va tien thu ho COD, cuoc SPX."""
from datetime import datetime, timedelta
from .common import COD_REMIT_DAYS, LATE_DAYS, RuleError, get_shipment, need_role, now


# ------------------------------------------------------------------ F06: tien thu ho COD va phi van chuyen
def cod_rows(db):
    rows = db.execute('SELECT v.*, s.delivered_at FROM v_cod_reconcile v JOIN shipments s ON s.shipment_id = v.shipment_id '
                      'WHERE v.cod_collected = 1 ORDER BY v.cod_remitted, s.delivered_at').fetchall()
    cod_cut = (datetime.now() - timedelta(days=COD_REMIT_DAYS)).strftime('%Y-%m-%d %H:%M:%S')
    for r in rows:
        r['is_overdue'] = bool(not r['cod_remitted'] and r['delivered_at'] and str(r['delivered_at'])[:19] <= cod_cut)
    return rows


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
    if s['fee_status'] != 'UNPAID':
        raise RuleError('Phí SPX đã được thanh toán hoặc trừ vào tiền thu hộ, không sửa nữa.')
    if s['status'] == 'PREPARING':
        raise RuleError('Chưa bàn giao cho SPX nên chưa có phí.')
    db.execute('UPDATE shipments SET carrier_fee = ?, last_update_at = ? WHERE shipment_id = ?', (int(f), now(), sid))


def mark_fee_paid(db, user, sid):
    need_role(user, 'ADMIN')
    s = get_shipment(db, sid)
    if s['fee_settlement'] != 'MONTHLY_TRANSFER' or s['carrier_fee'] is None or s['fee_status'] != 'UNPAID':
        raise RuleError('Chỉ đánh dấu đã trả phí cho vận đơn chuyển khoản hằng tháng, đã có phí và chưa trả.')
    db.execute("UPDATE shipments SET fee_status = 'PAID', last_update_at = ? WHERE shipment_id = ?", (now(), sid))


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


FEE_STATUS_VI = {'UNPAID': 'Chưa thanh toán', 'NETTED': 'Đã trừ vào tiền COD', 'PAID': 'Đã thanh toán'}
SETTLEMENT_VI = {'NET_FROM_COD': 'Trừ vào COD', 'MONTHLY_TRANSFER': 'Chuyển khoản hằng tháng'}


def cod_filter(rows, mode):
    """Loc danh sach doi soat: pending = SPX chua chuyen tien, diff = da chuyen nhung lech, done = da khop."""
    if mode == 'pending':
        return [r for r in rows if not r['cod_remitted']]
    if mode == 'diff':
        return [r for r in rows if r['cod_remitted'] and r['difference'] != 0]
    if mode == 'done':
        return [r for r in rows if r['cod_remitted'] and r['difference'] == 0]
    return list(rows)
