"""F04 Tra cuu hanh trinh va thong bao cho khach."""
from datetime import datetime, timedelta
from .common import MAX_ATTEMPTS, STATUS_VI, _same_province


# ------------------------------------------------------------------ Hien thi cho khach: nhan su kien, ngay giao du kien
# Nhan hien thi cho ma su kien SPX (khach khong can biet ma ky thuat).
EVENT_VI = {'HANDOVER': 'Đã bàn giao cho SPX', 'IN_TRANSIT': 'Đang trung chuyển',
            'OUT_FOR_DELIVERY': 'Shipper đang đi giao', 'DELIVERY_FAILED': 'Giao chưa thành công',
            'DELIVERED': 'Giao thành công', 'RETURNED': 'Đã hoàn về shop', 'CANCELLED': 'Đơn đã hủy'}
# Thoi gian giao du kien (so ngay, tinh tu luc ban giao SPX) - chi la uoc luong, SPX moi la ben quyet dinh.
# Khoa: (goi giao hang, cung tinh voi shop?) -> (it nhat, nhieu nhat)
ETA_DAYS = {('Tiêu chuẩn', True): (1, 3), ('Tiêu chuẩn', False): (3, 5),
            ('Nhanh', True): (1, 2), ('Nhanh', False): (2, 3)}


def event_label(log):
    """Nhan cho mot moc hanh trinh: uu tien ma su kien SPX, neu khong co thi dung ten trang thai."""
    return EVENT_VI.get(log['carrier_status']) or STATUS_VI.get(log['status'], log['status'])




def eta_text(s, shop_province='TP.HCM'):
    """Cau 'Du kien giao tu dd/mm den dd/mm' cho van don dang giao; None neu khong ap dung."""
    if s['status'] not in ('SHIPPING', 'FAILED') or not s['handed_over_at']:
        return None
    lo, hi = ETA_DAYS.get((s['service'], _same_province(s['ship_province'], shop_province)), (2, 5))
    base = datetime.strptime(str(s['handed_over_at'])[:19], '%Y-%m-%d %H:%M:%S')
    f = lambda d: (base + timedelta(days=d)).strftime('%d/%m')
    return f'Dự kiến giao từ {f(lo)} đến {f(hi)} (ước tính, tùy SPX)'


def headline(s, logs):
    """(tieu de, mo ta, sac thai) - mot cau ngan cho khach biet 'bay gio don dang o dau, toi can lam gi'."""
    last = logs[0]['carrier_status'] if logs else ''
    st = s['status']
    if st == 'PREPARING':
        return ('Shop đang chuẩn bị đơn của bạn',
                'Đơn sẽ được bàn giao cho SPX sớm nhất có thể. Trước lúc đó bạn vẫn có thể hủy đơn hoặc đổi thông tin nhận hàng.', 'info')
    if st == 'SHIPPING' and last == 'OUT_FOR_DELIVERY':
        return ('Shipper SPX đang đi giao đến bạn', 'Hãy giữ điện thoại bên mình để shipper liên hệ khi tới nơi.', 'go')
    if st == 'SHIPPING':
        return ('SPX đang vận chuyển đơn của bạn', 'Đơn đã rời shop. Hành trình bên dưới được cập nhật mỗi khi SPX ghi nhận.', 'go')
    if st == 'FAILED':
        left = MAX_ATTEMPTS - s['attempt_count']
        return (f"Giao chưa thành công (lần {s['attempt_count']}/{MAX_ATTEMPTS})",
                f'SPX sẽ giao lại, còn {left} lần. Nếu cần đổi lịch hoặc người nhận, hãy liên hệ shop.' if left > 0
                else 'Đã hết số lần giao lại, đơn sẽ được hoàn về shop.', 'warn')
    if st == 'DELIVERED':
        return ('Đơn đã giao thành công', f"Người nhận: {s['received_by']}." if s['received_by'] else '', 'ok')
    if st == 'RETURNED':
        return ('Đơn đã được hoàn về shop', 'Shop sẽ liên hệ bạn để xử lý tiếp (giao lại hoặc hoàn tiền).', 'warn')
    return ('Đơn đã bị hủy', 'Nếu bạn không yêu cầu hủy đơn này, hãy liên hệ shop.', 'warn')


def age_hours(ts):
    """So gio ke tu moc ts (chuoi 'YYYY-MM-DD HH:MM:SS'); None neu khong co."""
    if not ts:
        return None
    try:
        return max(int((datetime.now() - datetime.strptime(str(ts)[:19], '%Y-%m-%d %H:%M:%S')).total_seconds() // 3600), 0)
    except ValueError:
        return None


def age_text(ts):
    h = age_hours(ts)
    if h is None:
        return '—'
    return 'vừa xong' if h < 1 else (f'{h} giờ trước' if h < 48 else f'{h // 24} ngày trước')


# ------------------------------------------------------------------ F04: tra cuu va thong bao
def mask_name(name):
    parts = name.split()
    return ' '.join(['***'] * (len(parts) - 1) + parts[-1:]) if parts else '***'


def mask_phone(p):
    return p[:3] + '***' + p[-3:] if len(p) >= 7 else '***'


def tracking_view(db, code, viewer, shop_province='TP.HCM'):
    s = db.execute('SELECT s.*, o.customer_id FROM shipments s JOIN orders o ON o.order_id = s.order_id WHERE s.tracking_code = ? OR s.carrier_tracking_no = ?',
                   ((code or '').strip().upper(),) * 2).fetchone()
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
    head = headline(s, logs)
    if s['status'] in ('SHIPPING', 'FAILED') and db.execute("SELECT 1 FROM incidents WHERE shipment_id = ? AND status IN ('OPEN', 'CLAIMED')", (s['shipment_id'],)).fetchone():
        head = ('Shop đang làm việc với SPX về đơn của bạn',
                'Đơn gặp sự cố trong quá trình vận chuyển. Shop sẽ liên hệ bạn để giao lại hoặc hoàn tiền, bạn không cần làm gì thêm.', 'warn')
    return dict(s=s, level=level, logs=logs, books=items, head=head, eta=eta_text(s, shop_province),
                masked_name=mask_name(s['receiver_name']), masked_phone=mask_phone(s['receiver_phone']))


def unread_count(db, user):
    return db.execute("SELECT COUNT(*) AS n FROM notifications WHERE user_id = ? AND is_read = 0", (user['user_id'],)).fetchone()['n']


def warehouse_overview(db):
    """Du lieu rieng cho bang dieu khien Nhan vien kho (tac nghiep F01, F02, F03)."""
    counts = {r['status']: r['n'] for r in db.execute('SELECT status, COUNT(*) AS n FROM shipments GROUP BY status')}
    preparing = db.execute("SELECT * FROM shipments WHERE status = 'PREPARING' ORDER BY created_at, shipment_id").fetchall()
    shipping = db.execute("SELECT * FROM shipments WHERE status = 'SHIPPING' ORDER BY handed_over_at DESC, shipment_id DESC LIMIT 10").fetchall()
    failed = db.execute("SELECT * FROM shipments WHERE status = 'FAILED' ORDER BY last_update_at").fetchall()
    return dict(counts=counts, preparing=preparing, shipping=shipping, failed=failed)
