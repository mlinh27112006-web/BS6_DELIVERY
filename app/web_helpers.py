"""Tien ich dung chung cho cac Blueprint theo vai tro."""
from flask import current_app, flash, redirect

from . import services as sv
from .db import tx

HOME_BY_ROLE = {
    'CUSTOMER': 'customer.orders',
    'WAREHOUSE': 'warehouse.dashboard',
    'ADMIN': 'admin.dashboard',
}


def db():
    return current_app.get_db()


def run_tx(action, back, ok='Đã lưu.'):
    """Chay thao tac ghi trong giao dich; loi nghiep vu hoac vi pham rang buoc thi hoan tac va bao loi."""
    c = db()
    try:
        with tx(c):
            msg = action(c)
        flash(msg if isinstance(msg, str) and msg not in ('changed', 'logged') else ok, 'ok')
    except sv.RuleError as e:
        flash(str(e), 'error')
    except c.IntegrityError:
        flash('Dữ liệu bị từ chối vì vi phạm ràng buộc (có thể do thao tác trùng).', 'error')
    return redirect(back)
