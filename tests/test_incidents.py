"""F08 Su co van chuyen va yeu cau boi thuong SPX (nguoi phu trach: Ngan)."""
from app import services as sv
from tests.base import Base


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
