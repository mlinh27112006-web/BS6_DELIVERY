"""Giao dien chung: the thong bao, lien ket SPX gia lap tren menu kho (nguoi phu trach: Ngan)."""
from tests.base import Base


class TestUi(Base):
    def test_notifications_page_uses_wrapping_cards(self):
        html = self.client('an').get('/customer/notifications').get_data(as_text=True)
        self.assertIn('class="notif', html)

    def test_warehouse_nav_links_to_spx_sim(self):
        html = self.client('kho1').get('/warehouse/dashboard').get_data(as_text=True)
        self.assertIn('SPX giả lập', html)
        self.assertIn('/spx/', html)

    def test_customer_session_does_not_block_staff_login(self):
        c = self.client('an')                                   # dang nhap khach hang, khong xoa tab
        r = c.get('/staff/login')
        self.assertEqual(r.status_code, 200)                    # van thay form noi bo, khong bi day ve cong khach
        r = self.post(c, '/staff/login', {'username': 'kho1', 'password': 'demo123'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(c.get('/warehouse/dashboard').status_code, 200)   # da chuyen sang nhan vien kho
        self.assertEqual(c.get('/customer/orders').status_code, 403)       # phien khach cu da bi thay the

    def test_staff_session_does_not_block_customer_login(self):
        c = self.client('kho1')
        r = c.get('/login')
        self.assertEqual(r.status_code, 200)
        self.post(c, '/login', {'username': 'an', 'password': 'demo123'})
        self.assertEqual(c.get('/customer/orders').status_code, 200)

    def test_same_portal_still_redirects_home(self):
        self.assertEqual(self.client('an').get('/login').status_code, 302)
        self.assertEqual(self.client('admin').get('/staff/login').status_code, 302)

    def test_no_placeholder_hints_in_forms(self):
        for url in ('/login', '/staff/login', '/register', '/track'):
            self.assertNotIn('placeholder=', self.client().get(url).get_data(as_text=True), url)
        self.assertNotIn('placeholder=', self.client('an').get('/customer/checkout').get_data(as_text=True))

    def test_other_open_tab_still_works_after_login_in_this_tab(self):
        a = self.client()
        import re
        page = a.get('/login').get_data(as_text=True)            # tab A mo san trang dang nhap, giu ma CSRF cu
        token = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
        self.post(a, '/staff/login', {'username': 'kho1', 'password': 'demo123'})   # tab B dang nhap noi bo
        r = a.post('/login', data={'username': 'an', 'password': 'demo123', 'csrf': token})
        self.assertEqual(r.status_code, 302)                     # tab A van gui duoc, khong con loi 400
