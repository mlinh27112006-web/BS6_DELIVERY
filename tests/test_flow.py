"""Kiem thu F01-F03: tao van don, ban giao cho SPX, cap nhat trang thai va hanh trinh."""
from .base import Base, ago


class TestF01Create(Base):
    def test_create_copies_snapshot_and_logs(self):
        sid, _ = self.make(3)
        s = self.q('SELECT * FROM shipments WHERE shipment_id = ?', sid)[0]
        self.assertRegex(s['tracking_code'], r'^BS6-[A-HJ-NP-Z2-9]{10}$')
        self.assertEqual((s['status'], s['payment_method'], s['cod_amount'], s['shipping_fee'], s['service']),
                         ('PREPARING', 'COD', 497000, 47000, 'Nhanh'))
        self.assertEqual(s['ship_ward'], 'P. Sài Gòn')
        self.assertEqual(self.one('SELECT COUNT(*) FROM shipmentlogs WHERE shipment_id = ?', sid), 1)
        self.assertEqual(self.order_status(3), 'CONFIRMED')

    def test_online_order_has_zero_cod(self):
        sid, _ = self.make(2)
        self.assertEqual(self.one('SELECT cod_amount FROM shipments WHERE shipment_id = ?', sid), 0)

    def test_duplicate_wrong_state_and_roles(self):
        sid, kho = self.make(3)
        self.post(kho, '/warehouse/orders/3/create')
        self.assertIn('đã có vận đơn', self.flashes(kho))
        self.assertEqual(self.one('SELECT COUNT(*) FROM shipments WHERE order_id = 3'), 1)
        self.post(kho, '/warehouse/orders/4/create')
        self.assertEqual(self.one('SELECT COUNT(*) FROM shipments WHERE order_id = 4'), 1)
        self.assertEqual(self.post(self.client('an'), '/warehouse/orders/5/create').status_code, 403)
        self.assertEqual(self.post(self.client('admin'), '/warehouse/orders/5/create').status_code, 403)

    def test_tracking_codes_are_unique_random(self):
        _, kho = self.make(3)
        self.post(kho, '/warehouse/orders/2/create')
        codes = [r['tracking_code'] for r in self.q('SELECT tracking_code FROM shipments')]
        self.assertEqual(len(codes), len(set(codes)))


class TestF02Handover(Base):
    def test_handover_sets_state_order_and_notification(self):
        sid, kho = self.make(3)
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': 'spxvn99887766'})
        s = self.q('SELECT * FROM shipments WHERE shipment_id = ?', sid)[0]
        self.assertEqual((s['status'], s['carrier_tracking_no']), ('SHIPPING', 'SPXVN99887766'))
        self.assertTrue(s['handed_over_at'])
        self.assertEqual(self.order_status(3), 'SHIPPING')
        self.assertEqual(self.one("SELECT COUNT(*) FROM notifications WHERE shipment_id = ? AND status = 'SHIPPING'", sid), 1)

    def test_rejects_bad_number_duplicate_number_and_second_handover(self):
        sid, kho = self.make(3)
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': 'abc'})
        self.assertEqual(self.status(sid), 'PREPARING')
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': 'SPXVN01234567'})
        self.assertEqual(self.status(sid), 'PREPARING')
        self.assertIn('đã được dùng', self.flashes(kho))
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': 'SPXVN55556666'})
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': 'SPXVN77778888'})
        self.assertEqual(self.one('SELECT carrier_tracking_no FROM shipments WHERE shipment_id = ?', sid), 'SPXVN55556666')


class TestF03Status(Base):
    def test_delivered_cod_sets_collected_and_completes_order(self):
        sid, kho = self.ship(3)
        self.event(kho, sid, 'DELIVERED', 'DELIVERED', rb='')
        self.assertEqual(self.status(sid), 'SHIPPING')
        self.event(kho, sid, 'DELIVERED', 'DELIVERED', rb='Nguyễn Văn An')
        s = self.q('SELECT * FROM shipments WHERE shipment_id = ?', sid)[0]
        self.assertEqual((s['status'], s['cod_collected'], s['received_by']), ('DELIVERED', 1, 'Nguyễn Văn An'))
        self.assertEqual(self.order_status(3), 'COMPLETED')

    def test_delivered_online_has_no_cod_flag(self):
        sid, kho = self.ship(2, 'SPXVN11112222')
        self.event(kho, sid, 'DELIVERED', 'DELIVERED', rb='Lê Thị Hoa')
        self.assertEqual(self.one('SELECT cod_collected FROM shipments WHERE shipment_id = ?', sid), 0)

    def test_failed_needs_note_counts_attempts_and_limits_redelivery(self):
        sid, kho = self.ship(3)
        self.event(kho, sid, 'DELIVERY_FAILED', 'FAILED', note='')
        self.assertEqual(self.status(sid), 'SHIPPING')
        for n in (1, 2, 3):
            self.event(kho, sid, 'DELIVERY_FAILED', 'FAILED', note=f'Vắng nhà {n}', minutes=40 - n * 10)
            self.assertEqual(self.status(sid), 'FAILED')
            self.assertEqual(self.one('SELECT attempt_count FROM shipments WHERE shipment_id = ?', sid), n)
            if n < 3:
                self.event(kho, sid, 'OUT_FOR_DELIVERY', 'SHIPPING', minutes=35 - n * 10)
                self.assertEqual(self.status(sid), 'SHIPPING')
        self.event(kho, sid, 'OUT_FOR_DELIVERY', 'SHIPPING', minutes=1)
        self.assertEqual(self.status(sid), 'FAILED')
        self.assertIn('chỉ được hoàn hàng', self.flashes(kho))
        self.event(kho, sid, 'RETURNED', 'RETURNED', minutes=0)
        self.assertEqual(self.status(sid), 'RETURNED')
        self.assertEqual(self.order_status(3), 'RETURNED')

    def test_returned_forces_monthly_fee_settlement(self):
        sid, kho = self.make(3)
        self.post(kho, '/warehouse/orders/1/create')
        c = self.conn()
        c.execute("UPDATE shipments SET fee_settlement = 'NET_FROM_COD' WHERE shipment_id = ?", (sid,))
        c.close()
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': 'SPXVN33334444'})
        self.event(kho, sid, 'RETURNED', 'RETURNED')
        self.assertEqual(self.one('SELECT fee_settlement FROM shipments WHERE shipment_id = ?', sid), 'MONTHLY_TRANSFER')

    def test_terminal_and_preparing_reject_events_and_future_time(self):
        sid, kho = self.make(3)
        self.event(kho, sid, 'IN_TRANSIT')
        self.assertEqual(self.one('SELECT COUNT(*) FROM shipmentlogs WHERE shipment_id = ?', sid), 1)
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': 'SPXVN44445555'})
        self.post(kho, f'/warehouse/shipments/{sid}/event', {'carrier_status': 'IN_TRANSIT', 'event_at': ago(minutes=-600)})
        self.assertIn('tương lai', self.flashes(kho))
        self.event(kho, sid, 'DELIVERED', 'DELIVERED', rb='An')
        self.event(kho, sid, 'IN_TRANSIT', minutes=0)
        self.assertEqual(self.status(sid), 'DELIVERED')

    def test_intermediate_event_and_idempotent_duplicate(self):
        sid, kho = self.ship(3)
        self.event(kho, sid, 'IN_TRANSIT', '', minutes=30)
        n = self.one('SELECT COUNT(*) FROM shipmentlogs WHERE shipment_id = ?', sid)
        self.post(kho, f'/warehouse/shipments/{sid}/event', {'carrier_status': 'IN_TRANSIT', 'event_at': ago(30)})
        self.assertEqual(self.one('SELECT COUNT(*) FROM shipmentlogs WHERE shipment_id = ?', sid), n)

    def test_only_warehouse_updates_status(self):
        sid, kho = self.ship(3)
        for u in ('an', 'admin'):
            r = self.post(self.client(u), f'/warehouse/shipments/{sid}/event', {'carrier_status': 'DELIVERED', 'to': 'DELIVERED', 'received_by': 'x'})
            self.assertEqual(r.status_code, 403)
        self.assertEqual(self.status(sid), 'SHIPPING')


class TestWebhook(Base):
    def test_signature_and_state_changes(self):
        sid, _ = self.ship(3, 'SPXVN12121212')
        c = self.app.test_client()
        p = {'tracking_no': 'spxvn12121212', 'carrier_status': 'DELIVERED', 'event_at': ago(5), 'received_by': 'Nguyễn Văn An', 'location': 'TP.HCM'}
        self.assertEqual(self.webhook(c, p, sign=False).status_code, 401)
        self.assertEqual(self.webhook(c, p, secret='sai').status_code, 401)
        self.assertEqual(self.status(sid), 'SHIPPING')
        r = self.webhook(c, p)
        self.assertEqual((r.status_code, r.get_json()['result']), (200, 'changed'))
        self.assertEqual(self.status(sid), 'DELIVERED')
        self.assertEqual(self.order_status(3), 'COMPLETED')
        self.assertEqual(self.webhook(c, p).get_json()['result'], 'duplicate')

    def test_unknown_number_and_invalid_transition(self):
        sid, _ = self.ship(3, 'SPXVN13131313')
        c = self.app.test_client()
        self.assertEqual(self.webhook(c, {'tracking_no': 'KHONGCO123', 'carrier_status': 'DELIVERED'}).status_code, 404)
        r = self.webhook(c, {'tracking_no': 'SPXVN13131313', 'carrier_status': 'DELIVERED', 'event_at': ago(3)})
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.status(sid), 'SHIPPING')

    def test_failed_then_redelivery_then_info_event(self):
        sid, _ = self.ship(3, 'SPXVN14141414')
        c = self.app.test_client()
        self.webhook(c, {'tracking_no': 'SPXVN14141414', 'carrier_status': 'DELIVERY_FAILED', 'note': 'Vắng nhà', 'event_at': ago(30)})
        self.assertEqual(self.status(sid), 'FAILED')
        self.webhook(c, {'tracking_no': 'SPXVN14141414', 'carrier_status': 'OUT_FOR_DELIVERY', 'event_at': ago(20)})
        self.assertEqual(self.status(sid), 'SHIPPING')
        self.webhook(c, {'tracking_no': 'SPXVN14141414', 'carrier_status': 'OUT_FOR_DELIVERY', 'event_at': ago(10)})
        self.assertEqual(self.status(sid), 'SHIPPING')
