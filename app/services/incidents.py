"""F08 Su co van chuyen (that lac, hu hong) va yeu cau boi thuong SPX."""
from .common import RuleError, clean, get_shipment, money, need_role, notify, now, write_log


# ------------------------------------------------------------------ Su co van chuyen: that lac, hu hong va yeu cau boi thuong SPX
INCIDENT_KINDS = {'LOST': 'Thất lạc', 'DAMAGED': 'Hư hỏng', 'WRONG': 'Giao nhầm / thiếu hàng', 'OTHER': 'Khác'}
INCIDENT_STATUS_VI = {'OPEN': 'Mới ghi nhận', 'CLAIMED': 'Đã gửi yêu cầu cho SPX', 'RESOLVED': 'SPX đã bồi thường', 'REJECTED': 'SPX từ chối'}


def shipment_incidents(db, sid):
    return db.execute('SELECT i.*, u.full_name AS reporter FROM incidents i JOIN users u ON u.user_id = i.reported_by '
                      'WHERE i.shipment_id = ? ORDER BY i.incident_id DESC', (sid,)).fetchall()


def report_incident(db, user, sid, kind, description, claim_amount):
    need_role(user, 'WAREHOUSE', 'ADMIN')
    s = get_shipment(db, sid)
    if kind not in INCIDENT_KINDS:
        raise RuleError('Hãy chọn loại sự cố.')
    desc = clean(description, 500, 'Mô tả sự cố')
    if s['status'] in ('PREPARING', 'CANCELLED'):
        raise RuleError('Chỉ ghi nhận sự cố cho vận đơn đã bàn giao cho SPX.')
    amt = (str(claim_amount or '0')).strip()
    if not amt.isdigit():
        raise RuleError('Giá trị yêu cầu bồi thường phải là số nguyên không âm.')
    amt = int(amt)
    cap = db.execute('SELECT grand_total FROM orders WHERE order_id = ?', (s['order_id'],)).fetchone()['grand_total']
    if amt > cap:
        raise RuleError(f'Giá trị yêu cầu không được vượt quá giá trị đơn hàng ({money(cap)}).')
    if db.execute("SELECT 1 FROM incidents WHERE shipment_id = ? AND status IN ('OPEN', 'CLAIMED')", (sid,)).fetchone():
        raise RuleError('Vận đơn này đang có một sự cố chưa xử lý xong.')
    iid = db.insert('INSERT INTO incidents(shipment_id, kind, description, claim_amount, reported_by, created_at) VALUES (?,?,?,?,?,?)',
                    (sid, kind, desc, amt, user['user_id'], now()), 'incident_id')
    write_log(db, sid, s['status'], user['user_id'], f'Sự cố {INCIDENT_KINDS[kind].lower()}: {desc}'[:255], 'Kho', 'INCIDENT_REPORTED', visibility='INTERNAL')
    notify(db, s, s['status'], f"Shop đã ghi nhận sự cố ({INCIDENT_KINDS[kind].lower()}) với đơn #{s['order_id']} và đang làm việc với SPX. Shop sẽ liên hệ bạn sớm.")
    return iid


def claim_incident(db, user, iid):
    need_role(user, 'ADMIN')
    inc = db.execute('SELECT * FROM incidents WHERE incident_id = ?', (iid,)).fetchone()
    if not inc:
        raise RuleError('Không tìm thấy sự cố.')
    if inc['status'] != 'OPEN':
        raise RuleError('Chỉ gửi yêu cầu bồi thường cho sự cố mới ghi nhận.')
    n = db.execute("UPDATE incidents SET status = 'CLAIMED', claimed_at = ? WHERE incident_id = ? AND status = 'OPEN'", (now(), iid)).rowcount
    if n != 1:
        raise RuleError('Sự cố vừa được thay đổi bởi thao tác khác.')


def resolve_incident(db, user, iid, outcome, compensation, note):
    """outcome = RESOLVED (SPX boi thuong, can nhap so tien) hoac REJECTED (SPX tu choi)."""
    need_role(user, 'ADMIN')
    inc = db.execute('SELECT * FROM incidents WHERE incident_id = ?', (iid,)).fetchone()
    if not inc:
        raise RuleError('Không tìm thấy sự cố.')
    if inc['status'] != 'CLAIMED':
        raise RuleError('Hãy gửi yêu cầu cho SPX trước khi ghi nhận kết quả.')
    if outcome not in ('RESOLVED', 'REJECTED'):
        raise RuleError('Kết quả không hợp lệ.')
    nt = clean(note, 255, 'Ghi chú kết quả', required=outcome == 'REJECTED')
    comp = None
    if outcome == 'RESOLVED':
        c = (str(compensation or '')).strip()
        if not c.isdigit():
            raise RuleError('Số tiền SPX bồi thường phải là số nguyên không âm.')
        comp = int(c)
        if comp > inc['claim_amount']:
            raise RuleError('Số tiền bồi thường không được vượt quá giá trị đã yêu cầu.')
    n = db.execute('UPDATE incidents SET status = ?, compensation = ?, resolution_note = ?, resolved_at = ? WHERE incident_id = ? AND status = ?',
                   (outcome, comp, nt or None, now(), iid, 'CLAIMED')).rowcount
    if n != 1:
        raise RuleError('Sự cố vừa được thay đổi bởi thao tác khác.')


def incident_rows(db, status=''):
    where, args = ('WHERE i.status = ?', [status]) if status in INCIDENT_STATUS_VI else ('', [])
    return db.execute('SELECT i.*, s.tracking_code, s.carrier_tracking_no, s.order_id, s.receiver_name, s.status AS ship_status '
                      f'FROM incidents i JOIN shipments s ON s.shipment_id = i.shipment_id {where} ORDER BY i.incident_id DESC', args).fetchall()
