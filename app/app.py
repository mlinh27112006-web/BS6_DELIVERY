"""BS6 Giao hàng (shipper do SPX cử đến). Flask + SQLite; máy trạng thái dùng f03_status.update_status."""
import os, secrets, smtplib, sqlite3, string
from email.message import EmailMessage
from contextlib import contextmanager
from datetime import datetime, timedelta
from functools import wraps

from werkzeug.security import check_password_hash, generate_password_hash
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

from f03_status import (DELIVERED, FAILED, PREPARING, RETURNED, CANCELLED, SHIPPING,
                        InvalidTransition, Shipment, update_status)

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("BS6_DB", os.path.join(BASE, "bs6.db"))
FMT = "%Y-%m-%d %H:%M:%S"
STALE_DAYS = 3
DEMO_PASSWORD = os.environ.get("BS6_DEMO_PASSWORD", "bs6@2026")  # chỉ để demo; môi trường thật dùng BS1
STAFF = ("WAREHOUSE", "ADMIN")
LABELS = {"PREPARING": "Đang chuẩn bị", "SHIPPING": "Đang giao (SPX)", "DELIVERED": "Đã giao",
          "FAILED": "Giao thất bại", "RETURNED": "Đã hoàn về kho", "CANCELLED": "Đã hủy"}
ORDER_STATUS_OF = {SHIPPING: "SHIPPING", DELIVERED: "COMPLETED", RETURNED: "RETURNED", CANCELLED: "CANCELLED"}

VERSION = "v5 · 01/12/2026"
ORDER_LABELS = {"CONFIRMED": "Đã xác nhận", "SHIPPING": "Đang giao", "COMPLETED": "Hoàn tất", "RETURNED": "Đã hoàn hàng", "CANCELLED": "Đã hủy"}
app = Flask(__name__)
app.secret_key = os.environ.get("BS6_SECRET") or secrets.token_hex(16)  # không viết cứng khóa
app.jinja_env.globals.update(LABELS=LABELS, ORDER_LABELS=ORDER_LABELS, VERSION=VERSION)


# ---------- CSDL ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH, isolation_level=None)  # tự quản lý transaction
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d:
        d.close()


def init_db():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    d = sqlite3.connect(DB_PATH)
    for f in ("schema.sql", "seed.sql"):
        with open(os.path.join(BASE, f), encoding="utf-8") as fh:
            d.executescript(fh.read())
    d.execute("UPDATE Users SET password_hash=?", (generate_password_hash(DEMO_PASSWORD),))
    d.commit(); d.close()


@contextmanager
def tx(c):
    c.execute("BEGIN IMMEDIATE")
    try:
        yield
        c.execute("COMMIT")
    except BaseException:
        c.execute("ROLLBACK")
        raise


def now():
    return datetime.now()


def items_of(c, *oids):
    """Sách của các đơn: {order_id: [rows]}"""
    out = {o: [] for o in oids}
    for r in c.execute(f"SELECT i.*, b.title, b.author FROM OrderItems i JOIN Books b ON b.book_id=i.book_id "
                       f"WHERE i.order_id IN ({','.join('?' * len(oids)) or 'NULL'}) ORDER BY i.order_item_id", oids):
        out[r["order_id"]].append(r)
    return out


MISS, MAX_MISS, LOCK_MIN = {}, 5, 5  # (khóa theo phiên và theo IP) -> [số lần sai, thời điểm sai cuối]


def lock_keys():
    session.setdefault("sid", secrets.token_hex(8))
    return ("s:" + session["sid"], "ip:" + (request.remote_addr or "?"))


def locked():
    t = now()
    return any((m := MISS.get(k)) and m[0] >= MAX_MISS and t - m[1] < timedelta(minutes=LOCK_MIN) for k in lock_keys())


def miss():
    for k in lock_keys():
        m = MISS.get(k, [0, now()])
        MISS[k] = [m[0] + 1 if now() - m[1] < timedelta(minutes=LOCK_MIN) else 1, now()]


def mask_phone(p):
    return "*" * 7 + p[-3:]


def mask_name(n):
    return " ".join(w[0] + "*" * (len(w) - 1) for w in n.split())


app.jinja_env.globals.update(mask_phone=mask_phone, mask_name=mask_name)


# ---------- Đăng nhập: hai cổng riêng (nhân viên /staff, khách hàng /account) ----------
def login_required(*roles):
    def deco(f):
        @wraps(f)
        def wrapper(*a, **kw):
            u = session.get("user")
            if not u:
                portal = "staff_login" if roles and set(roles) <= set(STAFF) else "account_login"
                return redirect(url_for(portal, next=request.path))
            if roles and u["role"] not in roles:
                abort(403)
            return f(*a, **kw)
        return wrapper
    return deco


def safe_next(n):
    return n if n and n.startswith("/") and not n.startswith("//") else None


def do_login(portal):
    c = get_db()
    if request.method == "POST":
        u = c.execute("SELECT * FROM Users WHERE username=?", (request.form.get("username", "").strip(),)).fetchone()
        if (u and check_password_hash(u["password_hash"], request.form.get("password", ""))
                and (portal == "staff") == (u["role"] in STAFF)):   # sai cổng cũng báo chung một lỗi
            session.clear()
            session["user"] = {"id": u["user_id"], "name": u["full_name"], "role": u["role"]}
            return redirect(safe_next(request.args.get("next")) or url_for("staff" if portal == "staff" else "my_orders"))
        flash("Sai tên đăng nhập hoặc mật khẩu.", "error")
    return render_template("login.html", portal=portal, demo=DEMO_PASSWORD)


@app.route("/staff/login", methods=["GET", "POST"])
def staff_login():
    return do_login("staff")


@app.route("/account/login", methods=["GET", "POST"])
def account_login():
    return do_login("account")


@app.post("/logout")
def logout():
    was_staff = (session.get("user") or {}).get("role") in STAFF
    session.clear()
    return redirect(url_for("staff_login" if was_staff else "track"))


# ---------- Nghiệp vụ ----------
def new_tracking_code(c):
    alphabet = string.ascii_uppercase + string.digits
    for _ in range(10):
        code = "BS6-" + "".join(secrets.choice(alphabet) for _ in range(10))
        if not c.execute("SELECT 1 FROM Shipments WHERE tracking_code=?", (code,)).fetchone():
            return code
    raise RuntimeError("Không sinh được mã tra cứu")


def add_log(c, sid, status, uid, note=None, visibility="PUBLIC", location="Kho", carrier_status="", event_at=None):
    c.execute("INSERT INTO ShipmentLogs(shipment_id,status,visibility,location,note,carrier_status,event_at,changed_by) "
              "VALUES(?,?,?,?,?,?,?,?)",
              (sid, status, visibility, location, note, carrier_status, event_at or now().strftime(FMT), uid))


def notify(c, sid, status, msg):
    c.execute("INSERT INTO Notifications(user_id,shipment_id,status,message) "
              "SELECT cu.user_id,?,?,? FROM Shipments s JOIN Orders o ON o.order_id=s.order_id "
              "JOIN Customers cu ON cu.customer_id=o.customer_id WHERE s.shipment_id=?", (sid, status, msg, sid))
    r = c.execute("SELECT s.tracking_code, o.order_id, cu.email FROM Shipments s JOIN Orders o ON o.order_id=s.order_id "
                  "JOIN Customers cu ON cu.customer_id=o.customer_id WHERE s.shipment_id=?", (sid,)).fetchone()
    if r and r["email"]:
        link = request.host_url.rstrip("/") + url_for("track", q=r["tracking_code"])
        c.execute("INSERT INTO EmailOutbox(to_addr,subject,body) VALUES(?,?,?)",
                  (r["email"], f"[BookShop] Đơn #{r['order_id']}: {LABELS[status]}",
                   f"{msg}\n\nMã tra cứu: {r['tracking_code']}\nXem hành trình: {link}\n"))


def deliver_outbox(c):
    """Gửi email chờ gửi. Có BS6_SMTP_HOST thì gửi thật qua SMTP; không có thì chỉ mô phỏng (đánh dấu SIMULATED)."""
    host = os.environ.get("BS6_SMTP_HOST")
    for m in c.execute("SELECT * FROM EmailOutbox WHERE status='PENDING' ORDER BY email_id").fetchall():
        status, err = "SIMULATED", None
        if host:
            try:
                msg = EmailMessage()
                msg["From"], msg["To"], msg["Subject"] = os.environ.get("BS6_MAIL_FROM", "no-reply@bookshop.local"), m["to_addr"], m["subject"]
                msg.set_content(m["body"])
                with smtplib.SMTP(host, int(os.environ.get("BS6_SMTP_PORT", "587")), timeout=10) as sm:
                    if os.environ.get("BS6_SMTP_TLS", "1") != "0":
                        sm.starttls()
                    if os.environ.get("BS6_SMTP_USER"):
                        sm.login(os.environ["BS6_SMTP_USER"], os.environ.get("BS6_SMTP_PASSWORD", ""))
                    sm.send_message(msg)
                status = "SENT"
            except Exception as e:  # lỗi mail không được làm hỏng cập nhật vận đơn
                status, err = "FAILED", str(e)[:200]
        c.execute("UPDATE EmailOutbox SET status=?, error=?, sent_at=? WHERE email_id=?", (status, err, now().strftime(FMT), m["email_id"]))


def apply_status(c, sid, new, uid, *, reason=None, received_by=None, carrier_no=None,
                 warehouse_confirmed=False, event_at=None, carrier_status="", location="Kho"):
    """Đổi trạng thái + ghi hành trình + thông báo + đồng bộ đơn trong MỘT transaction."""
    with tx(c):
        row = c.execute("SELECT * FROM Shipments WHERE shipment_id=?", (sid,)).fetchone() or abort(404)
        cur = Shipment(status=row["status"], attempt_count=row["attempt_count"],
                       carrier_tracking_no=row["carrier_tracking_no"], received_by=row["received_by"])
        t = now()
        nxt, log = update_status(cur, new, t, carrier_tracking_no=carrier_no, received_by=received_by,
                                 reason=reason, warehouse_confirmed=warehouse_confirmed)
        ts = t.strftime(FMT)
        cols = {"status": nxt.status, "attempt_count": nxt.attempt_count, "last_update_at": ts}
        if nxt.carrier_tracking_no != cur.carrier_tracking_no:
            cols.update(carrier_tracking_no=nxt.carrier_tracking_no, handed_over_at=ts)
        if new == DELIVERED:
            cols.update(received_by=nxt.received_by, delivered_at=ts)
        if new == RETURNED:
            cols["returned_at"] = ts
            cols["fee_settlement"] = "MONTHLY_TRANSFER"  # đơn hoàn: cước trả theo bảng kê tháng
        # điều kiện status cũ: chặn hai người cập nhật cùng lúc
        n = c.execute(f"UPDATE Shipments SET {', '.join(k + '=?' for k in cols)} WHERE shipment_id=? AND status=?",
                      (*cols.values(), sid, row["status"])).rowcount
        if n != 1:
            raise InvalidTransition("Vận đơn vừa được người khác cập nhật, hãy tải lại trang")
        add_log(c, sid, new, uid, log["note"], "PUBLIC", location, carrier_status, event_at or ts)
        if new in ORDER_STATUS_OF:
            c.execute("UPDATE Orders SET order_status=? WHERE order_id=?", (ORDER_STATUS_OF[new], row["order_id"]))
        notify(c, sid, new, f"Đơn #{row['order_id']}: {LABELS[new]}" + (f" ({reason})" if reason else ""))
    deliver_outbox(c)


def parse_dt(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s).strftime(FMT)
    except ValueError:
        raise InvalidTransition("Thời điểm sự kiện không hợp lệ")


def run(fn, ok_msg):
    """Chạy một thao tác, gom mọi lỗi nghiệp vụ thành thông báo."""
    try:
        fn()
        flash(ok_msg, "ok")
    except InvalidTransition as e:
        flash(str(e), "error")
    except sqlite3.IntegrityError as e:
        msg = str(e)
        flash("Mã vận đơn SPX đã được dùng cho vận đơn khác." if "carrier_tracking_no" in msg
              else "Sự kiện này đã được ghi trước đó." if "event_at" in msg else "Dữ liệu vi phạm ràng buộc.", "error")


# ---------- F04: tra cứu (công khai) ----------
@app.route("/", methods=["GET"])
@app.route("/track")
def track():
    q = (request.args.get("q") or "").strip().upper()
    s = logs = None
    if q and locked():
        flash(f"Tra cứu sai quá nhiều lần, vui lòng thử lại sau {LOCK_MIN} phút.", "error")
    elif q:
        c = get_db()
        s = c.execute("SELECT s.*, cu.user_id AS owner_uid FROM Shipments s JOIN Orders o ON o.order_id=s.order_id "
                      "JOIN Customers cu ON cu.customer_id=o.customer_id WHERE s.tracking_code=?", (q,)).fetchone()
        if s:
            u = session.get("user") or {}
            is_staff = u.get("role") in STAFF
            logs = c.execute("SELECT * FROM ShipmentLogs WHERE shipment_id=? " + ("" if is_staff else "AND visibility='PUBLIC' ")
                             + "ORDER BY event_at, log_id", (s["shipment_id"],)).fetchall()
            full = is_staff or u.get("id") == s["owner_uid"]
            items = items_of(c, s["order_id"])[s["order_id"]] if full else []
            return render_template("track.html", q=q, s=s, logs=logs, full=full, is_staff=is_staff, items=items)
        miss()
        flash("Không tìm thấy vận đơn.", "error")  # cùng một thông báo cho mọi trường hợp
    return render_template("track.html", q=q, s=None, logs=None, full=False, is_staff=False, items=[])


# ---------- F01, F06.1: nhân viên kho ----------
@app.route("/staff")
@login_required(*STAFF)
def staff():
    c = get_db()
    pending = c.execute("SELECT o.* FROM Orders o LEFT JOIN Shipments s ON s.order_id=o.order_id "
                        "WHERE s.shipment_id IS NULL AND o.order_status='CONFIRMED' ORDER BY o.order_id").fetchall()
    q, st = (request.args.get("q") or "").strip(), request.args.get("status")
    where, args = [], []
    if st in LABELS:
        where.append("status=?"); args.append(st)
    if q:
        where.append("(tracking_code LIKE ? OR carrier_tracking_no LIKE ? OR receiver_phone LIKE ?)")
        args += [f"%{q}%"] * 3
    rows = c.execute("SELECT * FROM Shipments" + (" WHERE " + " AND ".join(where) if where else "")
                     + " ORDER BY shipment_id DESC", args).fetchall()
    limit = (now() - timedelta(days=STALE_DAYS)).strftime(FMT)
    stale = c.execute("SELECT * FROM Shipments WHERE status IN('SHIPPING','FAILED') AND last_update_at<?", (limit,)).fetchall()
    counts = {r["status"]: r["n"] for r in c.execute("SELECT status, COUNT(*) n FROM Shipments GROUP BY status")}
    return render_template("staff.html", items=items_of(c, *[o["order_id"] for o in pending]), pending=pending, rows=rows, stale=stale, counts=counts, q=q, st=st)


@app.route("/staff/handover")
@login_required(*STAFF)
def handover_page():
    c = get_db()
    queue = c.execute("SELECT * FROM Shipments WHERE status='PREPARING' ORDER BY shipment_id").fetchall()
    recent = c.execute("SELECT * FROM Shipments WHERE handed_over_at IS NOT NULL ORDER BY handed_over_at DESC, shipment_id DESC LIMIT 8").fetchall()
    return render_template("handover.html", queue=queue, recent=recent, items=items_of(c, *[s["order_id"] for s in queue]))


@app.post("/staff/handover")  # quét mã BS6 rồi quét mã SPX
@login_required(*STAFF)
def handover():
    c, f = get_db(), request.form
    code, spx = (f.get("tracking_code") or "").strip().upper(), (f.get("carrier_tracking_no") or "").strip().upper()
    s = c.execute("SELECT shipment_id FROM Shipments WHERE tracking_code=?", (code,)).fetchone()
    if not s:
        flash(f"Không tìm thấy vận đơn {code or '(trống)'}.", "error")
    else:
        run(lambda: apply_status(c, s["shipment_id"], SHIPPING, session["user"]["id"], carrier_no=spx or None),
            f"Đã bàn giao {code} cho SPX, mã {spx}.")
    return redirect(url_for("handover_page"))


@app.get("/staff/scan")  # ô quét ở thanh trên: mã BS6, mã SPX hoặc số điện thoại
@login_required(*STAFF)
def scan():
    q = (request.args.get("code") or "").strip().upper()
    s = q and get_db().execute("SELECT shipment_id FROM Shipments WHERE tracking_code=? OR carrier_tracking_no=? OR receiver_phone=? "
                               "ORDER BY shipment_id DESC", (q, q, q)).fetchone()
    if s:
        return redirect(url_for("shipment", sid=s["shipment_id"]))
    flash(f"Không có vận đơn nào khớp “{q}”.", "error")
    return redirect(url_for("staff"))


@app.post("/staff/create/<int:oid>")
@login_required(*STAFF)
def create_shipment(oid):
    c = get_db()
    uid = session["user"]["id"]

    def go():
        with tx(c):
            o = c.execute("SELECT * FROM Orders WHERE order_id=?", (oid,)).fetchone() or abort(404)
            if o["order_status"] != "CONFIRMED" or c.execute("SELECT 1 FROM Shipments WHERE order_id=?", (oid,)).fetchone():
                raise InvalidTransition("Đơn đã có vận đơn hoặc không còn ở trạng thái CONFIRMED.")
            ts = now().strftime(FMT)
            cod = o["grand_total"] if o["payment_method"] == "COD" else 0  # sao chép từ BS3, không tự tính
            cur = c.execute("INSERT INTO Shipments(order_id,tracking_code,service,receiver_name,receiver_phone,ship_street,"
                            "ship_ward,ship_province,payment_method,shipping_fee,cod_amount,created_by,created_at,last_update_at,fee_settlement) "
                            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (oid, new_tracking_code(c), o["shipping_service"], o["receiver_name"], o["receiver_phone"],
                             o["ship_street"], o["ship_ward"], o["ship_province"], o["payment_method"],
                             o["shipping_fee"], cod, uid, ts, ts, "NET_FROM_COD" if cod else "MONTHLY_TRANSFER"))
            add_log(c, cur.lastrowid, PREPARING, uid, "Đã tạo vận đơn", event_at=ts)
            g.new_sid = cur.lastrowid
    run(go, "Đã tạo vận đơn.")
    return redirect(url_for("shipment", sid=g.get("new_sid")) if g.get("new_sid") else url_for("staff"))


@app.route("/staff/shipment/<int:sid>")
@login_required(*STAFF)
def shipment(sid):
    c = get_db()
    s = c.execute("SELECT * FROM Shipments WHERE shipment_id=?", (sid,)).fetchone() or abort(404)
    logs = c.execute("SELECT * FROM ShipmentLogs WHERE shipment_id=? ORDER BY event_at, log_id", (sid,)).fetchall()
    rec = c.execute("SELECT * FROM v_cod_reconcile WHERE shipment_id=?", (sid,)).fetchone()
    return render_template("shipment.html", s=s, logs=logs, rec=rec, items=items_of(c, s["order_id"])[s["order_id"]])


@app.post("/staff/shipment/<int:sid>/status")  # F02 (bàn giao) và F03 (cập nhật theo SPX)
@login_required(*STAFF)
def update(sid):
    f = request.form
    run(lambda: apply_status(get_db(), sid, f.get("new_status"), session["user"]["id"],
                             reason=f.get("reason") or None, received_by=f.get("received_by") or None,
                             carrier_no=(f.get("carrier_tracking_no") or "").strip().upper() or None,
                             warehouse_confirmed=bool(f.get("warehouse_confirmed")),
                             event_at=parse_dt(f.get("event_at")), carrier_status=(f.get("carrier_status") or "").strip(),
                             location=(f.get("location") or "Kho").strip()), "Đã cập nhật trạng thái.")
    return redirect(url_for("shipment", sid=sid))


@app.post("/staff/shipment/<int:sid>/note")  # ghi chú nội bộ: không đổi last_update_at
@login_required(*STAFF)
def internal_note(sid):
    c = get_db()
    s = c.execute("SELECT status FROM Shipments WHERE shipment_id=?", (sid,)).fetchone() or abort(404)
    note = (request.form.get("note") or "").strip()
    if note:
        add_log(c, sid, s["status"], session["user"]["id"], note, "INTERNAL")
        flash("Đã ghi chú nội bộ.", "ok")
    return redirect(url_for("shipment", sid=sid))


@app.post("/staff/shipment/<int:sid>/cod")  # F06.2: tiền thu hộ và cước SPX
@login_required(*STAFF)
def cod(sid):
    c, f = get_db(), request.form
    act = f.get("action")

    def go():
        with tx(c):
            s = c.execute("SELECT * FROM Shipments WHERE shipment_id=?", (sid,)).fetchone() or abort(404)
            if act == "collected":
                if s["payment_method"] != "COD" or s["status"] != DELIVERED:
                    raise InvalidTransition("Chỉ đánh dấu đã thu với đơn COD đã giao.")
                c.execute("UPDATE Shipments SET cod_collected=1 WHERE shipment_id=?", (sid,))
            elif act == "remit":
                if not s["cod_collected"]:
                    raise InvalidTransition("SPX chưa thu tiền nên chưa thể ghi nhận chuyển tiền.")
                amt = int(f["remitted_amount"])
                if not 0 <= amt <= s["cod_amount"]:
                    raise InvalidTransition("Số tiền không hợp lệ.")
                c.execute("UPDATE Shipments SET cod_remitted=1, remitted_amount=?, remitted_at=? WHERE shipment_id=?",
                          (amt, f["remitted_at"], sid))
            elif act == "fee":
                fee, mode = int(f["carrier_fee"]), f["fee_settlement"]
                if fee < 0 or mode not in ("NET_FROM_COD", "MONTHLY_TRANSFER"):
                    raise InvalidTransition("Dữ liệu cước không hợp lệ.")
                if s["fee_status"] != "UNPAID":
                    raise InvalidTransition("Cước đã quyết toán, không sửa được.")
                if mode == "NET_FROM_COD" and (s["payment_method"] != "COD" or s["status"] == RETURNED):
                    raise InvalidTransition("Chỉ cấn trừ cước vào tiền thu hộ của đơn COD không bị hoàn.")
                c.execute("UPDATE Shipments SET carrier_fee=?, fee_settlement=? WHERE shipment_id=?", (fee, mode, sid))
            elif act == "fee_settle":
                if s["carrier_fee"] is None or s["fee_status"] != "UNPAID":
                    raise InvalidTransition("Chưa có bảng kê cước hoặc cước đã quyết toán.")
                if s["fee_settlement"] == "NET_FROM_COD" and not s["cod_collected"]:
                    raise InvalidTransition("SPX chưa thu COD nên chưa cấn trừ được cước.")
                c.execute("UPDATE Shipments SET fee_status=? WHERE shipment_id=?",
                          ("NETTED" if s["fee_settlement"] == "NET_FROM_COD" else "PAID", sid))
            else:
                raise InvalidTransition("Thao tác không hợp lệ.")
    try:
        run(go, "Đã lưu.")
    except (KeyError, ValueError):
        flash("Dữ liệu không hợp lệ.", "error")
    return redirect(url_for("shipment", sid=sid))


@app.route("/staff/reconcile")
@login_required(*STAFF)
def reconcile():
    c = get_db()
    rows = c.execute("SELECT * FROM v_cod_reconcile WHERE cod_state IN('WAITING','CHECK') OR fee_state IN('TO_NET','TO_PAY_MONTHLY') "
                     "OR (fee_state='NO_BILL' AND status IN('DELIVERED','RETURNED')) ORDER BY shipment_id DESC").fetchall()
    one = lambda sql: c.execute(sql).fetchone()
    waiting = one("SELECT COUNT(*) n, COALESCE(SUM(expected_remit),0) t FROM v_cod_reconcile WHERE cod_state='WAITING'")
    check = one("SELECT COUNT(*) n, COALESCE(SUM(diff),0) t FROM v_cod_reconcile WHERE cod_state='CHECK'")
    fees = one("SELECT COUNT(*) n, COALESCE(SUM(carrier_fee),0) t FROM v_cod_reconcile WHERE fee_state IN('TO_NET','TO_PAY_MONTHLY')")
    return render_template("reconcile.html", rows=rows, waiting=waiting, check=check, fees=fees)


@app.route("/staff/outbox")
@login_required(*STAFF)
def outbox():
    return render_template("outbox.html", mails=get_db().execute("SELECT * FROM EmailOutbox ORDER BY email_id DESC LIMIT 50").fetchall())


# ---------- Phiếu đóng gói + mã vạch Code 39 (quét được bằng súng quét thông thường) ----------
CODE39 = {"0": "nnnwwnwnn", "1": "wnnwnnnnw", "2": "nnwwnnnnw", "3": "wnwwnnnnn", "4": "nnnwwnnnw", "5": "wnnwwnnnn", "6": "nnwwwnnnn",
          "7": "nnnwnnwnw", "8": "wnnwnnwnn", "9": "nnwwnnwnn", "A": "wnnnnwnnw", "B": "nnwnnwnnw", "C": "wnwnnwnnn", "D": "nnnnwwnnw",
          "E": "wnnnwwnnn", "F": "nnwnwwnnn", "G": "nnnnnwwnw", "H": "wnnnnwwnn", "I": "nnwnnwwnn", "J": "nnnnwwwnn", "K": "wnnnnnnww",
          "L": "nnwnnnnww", "M": "wnwnnnnwn", "N": "nnnnwnnww", "O": "wnnnwnnwn", "P": "nnwnwnnwn", "Q": "nnnnnnwww", "R": "wnnnnnwwn",
          "S": "nnwnnnwwn", "T": "nnnnwnwwn", "U": "wwnnnnnnw", "V": "nwwnnnnnw", "W": "wwwnnnnnn", "X": "nwnnwnnnw", "Y": "wwnnwnnnn",
          "Z": "nwwnwnnnn", "-": "nwnnnnwnw", ".": "wwnnnnwnn", " ": "nwwnnnwnn", "*": "nwnnwnwnn"}


def code39_svg(text, narrow=2, height=70):
    x, bars = 0, []
    for ch in "*" + text.upper() + "*":
        for i, e in enumerate(CODE39[ch]):
            w = narrow * 3 if e == "w" else narrow
            if i % 2 == 0:
                bars.append(f'<rect x="{x}" y="0" width="{w}" height="{height}"/>')
            x += w
        x += narrow  # khoảng cách giữa các ký tự
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {x - narrow} {height}" preserveAspectRatio="none" '
            f'class="bars" role="img" aria-label="{text}">{"".join(bars)}</svg>')


app.jinja_env.globals.update(code39_svg=code39_svg)


@app.route("/staff/shipment/<int:sid>/label")
@login_required(*STAFF)
def label(sid):
    c = get_db()
    s = c.execute("SELECT * FROM Shipments WHERE shipment_id=?", (sid,)).fetchone() or abort(404)
    return render_template("label.html", s=s, items=items_of(c, s["order_id"])[s["order_id"]])


# ---------- Khách hàng: US05, US06, US07 ----------
@app.route("/account")
@login_required("CUSTOMER")
def my_orders():
    c = get_db()
    rows = c.execute("SELECT o.*, s.tracking_code, s.status AS ship_status FROM Orders o JOIN Customers cu "
                     "ON cu.customer_id=o.customer_id LEFT JOIN Shipments s ON s.order_id=o.order_id "
                     "WHERE cu.user_id=? ORDER BY o.order_id DESC", (session["user"]["id"],)).fetchall()
    notes = c.execute("SELECT * FROM Notifications WHERE user_id=? ORDER BY notification_id DESC", (session["user"]["id"],)).fetchall()
    return render_template("me.html", rows=rows, notes=notes, items=items_of(c, *[o["order_id"] for o in rows]))


@app.post("/account/notification/<int:nid>/read")
@login_required("CUSTOMER")
def mark_read(nid):
    get_db().execute("UPDATE Notifications SET is_read=1 WHERE notification_id=? AND user_id=?", (nid, session["user"]["id"]))
    return redirect(url_for("my_orders"))


def owned_order(c, oid):
    return c.execute("SELECT o.* FROM Orders o JOIN Customers cu ON cu.customer_id=o.customer_id "
                     "WHERE o.order_id=? AND cu.user_id=?", (oid, session["user"]["id"])).fetchone() or abort(404)


@app.post("/account/order/<int:oid>/cancel")
@login_required("CUSTOMER")
def cancel(oid):
    c = get_db()
    o = owned_order(c, oid)
    s = c.execute("SELECT * FROM Shipments WHERE order_id=?", (oid,)).fetchone()

    def go():
        if s:
            apply_status(c, s["shipment_id"], CANCELLED, session["user"]["id"], reason="Khách yêu cầu hủy đơn")
        elif o["order_status"] == "CONFIRMED":
            c.execute("UPDATE Orders SET order_status='CANCELLED' WHERE order_id=? AND order_status='CONFIRMED'", (oid,))
        else:
            raise InvalidTransition("Đơn không còn hủy được.")
    try:
        go(); flash("Đã hủy đơn.", "ok")
    except InvalidTransition:
        flash("Đơn đã bàn giao cho SPX, vui lòng liên hệ cửa hàng để được hỗ trợ.", "error")
    return redirect(url_for("my_orders"))


@app.post("/account/order/<int:oid>/address")
@login_required("CUSTOMER")
def change_address(oid):
    c, f = get_db(), request.form
    owned_order(c, oid)
    s = c.execute("SELECT * FROM Shipments WHERE order_id=?", (oid,)).fetchone()
    try:
        if not s or s["status"] != PREPARING:
            raise InvalidTransition("Chỉ đổi địa chỉ khi vận đơn còn ở trạng thái chuẩn bị.")
        if (f.get("ship_province") or "").strip() != s["ship_province"]:
            raise InvalidTransition("Không đổi sang tỉnh/thành khác được, hãy hủy đơn và đặt lại.")
        vals = [(f.get(k) or "").strip() for k in ("receiver_name", "receiver_phone", "ship_street", "ship_ward")]
        if not all(vals):
            raise InvalidTransition("Vui lòng nhập đủ thông tin.")
        with tx(c):
            c.execute("UPDATE Shipments SET receiver_name=?,receiver_phone=?,ship_street=?,ship_ward=? "
                      "WHERE shipment_id=? AND status='PREPARING'", (*vals, s["shipment_id"]))
            add_log(c, s["shipment_id"], PREPARING, session["user"]["id"], "Khách đổi địa chỉ giao", "INTERNAL")
        flash("Đã đổi địa chỉ giao.", "ok")
    except InvalidTransition as e:
        flash(str(e), "error")
    except sqlite3.IntegrityError:
        flash("Số điện thoại phải gồm 10 chữ số, bắt đầu bằng 0.", "error")
    return redirect(url_for("my_orders"))


if __name__ == "__main__":
    if not os.path.exists(DB_PATH) or "initdb" in __import__("sys").argv:
        init_db()
    app.run(debug=os.environ.get("BS6_DEBUG") == "1")
