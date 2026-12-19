"""SPX gia lap (chi o che do demo): man hinh cua buu ta / buu cuc SPX.

Lay thang cac van don da duoc shop gui cho SPX trong he thong; moi kien chi co dung buoc tiep theo hop le
(nhan kien -> trung chuyen -> di giao -> giao thanh cong hoac giao that bai -> giao lai hoac hoan hang).
Moi buoc la mot yeu cau webhook co chu ky HMAC toi /api/spx/webhook, giong nhu SPX that se goi shop.
Phan dang don (shop goi SPX de nhan ma van don) nam o cuoi file."""
import hashlib
import hmac
import json
from datetime import datetime, timedelta

from flask import Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request, url_for

from .services import MAX_ATTEMPTS
from .web_helpers import db

bp = Blueprint('spx', __name__, url_prefix='/spx')

# Quy trinh cua mot kien tai SPX: man hinh chi cho bam buoc tiep theo hop le, khong cho chon su kien tuy y.
STAGE_LABEL = {'RECEIVED': 'SPX đã nhận kiện', 'TRANSIT': 'Đang trung chuyển', 'OUT': 'Đang đi giao', 'FAILED': 'Giao thất bại'}
NEXT = {'RECEIVED': ['IN_TRANSIT'], 'TRANSIT': ['OUT_FOR_DELIVERY'], 'OUT': ['DELIVERED', 'DELIVERY_FAILED'], 'FAILED': ['OUT_FOR_DELIVERY', 'RETURNED']}
FAIL_REASONS = ['Khách vắng nhà', 'Không liên hệ được người nhận', 'Người nhận từ chối nhận hàng', 'Sai hoặc thiếu địa chỉ']
NOTES = {'IN_TRANSIT': 'Kiện hàng đang được trung chuyển tại bưu cục SPX.', 'OUT_FOR_DELIVERY': 'Nhân viên SPX đang mang kiện hàng đi giao.',
         'DELIVERED': 'Giao hàng thành công.', 'RETURNED': 'Kiện hàng đã được chuyển hoàn về kho người gửi.'}


def _stage(s, last):
    if s['status'] == 'FAILED':
        return 'FAILED'
    return {'OUT_FOR_DELIVERY': 'OUT', 'IN_TRANSIT': 'TRANSIT'}.get(last, 'RECEIVED')


def _last_event(c, sid):
    r = c.execute("SELECT carrier_status FROM shipmentlogs WHERE shipment_id = ? AND carrier_status IN ('IN_TRANSIT', 'OUT_FOR_DELIVERY', 'DELIVERY_FAILED') "
                  'ORDER BY event_at DESC, log_id DESC LIMIT 1', (sid,)).fetchone()
    return r['carrier_status'] if r else None


CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'


def issue_tracking_no(secret, client_order_code):
    """Ma van don SPX cho mot don cua shop. Cung client_order_code thi luon ra cung mot ma (dang don lai khong sinh don trung)."""
    digest = hmac.new(secret.encode(), ('order:' + client_order_code).encode(), hashlib.sha256).digest()
    return 'SPXVN' + ''.join(CODE_ALPHABET[b % len(CODE_ALPHABET)] for b in digest[:8])


@bp.before_request
def _demo_only():
    if not current_app.config['DEMO_MODE']:
        abort(404)


def _event_time(c, sid):
    """Thoi diem su kien: bay gio, nhung luon sau su kien truoc cua kien nay it nhat 1 giay (khong bi coi la gui trung)."""
    at = datetime.now().replace(microsecond=0)
    last = c.execute('SELECT MAX(event_at) AS m FROM shipmentlogs WHERE shipment_id = ?', (sid,)).fetchone()['m']
    if last:
        prev = datetime.strptime(str(last)[:19], '%Y-%m-%d %H:%M:%S')
        if at <= prev:
            at = prev + timedelta(seconds=1)
    return at


def _post_event(s, event, note, received_by='', event_at=None):
    """Gui mot su kien toi webhook cua chinh ung dung nay (co chu ky), tra ve (ok, thong diep)."""
    payload = {'tracking_no': s['carrier_tracking_no'], 'carrier_status': event,
               'location': 'Bưu cục SPX ' + s['ship_province'], 'note': note,
               'event_at': (event_at or datetime.now()).strftime('%Y-%m-%d %H:%M:%S')}
    if event == 'DELIVERED':
        payload['received_by'] = received_by or s['receiver_name']
    raw = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    sig = hmac.new(current_app.config['SPX_WEBHOOK_SECRET'].encode(), raw, hashlib.sha256).hexdigest()
    r = current_app.test_client().post('/api/spx/webhook', data=raw, headers={'X-Signature': sig, 'Content-Type': 'application/json'})
    body = r.get_json(silent=True) or {}
    if r.status_code == 200:
        return True, 'Shop báo sự kiện trùng, bỏ qua' if body.get('result') == 'duplicate' else 'Đã cập nhật cho shop'
    return False, body.get('error') or f'Lỗi HTTP {r.status_code}'


@bp.route('/')
def index():
    c = db()
    rows = c.execute("SELECT * FROM shipments WHERE carrier_tracking_no IS NOT NULL AND status IN ('SHIPPING', 'FAILED') "
                     'ORDER BY handed_over_at DESC').fetchall()
    live = []
    for s in rows:
        st = _stage(s, _last_event(c, s['shipment_id']))
        live.append(dict(s=s, stage=st, label=STAGE_LABEL[st], actions=NEXT[st] if not (st == 'FAILED' and s['attempt_count'] >= MAX_ATTEMPTS) else ['RETURNED']))
    done = c.execute("SELECT * FROM shipments WHERE carrier_tracking_no IS NOT NULL AND status IN ('DELIVERED', 'RETURNED') "
                     'ORDER BY last_update_at DESC LIMIT 8').fetchall()
    return render_template('spx/index.html', live=live, done=done, reasons=FAIL_REASONS, max_attempts=MAX_ATTEMPTS)


@bp.route('/step', methods=['POST'])
def step():
    c = db()
    s = c.execute('SELECT * FROM shipments WHERE shipment_id = ? AND carrier_tracking_no IS NOT NULL', (request.form.get('shipment_id', type=int),)).fetchone()
    event = (request.form.get('event') or '').upper()
    if not s or s['status'] not in ('SHIPPING', 'FAILED'):
        flash('Không tìm thấy kiện đang vận chuyển.', 'error')
        return redirect(url_for('spx.index'))
    stage = _stage(s, _last_event(c, s['shipment_id']))
    allowed = NEXT[stage] if not (stage == 'FAILED' and s['attempt_count'] >= MAX_ATTEMPTS) else ['RETURNED']
    if event not in allowed:
        flash('Bước này không hợp lệ với trạng thái hiện tại của kiện.', 'error')
        return redirect(url_for('spx.index'))
    if event == 'DELIVERY_FAILED':
        note = request.form.get('reason', '')
        if note not in FAIL_REASONS:
            flash('Hãy chọn lý do giao thất bại.', 'error')
            return redirect(url_for('spx.index'))
    else:
        note = 'SPX giao lại.' if (event == 'OUT_FOR_DELIVERY' and stage == 'FAILED') else NOTES[event]
    ok, msg = _post_event(s, event, note, event_at=_event_time(c, s['shipment_id']))
    flash(f"{s['carrier_tracking_no']}: {msg}", 'ok' if ok else 'error')
    return redirect(url_for('spx.index'))


def handle_create_order(raw, signature, secret):
    """Xu ly yeu cau dang don cua SPX gia lap: tra ve (ma HTTP, noi dung JSON). Tach rieng khoi Flask de shop goi truc tiep
    ma khong lam hong g.user cua yeu cau dang xu ly."""
    expected = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature or '', expected):
        return 401, {'success': False, 'message': 'Sai chữ ký.'}
    try:
        d = json.loads(raw.decode('utf-8'))
        code = str(d['client_order_code']).strip()
        for k in ('receiver_name', 'receiver_phone', 'to_address'):
            if not str(d.get(k, '')).strip():
                raise ValueError(f'Thiếu {k}.')
        if int(d.get('cod_amount', 0)) < 0:
            raise ValueError('cod_amount không được âm.')
        if not code or len(code) > 50:
            raise ValueError('client_order_code không hợp lệ.')
    except (KeyError, ValueError, TypeError) as e:
        return 400, {'success': False, 'message': str(e) or 'Dữ liệu không hợp lệ.'}
    return 200, {'success': True, 'message': 'Tạo đơn thành công.',
                 'data': {'tracking_no': issue_tracking_no(secret, code), 'client_order_code': code, 'status': 'ready_to_pick'}}


@bp.route('/api/v1/orders', methods=['POST'])
def api_create_order():
    """API gia lap cua SPX: shop 'dang don' va nhan ngay ma van don (giong GHN/GHTK: shop gui ma don cua minh
    la client_order_code, hang van chuyen tra ve ma van don). Yeu cau co chu ky HMAC-SHA256 trong header X-Signature."""
    status, body = handle_create_order(request.get_data(), request.headers.get('X-Signature', ''), current_app.config['SPX_WEBHOOK_SECRET'])
    return jsonify(body), status
