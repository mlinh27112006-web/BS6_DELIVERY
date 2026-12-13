"""Nghiep vu giao hang BS6 theo bao cao: F01 tao van don, F02 ban giao cho SPX,
F03 cap nhat trang thai va hanh trinh, F04 tra cuu va thong bao, F05 huy don va doi dia chi,
F06 giam sat van don va tien thu ho COD.
Moi ham ghi chay trong mot giao dich do noi goi (views) mo bang db.tx; loi nghiep vu nem RuleError."""
import math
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




def _same_province(a, b):
    norm = lambda x: re.sub(r'[\s\.]', '', (x or '').lower())
    return norm(a) == norm(b)
