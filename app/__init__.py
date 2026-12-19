import os
import secrets
from datetime import datetime

from flask import Flask, abort, g, render_template, request, session

from . import db as dbm
from . import security, services as sv
from .services import STATUS_VI, money


def load_env_file(path):
    """Doc file .env don gian (KEY=VALUE) de khong can them thu vien."""
    if os.path.exists(path):
        for line in open(path, encoding='utf8'):
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def create_app(config=None):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    load_env_file(os.path.join(root, '.env'))
    app = Flask(__name__)
    app.config.update(
        DATABASE_URL=os.environ.get('DATABASE_URL', 'postgresql://postgres:postgres@localhost:5432/bookshop_bs6'),
        SECRET_KEY=os.environ.get('SECRET_KEY') or secrets.token_hex(16),
        SPX_WEBHOOK_SECRET=os.environ.get('SPX_WEBHOOK_SECRET', 'doi-chuoi-bi-mat-nay'),
        # Thong tin nguoi gui in tren phieu giao hang (dat trong .env)
        SHOP_NAME=os.environ.get('SHOP_NAME', 'BookShop'),
        SHOP_PHONE=os.environ.get('SHOP_PHONE', ''),
        SHOP_PROVINCE=os.environ.get('SHOP_PROVINCE', 'TP.HCM'),   # dung de uoc tinh ngay giao noi tinh / lien tinh
        # ten cookie rieng: tren 127.0.0.1 cac ung dung Flask khac (cung ten 'session') se khong ghi de phien dang nhap cua shop
        SESSION_COOKIE_NAME='bs6_session',
        SPX_TRACK_URL='https://spx.vn/track',                        # trang tra cuu chinh thuc cua SPX
        # DEMO_MODE mac dinh BAT (do an/demo): hien SPX gia lap + nut tao ma SPX demo. Chay that thi dat DEMO_MODE=0 trong .env.
        DEMO_MODE=os.environ.get('DEMO_MODE', '1').lower() in ('1', 'true', 'yes'),
    )
    if config:
        app.config.update(config)

    def get_db():
        if 'db' not in g:
            g.db = dbm.connect(app.config['DATABASE_URL'])
        return g.db

    app.get_db = get_db

    @app.teardown_appcontext
    def close_db(_exc):
        d = g.pop('db', None)
        if d is not None:
            d.close()

    @app.before_request
    def load_user_and_csrf():
        g.user = None
        uid = session.get('uid')
        if uid:
            g.user = get_db().execute('SELECT * FROM users WHERE user_id = ?', (uid,)).fetchone()
        session.setdefault('csrf', secrets.token_hex(16))
        if request.method == 'POST' and request.endpoint not in ('api.spx_webhook', 'spx.api_create_order') and not security.csrf_ok():
            abort(400, 'Thiếu hoặc sai mã CSRF.')

    app.jinja_env.globals['code_of'] = lambda s: (s['carrier_tracking_no'] or s['tracking_code']) if s else ''

    @app.context_processor
    def inject():
        n = 0
        if g.get('user') and g.user['role'] == 'CUSTOMER':
            n = sv.unread_count(get_db(), g.user)
        cfg = app.config
        shop = dict(name=cfg['SHOP_NAME'], phone=cfg['SHOP_PHONE'])
        return dict(me=g.get('user'), csrf=session.get('csrf', ''), STATUS_VI=STATUS_VI, money=money, unread=n,
                    shop=shop, demo_mode=cfg['DEMO_MODE'], spx_track_url=cfg['SPX_TRACK_URL'],
                    event_label=sv.event_label, age_hours=sv.age_hours,
                    INCIDENT_KINDS=sv.INCIDENT_KINDS, INCIDENT_STATUS_VI=sv.INCIDENT_STATUS_VI)

    def _fmt(v, f):
        if not v:
            return '—'
        try:
            return datetime.strptime(str(v)[:19], '%Y-%m-%d %H:%M:%S').strftime(f)
        except ValueError:
            try:
                return datetime.strptime(str(v)[:10], '%Y-%m-%d').strftime('%d/%m/%Y')
            except ValueError:
                return str(v)

    app.jinja_env.filters['vdt'] = lambda v: _fmt(v, '%H:%M %d/%m/%Y')
    app.jinja_env.filters['vday'] = lambda v: _fmt(v, '%d/%m/%Y')
    app.jinja_env.filters['vtime'] = lambda v: _fmt(v, '%H:%M')
    app.jinja_env.filters['ago'] = sv.age_text

    @app.errorhandler(403)
    def e403(_e):
        return (
            render_template(
                'public/error.html',
                code=403,
                msg='Bạn không có quyền truy cập trang của vai trò khác.',
            ),
            403,
        )

    @app.errorhandler(404)
    def e404(_e):
        return render_template('public/error.html', code=404, msg='Không tìm thấy trang hoặc dữ liệu.'), 404

    @app.errorhandler(400)
    def e400(e):
        return (
            render_template(
                'public/error.html',
                code=400,
                msg=getattr(e, 'description', 'Yêu cầu không hợp lệ.'),
            ),
            400,
        )

    @app.errorhandler(500)
    def e500(_e):
        msg = 'Hệ thống gặp lỗi khi xử lý. Nếu vừa cập nhật mã nguồn, hãy chạy "python manage.py upgradedb" rồi tải lại trang.'
        try:
            return render_template('public/error.html', code=500, msg=msg), 500
        except Exception:      # chinh CSDL hong thi trang loi co ngu canh cung co the hong: tra trang thuan
            return f'<h1>500</h1><p>{msg}</p>', 500

    from .views_admin import bp as bp_admin
    from .views_api import bp as bp_api
    from .views_customer import bp as bp_customer
    from .views_public import bp as bp_public
    from .views_spx import bp as bp_spx
    from .views_warehouse import bp as bp_warehouse
    from . import views_incidents  # noqa: F401  (gan route F08 vao blueprint admin va warehouse truoc khi dang ky)

    app.register_blueprint(bp_public)
    app.register_blueprint(bp_customer)
    app.register_blueprint(bp_warehouse)
    app.register_blueprint(bp_admin)
    app.register_blueprint(bp_api)
    app.register_blueprint(bp_spx)
    if app.config.get('AUTO_UPGRADE_DB', True):       # CSDL tao tu ban cu tu duoc them bang moi, khong mat du lieu
        try:
            conn = dbm.connect(app.config['DATABASE_URL'])
            dbm.apply_upgrades(conn, os.path.join(root, 'sql', 'pg'))
            conn.close()
        except Exception as e:      # chua co CSDL (chua initdb) hoac khong ket noi duoc: bo qua, loi that se hien khi dung
            print('Canh bao: khong tu nang cap duoc CSDL:', str(e).strip()[:120])
    if os.environ.get('FLASK_RUN_FROM_CLI') == 'true' and os.environ.get('WERKZEUG_RUN_MAIN') != 'true':
        print('=' * 64)
        print('  HE THONG GIAO HANG BS6 DA KHOI DONG:')
        print('  - Cong Khach hang (Dang nhap / Dang ky): http://127.0.0.1:5000/login')
        print('  - Cong Nhan vien & Quan tri (Noi bo):    http://127.0.0.1:5000/staff/login')
        print('  - Tra cuu van don cong khai:             http://127.0.0.1:5000/track')
        print('=' * 64)
    return app
