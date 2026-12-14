"""F05 Huy don va doi dia chi khi van don chua ban giao."""
from .common import PHONE_RE, RuleError, bs3_set_order_status, clean, get_shipment, need_role, notify, now, write_log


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
