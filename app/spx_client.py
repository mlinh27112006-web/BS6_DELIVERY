"""Phia shop goi API SPX de 'dang don' va nhan ma van don (thay cho viec go ma bang tay).

O che do demo, SPX la trang gia lap trong chinh web (views_spx.api_create_order), duoc goi bang HTTP noi bo co chu ky HMAC.
Khi co API SPX that: doi phan gui yeu cau o day (URL, token), cac phan con lai cua he thong khong doi."""
import hashlib
import hmac
import json

from flask import current_app

from .services import RuleError
from .views_spx import handle_create_order


def create_order(shipment):
    """Dang don len SPX, tra ve ma van don SPX. Nem RuleError neu chua ket noi hoac SPX tu choi."""
    cfg = current_app.config
    if not cfg['DEMO_MODE']:
        raise RuleError('Chưa cấu hình kết nối API SPX. Hãy nhập mã vận đơn SPX thủ công.')
    s = shipment
    payload = {'client_order_code': s['tracking_code'], 'service': s['service'],
               'receiver_name': s['receiver_name'], 'receiver_phone': s['receiver_phone'],
               'to_address': f"{s['ship_street']}, {s['ship_ward']}, {s['ship_province']}",
               'cod_amount': int(s['cod_amount'] or 0)}
    raw = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    sig = hmac.new(cfg['SPX_WEBHOOK_SECRET'].encode(), raw, hashlib.sha256).hexdigest()
    status, body = handle_create_order(raw, sig, cfg['SPX_WEBHOOK_SECRET'])   # trong demo goi thang ham xu ly cua SPX gia lap
    if status == 200 and body.get('success') and body.get('data', {}).get('tracking_no'):
        return body['data']['tracking_no']
    raise RuleError('SPX từ chối tạo đơn: ' + (body.get('message') or f'lỗi HTTP {status}'))
