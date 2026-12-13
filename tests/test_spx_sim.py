"""SPX gia lap chay doc lap goi webhook bang HTTP that, va du lieu demo phong phu (nguoi phu trach: Linh)."""
import importlib.util
import os
import threading

from werkzeug.serving import make_server

from app import services as sv
from tests.base import Base

_spec = importlib.util.spec_from_file_location('spx_sim_server', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'spx_sim', 'server.py'))
spx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(spx)   # app SPX gia lap la mot chuong trinh rieng, nap theo duong dan de khong trung ten goi 'app'


class TestSpxSimulatorStandalone(Base):
    """Chay web shop that tren mot cong va cho app SPX gia lap goi vao bang HTTP that."""
    def setUp(self):
        super().setUp()
        self.srv = make_server('127.0.0.1', 0, self.app, threaded=True)
        self.base = f'http://127.0.0.1:{self.srv.server_port}'
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.sim = spx.create_app({'TESTING': True, 'SHOP_BASE_URL': self.base, 'SPX_WEBHOOK_SECRET': 'test-secret',
                                   'DATA_FILE': os.path.join(os.path.dirname(self.url[len('sqlite:///'):]), 'spx.json'),
                                   'SCENARIO_DELAY': 1.05})

    def tearDown(self):
        self.srv.shutdown()

    def test_issue_and_scenario_over_real_http(self):
        sc = self.sim.test_client()
        sc.post('/issue')
        code = spx.Store(self.sim.config['DATA_FILE']).load()['parcels'][0]['code']
        sid, kho = self.make(3)
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': code})
        r = sc.post('/scenario', data={'code': code, 'scenario': 'retry', 'received_by': 'Nguyễn Văn An'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.status(sid), 'DELIVERED')
        self.assertEqual(self.one('SELECT attempt_count FROM shipments WHERE shipment_id = ?', sid), 1)
        self.assertEqual(self.one('SELECT received_by FROM shipments WHERE shipment_id = ?', sid), 'Nguyễn Văn An')

    def test_wrong_secret_and_unknown_code_reported(self):
        status, body = spx.send_webhook(self.base, 'sai-bi-mat', spx.build_payload('SPXVN00000000', 'IN_TRANSIT'))
        self.assertEqual(status, 401)
        status, body = spx.send_webhook(self.base, 'test-secret', spx.build_payload('SPXVN00000000', 'IN_TRANSIT'))
        self.assertEqual(status, 404)

    def test_shop_down_is_reported(self):
        status, body = spx.send_webhook('http://127.0.0.1:9', 'x', spx.build_payload('A', 'IN_TRANSIT'), timeout=1)
        self.assertEqual(status, 0)
        self.assertIn('Không kết nối', body['error'])


class TestRichDemoData(Base):
    def test_rich_seed_loads_and_pages_render(self):
        import tempfile

        import manage
        from app import create_app
        self.url = 'sqlite:///' + os.path.join(tempfile.mkdtemp(), 'rich.db')
        manage.initdb(self.url, quiet=True, rich=True)
        self.app = create_app({'TESTING': True, 'DATABASE_URL': self.url, 'SPX_WEBHOOK_SECRET': 'x', 'SECRET_KEY': 'k'})
        m = sv.monitoring(self.conn())
        self.assertEqual(m['counts'].get('FAILED'), 1)
        self.assertEqual(m['counts'].get('RETURNED'), 1)
        self.assertEqual(m['cod_diff'], 1)
        self.assertEqual(m['inc_open'], 1)
        adm = self.client('admin')
        for u in ('/admin/dashboard', '/admin/cod?f=diff', '/admin/incidents', '/admin/shipments'):
            self.assertEqual(adm.get(u).status_code, 200, u)
        self.assertEqual(self.client('kho1').get('/warehouse/dashboard').status_code, 200)
