"""Phi giao hang theo can nang/vung, su co van chuyen va app SPX gia lap doc lap."""
import os
import threading
import urllib.request

from werkzeug.serving import make_server

from app import services as sv
from tests.base import Base

import importlib.util   # noqa: E402

_spec = importlib.util.spec_from_file_location('spx_sim_server', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'spx_sim', 'server.py'))
spx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(spx)   # app SPX gia lap la mot chuong trinh rieng, nap theo duong dan de khong trung ten goi 'app'


class TestFeeQuote(Base):
    def test_zones_and_weight_steps(self):
        q = sv.quote_fee
        self.assertEqual(q('Tiêu chuẩn', 'TP.HCM', 500), 18000)
        self.assertEqual(q('Tiêu chuẩn', 'tp hcm', 501), 22000)      # chuan hoa ten tinh, tron len moi 500 g
        self.assertEqual(q('Tiêu chuẩn', 'Đà Nẵng', 500), 25000)
        self.assertEqual(q('Nhanh', 'Đà Nẵng', 1500), 47000 + 2 * 6000)

    def test_rejects_bad_input(self):
        for args in (('Siêu tốc', 'TP.HCM', 100), ('Nhanh', 'TP.HCM', 0), ('Nhanh', 'TP.HCM', sv.MAX_WEIGHT_G + 1)):
            with self.assertRaises(sv.RuleError):
                sv.quote_fee(*args)

    def test_checkout_charges_server_side_fee(self):
        c = self.client('an')
        r = self.post(c, '/customer/checkout', {'qty_1': '1', 'qty_4': '1', 'name': 'An', 'phone': '0901234567', 'street': '1 A',
                                                'ward': 'P1', 'province': 'Hà Nội', 'service': 'Nhanh', 'payment_method': 'COD',
                                                'shipping_fee': '1'})     # gia tri phi do client gui bi bo qua
        self.assertEqual(r.status_code, 302)
        # sach 1 (220 g) + sach 4 (700 g) = 920 g -> 2 moc 500 g, lien tinh, goi Nhanh
        self.assertEqual(self.one('SELECT shipping_fee FROM orders ORDER BY order_id DESC LIMIT 1'), 47000 + 6000)

    def test_checkout_rejects_too_heavy(self):
        c = self.client('an')
        self.post(c, '/customer/checkout', {'qty_4': '40', 'name': 'An', 'phone': '0901234567', 'street': '1 A', 'ward': 'P1',
                                            'province': 'TP.HCM', 'service': 'Tiêu chuẩn', 'payment_method': 'COD'})
        self.assertIn('tách', self.flashes(c))
        self.assertEqual(self.one('SELECT COUNT(*) FROM orders'), 5)


class TestIncidents(Base):
    def _setup(self):
        sid, kho = self.ship(3, 'SPXVN55550001')
        return sid, kho

    def test_full_flow_with_compensation(self):
        sid, kho = self._setup()
        adm = self.client('admin')
        self.post(kho, f'/warehouse/shipments/{sid}/incident', {'kind': 'LOST', 'description': 'SPX mất kiện', 'claim_amount': '497000'})
        iid = self.one('SELECT incident_id FROM incidents WHERE shipment_id = ?', sid)
        self.assertEqual(self.one('SELECT status FROM incidents WHERE incident_id = ?', iid), 'OPEN')
        # khach duoc bao va trang tra cuu doi thong diep, nhung dong nhat ky la noi bo
        self.assertEqual(self.one("SELECT COUNT(*) FROM notifications WHERE shipment_id = ? AND message LIKE '%sự cố%'", sid), 1)
        track = self.client().get(f"/track?code={self.one('SELECT tracking_code FROM shipments WHERE shipment_id = ?', sid)}").get_data(as_text=True)
        self.assertIn('Shop đang làm việc với SPX', track)
        self.assertNotIn('SPX mất kiện', track)
        # khong cho resolve khi chua gui yeu cau
        self.post(adm, f'/admin/incidents/{iid}/resolve', {'outcome': 'RESOLVED', 'compensation': '1'})
        self.assertEqual(self.one('SELECT status FROM incidents WHERE incident_id = ?', iid), 'OPEN')
        self.post(adm, f'/admin/incidents/{iid}/claim')
        self.post(adm, f'/admin/incidents/{iid}/resolve', {'outcome': 'RESOLVED', 'compensation': '600000'})   # vuot muc yeu cau
        self.assertEqual(self.one('SELECT status FROM incidents WHERE incident_id = ?', iid), 'CLAIMED')
        self.post(adm, f'/admin/incidents/{iid}/resolve', {'outcome': 'RESOLVED', 'compensation': '450000'})
        self.assertEqual(self.one('SELECT status FROM incidents WHERE incident_id = ?', iid), 'RESOLVED')
        self.assertEqual(self.one('SELECT compensation FROM incidents WHERE incident_id = ?', iid), 450000)
        self.assertEqual(adm.get('/admin/incidents').status_code, 200)
        self.assertEqual(adm.get(f'/admin/shipments/{sid}').status_code, 200)

    def test_reject_requires_note_and_single_open(self):
        sid, kho = self._setup()
        adm = self.client('admin')
        self.post(kho, f'/warehouse/shipments/{sid}/incident', {'kind': 'DAMAGED', 'description': 'Rách bìa', 'claim_amount': '100000'})
        self.post(kho, f'/warehouse/shipments/{sid}/incident', {'kind': 'LOST', 'description': 'Trùng', 'claim_amount': '0'})
        self.assertEqual(self.one('SELECT COUNT(*) FROM incidents'), 1)
        iid = self.one('SELECT incident_id FROM incidents')
        self.post(adm, f'/admin/incidents/{iid}/claim')
        self.post(adm, f'/admin/incidents/{iid}/resolve', {'outcome': 'REJECTED', 'note': ''})
        self.assertEqual(self.one('SELECT status FROM incidents'), 'CLAIMED')
        self.post(adm, f'/admin/incidents/{iid}/resolve', {'outcome': 'REJECTED', 'note': 'SPX cho rằng do đóng gói'})
        self.assertEqual(self.one('SELECT status FROM incidents'), 'REJECTED')

    def test_rules_and_permissions(self):
        sid, kho = self.make(3)                      # van don chua ban giao
        self.post(kho, f'/warehouse/shipments/{sid}/incident', {'kind': 'LOST', 'description': 'x', 'claim_amount': '0'})
        self.assertEqual(self.one('SELECT COUNT(*) FROM incidents'), 0)
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': 'SPXVN55550002'})
        self.post(kho, f'/warehouse/shipments/{sid}/incident', {'kind': 'LOST', 'description': 'x', 'claim_amount': '999999999'})
        self.assertEqual(self.one('SELECT COUNT(*) FROM incidents'), 0)       # vuot gia tri don
        self.assertEqual(self.post(self.client('an'), f'/warehouse/shipments/{sid}/incident', {'kind': 'LOST'}).status_code, 403)
        self.assertEqual(self.client('kho1').get('/admin/incidents').status_code, 403)

    def test_lost_shipment_not_in_late_alert(self):
        sid, kho = self._setup()
        c = self.conn()
        c.execute('UPDATE shipments SET handed_over_at = ? WHERE shipment_id = ?', ('2026-01-01 08:00:00', sid))
        c.close()
        self.assertTrue(any(s['shipment_id'] == sid for s in sv.monitoring(self.conn())['late']))
        self.post(kho, f'/warehouse/shipments/{sid}/incident', {'kind': 'LOST', 'description': 'mất', 'claim_amount': '0'})
        self.assertFalse(any(s['shipment_id'] == sid for s in sv.monitoring(self.conn())['late']))
        self.assertEqual(sv.monitoring(self.conn())['inc_open'], 1)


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


class TestShippingQuoteApiAndUi(Base):
    def test_quote_api(self):
        c = self.client()
        d = c.get('/api/shipping/quote?province=H%C3%A0+N%E1%BB%99i&weight_g=920').get_json()
        self.assertEqual(d['fees'], {'Tiêu chuẩn': 25000 + 4000, 'Nhanh': 47000 + 6000})
        self.assertEqual(c.get('/api/shipping/quote?province=x&weight_g=abc').status_code, 400)
        self.assertEqual(c.get('/api/shipping/quote?weight_g=100').status_code, 400)
        self.assertEqual(c.get('/api/shipping/quote?province=x&weight_g=99999').status_code, 422)

    def test_notifications_page_uses_wrapping_cards(self):
        html = self.client('an').get('/customer/notifications').get_data(as_text=True)
        self.assertIn('class="notif', html)

    def test_warehouse_nav_links_to_spx_sim(self):
        html = self.client('kho1').get('/warehouse/dashboard').get_data(as_text=True)
        self.assertIn('SPX giả lập', html)
        self.assertIn('127.0.0.1:5001', html)
