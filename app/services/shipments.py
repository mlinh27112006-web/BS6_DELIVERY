"""F01 tao van don, F02 ban giao cho SPX, F03 cap nhat trang thai va hanh trinh."""
import secrets
from datetime import datetime, timedelta
from .common import CARRIER_NO_RE, CODE_ALPHABET, MAX_ATTEMPTS, RuleError, SHIP_TO_ORDER, STATUS_VI, TERMINAL, TRANSITIONS, bs3_set_order_status, clean, get_shipment, need_role, notify, now, write_log


# ------------------------------------------------------------------ F01: tao van don
def pending_orders(db):
    return db.execute("SELECT o.*, c.full_name AS customer FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
                      "WHERE o.order_status = 'CONFIRMED' AND NOT EXISTS (SELECT 1 FROM shipments s WHERE s.order_id = o.order_id) "
                      "ORDER BY o.order_id").fetchall()


def new_tracking_code(db):
    for _ in range(20):
        code = 'BS6-' + ''.join(secrets.choice(CODE_ALPHABET) for _ in range(10))
        if not db.execute('SELECT 1 FROM shipments WHERE tracking_code = ?', (code,)).fetchone():
            return code
    raise RuleError('Không sinh được mã tra cứu, vui lòng thử lại.')


def create_shipment(db, user, order_id, net_from_cod=False):
    need_role(user, 'WAREHOUSE')
    order = db.execute('SELECT * FROM orders WHERE order_id = ?', (order_id,)).fetchone()
    if not order:
        raise RuleError('Không tìm thấy đơn hàng.')
    if db.execute('SELECT 1 FROM shipments WHERE order_id = ?', (order_id,)).fetchone():
        raise RuleError('Đơn hàng này đã có vận đơn.')
    if order['order_status'] != 'CONFIRMED':
        raise RuleError('Chỉ tạo vận đơn cho đơn đã xác nhận.')
    cod = order['grand_total'] if order['payment_method'] == 'COD' else 0
    settlement = 'NET_FROM_COD' if (net_from_cod and order['payment_method'] == 'COD') else 'MONTHLY_TRANSFER'
    sid = db.insert(
        'INSERT INTO shipments(order_id, tracking_code, service, receiver_name, receiver_phone, ship_street, ship_ward, ship_province, '
        'payment_method, shipping_fee, cod_amount, fee_settlement, created_by, created_at, last_update_at) '
        'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
        (order_id, new_tracking_code(db), order['service'], order['receiver_name'], order['receiver_phone'], order['ship_street'],
         order['ship_ward'], order['ship_province'], order['payment_method'], order['shipping_fee'], cod, settlement,
         user['user_id'], now(), now()), 'shipment_id')
    write_log(db, sid, 'PREPARING', user['user_id'], 'Đã tạo vận đơn')
    return sid


# ------------------------------------------------------------------ F02: ban giao cho SPX
def handover(db, user, sid, carrier_tracking_no):
    need_role(user, 'WAREHOUSE')
    s = get_shipment(db, sid)
    no = (carrier_tracking_no or '').strip().upper()
    if not CARRIER_NO_RE.match(no):
        raise RuleError('Mã vận đơn SPX gồm 8 đến 30 chữ hoặc số, không dấu cách.')
    if s['status'] != 'PREPARING':
        raise RuleError('Chỉ bàn giao khi vận đơn đang chuẩn bị.')
    if db.execute('SELECT 1 FROM shipments WHERE carrier_tracking_no = ?', (no,)).fetchone():
        raise RuleError('Mã vận đơn SPX này đã được dùng cho vận đơn khác.')
    t = now()
    n = db.execute("UPDATE shipments SET status = 'SHIPPING', carrier_tracking_no = ?, handed_over_at = ?, last_update_at = ? "
                   "WHERE shipment_id = ? AND status = 'PREPARING'", (no, t, t, sid)).rowcount
    if n != 1:
        raise RuleError('Vận đơn vừa được thay đổi bởi thao tác khác, vui lòng tải lại.')
    write_log(db, sid, 'SHIPPING', user['user_id'], 'Đã bàn giao cho SPX', 'Kho', 'HANDOVER', event_at=t)
    bs3_set_order_status(db, s['order_id'], 'SHIPPING')
    notify(db, s, 'SHIPPING', f"Đơn #{s['order_id']} đã bàn giao cho SPX. Mã vận đơn SPX: {no}.")


# ------------------------------------------------------------------ F03: cap nhat trang thai va hanh trinh
def add_event(db, user, sid, carrier_status, location='', note='', event_at=None, to=None, received_by=''):
    """Ghi mot su kien SPX. to=None: chi them moc hanh trinh (trang thai khong doi);
    to=<trang thai>: doi trang thai theo bang chuyen hop le. Gui lap cung su kien thi bo qua (idempotent)."""
    need_role(user, 'WAREHOUSE')
    s = get_shipment(db, sid)
    cs = clean(carrier_status, 100, 'Mã trạng thái SPX')
    ev = (event_at or now()).strip().replace('T', ' ')
    if len(ev) == 16:
        ev += ':00'
    try:
        evd = datetime.strptime(ev, '%Y-%m-%d %H:%M:%S')
    except ValueError:
        raise RuleError('Thời điểm sự kiện không hợp lệ (định dạng năm-tháng-ngày giờ:phút).')
    if evd > datetime.now() + timedelta(minutes=5):
        raise RuleError('Thời điểm sự kiện không được ở tương lai.')
    if db.execute('SELECT 1 FROM shipmentlogs WHERE shipment_id = ? AND event_at = ? AND carrier_status = ?', (sid, ev, cs)).fetchone():
        return 'duplicate'
    if s['status'] in TERMINAL:
        raise RuleError('Vận đơn đã kết thúc, không nhận thêm sự kiện.')
    if s['status'] == 'PREPARING':
        raise RuleError('Vận đơn chưa bàn giao cho SPX, chưa nhận được sự kiện từ SPX.')
    loc = clean(location, 100, 'Địa điểm', required=False) or 'SPX'
    nt = clean(note, 255, 'Ghi chú', required=False)
    if to is None or to == s['status']:
        write_log(db, sid, s['status'], user['user_id'], nt, loc, cs, event_at=ev)
        return 'logged'
    if to not in TRANSITIONS.get(s['status'], set()):
        raise RuleError(f"Không thể chuyển từ {STATUS_VI[s['status']]} sang {STATUS_VI.get(to, to)}.")
    sets, args = ['status = ?', 'last_update_at = ?'], [to, now()]
    text = None
    if to == 'DELIVERED':
        rb = clean(received_by, 100, 'Người nhận')
        sets += ['delivered_at = ?', 'received_by = ?']
        args += [ev, rb]
        if s['payment_method'] == 'COD':
            sets.append('cod_collected = 1')
        text = f"Đơn #{s['order_id']} đã giao thành công."
    elif to == 'FAILED':
        if not nt:
            raise RuleError('Giao thất bại phải ghi lý do.')
        if s['attempt_count'] >= MAX_ATTEMPTS:
            raise RuleError('Đã thất bại đủ số lần cho phép.')
        sets.append('attempt_count = attempt_count + 1')
        text = f"Đơn #{s['order_id']} giao chưa thành công: {nt}."
    elif to == 'RETURNED':
        sets += ['returned_at = ?', "fee_settlement = 'MONTHLY_TRANSFER'"]
        args.append(ev)
        text = f"Đơn #{s['order_id']} đã được SPX hoàn trả về kho."
    elif to == 'SHIPPING':        # giao lai sau khi that bai
        if s['attempt_count'] >= MAX_ATTEMPTS:
            raise RuleError(f'Đã giao thất bại {MAX_ATTEMPTS} lần, chỉ được hoàn hàng.')
        text = f"Đơn #{s['order_id']} đang được giao lại."
    n = db.execute(f"UPDATE shipments SET {', '.join(sets)} WHERE shipment_id = ? AND status = ?", args + [sid, s['status']]).rowcount
    if n != 1:
        raise RuleError('Vận đơn vừa được thay đổi bởi thao tác khác, vui lòng tải lại.')
    write_log(db, sid, to, user['user_id'], nt, loc, cs, event_at=ev)
    if to in SHIP_TO_ORDER and to != 'SHIPPING':
        bs3_set_order_status(db, s['order_id'], SHIP_TO_ORDER[to])
    notify(db, s, to, text)
    return 'changed'




def suggest_carrier_no(db):
    """Sinh ma van don SPX hop le (SPXVN + 8 ky tu chu/so in hoa, khong trung)."""
    for _ in range(20):
        no = 'SPXVN' + ''.join(secrets.choice('0123456789ABCDEFGHJKLMNPQRSTUVWXYZ') for _ in range(8))
        if not db.execute('SELECT 1 FROM shipments WHERE carrier_tracking_no = ?', (no,)).fetchone():
            return no
    return 'SPXVN' + datetime.now().strftime('%H%M%S%f')[:8]
