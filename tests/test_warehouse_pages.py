"""Trang kho: bang dieu khien, chi tiet van don, in phieu A6, gui hang loat SPX, bien ban ban giao (nguoi phu trach: An)."""
from tests.base import Base


class TestWarehousePages(Base):
    def test_dashboard_and_detail_render(self):
        c = self.client('kho1')
        self.assertEqual(c.get('/warehouse/dashboard').status_code, 200)
        self.assertEqual(c.get('/warehouse/shipments/1').status_code, 200)
        self.assertEqual(c.get('/warehouse/shipments/999').status_code, 404)

    def test_staff_only(self):
        for url in ('/warehouse/dashboard', '/warehouse/shipments/1', '/warehouse/labels', '/warehouse/manifest'):
            self.assertIn(self.client('an').get(url).status_code, (302, 403), url)

    def test_a6_labels_and_manifest_render(self):
        c = self.client('kho1')
        r1 = c.get('/warehouse/shipments/1/label')
        self.assertEqual(r1.status_code, 200)
        html1 = r1.get_data(as_text=True)
        self.assertIn('svg class="bc"', html1)
        self.assertIn('BS6-K7M2Q9X4TP', html1)

        r_batch = c.get('/warehouse/labels?ids=1')
        self.assertEqual(r_batch.status_code, 200)
        self.assertIn('In 1 phiếu A6', r_batch.get_data(as_text=True))

        r_man = c.get('/warehouse/manifest')
        self.assertEqual(r_man.status_code, 200)
        self.assertIn('Biên bản bàn giao cho SPX Express', r_man.get_data(as_text=True))

    def test_batch_handover_to_spx(self):
        sid1, kho = self.make(2)
        sid2, _ = self.make(3, kho)
        r = self.post(kho, '/warehouse/shipments/handover-batch', {'sid': [str(sid1), str(sid2)]})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.status(sid1), 'SHIPPING')
        self.assertEqual(self.status(sid2), 'SHIPPING')
        self.assertIn('Đã gửi 2 vận đơn cho SPX', self.flashes(kho))
        # Bien ban ban giao phai hien thi ca 2 kien vua gui SPX
        man_html = kho.get('/warehouse/manifest').get_data(as_text=True)
        self.assertIn(self.one('SELECT carrier_tracking_no FROM shipments WHERE shipment_id = ?', sid1), man_html)
        self.assertIn(self.one('SELECT carrier_tracking_no FROM shipments WHERE shipment_id = ?', sid2), man_html)
