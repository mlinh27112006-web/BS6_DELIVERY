"""Kiem tra tren PostgreSQL THAT: nap script, thu trigger/rang buoc, chay luong nghiep vu qua lop dich vu.
Chay:  python scripts/pg_check.py      (can DATABASE_URL tro toi mot CSDL PostgreSQL RONG hoac CSDL demo)
CANH BAO: lenh se XOA va tao lai cac bang demo."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import manage                                  # noqa: E402
from app import db as dbm                      # noqa: E402
from app import services as sv                 # noqa: E402

url = os.environ.get('DATABASE_URL')
if not url:
    manage.load_env_file(os.path.join(manage.HERE, '.env'))
    url = os.environ.get('DATABASE_URL')
if not url or not url.startswith('postgres'):
    sys.exit('Hay dat DATABASE_URL tro toi PostgreSQL (xem .env.example).')

manage.initdb(url, quiet=True)
db = dbm.connect(url)
kho = db.execute("SELECT * FROM users WHERE username = 'kho1'").fetchone()
admin = db.execute("SELECT * FROM users WHERE username = 'admin'").fetchone()
ok, bad = 0, 0


def check(name, cond):
    global ok, bad
    print(('DAT  ' if cond else 'LOI  ') + name)
    ok, bad = (ok + 1, bad) if cond else (ok, bad + 1)


def raises(sql, params=()):
    try:
        with dbm.tx(db):
            db.execute(sql, params)
        return False
    except Exception:
        return True


check('nap du lieu mau: 2 van don', db.execute('SELECT COUNT(*) AS n FROM shipments').fetchone()['n'] == 2)
check('trigger: khong sua nhat ky', raises("UPDATE shipmentlogs SET note = 'x' WHERE log_id = 1"))
check('trigger: khong xoa nhat ky', raises('DELETE FROM shipmentlogs WHERE log_id = 1'))
with dbm.tx(db):
    sid = sv.create_shipment(db, kho, 3)
check('trigger: PREPARING khong len DELIVERED', raises(
    "UPDATE shipments SET status = 'DELIVERED', delivered_at = NOW(), received_by = 'x', carrier_tracking_no = 'SPXZZZ99999', handed_over_at = NOW() WHERE shipment_id = ?", (sid,)))
check('trigger: khong doi ma tra cuu', raises("UPDATE shipments SET tracking_code = 'BS6-ZZZZZZZZZZ' WHERE shipment_id = ?", (sid,)))
check('trigger: khong doi tinh/thanh', raises("UPDATE shipments SET ship_province = 'Hà Nội' WHERE shipment_id = ?", (sid,)))
check('rang buoc: COD phai co tien thu ho', raises("UPDATE shipments SET cod_amount = 0 WHERE shipment_id = ?", (sid,)))
with dbm.tx(db):
    sv.handover(db, kho, sid, 'SPXVN90909090')
    sv.add_event(db, kho, sid, 'DELIVERY_FAILED', 'Hà Nội', 'Vắng nhà', sv.now(), 'FAILED')
check('luong F03: that bai tang attempt_count', db.execute('SELECT attempt_count FROM shipments WHERE shipment_id = ?', (sid,)).fetchone()['attempt_count'] == 1)
check('luong F03: dong bo trang thai don sang BS3', db.execute('SELECT order_status FROM orders WHERE order_id = 3').fetchone()['order_status'] == 'SHIPPING')
check('F05: khong huy sau ban giao', raises("UPDATE shipments SET status = 'CANCELLED' WHERE shipment_id = ?", (sid,)))
v = db.execute('SELECT * FROM v_cod_reconcile WHERE shipment_id = 2').fetchone()
check('view doi soat COD tra ve du lieu', v is not None and v['expected_remit'] == 132500)
print(f'\nTong: {ok} dat, {bad} loi')
db.close()
sys.exit(1 if bad else 0)
