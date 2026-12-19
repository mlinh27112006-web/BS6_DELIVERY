"""SPX gia lap nam ngay trong web (/spx/), lay thang van don va goi webhook co chu ky; nang cap CSDL tu dong;
cookie phien rieng; du lieu demo phong phu (nguoi phu trach: Linh)."""
import os
import tempfile

import hashlib
import hmac
import json
import re

from app import create_app, services as sv, views_spx
from app import db as dbm
from tests.base import Base


class TestSpxInApp(Base):
    def _anon(self):
        c = self.client()
        c.get('/spx/')                      # tao phien va ma CSRF
        return c

    def _step(self, c, sid, event, **extra):
        return self.post(c, '/spx/step', dict({'shipment_id': sid, 'event': event}, **extra))

    def test_lists_only_sent_shipments(self):
        sid, _ = self.make(3)                                     # moi tao, chua gui cho SPX
        self.assertEqual(self._anon().get('/spx/').status_code, 200)
        self.assertNotIn('SPXVN55550003', self._anon().get('/spx/').get_data(as_text=True))
        self.post(self.client('kho1'), f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': 'SPXVN55550003'})
        html = self._anon().get('/spx/').get_data(as_text=True)
        self.assertIn('SPXVN55550003', html)
        self.assertIn('SPX đã nhận kiện', html)

    def test_page_has_no_free_text_event_or_location_inputs(self):
        self.ship(3, 'SPXVN55550009')
        html = self._anon().get('/spx/').get_data(as_text=True)
        for gone in ('name="location"', 'name="received_by"', 'name="scenario"', 'Chạy kịch bản'):
            self.assertNotIn(gone, html)

    @staticmethod
    def _card(html, code):
        # mot the kien: tu \"<div class=\"card\">\" chua ma kien den the ke tiep (du lieu mau con kien khac o cung trang)
        return next(b for b in html.split('<div class="card">')[1:] if code in b)

    def test_only_the_next_valid_step_is_offered(self):
        sid, _ = self.ship(3, 'SPXVN55550004')
        c = self._anon()
        card = lambda: self._card(c.get('/spx/').get_data(as_text=True), 'SPXVN55550004')
        h = card()
        self.assertIn('Chuyển đến trung tâm khai thác', h)
        self.assertNotIn('Giao thành công', h)
        self._step(c, sid, 'IN_TRANSIT')
        h = card()
        self.assertIn('Đưa đi giao', h)
        self.assertNotIn('Chuyển đến trung tâm khai thác', h)
        self._step(c, sid, 'OUT_FOR_DELIVERY')
        h = card()
        self.assertIn('Giao thành công', h)
        self.assertIn('Lý do giao thất bại', h)

    def test_cannot_skip_steps(self):
        sid, _ = self.ship(3, 'SPXVN55550010')
        c = self._anon()
        self._step(c, sid, 'DELIVERED')                           # nhay coc: chua trung chuyen, chua di giao
        self.assertIn('không hợp lệ', self.flashes(c))
        self.assertEqual(self.status(sid), 'SHIPPING')
        self._step(c, sid, 'KHONG_CO')
        self.assertIn('không hợp lệ', self.flashes(c))

    def test_failed_delivery_needs_a_reason_then_retry_then_success(self):
        sid, _ = self.ship(3, 'SPXVN55550005')
        c = self._anon()
        self._step(c, sid, 'IN_TRANSIT'); self._step(c, sid, 'OUT_FOR_DELIVERY')
        self._step(c, sid, 'DELIVERY_FAILED', reason='tuy y')
        self.assertIn('lý do', self.flashes(c))
        self.assertEqual(self.status(sid), 'SHIPPING')
        self._step(c, sid, 'DELIVERY_FAILED', reason='Khách vắng nhà')
        self.assertEqual(self.status(sid), 'FAILED')
        self.assertEqual(self.one('SELECT attempt_count FROM shipments WHERE shipment_id = ?', sid), 1)
        self.assertIn('Giao lại', c.get('/spx/').get_data(as_text=True))
        self._step(c, sid, 'OUT_FOR_DELIVERY')
        self._step(c, sid, 'DELIVERED')
        self.assertEqual(self.status(sid), 'DELIVERED')
        self.assertEqual(self.one('SELECT received_by FROM shipments WHERE shipment_id = ?', sid), self.one('SELECT receiver_name FROM shipments WHERE shipment_id = ?', sid))
        self.assertIn('Đã kết thúc', c.get('/spx/').get_data(as_text=True))

    def test_failed_then_return_to_shop(self):
        sid, _ = self.ship(2, 'SPXVN55550006')
        c = self._anon()
        for ev, extra in (('IN_TRANSIT', {}), ('OUT_FOR_DELIVERY', {}), ('DELIVERY_FAILED', {'reason': 'Không liên hệ được người nhận'}), ('RETURNED', {})):
            self._step(c, sid, ev, **extra)
        self.assertEqual(self.status(sid), 'RETURNED')

    def test_requires_csrf_and_demo_mode(self):
        sid, _ = self.ship(3, 'SPXVN55550008')
        self.assertEqual(self.client().post('/spx/step', data={'shipment_id': sid, 'event': 'IN_TRANSIT'}).status_code, 400)
        self.app.config['DEMO_MODE'] = False
        self.assertEqual(self.client().get('/spx/').status_code, 404)

    def test_warehouse_menu_links_to_in_app_simulator(self):
        html = self.client('kho1').get('/warehouse/dashboard').get_data(as_text=True)
        self.assertIn('href="/spx/"', html)


class TestSpxCreateOrder(Base):
    """Kho 'gui don cho SPX' va nhan ma van don tu SPX (nhu GHN/GHTK), khong go ma bang tay."""

    def _code(self, sid):
        return self.one('SELECT carrier_tracking_no FROM shipments WHERE shipment_id = ?', sid)

    def test_handover_without_typing_a_code(self):
        sid, kho = self.make(3)
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {})
        self.assertEqual(self.status(sid), 'SHIPPING')
        self.assertRegex(self._code(sid), r'^SPXVN[A-Z2-9]{8}$')
        self.assertIn('Đã gửi đơn cho SPX', self.flashes(kho))
        tracking = self.one('SELECT tracking_code FROM shipments WHERE shipment_id = ?', sid)
        self.assertEqual(self._code(sid), views_spx.issue_tracking_no(self.app.config['SPX_WEBHOOK_SECRET'], tracking))

    def test_manual_code_is_still_accepted_as_fallback(self):
        sid, kho = self.make(3)
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': 'spxvn12345678'})
        self.assertEqual(self._code(sid), 'SPXVN12345678')

    def test_without_spx_connection_nothing_changes(self):
        sid, kho = self.make(3)
        self.app.config['DEMO_MODE'] = False
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {})
        self.assertEqual(self.status(sid), 'PREPARING')
        self.assertIn('Chưa cấu hình kết nối API SPX', self.flashes(kho))

    def test_create_order_api_is_signed_and_idempotent(self):
        c = self.client()
        body = json.dumps({'client_order_code': 'BS6-ABC', 'receiver_name': 'An', 'receiver_phone': '0901234567',
                           'to_address': '1 A, P1, TP.HCM', 'cod_amount': 0}).encode()
        sig = hmac.new(self.app.config['SPX_WEBHOOK_SECRET'].encode(), body, hashlib.sha256).hexdigest()
        self.assertEqual(c.post('/spx/api/v1/orders', data=body, headers={'X-Signature': 'sai'}).status_code, 401)
        r1 = c.post('/spx/api/v1/orders', data=body, headers={'X-Signature': sig}).get_json()
        r2 = c.post('/spx/api/v1/orders', data=body, headers={'X-Signature': sig}).get_json()
        self.assertTrue(r1['success'])
        self.assertEqual(r1['data']['tracking_no'], r2['data']['tracking_no'])       # dang lai cung don: khong sinh ma moi
        bad = json.dumps({'client_order_code': 'X'}).encode()
        bsig = hmac.new(self.app.config['SPX_WEBHOOK_SECRET'].encode(), bad, hashlib.sha256).hexdigest()
        self.assertEqual(c.post('/spx/api/v1/orders', data=bad, headers={'X-Signature': bsig}).status_code, 400)

    def test_customer_sees_one_tracking_code_and_can_look_up_by_it(self):
        sid, kho = self.make(3)
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {})
        carrier = self._code(sid)
        internal = self.one('SELECT tracking_code FROM shipments WHERE shipment_id = ?', sid)
        html = self.client().get(f'/track?code={carrier}').get_data(as_text=True)
        self.assertIn(carrier, html)
        self.assertNotIn(internal, html)                                              # ma noi bo cua shop khong lo ra cho khach
        self.assertNotIn('Mã vận đơn SPX', html)
        self.assertIn(carrier, self.client().get(f'/track?code={internal}').get_data(as_text=True))   # tra bang ma cu van duoc
        staff = self.client('kho1').get(f'/warehouse/shipments/{sid}').get_data(as_text=True)
        self.assertIn(internal, staff)                                                # nhan vien thay ca hai ma


class TestPlatformRobustness(Base):
    def test_session_cookie_has_its_own_name(self):
        c = self.client('an')
        names = [ck.key for ck in c._cookies.values()] if hasattr(c, '_cookies') else []
        self.assertIn('bs6_session', names)
        self.assertNotIn('session', names)

    def test_old_database_is_upgraded_on_startup(self):
        conn = self.conn()
        conn.execute('DROP TABLE incidents')
        conn.close()
        create_app({'TESTING': True, 'DATABASE_URL': self.url, 'SPX_WEBHOOK_SECRET': 'x', 'SECRET_KEY': 'k'})
        self.assertEqual(self.one('SELECT COUNT(*) FROM incidents'), 0)          # bang duoc tao lai, trang chi tiet khong con loi 500
        sid, kho = self.make(3)
        self.assertEqual(kho.get(f'/warehouse/shipments/{sid}').status_code, 200)

    def test_upgrade_is_idempotent(self):
        conn = self.conn()
        dbm.apply_upgrades(conn, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sql', 'pg'))
        dbm.apply_upgrades(conn, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sql', 'pg'))
        conn.close()

    def test_friendly_500_page(self):
        @self.app.route('/_boom')
        def _boom():
            raise RuntimeError('x')
        self.app.config['PROPAGATE_EXCEPTIONS'] = False
        r = self.client().get('/_boom')
        self.assertEqual(r.status_code, 500)
        self.assertIn('upgradedb', r.get_data(as_text=True))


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
