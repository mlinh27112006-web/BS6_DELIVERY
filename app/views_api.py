import hashlib
import hmac
import json

from flask import Blueprint, current_app, jsonify, request

from . import services as sv
from .db import tx
from .web_helpers import db

bp = Blueprint('api', __name__)
SPX_MAP = {'DELIVERED': 'DELIVERED', 'DELIVERY_FAILED': 'FAILED', 'RETURNED': 'RETURNED'}


@bp.route('/api/spx/webhook', methods=['POST'])
def spx_webhook():
    raw = request.get_data()
    expect = hmac.new(current_app.config['SPX_WEBHOOK_SECRET'].encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expect, request.headers.get('X-Signature', '')):
        return jsonify(error='Chữ ký không hợp lệ.'), 401
    try:
        d = json.loads(raw)
    except ValueError:
        return jsonify(error='Dữ liệu JSON không hợp lệ.'), 400
    if not isinstance(d, dict):
        return jsonify(error='Dữ liệu JSON phải là một đối tượng (object).'), 400
    tracking_no = str(d.get('tracking_no') or '').strip().upper()
    if not tracking_no:
        return jsonify(error='Thiếu mã vận đơn tracking_no.'), 400
    cs = str(d.get('carrier_status') or '').strip().upper()
    if not cs:
        return jsonify(error='Thiếu mã trạng thái carrier_status.'), 400
    c = db()
    s = c.execute(
        'SELECT * FROM shipments WHERE carrier_tracking_no = ?',
        (tracking_no,),
    ).fetchone()
    if not s:
        return jsonify(error='Không tìm thấy vận đơn SPX.'), 404
    system = c.execute("SELECT * FROM users WHERE username = 'spx'").fetchone()
    if not system:
        return jsonify(error='Chưa cấu hình tài khoản hệ thống spx trong CSDL.'), 500
    req_status = str(d.get('status') or '').strip().upper()
    to = req_status if req_status in sv.STATUSES else SPX_MAP.get(cs)
    if cs == 'OUT_FOR_DELIVERY' and s['status'] == 'FAILED':
        to = 'SHIPPING'
    try:
        with tx(c):
            r = sv.add_event(
                c,
                system,
                s['shipment_id'],
                cs,
                d.get('location') or '',
                d.get('note') or '',
                d.get('event_at'),
                to,
                d.get('received_by') or '',
            )
    except sv.RuleError as e:
        if s['status'] in sv.TERMINAL and 'đã kết thúc' in str(e):
            return jsonify(result='ignored_terminal'), 200
        return jsonify(error=str(e)), 422
    return jsonify(result=r), 200


@bp.route('/api/shipping/quote')
def shipping_quote():
    """Module 6 bao phi giao hang cho module Dat hang (BS3): GET ?province=...&weight_g=...  ->  {fees: {goi: phi}}."""
    try:
        weight = int(request.args.get('weight_g', ''))
    except ValueError:
        return jsonify(error='weight_g phải là số nguyên (gam).'), 400
    province = (request.args.get('province') or '').strip()
    if not province:
        return jsonify(error='Thiếu tỉnh/thành nhận hàng.'), 400
    try:
        return jsonify(weight_g=weight, province=province, fees=sv.quote_all(province, weight, current_app.config['SHOP_PROVINCE']))
    except sv.RuleError as e:
        return jsonify(error=str(e)), 422
