"""SPX giả lập — ứng dụng ĐỘC LẬP, đóng vai đơn vị vận chuyển bên thứ ba.

Chạy riêng cạnh web shop:   python server.py      (mặc định http://127.0.0.1:5001)
Nó có kho dữ liệu riêng (data.json), không đọc database của shop. Mọi cập nhật đi tới shop
bằng HTTP POST có chữ ký HMAC-SHA256 vào /api/spx/webhook, đúng như SPX thật sẽ làm.
"""
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime

from flask import Flask, flash, redirect, render_template, request, url_for

HERE = os.path.dirname(os.path.abspath(__file__))
ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
EVENTS = {
    'IN_TRANSIT': ('Đang trung chuyển', 'Kiện hàng đang được trung chuyển tại bưu cục SPX.'),
    'OUT_FOR_DELIVERY': ('Đang đi giao / giao lại', 'Nhân viên SPX đang mang kiện hàng đi giao.'),
    'DELIVERY_FAILED': ('Giao thất bại', 'Không liên hệ được người nhận trong lần giao này.'),
    'DELIVERED': ('Giao thành công', 'Giao hàng thành công, người nhận đã xác nhận.'),
    'RETURNED': ('Hoàn hàng về shop', 'Kiện hàng đã được chuyển hoàn về kho người gửi.'),
}
SCENARIOS = {
    'success': ('Giao thành công', ['IN_TRANSIT', 'OUT_FOR_DELIVERY', 'DELIVERED']),
    'retry': ('Giao lỗi 1 lần rồi giao lại', ['IN_TRANSIT', 'OUT_FOR_DELIVERY', 'DELIVERY_FAILED', 'OUT_FOR_DELIVERY', 'DELIVERED']),
    'return': ('Giao lỗi rồi hoàn hàng', ['IN_TRANSIT', 'OUT_FOR_DELIVERY', 'DELIVERY_FAILED', 'RETURNED']),
}


def load_env(path, only=None):
    """Doc file .env (KEY=VALUE). only: chi lay cac khoa nay (dung khi doc .env cua shop)."""
    if os.path.exists(path):
        with open(path, encoding='utf8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    k, v = line.split('=', 1)
                    if only is None or k.strip() in only:
                        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def sign(secret, raw):
    return hmac.new(secret.encode('utf-8'), raw, hashlib.sha256).hexdigest()


def build_payload(code, event, location='', note='', received_by=''):
    label, default_note = EVENTS[event]
    p = {'tracking_no': code, 'carrier_status': event,
         'location': (location or 'Trung tâm khai thác SPX').strip()[:100],
         'note': (note or default_note).strip()[:255],
         'event_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    if event == 'DELIVERED':
        p['received_by'] = (received_by or 'Người nhận').strip()[:100]
    return p


def send_webhook(base_url, secret, payload, opener=urllib.request.urlopen, timeout=8):
    """Gửi sự kiện tới shop. Trả về (mã HTTP, nội dung JSON hoặc thông báo lỗi)."""
    raw = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    req = urllib.request.Request(base_url.rstrip('/') + '/api/spx/webhook', data=raw, method='POST',
                                 headers={'Content-Type': 'application/json', 'X-Signature': sign(secret, raw)})
    try:
        with opener(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode('utf-8') or '{}')
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode('utf-8') or '{}')
        except ValueError:
            return e.code, {'error': 'Phản hồi không hợp lệ từ shop.'}
    except (urllib.error.URLError, OSError) as e:
        return 0, {'error': f'Không kết nối được tới shop ({e}). Web shop đã chạy chưa?'}


class Store:
    """Kho dữ liệu JSON đơn giản của SPX giả lập (danh sách kiện và lịch sử gửi sự kiện)."""
    def __init__(self, path):
        self.path, self.lock = path, threading.Lock()

    def load(self):
        try:
            with open(self.path, encoding='utf8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {'parcels': []}

    def save(self, data):
        tmp = self.path + '.tmp'
        with open(tmp, 'w', encoding='utf8') as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)


def create_app(config=None):
    load_env(os.path.join(HERE, '.env'))
    load_env(os.path.join(os.path.dirname(HERE), '.env'), only=('SPX_WEBHOOK_SECRET',))   # dung chung bi mat voi shop neu chua cau hinh rieng
    app = Flask(__name__)
    app.config.update(SECRET_KEY=os.environ.get('SECRET_KEY') or secrets.token_hex(16),
                      SHOP_BASE_URL=os.environ.get('SHOP_BASE_URL', 'http://127.0.0.1:5000'),
                      SPX_WEBHOOK_SECRET=os.environ.get('SPX_WEBHOOK_SECRET', 'doi-chuoi-bi-mat-nay'),
                      DATA_FILE=os.path.join(HERE, 'data.json'), OPENER=urllib.request.urlopen, SCENARIO_DELAY=1.1)
    if config:
        app.config.update(config)
    store = Store(app.config['DATA_FILE'])

    def deliver(code, event, form):
        payload = build_payload(code, event, form.get('location', ''), form.get('note', ''), form.get('received_by', ''))
        status, body = send_webhook(app.config['SHOP_BASE_URL'], app.config['SPX_WEBHOOK_SECRET'], payload, app.config['OPENER'])
        ok = status == 200
        with store.lock:
            data = store.load()
            p = next((x for x in data['parcels'] if x['code'] == code), None)
            if p is None:                          # gui cho ma do nguoi dung tu nhap: SPX ghi nhan luon kien nay
                p = {'code': code, 'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'history': []}
                data['parcels'].insert(0, p)
            msg = body.get('error') or ('Shop đã nhận' if body.get('result') != 'duplicate' else 'Shop báo sự kiện trùng, bỏ qua')
            p['history'].append({'at': datetime.now().strftime('%H:%M:%S'), 'event': event, 'http': status, 'ok': ok, 'msg': msg})
            p['last'] = event if ok else p.get('last')
            store.save(data)
        return ok, msg

    @app.route('/')
    def index():
        data = store.load()
        return render_template('index.html', parcels=data['parcels'], events=EVENTS, scenarios=SCENARIOS,
                               shop=app.config['SHOP_BASE_URL'])

    @app.route('/issue', methods=['POST'])
    def issue():
        code = 'SPXVN' + ''.join(secrets.choice(ALPHABET) for _ in range(8))
        with store.lock:
            data = store.load()
            data['parcels'].insert(0, {'code': code, 'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'history': []})
            store.save(data)
        flash(f'Đã cấp mã vận đơn {code}. Nhập mã này vào ô "Bàn giao" ở trang kho của shop.', 'ok')
        return redirect(url_for('index'))

    @app.route('/send', methods=['POST'])
    def send():
        code = (request.form.get('code') or '').strip().upper()
        event = (request.form.get('event') or '').strip().upper()
        if not code or event not in EVENTS:
            flash('Hãy nhập mã vận đơn SPX và chọn sự kiện.', 'error')
        else:
            ok, msg = deliver(code, event, request.form)
            flash(f'{code} · {EVENTS[event][0]}: {msg}', 'ok' if ok else 'error')
        return redirect(url_for('index'))

    @app.route('/scenario', methods=['POST'])
    def scenario():
        code = (request.form.get('code') or '').strip().upper()
        key = request.form.get('scenario')
        if not code or key not in SCENARIOS:
            flash('Hãy chọn kiện và kịch bản.', 'error')
            return redirect(url_for('index'))
        for n, event in enumerate(SCENARIOS[key][1]):
            if n:
                time.sleep(app.config['SCENARIO_DELAY'])     # moi su kien cach nhau >= 1 giay de khong bi coi la trung
            ok, msg = deliver(code, event, request.form)
            if not ok:
                flash(f'Dừng ở bước {EVENTS[event][0]}: {msg}', 'error')
                return redirect(url_for('index'))
        flash(f'{code}: đã chạy xong kịch bản "{SCENARIOS[key][0]}".', 'ok')
        return redirect(url_for('index'))

    @app.route('/reset', methods=['POST'])
    def reset():
        with store.lock:
            store.save({'parcels': []})
        flash('Đã xóa toàn bộ dữ liệu SPX giả lập.', 'ok')
        return redirect(url_for('index'))

    return app


if __name__ == '__main__':
    create_app().run(host='127.0.0.1', port=int(os.environ.get('PORT', '5001')), debug=False)
