from tests.base import Base


class TestLabelAndDashboard(Base):
    def test_label_and_dashboard_render(self):
        c = self.client('kho1')
        r = c.get('/warehouse/shipments/1/label')
        self.assertEqual(r.status_code, 200)
        body = r.get_data(as_text=True)
        self.assertIn('BS6-K7M2Q9X4TP', body)
        self.assertIn('0.84 kg', body)          # 220 g + 300 g + 320 g
        self.assertEqual(c.get('/warehouse/shipments/999/label').status_code, 404)
        self.assertEqual(c.get('/warehouse/dashboard').status_code, 200)
        self.assertEqual(c.get('/warehouse/shipments/1').status_code, 200)

    def test_label_is_staff_only(self):
        r = self.client('an').get('/warehouse/shipments/1/label')
        self.assertIn(r.status_code, (302, 403))
