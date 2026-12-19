"""Trang kho: bang dieu khien, chi tiet van don, quyen truy cap (nguoi phu trach: An)."""
from tests.base import Base


class TestWarehousePages(Base):
    def test_dashboard_and_detail_render(self):
        c = self.client('kho1')
        self.assertEqual(c.get('/warehouse/dashboard').status_code, 200)
        self.assertEqual(c.get('/warehouse/shipments/1').status_code, 200)
        self.assertEqual(c.get('/warehouse/shipments/999').status_code, 404)

    def test_staff_only(self):
        self.assertIn(self.client('an').get('/warehouse/dashboard').status_code, (302, 403))
        self.assertIn(self.client('an').get('/warehouse/shipments/1').status_code, (302, 403))

    def test_label_printing_was_removed(self):
        c = self.client('kho1')
        self.assertEqual(c.get('/warehouse/shipments/1/label').status_code, 404)
        self.assertEqual(c.get('/warehouse/labels').status_code, 404)
        html = c.get('/warehouse/shipments/1').get_data(as_text=True) + c.get('/warehouse/dashboard').get_data(as_text=True)
        self.assertNotIn('In phiếu', html)
