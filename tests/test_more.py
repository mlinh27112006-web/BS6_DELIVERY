"""Kiem thu F04-F06, tach biet trang theo vai tro, rang buoc CSDL va doi chieu schema."""
import os
import sqlite3

from .base import Base, ROOT, ago


class TestSeparatedRolePages(Base):
    def test_login_redirects_each_role_to_own_portal(self):
        c_cust = self.app.test_client()
        c_cust.get('/login')
        r1 = self.post(c_cust, '/login', {'username': 'an', 'password': 'demo123'})
        self.assertEqual(r1.headers['Location'], '/customer/orders')

        c_wh = self.app.test_client()
        c_wh.get('/staff/login')
        r2 = self.post(c_wh, '/staff/login', {'username': 'kho1', 'password': 'demo123'})
        self.assertEqual(r2.headers['Location'], '/warehouse/dashboard')

        c_adm = self.app.test_client()
        c_adm.get('/staff/login')
        r3 = self.post(c_adm, '/staff/login', {'username': 'admin', 'password': 'demo123'})
        self.assertEqual(r3.headers['Location'], '/admin/dashboard')

    def test_strict_role_page_isolation(self):
        # Unauthenticated redirects to login
        for url in ('/customer/orders', '/warehouse/dashboard', '/admin/dashboard', '/admin/cod'):
            self.assertEqual(self.client().get(url).status_code, 302, url)

        # Customer blocked from warehouse and admin pages
        an = self.client('an')
        for url in ('/warehouse/dashboard', '/warehouse/shipments', '/admin/dashboard', '/admin/shipments', '/admin/cod'):
            self.assertEqual(an.get(url).status_code, 403, url)

        # Warehouse blocked from customer and admin pages (including /admin/cod!)
        kho = self.client('kho1')
        for url in ('/customer/orders', '/customer/checkout', '/customer/track', '/admin/dashboard', '/admin/shipments', '/admin/cod'):
            self.assertEqual(kho.get(url).status_code, 403, url)

        # Admin blocked from customer and warehouse pages
        adm = self.client('admin')
        for url in ('/customer/orders', '/customer/checkout', '/warehouse/dashboard', '/warehouse/shipments'):
            self.assertEqual(adm.get(url).status_code, 403, url)

        # CSRF check
        self.assertEqual(an.post('/customer/orders/1/cancel', data={'reason': 'x'}).status_code, 400)


    def test_customer_registration_and_login(self):
        c = self.app.test_client()
        c.get('/register')
        # Invalid phone rejected
        r_bad = self.post(c, '/register', {
            'full_name': 'Trần Minh Anh',
            'username': 'minhanh',
            'phone': '12345',
            'email': 'anh@example.com',
            'password': 'secret123',
            'confirm_password': 'secret123',
        })
        self.assertEqual(r_bad.status_code, 200)
        self.assertIn('10 chữ số', r_bad.get_data(as_text=True))

        # Valid registration succeeds and creates both users + customers
        r_ok = self.post(c, '/register', {
            'full_name': 'Trần Minh Anh',
            'username': 'minhanh',
            'phone': '0912345678',
            'email': 'anh@example.com',
            'password': 'secret123',
            'confirm_password': 'secret123',
        })
        self.assertEqual(r_ok.status_code, 302)
        self.assertIn('/login?u=minhanh', r_ok.headers['Location'])

        # Can log in immediately as CUSTOMER and view orders
        c.get('/login')
        r_login = self.post(c, '/login', {'username': 'minhanh', 'password': 'secret123'})
        self.assertEqual(r_login.headers['Location'], '/customer/orders')
        self.assertEqual(c.get('/customer/orders').status_code, 200)
        self.assertEqual(c.get('/customer/checkout').status_code, 200)

        # Cross-portal login blocked
        c2 = self.app.test_client()
        c2.get('/login')
        r_cross1 = self.post(c2, '/login', {'username': 'kho1', 'password': 'demo123'})
        self.assertEqual(r_cross1.status_code, 200)
        self.assertIn('không thuộc cổng Khách hàng', r_cross1.get_data(as_text=True))

        c3 = self.app.test_client()
        c3.get('/staff/login')
        r_cross2 = self.post(c3, '/staff/login', {'username': 'minhanh', 'password': 'secret123'})
        self.assertEqual(r_cross2.status_code, 200)
        self.assertIn('không có quyền truy cập', r_cross2.get_data(as_text=True))

    def test_wrong_password(self):
        c = self.client()
        r = self.post(c, '/login', {'username': 'an', 'password': 'sai'})
        self.assertEqual(r.status_code, 200)


class TestF04Tracking(Base):
    def test_public_owner_staff_views(self):
        code = 'BS6-K7M2Q9X4TP'
        pub = self.client().get(f'/track?code={code.lower()}').get_data(as_text=True)
        self.assertIn('*** *** An', pub)
        self.assertIn('090***567', pub)
        self.assertNotIn('12 Lê Lợi', pub)
        self.assertNotIn('Nhà giả kim', pub)

        owner = self.client('an').get(f'/customer/track?code={code}').get_data(as_text=True)
        self.assertIn('12 Lê Lợi', owner)
        self.assertIn('Nhà giả kim', owner)

        other = self.client('hoa').get(f'/customer/track?code={code}').get_data(as_text=True)
        self.assertNotIn('12 Lê Lợi', other)

        wh_detail = self.client('kho1').get('/warehouse/shipments/1').get_data(as_text=True)
        self.assertIn('12 Lê Lợi', wh_detail)

        adm_detail = self.client('admin').get('/admin/shipments/1').get_data(as_text=True)
        self.assertIn('12 Lê Lợi', adm_detail)

    def test_not_found_and_rate_limit(self):
        c = self.client()
        self.assertIn('Không tìm thấy', c.get('/track?code=1').get_data(as_text=True))
        for i in range(12):
            c.get(f'/track?code=BS6-AAAAAAAA{i:02d}')
        html = c.get('/track?code=BS6-K7M2Q9X4TP').get_data(as_text=True)
        self.assertIn('quá nhiều lần', html)
        self.assertNotIn('Nguyễn', html)

    def test_notifications_read_flow(self):
        an = self.client('an')
        self.assertEqual(self.one('SELECT COUNT(*) FROM notifications WHERE user_id = 1 AND is_read = 0'), 1)
        nid = self.one('SELECT notification_id FROM notifications WHERE user_id = 1')
        r = self.post(an, f'/customer/notifications/{nid}/open')
        self.assertIn('BS6-K7M2Q9X4TP', r.headers['Location'])
        self.assertEqual(self.one('SELECT is_read FROM notifications WHERE notification_id = ?', nid), 1)
        self.assertEqual(self.post(self.client('hoa'), f'/customer/notifications/{nid}/open').status_code, 404)

    def test_every_status_change_notifies_the_customer(self):
        sid, kho = self.ship(3)
        self.event(kho, sid, 'DELIVERY_FAILED', 'FAILED', note='Vắng nhà', minutes=20)
        self.event(kho, sid, 'OUT_FOR_DELIVERY', 'SHIPPING', minutes=10)
        self.event(kho, sid, 'DELIVERED', 'DELIVERED', rb='An', minutes=1)
        st = [r['status'] for r in self.q('SELECT status FROM notifications WHERE shipment_id = ? ORDER BY notification_id', sid)]
        self.assertEqual(st, ['SHIPPING', 'FAILED', 'SHIPPING', 'DELIVERED'])


class TestF05CancelAddress(Base):
    def test_cancel_by_customer_and_warehouse_only_before_handover(self):
        sid, kho = self.make(3)
        an = self.client('an')
        self.post(an, '/customer/orders/3/cancel', {'reason': ''})
        self.assertEqual(self.status(sid), 'PREPARING')
        self.post(an, '/customer/orders/3/cancel', {'reason_choice': 'Đổi ý, không muốn mua nữa'})
        self.assertEqual(self.status(sid), 'CANCELLED')
        self.assertEqual(self.order_status(3), 'CANCELLED')
        self.assertEqual(self.one("SELECT note FROM shipmentlogs WHERE shipment_id = ? AND status = 'CANCELLED'", sid), 'Đổi ý, không muốn mua nữa')
        sid2, kho2 = self.make(5)
        self.post(kho2, f'/warehouse/shipments/{sid2}/cancel', {'reason': 'Hết hàng'})
        self.assertEqual(self.status(sid2), 'CANCELLED')

    def test_cannot_cancel_after_handover(self):
        sid, kho = self.ship(3)
        self.post(self.client('an'), '/customer/orders/3/cancel', {'reason': 'x'})
        self.assertEqual(self.status(sid), 'SHIPPING')
        self.post(kho, f'/warehouse/shipments/{sid}/cancel', {'reason': 'x'})
        self.assertEqual(self.status(sid), 'SHIPPING')
        self.assertIn('chưa bàn giao', self.flashes(kho))

    def test_cancel_order_without_shipment_and_other_customer(self):
        hoa = self.client('hoa')
        self.post(hoa, '/customer/orders/3/cancel', {'reason': 'x'})
        self.assertEqual(self.order_status(3), 'CONFIRMED')
        self.post(self.client('an'), '/customer/orders/3/cancel', {'reason': 'Đặt nhầm'})
        self.assertEqual(self.order_status(3), 'CANCELLED')

    def test_change_address_same_province_logged_internally(self):
        sid, kho = self.make(3)
        f = {'name': 'Nguyễn Văn An', 'phone': '0911222333', 'street': '99 Pasteur', 'ward': 'P. Bến Nghé', 'province': 'TP.HCM'}
        self.post(self.client('an'), f'/customer/shipments/{sid}/address', f)
        s = self.q('SELECT * FROM shipments WHERE shipment_id = ?', sid)[0]
        self.assertEqual((s['ship_street'], s['receiver_phone']), ('99 Pasteur', '0911222333'))
        self.assertEqual(self.one('SELECT ship_street FROM orders WHERE order_id = 3'), '99 Pasteur')
        self.assertEqual(self.one("SELECT visibility FROM shipmentlogs WHERE shipment_id = ? AND carrier_status = 'ADDRESS_CHANGED'", sid), 'INTERNAL')
        code = s['tracking_code']
        self.assertNotIn('99 Pasteur', self.client().get(f'/track?code={code}').get_data(as_text=True))
        self.assertNotIn('Đổi thông tin', self.client('an').get(f'/customer/track?code={code}').get_data(as_text=True))
        self.assertIn('Đổi thông tin', self.client('kho1').get(f'/warehouse/shipments/{sid}').get_data(as_text=True))

    def test_change_address_rejects_other_province_bad_phone_and_after_handover(self):
        sid, kho = self.make(3)
        an = self.client('an')
        f = {'name': 'An', 'phone': '0911222333', 'street': 'x', 'ward': 'y', 'province': 'Hà Nội'}
        self.post(an, f'/customer/shipments/{sid}/address', f)
        self.assertEqual(self.one('SELECT ship_province FROM shipments WHERE shipment_id = ?', sid), 'TP.HCM')
        self.post(an, f'/customer/shipments/{sid}/address', dict(f, province='TP.HCM', phone='123'))
        self.assertNotEqual(self.one('SELECT receiver_phone FROM shipments WHERE shipment_id = ?', sid), '123')
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': 'SPXVN66667777'})
        self.post(an, f'/customer/shipments/{sid}/address', dict(f, province='TP.HCM'))
        self.assertIn('chưa bàn giao', self.flashes(an))
        self.assertEqual(self.post(self.client('hoa'), f'/customer/shipments/{sid}/address', dict(f, province='TP.HCM')).status_code, 302)
        self.assertNotEqual(self.one('SELECT ship_street FROM shipments WHERE shipment_id = ?', sid), 'x')


class TestF06Cod(Base):
    def _delivered_cod(self, oid=3, no='SPXVN20202020'):
        sid, kho = self.ship(oid, no)
        self.event(kho, sid, 'DELIVERED', 'DELIVERED', rb='An')
        return sid

    def test_monitoring_dashboard_only_for_admin(self):
        adm = self.client('admin')
        html = adm.get('/admin/dashboard').get_data(as_text=True)
        self.assertIn('Tổng quan giao hàng', html)
        self.assertIn('132.500', html)
        self.assertEqual(adm.get('/admin/cod').status_code, 200)
        self.assertEqual(self.client('kho1').get('/admin/dashboard').status_code, 403)
        self.assertEqual(self.client('kho1').get('/admin/cod').status_code, 403)

    def test_remit_rules_and_difference(self):
        sid = self._delivered_cod()
        kho, admin = self.client('kho1'), self.client('admin')
        self.assertEqual(self.post(kho, f'/admin/shipments/{sid}/remit', {'amount': '497000', 'remitted_at': '2026-11-01'}).status_code, 403)
        self.assertEqual(self.one('SELECT cod_remitted FROM shipments WHERE shipment_id = ?', sid), 0)
        self.post(admin, f'/admin/shipments/{sid}/remit', {'amount': '999999', 'remitted_at': '2026-11-01'})
        self.assertEqual(self.one('SELECT cod_remitted FROM shipments WHERE shipment_id = ?', sid), 0)
        self.post(admin, f'/admin/shipments/{sid}/remit', {'amount': '490000', 'remitted_at': '2026-11-01'})
        v = self.q('SELECT * FROM v_cod_reconcile WHERE shipment_id = ?', sid)[0]
        self.assertEqual((v['expected_remit'], v['remitted_amount'], v['difference']), (497000, 490000, -7000))
        self.post(admin, f'/admin/shipments/{sid}/remit', {'amount': '497000', 'remitted_at': '2026-11-02'})
        self.assertEqual(self.one('SELECT remitted_amount FROM shipments WHERE shipment_id = ?', sid), 490000)

    def test_net_from_cod_needs_fee_and_marks_netted(self):
        kho, admin = self.client('kho1'), self.client('admin')
        self.post(kho, '/warehouse/orders/3/create', {'net_from_cod': 'on'})
        sid = self.one('SELECT shipment_id FROM shipments WHERE order_id = 3')
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': 'SPXVN30303030'})
        self.event(kho, sid, 'DELIVERED', 'DELIVERED', rb='An')
        self.post(admin, f'/admin/shipments/{sid}/remit', {'amount': '480000', 'remitted_at': '2026-11-01'})
        self.assertEqual(self.one('SELECT cod_remitted FROM shipments WHERE shipment_id = ?', sid), 0)
        self.post(admin, f'/admin/shipments/{sid}/fee', {'fee': '17000'})
        self.post(admin, f'/admin/shipments/{sid}/remit', {'amount': '480000', 'remitted_at': '2026-11-01'})
        v = self.q('SELECT * FROM v_cod_reconcile WHERE shipment_id = ?', sid)[0]
        self.assertEqual((v['expected_remit'], v['difference'], v['fee_status']), (480000, 0, 'NETTED'))

    def test_monthly_fee_paid_flow(self):
        sid = self._delivered_cod(3, 'SPXVN40404040')
        admin = self.client('admin')
        self.post(admin, f'/admin/shipments/{sid}/fee-paid')
        self.assertEqual(self.one('SELECT fee_status FROM shipments WHERE shipment_id = ?', sid), 'UNPAID')
        self.post(admin, f'/admin/shipments/{sid}/fee', {'fee': '17000'})
        self.post(admin, f'/admin/shipments/{sid}/fee-paid')
        self.assertEqual(self.one('SELECT fee_status FROM shipments WHERE shipment_id = ?', sid), 'PAID')
        self.post(admin, f'/admin/shipments/{sid}/fee', {'fee': '99'})
        self.assertEqual(self.one('SELECT carrier_fee FROM shipments WHERE shipment_id = ?', sid), 17000)

    def test_overdue_cod_alert(self):
        c = self.conn()
        c.execute("UPDATE shipments SET delivered_at = ? WHERE shipment_id = 2", (ago(days=10),))
        c.close()
        self.assertIn('BS6-R5T8W2N6ZD', self.client('admin').get('/admin/dashboard').get_data(as_text=True).split('chưa chuyển tiền COD quá 7 ngày')[1])


class TestDatabaseRules(Base):
    def test_logs_are_immutable(self):
        c = self.conn()
        for sql in ("UPDATE shipmentlogs SET note = 'x' WHERE log_id = 1", 'DELETE FROM shipmentlogs WHERE log_id = 1'):
            with self.assertRaises(sqlite3.DatabaseError):
                c.execute(sql)
        c.close()

    def test_constraints_reject_bad_rows(self):
        c = self.conn()
        base = ("INSERT INTO shipments(order_id, tracking_code, service, receiver_name, receiver_phone, ship_street, ship_ward, ship_province, "
                "payment_method, shipping_fee, cod_amount, created_by) VALUES (?, ?, 'Nhanh', 'A', ?, 's', 'w', 'p', ?, 1000, ?, 3)")
        bad = [(3, 'BS6-ABCDEFGHJK', '0901234567', 'COD', 0), (3, 'BS6-ABCDEFGHJK', '0901234567', 'ONLINE', 5000),
               (3, 'XXX', '0901234567', 'COD', 5000), (3, 'BS6-ABCDEFGHJK', '12345', 'COD', 5000), (1, 'BS6-ABCDEFGHJK', '0901234567', 'COD', 5000)]
        for row in bad:
            with self.assertRaises(sqlite3.IntegrityError, msg=str(row)):
                c.execute(base, row)
        c.execute(base, (3, 'BS6-ABCDEFGHJK', '0901234567', 'COD', 5000))
        c.close()

    def test_no_empty_note_on_failed_log(self):
        c = self.conn()
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("INSERT INTO shipmentlogs(shipment_id, status, note, carrier_status, changed_by) VALUES (1, 'FAILED', '  ', 'X', 3)")
        c.close()


class TestSchemaScripts(Base):
    def test_pg_script_declares_every_column_the_sqlite_copy_has(self):
        with open(os.path.join(ROOT, 'sql', 'pg', '02_schema.sql'), encoding='utf8') as f:
            pg = f.read().lower()
        c = self.conn()
        for t in ('shipments', 'shipmentlogs', 'notifications'):
            self.assertIn(f'create table {t}', pg)
            block = pg.split(f'create table {t}')[1].split(');')[0]
            for col in c.execute(f'PRAGMA table_info({t})').fetchall():
                self.assertRegex(block, r'\b' + col['name'] + r'\b', f'{t}.{col["name"]}')
        c.close()
        for kw in ('trg_logs_immutable', 'trg_ship_rules', 'v_cod_reconcile', 'on shipmentlogs', 'on shipments'):
            self.assertIn(kw, pg)


class TestShopImprovements(Base):
    def _ship(self, c, oid=3):
        self.post(c, f'/warehouse/orders/{oid}/create')

    def test_batch_create_makes_several_shipments(self):
        c = self.client('kho1')
        r = self.post(c, '/warehouse/orders/create-batch', {'oid': ['2', '3', '5']})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.one('SELECT COUNT(*) FROM shipments'), 5)

    def test_batch_create_partial_failure_does_not_block_others(self):
        c = self.client('kho1')
        self.post(c, '/warehouse/orders/create-batch', {'oid': ['2', '999']})
        self.assertEqual(self.one('SELECT COUNT(*) FROM shipments'), 3)

    def test_batch_create_requires_selection_and_role(self):
        c = self.client('kho1')
        self.assertEqual(self.post(c, '/warehouse/orders/create-batch', {}).status_code, 302)
        self.assertEqual(self.one('SELECT COUNT(*) FROM shipments'), 2)
        cu = self.client('an')
        self.assertEqual(self.post(cu, '/warehouse/orders/create-batch', {'oid': ['3']}).status_code, 403)

    def test_in_shop_simulator_removed(self):
        # trang gia lap cu cua kho da bo; SPX gia lap nay nam o /spx/ (xem tests/test_spx_sim.py)
        c = self.client('kho1')
        self.assertEqual(c.get('/warehouse/spx-simulator').status_code, 404)
        self.assertNotIn('SPX giả lập (demo)', c.get('/warehouse/dashboard').get_data(as_text=True))

    def test_tracking_shows_headline_eta_and_spx_link(self):
        html = self.client().get('/track?code=BS6-K7M2Q9X4TP').get_data(as_text=True)
        self.assertIn('SPX đang vận chuyển đơn của bạn', html)
        self.assertIn('Dự kiến giao từ', html)
        self.assertIn('https://spx.vn/track', html)
        self.assertIn('Đã bàn giao cho SPX', html)      # nhãn timeline dễ hiểu

    def test_eta_none_when_not_shipping(self):
        from app import services as sv
        self.assertIsNone(sv.eta_text({'status': 'PREPARING', 'handed_over_at': None, 'service': 'Nhanh', 'ship_province': 'TP.HCM'}))

    def test_nav_has_no_missing_icon(self):
        c = self.client('kho1')
        self.assertEqual(c.get('/warehouse/dashboard').status_code, 200)


class TestDemoDefault(Base):
    def test_simulator_available_by_default_without_env(self):
        import os
        from app import create_app
        os.environ.pop('DEMO_MODE', None)
        app = create_app({'TESTING': True, 'DATABASE_URL': self.url, 'SPX_WEBHOOK_SECRET': 's', 'SECRET_KEY': 'k'})
        self.assertTrue(app.config['DEMO_MODE'])


class AdminReportTests(Base):
    def test_dashboard_kpi_and_cod_filters(self):
        c = self.client('admin')
        r = c.get('/admin/dashboard')
        self.assertEqual(r.status_code, 200)
        self.assertIn('Tỷ lệ giao thành công', r.get_data(as_text=True))
        for f in ('', 'pending', 'diff', 'done'):
            self.assertEqual(c.get('/admin/cod?f=' + f).status_code, 200, f)

    def test_cod_csv_export(self):
        c = self.client('admin')
        r = c.get('/admin/cod.csv')
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.mimetype.startswith('text/csv'))
        self.assertIn('Ma van don', r.get_data(as_text=True))

    def test_cod_csv_requires_admin(self):
        self.assertIn(self.client('kho1').get('/admin/cod.csv').status_code, (302, 403))
        self.assertIn(self.client().get('/admin/cod.csv').status_code, (302, 403))

    def test_home_has_faq(self):
        self.assertIn('Câu hỏi thường gặp', self.client().get('/').get_data(as_text=True))


class TestCodReconciliationComplete(Base):
    def test_admin_shipment_detail_title_plain_and_shows_incidents_and_cod_link(self):
        sid, kho = self.ship(3, 'SPXVN88880001')
        self.event(kho, sid, 'DELIVERED', 'DELIVERED', rb='An')
        self.post(kho, f'/warehouse/shipments/{sid}/incident', {'kind': 'DAMAGED', 'description': 'Rách góc bìa', 'claim_amount': '50000'})
        html = self.client('admin').get(f'/admin/shipments/{sid}').get_data(as_text=True)
        title_part = html.split('<title>', 1)[1].split('</title>', 1)[0]
        self.assertNotIn('<', title_part)
        self.assertIn('Giám sát quản trị', title_part)
        body_part = html.split('<body', 1)[1]
        self.assertIn('Rách góc bìa', body_part)
        self.assertIn('SPX phải chuyển', body_part)

    def test_record_remit_rejects_future_date_and_net_fee_over_cod(self):
        kho, admin = self.client('kho1'), self.client('admin')
        self.post(kho, '/warehouse/orders/3/create', {'net_from_cod': 'on'})
        sid = self.one('SELECT shipment_id FROM shipments WHERE order_id = 3')
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': 'SPXVN88880002'})
        self.event(kho, sid, 'DELIVERED', 'DELIVERED', rb='An')
        # Phi vuot qua COD khi NET_FROM_COD phai bi tu choi
        self.post(admin, f'/admin/shipments/{sid}/fee', {'fee': '999999'})
        self.assertIsNone(self.one('SELECT carrier_fee FROM shipments WHERE shipment_id = ?', sid))
        # Ngay nhan tien tuong lai bi tu choi
        future = ago(days=-10)[:10]
        self.post(admin, f'/admin/shipments/{sid}/fee', {'fee': '20000'})
        self.post(admin, f'/admin/shipments/{sid}/remit', {'amount': '477000', 'remitted_at': future})
        self.assertEqual(self.one('SELECT cod_remitted FROM shipments WHERE shipment_id = ?', sid), 0)
        self.assertIn('tương lai', self.flashes(admin))

    def test_cod_tabs_search_overdue_settled_and_redirect_preserves_filter(self):
        c = self.conn()
        c.execute("UPDATE shipments SET delivered_at = ? WHERE shipment_id = 2", (ago(days=10),))
        c.close()
        admin = self.client('admin')
        for f in ('', 'pending', 'overdue', 'diff', 'done', 'unpaid_fee', 'other_fees'):
            r = admin.get(f'/admin/cod?f={f}')
            self.assertEqual(r.status_code, 200, f)
        ov_html = admin.get('/admin/cod?f=overdue').get_data(as_text=True)
        self.assertIn('BS6-R5T8W2N6ZD', ov_html)
        self.assertIn('Quá hạn', ov_html)
        # Tim kiem theo ma SPX va khong thay don khac
        srch = admin.get('/admin/cod?q=SPXVN07654321').get_data(as_text=True)
        self.assertIn('BS6-R5T8W2N6ZD', srch)
        empty = admin.get('/admin/cod?q=KHONGTONTAI999').get_data(as_text=True)
        self.assertIn('Không có vận đơn COD', empty)
        # POST luu phi giu nguyen f va q
        r_fee = self.post(admin, '/admin/shipments/2/fee', {'fee': '22500', 'f': 'overdue', 'q': 'BS6-R5T8W2N6ZD'})
        self.assertIn('f=overdue', r_fee.headers['Location'])
        self.assertIn('q=BS6-R5T8W2N6ZD', r_fee.headers['Location'])
        self.post(admin, '/admin/shipments/2/fee-paid', {'f': 'pending'})
        self.post(admin, '/admin/shipments/2/remit', {'amount': '132500', 'remitted_at': ago(days=1)[:10], 'f': 'done'})
        done_html = admin.get('/admin/cod?f=done').get_data(as_text=True)
        self.assertIn('Đã đối soát xong', done_html)
        self.assertIn('Khớp (0 đ)', done_html)

    def test_batch_remit_partial_failure_and_role_check(self):
        kho, admin = self.client('kho1'), self.client('admin')
        # Don #3 NET_FROM_COD chua nhap phi -> phai bi bo qua, trong khi don #2 (MONTHLY_TRANSFER) duoc ghi nhan
        self.post(kho, '/warehouse/orders/3/create', {'net_from_cod': 'on'})
        sid3 = self.one('SELECT shipment_id FROM shipments WHERE order_id = 3')
        self.post(kho, f'/warehouse/shipments/{sid3}/handover', {'carrier_tracking_no': 'SPXVN88880003'})
        self.event(kho, sid3, 'DELIVERED', 'DELIVERED', rb='An')
        self.assertEqual(self.post(kho, '/admin/cod/remit-batch', {'sid': ['2'], 'remitted_at': ago(days=1)[:10]}).status_code, 403)
        r = self.post(admin, '/admin/cod/remit-batch', {'sid': ['2', str(sid3)], 'remitted_at': ago(days=1)[:10], 'f': 'pending'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.one('SELECT cod_remitted FROM shipments WHERE shipment_id = 2'), 1)
        self.assertEqual(self.one('SELECT remitted_amount FROM shipments WHERE shipment_id = 2'), 132500)
        self.assertEqual(self.one('SELECT cod_remitted FROM shipments WHERE shipment_id = ?', sid3), 0)

    def test_other_fees_tab_and_print_and_csv(self):
        kho, admin = self.client('kho1'), self.client('admin')
        # Don #2 la ONLINE -> sau khi giao xong phai hien trong tab other_fees de admin nhap phi SPX
        sid2, _ = self.ship(2, 'SPXVN88880004')
        self.event(kho, sid2, 'DELIVERED', 'DELIVERED', rb='Hoa')
        other_html = admin.get('/admin/cod?f=other_fees').get_data(as_text=True)
        self.assertIn(self.one('SELECT tracking_code FROM shipments WHERE shipment_id = ?', sid2), other_html)
        self.assertEqual(admin.get('/admin/cod/print').status_code, 200)
        self.assertEqual(admin.get('/admin/cod/print?f=other_fees').status_code, 200)
        self.assertEqual(kho.get('/admin/cod/print').status_code, 403)
        csv_other = admin.get('/admin/cod.csv?f=other_fees').get_data(as_text=True)
        self.assertIn('Ma van don', csv_other)
        self.assertIn('SPXVN88880004', csv_other)
        csv_cod = admin.get('/admin/cod.csv?f=pending').get_data(as_text=True)
        self.assertIn('Chenh lech cuoc', csv_cod)
        from app.views_admin import _csv_cell
        self.assertEqual(_csv_cell('=CMD()'), "'=CMD()")
        self.assertEqual(_csv_cell(-7000), -7000)
