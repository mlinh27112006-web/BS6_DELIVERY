"""Nghiep vu giao hang BS6 theo bao cao: F01 tao van don, F02 ban giao cho SPX,
F03 cap nhat trang thai va hanh trinh, F04 tra cuu va thong bao, F05 huy don va doi dia chi,
F06 giam sat van don va tien thu ho COD.
Moi ham ghi chay trong mot giao dich do noi goi (views) mo bang db.tx; loi nghiep vu nem RuleError."""
import re
import secrets
from datetime import datetime, timedelta

PHONE_RE = re.compile(r'^0[0-9]{9}$')
CARRIER_NO_RE = re.compile(r'^[A-Z0-9]{8,30}$')
CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'      # bo ky tu de nham I, O, 0, 1
STATUSES = ['PREPARING', 'SHIPPING', 'DELIVERED', 'FAILED', 'RETURNED', 'CANCELLED']
STATUS_VI = {'PREPARING': 'Đang chuẩn bị', 'SHIPPING': 'Đang giao', 'DELIVERED': 'Đã giao',
             'FAILED': 'Giao thất bại', 'RETURNED': 'Đã hoàn trả', 'CANCELLED': 'Đã hủy'}
TRANSITIONS = {'PREPARING': {'SHIPPING', 'CANCELLED'},
               'SHIPPING': {'DELIVERED', 'FAILED', 'RETURNED'},
               'FAILED': {'SHIPPING', 'RETURNED'}}
TERMINAL = {'DELIVERED', 'RETURNED', 'CANCELLED'}
MAX_ATTEMPTS = 3
LATE_DAYS = 5          # dang giao qua 5 ngay: canh bao tre
COD_REMIT_DAYS = 7     # da giao qua 7 ngay ma SPX chua chuyen tien thu ho: canh bao
ORDER_NEXT = {('CONFIRMED', 'SHIPPING'), ('CONFIRMED', 'CANCELLED'), ('SHIPPING', 'COMPLETED'), ('SHIPPING', 'RETURNED')}
SHIP_TO_ORDER = {'SHIPPING': 'SHIPPING', 'DELIVERED': 'COMPLETED', 'RETURNED': 'RETURNED', 'CANCELLED': 'CANCELLED'}


class RuleError(Exception):
    """Vi pham quy tac nghiep vu: hien thong bao cho nguoi dung, giao dich bi hoan tac."""


def now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def money(v):
    return '{:,}'.format(int(v or 0)).replace(',', '.') + ' đ'


def clean(text, maxlen, label, required=True):
    text = re.sub(r'[\x00-\x1f\x7f<>"\']', '', (text or '')).strip()
    if required and not text:
        raise RuleError(f'{label} không được để trống.')
    if len(text) > maxlen:
        raise RuleError(f'{label} tối đa {maxlen} ký tự.')
    return text


def need_role(user, *roles):
    if not user or user['role'] not in roles:
        raise RuleError('Vai trò của bạn không được thực hiện thao tác này.')


# ------------------------------------------------------------------ BS3 gia lap (chu so huu trang thai don)
def bs3_set_order_status(db, order_id, new):
    cur = db.execute('SELECT order_status FROM orders WHERE order_id = ?', (order_id,)).fetchone()
    if not cur or (cur['order_status'], new) not in ORDER_NEXT:
        raise RuleError(f'BS3 không chấp nhận chuyển đơn sang {new}.')
    n = db.execute('UPDATE orders SET order_status = ? WHERE order_id = ? AND order_status = ?',
                   (new, order_id, cur['order_status'])).rowcount
    if n != 1:
        raise RuleError('Đơn hàng vừa được thay đổi bởi thao tác khác, vui lòng tải lại.')


def get_shipment(db, sid):
    s = db.execute('SELECT * FROM shipments WHERE shipment_id = ?', (sid,)).fetchone()
    if not s:
        raise RuleError('Không tìm thấy vận đơn.')
    return s


def write_log(db, sid, status, user_id, note='', location='Kho', carrier_status='', visibility='PUBLIC', event_at=None):
    db.execute('INSERT INTO shipmentlogs(shipment_id, status, visibility, location, note, carrier_status, event_at, changed_by, created_at) '
               'VALUES (?,?,?,?,?,?,?,?,?)',
               (sid, status, visibility, location, note or None, carrier_status, event_at or now(), user_id, now()))


def notify(db, s, status, text):
    row = db.execute('SELECT c.user_id FROM orders o JOIN customers c ON c.customer_id = o.customer_id WHERE o.order_id = ?',
                     (s['order_id'],)).fetchone()
    if row:
        db.execute('INSERT INTO notifications(user_id, shipment_id, status, message, channel, is_read, created_at) '
                   'VALUES (?,?,?,?,?,?,?)', (row['user_id'], s['shipment_id'], status, text, 'WEB', 0, now()))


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


# ------------------------------------------------------------------ F05: huy don, doi dia chi (chi khi chua ban giao)
def cancel_shipment(db, user, sid, reason):
    s = get_shipment(db, sid)
    owner = db.execute('SELECT c.user_id FROM orders o JOIN customers c ON c.customer_id = o.customer_id WHERE o.order_id = ?',
                       (s['order_id'],)).fetchone()
    if user['role'] == 'CUSTOMER':
        if not owner or owner['user_id'] != user['user_id']:
            raise RuleError('Đơn hàng này không thuộc về bạn.')
    elif user['role'] not in ('WAREHOUSE', 'ADMIN'):
        raise RuleError('Vai trò của bạn không được thực hiện thao tác này.')
    rs = clean(reason, 255, 'Lý do hủy')
    if s['status'] != 'PREPARING':
        raise RuleError('Chỉ hủy được khi vận đơn đang chuẩn bị (chưa bàn giao cho SPX).')
    t = now()
    n = db.execute("UPDATE shipments SET status = 'CANCELLED', last_update_at = ? WHERE shipment_id = ? AND status = 'PREPARING'",
                   (t, sid)).rowcount
    if n != 1:
        raise RuleError('Vận đơn vừa được thay đổi bởi thao tác khác, vui lòng tải lại.')
    write_log(db, sid, 'CANCELLED', user['user_id'], rs, 'Kho', 'CANCELLED', event_at=t)
    bs3_set_order_status(db, s['order_id'], 'CANCELLED')
    notify(db, s, 'CANCELLED', f"Đơn #{s['order_id']} đã bị hủy.")


def cancel_order_without_shipment(db, user, order_id, reason):
    need_role(user, 'CUSTOMER')
    o = db.execute('SELECT o.*, c.user_id FROM orders o JOIN customers c ON c.customer_id = o.customer_id WHERE o.order_id = ?',
                   (order_id,)).fetchone()
    if not o or o['user_id'] != user['user_id']:
        raise RuleError('Đơn hàng này không thuộc về bạn.')
    clean(reason, 255, 'Lý do hủy')
    if db.execute('SELECT 1 FROM shipments WHERE order_id = ?', (order_id,)).fetchone():
        raise RuleError('Đơn đã có vận đơn.')
    bs3_set_order_status(db, order_id, 'CANCELLED')


def change_address(db, user, sid, name, phone, street, ward, province):
    s = get_shipment(db, sid)
    owner = db.execute('SELECT c.user_id FROM orders o JOIN customers c ON c.customer_id = o.customer_id WHERE o.order_id = ?',
                       (s['order_id'],)).fetchone()
    if user['role'] == 'CUSTOMER':
        if not owner or owner['user_id'] != user['user_id']:
            raise RuleError('Đơn hàng này không thuộc về bạn.')
    elif user['role'] not in ('WAREHOUSE', 'ADMIN'):
        raise RuleError('Vai trò của bạn không được thực hiện thao tác này.')
    nm = clean(name, 100, 'Tên người nhận')
    ph = (phone or '').strip()
    if not PHONE_RE.match(ph):
        raise RuleError('Số điện thoại phải gồm đúng 10 chữ số và bắt đầu bằng 0.')
    st, wd, pv = clean(street, 200, 'Số nhà và đường'), clean(ward, 100, 'Xã/phường'), clean(province, 100, 'Tỉnh/thành phố')
    if s['status'] != 'PREPARING':
        raise RuleError('Chỉ đổi được địa chỉ khi vận đơn đang chuẩn bị (chưa bàn giao cho SPX).')
    if pv.lower() != s['ship_province'].lower():
        raise RuleError('Không đổi sang tỉnh/thành phố khác vì phí giao sẽ thay đổi; hãy hủy đơn và đặt lại.')
    n = db.execute("UPDATE shipments SET receiver_name = ?, receiver_phone = ?, ship_street = ?, ship_ward = ?, ship_province = ?, "
                   "last_update_at = ? WHERE shipment_id = ? AND status = 'PREPARING'",
                   (nm, ph, st, wd, s['ship_province'], now(), sid)).rowcount
    if n != 1:
        raise RuleError('Vận đơn vừa được thay đổi bởi thao tác khác, vui lòng tải lại.')
    db.execute('UPDATE orders SET receiver_name = ?, receiver_phone = ?, ship_street = ?, ship_ward = ? WHERE order_id = ?',
               (nm, ph, st, wd, s['order_id']))
    old = f"{s['receiver_name']}, {s['receiver_phone']}, {s['ship_street']}, {s['ship_ward']}"
    new = f'{nm}, {ph}, {st}, {wd}'
    # Dia chi cu va moi la du lieu ca nhan nen ghi o muc INTERNAL: tra cuu cong khai khong hien dong nay
    write_log(db, sid, 'PREPARING', user['user_id'], f'Đổi thông tin nhận hàng: {old} -> {new}'[:255], 'Kho', 'ADDRESS_CHANGED',
              visibility='INTERNAL')


# ------------------------------------------------------------------ F06: tien thu ho COD va phi van chuyen
def cod_rows(db):
    return db.execute('SELECT v.*, s.delivered_at FROM v_cod_reconcile v JOIN shipments s ON s.shipment_id = v.shipment_id '
                      'WHERE v.cod_collected = 1 ORDER BY v.cod_remitted, s.delivered_at').fetchall()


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
        datetime.strptime(d, '%Y-%m-%d')
    except ValueError:
        raise RuleError('Ngày nhận tiền không hợp lệ (năm-tháng-ngày).')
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
    late = db.execute("SELECT * FROM shipments WHERE status = 'SHIPPING' AND handed_over_at <= ? ORDER BY handed_over_at", (late_cut,)).fetchall()
    failed = db.execute("SELECT * FROM shipments WHERE status = 'FAILED' ORDER BY last_update_at").fetchall()
    cod_over = db.execute("SELECT * FROM shipments WHERE payment_method = 'COD' AND cod_collected = 1 AND cod_remitted = 0 "
                          "AND delivered_at <= ? ORDER BY delivered_at", (cod_cut,)).fetchall()
    cod_wait = db.execute("SELECT COALESCE(SUM(cod_amount), 0) AS t FROM shipments WHERE payment_method = 'COD' AND cod_collected = 1 "
                          "AND cod_remitted = 0").fetchone()['t']
    return dict(counts=counts, late=late, failed=failed, cod_over=cod_over, cod_wait=cod_wait)


# ------------------------------------------------------------------ F04: tra cuu va thong bao
def mask_name(name):
    parts = name.split()
    return ' '.join(['***'] * (len(parts) - 1) + parts[-1:]) if parts else '***'


def mask_phone(p):
    return p[:3] + '***' + p[-3:] if len(p) >= 7 else '***'


def tracking_view(db, code, viewer):
    s = db.execute('SELECT s.*, o.customer_id FROM shipments s JOIN orders o ON o.order_id = s.order_id WHERE s.tracking_code = ?',
                   ((code or '').strip().upper(),)).fetchone()
    if not s:
        return None
    level = 'public'
    if viewer:
        if viewer['role'] in ('WAREHOUSE', 'ADMIN'):
            level = 'staff'
        elif viewer['role'] == 'CUSTOMER':
            c = db.execute('SELECT user_id FROM customers WHERE customer_id = ?', (s['customer_id'],)).fetchone()
            if c and c['user_id'] == viewer['user_id']:
                level = 'owner'
    vis = "" if level == 'staff' else "AND visibility = 'PUBLIC'"
    logs = db.execute(f'SELECT * FROM shipmentlogs WHERE shipment_id = ? {vis} ORDER BY event_at DESC, log_id DESC', (s['shipment_id'],)).fetchall()
    items = []
    if level in ('owner', 'staff'):
        items = db.execute('SELECT b.title, b.author, i.quantity, i.unit_price FROM orderitems i JOIN books b ON b.book_id = i.book_id '
                           'WHERE i.order_id = ?', (s['order_id'],)).fetchall()
    return dict(s=s, level=level, logs=logs, books=items,
                masked_name=mask_name(s['receiver_name']), masked_phone=mask_phone(s['receiver_phone']))


def unread_count(db, user):
    return db.execute("SELECT COUNT(*) AS n FROM notifications WHERE user_id = ? AND is_read = 0", (user['user_id'],)).fetchone()['n']
