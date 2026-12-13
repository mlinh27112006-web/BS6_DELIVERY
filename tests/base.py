import hashlib
import hmac
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import manage                       # noqa: E402
from app import create_app, security          # noqa: E402
from app import db as dbm           # noqa: E402

SECRET = 'test-secret'


def ago(minutes=0, days=0):
    return (datetime.now() - timedelta(minutes=minutes, days=days)).strftime('%Y-%m-%d %H:%M:%S')


class Base(unittest.TestCase):
    def setUp(self):
        self.url = 'sqlite:///' + os.path.join(tempfile.mkdtemp(), 'test.db')
        manage.initdb(self.url, quiet=True)
        self.app = create_app({'TESTING': True, 'DATABASE_URL': self.url, 'SPX_WEBHOOK_SECRET': SECRET, 'SECRET_KEY': 'k', 'DEMO_MODE': True})
        security.reset_limits()

    def client(self, username=None):
        c = self.app.test_client()
        login_url = '/staff/login' if username in ('kho1', 'admin', 'spx') else '/login'
        c.get(login_url)
        if username:
            r = self.post(c, login_url, {'username': username, 'password': 'demo123'})
            self.assertEqual(r.status_code, 302, username)
        return c

    def post(self, c, url, data=None, **kw):
        with c.session_transaction() as s:
            token = s.get('csrf', '')
        d = dict(data or {})
        d['csrf'] = token
        return c.post(url, data=d, **kw)

    def conn(self):
        return dbm.connect(self.url)

    def q(self, sql, *a):
        c = self.conn()
        try:
            return c.execute(sql, a).fetchall()
        finally:
            c.close()

    def one(self, sql, *a):
        return self.q(sql, *a)[0][0]

    def flashes(self, c):
        with c.session_transaction() as s:
            return ' | '.join(m for _, m in s.get('_flashes', []))

    def status(self, sid):
        return self.one('SELECT status FROM shipments WHERE shipment_id = ?', sid)

    def order_status(self, oid):
        return self.one('SELECT order_status FROM orders WHERE order_id = ?', oid)

    def make(self, oid=3, kho=None):
        kho = kho or self.client('kho1')
        self.post(kho, f'/warehouse/orders/{oid}/create')
        return self.one('SELECT shipment_id FROM shipments WHERE order_id = ?', oid), kho

    def ship(self, oid=3, no='SPXVN99887766'):
        sid, kho = self.make(oid)
        self.post(kho, f'/warehouse/shipments/{sid}/handover', {'carrier_tracking_no': no})
        return sid, kho

    def event(self, kho, sid, cs, to='', note='', rb='', minutes=1, loc='Hà Nội'):
        return self.post(kho, f'/warehouse/shipments/{sid}/event', {
            'carrier_status': cs, 'to': to, 'note': note, 'received_by': rb, 'location': loc, 'event_at': ago(minutes)})

    def webhook(self, c, payload, secret=SECRET, sign=True):
        raw = json.dumps(payload).encode()
        h = {'Content-Type': 'application/json'}
        if sign:
            h['X-Signature'] = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
        return c.post('/api/spx/webhook', data=raw, headers=h)
