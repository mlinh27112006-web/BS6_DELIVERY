"""F07 Bao phi giao hang theo can nang va vung (nguoi phu trach: An)."""
from app import services as sv
from tests.base import Base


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


class TestShippingQuoteApiAndUi(Base):
    def test_quote_api(self):
        c = self.client()
        d = c.get('/api/shipping/quote?province=H%C3%A0+N%E1%BB%99i&weight_g=920').get_json()
        self.assertEqual(d['fees'], {'Tiêu chuẩn': 25000 + 4000, 'Nhanh': 47000 + 6000})
        self.assertEqual(c.get('/api/shipping/quote?province=x&weight_g=abc').status_code, 400)
        self.assertEqual(c.get('/api/shipping/quote?weight_g=100').status_code, 400)
        self.assertEqual(c.get('/api/shipping/quote?province=x&weight_g=99999').status_code, 422)
