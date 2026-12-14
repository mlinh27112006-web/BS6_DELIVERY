"""Giao dien chung: the thong bao, lien ket SPX gia lap tren menu kho (nguoi phu trach: Ngan)."""
from tests.base import Base


class TestUi(Base):
    def test_notifications_page_uses_wrapping_cards(self):
        html = self.client('an').get('/customer/notifications').get_data(as_text=True)
        self.assertIn('class="notif', html)

    def test_warehouse_nav_links_to_spx_sim(self):
        html = self.client('kho1').get('/warehouse/dashboard').get_data(as_text=True)
        self.assertIn('SPX giả lập', html)
        self.assertIn('127.0.0.1:5001', html)
