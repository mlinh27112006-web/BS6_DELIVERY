"""Dang nhap, phan quyen tach biet theo tung vai tro, CSRF, gioi han tra cuu."""
import secrets
import time
from collections import defaultdict, deque
from functools import wraps

from flask import abort, g, redirect, request, session, url_for


def login_required(*roles):
    def deco(f):
        @wraps(f)
        def wrapper(*a, **k):
            if not g.user:
                is_staff_area = bool(roles) and set(roles).issubset({'WAREHOUSE', 'ADMIN'})
                login_ep = 'public.staff_login' if is_staff_area else 'public.customer_login'
                return redirect(url_for(login_ep, next=request.path))
            if roles and g.user['role'] not in roles:
                abort(403)
            return f(*a, **k)
        return wrapper
    return deco


def start_session(uid=None):
    """Doi phien dang nhap (dang nhap, dang xuat) nhung GIU ma CSRF: cac tab khac dang mo cung trinh duyet
    van gui form duoc, khong bi loi 400 chi vi tab kia vua dang nhap hoac dang xuat."""
    csrf = session.get('csrf') or secrets.token_hex(16)
    session.clear()
    session['csrf'] = csrf
    if uid is not None:
        session['uid'] = uid


def csrf_ok():
    return secrets.compare_digest(request.form.get('csrf', ''), session.get('csrf', ''))


# Gioi han tra cuu sai: qua 10 lan/phut tu mot IP thi khoa 5 phut
_FAILED = defaultdict(deque)
_BLOCKED = {}


def lookup_blocked(ip):
    return _BLOCKED.get(ip, 0) > time.time()


def record_failed_lookup(ip):
    q, t = _FAILED[ip], time.time()
    q.append(t)
    while q and t - q[0] > 60:
        q.popleft()
    if len(q) > 10:
        _BLOCKED[ip] = t + 300
        q.clear()


def reset_limits():
    _FAILED.clear()
    _BLOCKED.clear()
