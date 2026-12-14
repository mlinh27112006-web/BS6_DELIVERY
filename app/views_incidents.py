"""F08 Su co van chuyen: cac trang cua nhan vien kho (bao su co) va quan tri vien (yeu cau boi thuong SPX).

File nay gan them route vao hai blueprint co san (warehouse, admin) nen ten endpoint van la
warehouse.incident, admin.incidents, ... Phai duoc import truoc khi dang ky blueprint (xem app/__init__.py)."""
from flask import g, render_template, request, url_for

from . import security, services as sv
from .views_admin import bp as admin_bp
from .views_warehouse import bp as warehouse_bp
from .web_helpers import db, run_tx


@warehouse_bp.route('/shipments/<int:sid>/incident', methods=['POST'])
@security.login_required('WAREHOUSE')
def incident(sid):
    f = request.form
    return run_tx(
        lambda c: (sv.report_incident(c, g.user, sid, f.get('kind'), f.get('description'), f.get('claim_amount')),
                   'Đã ghi nhận sự cố. Quản trị viên sẽ gửi yêu cầu bồi thường cho SPX.')[1],
        url_for('warehouse.shipment_detail', sid=sid),
    )


@admin_bp.route('/incidents')
@security.login_required('ADMIN')
def incidents():
    status = request.args.get('f', '')
    status = status if status in sv.INCIDENT_STATUS_VI else ''
    c = db()
    counts = {k: c.execute('SELECT COUNT(*) AS n FROM incidents' + (' WHERE status = ?' if k else ''), (k,) if k else ()).fetchone()['n']
              for k in [''] + list(sv.INCIDENT_STATUS_VI)}
    return render_template('admin/incidents.html', rows=sv.incident_rows(c, status), status=status, counts=counts)


@admin_bp.route('/incidents/<int:iid>/claim', methods=['POST'])
@security.login_required('ADMIN')
def incident_claim(iid):
    return run_tx(lambda c: (sv.claim_incident(c, g.user, iid), 'Đã đánh dấu gửi yêu cầu bồi thường cho SPX.')[1], url_for('admin.incidents'))


@admin_bp.route('/incidents/<int:iid>/resolve', methods=['POST'])
@security.login_required('ADMIN')
def incident_resolve(iid):
    f = request.form
    return run_tx(
        lambda c: (sv.resolve_incident(c, g.user, iid, f.get('outcome'), f.get('compensation'), f.get('note')), 'Đã ghi nhận kết quả từ SPX.')[1],
        url_for('admin.incidents'),
    )
