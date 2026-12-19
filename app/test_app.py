"""Kiểm thử ứng dụng (AT01–AT12 của tài liệu). Chạy: python -m unittest test_app -v"""
import os, re, sqlite3, tempfile, unittest
os.environ["BS6_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
import app as A


class T(unittest.TestCase):
    def setUp(self):
        A.init_db(); A.app.config["TESTING"] = True
        self.c = A.app.test_client()

    def login(self, u):
        self.c.post("/staff/login" if u in ("kho1", "admin") else "/account/login", data={"username": u, "password": "bs6@2026"})
    def q(self, sql, *a):
        d = sqlite3.connect(A.DB_PATH); d.row_factory = sqlite3.Row
        try: return d.execute(sql, a).fetchall()
        finally: d.close()
    def create(self, oid=3):
        self.login("kho1"); self.c.post(f"/staff/create/{oid}")
        return self.q("SELECT * FROM Shipments WHERE order_id=?", oid)[0]
    def upd(self, sid, **d): return self.c.post(f"/staff/shipment/{sid}/status", data=d)
    def status(self, sid): return self.q("SELECT status FROM Shipments WHERE shipment_id=?", sid)[0][0]
    n = 0
    def ev(self):                       # mỗi sự kiện một thời điểm riêng
        T.n += 1; return f"2026-11-0{T.n % 9 + 1}T10:{T.n:02d}"

    def test_create_copies_order_and_code_format(self):          # US01 AC1-AC3
        s = self.create(3)
        self.assertRegex(s["tracking_code"], r"^BS6-[A-Z0-9]{10}$")
        self.assertEqual((s["cod_amount"], s["shipping_fee"], s["status"]), (485000, 35000, "PREPARING"))
        self.c.post("/staff/create/3")
        self.assertEqual(len(self.q("SELECT 1 FROM Shipments WHERE order_id=3")), 1)
        self.assertEqual(len(self.q("SELECT 1 FROM Shipments WHERE order_id=1 OR order_id=4")), 2)
        self.c.post("/staff/create/1")                            # đơn không còn CONFIRMED
        self.assertEqual(len(self.q("SELECT 1 FROM Shipments WHERE order_id=1")), 1)

    def test_online_order_has_zero_cod(self):
        self.assertEqual(self.create(2)["cod_amount"], 0)

    def test_handover_needs_unique_spx_code(self):               # US02
        sid = self.create(3)["shipment_id"]
        self.upd(sid, new_status="SHIPPING", event_at=self.ev())
        self.assertEqual(self.status(sid), "PREPARING")
        self.upd(sid, new_status="SHIPPING", carrier_tracking_no="SPXVN-DEMO-0001", event_at=self.ev())
        self.assertEqual(self.status(sid), "PREPARING")           # trùng mã
        self.upd(sid, new_status="SHIPPING", carrier_tracking_no="SPXVN-9", event_at=self.ev())
        r = self.q("SELECT * FROM Shipments WHERE shipment_id=?", sid)[0]
        self.assertEqual((r["status"], r["handed_over_at"] is not None), ("SHIPPING", True))
        self.assertEqual(self.q("SELECT order_status FROM Orders WHERE order_id=3")[0][0], "SHIPPING")

    def test_three_failures_then_only_returned(self):            # US03 AC3-AC5
        sid = self.create(3)["shipment_id"]
        self.upd(sid, new_status="SHIPPING", carrier_tracking_no="SPXVN-9", event_at=self.ev())
        self.upd(sid, new_status="FAILED", event_at=self.ev())    # thiếu lý do
        self.assertEqual(self.status(sid), "SHIPPING")
        for i in range(3):
            self.upd(sid, new_status="FAILED", reason=f"lần {i+1}", event_at=self.ev())
            if i < 2: self.upd(sid, new_status="SHIPPING", event_at=self.ev())
        self.assertEqual(self.q("SELECT attempt_count FROM Shipments WHERE shipment_id=?", sid)[0][0], 3)
        self.upd(sid, new_status="SHIPPING", event_at=self.ev()); self.assertEqual(self.status(sid), "FAILED")
        self.upd(sid, new_status="RETURNED", event_at=self.ev()); self.assertEqual(self.status(sid), "FAILED")  # chưa xác nhận kho
        self.upd(sid, new_status="RETURNED", warehouse_confirmed="1", event_at=self.ev())
        self.assertEqual(self.status(sid), "RETURNED")
        self.assertEqual(self.q("SELECT order_status FROM Orders WHERE order_id=3")[0][0], "RETURNED")

    def test_t8_direct_return_only_without_failures(self):
        sid = self.create(3)["shipment_id"]
        self.upd(sid, new_status="SHIPPING", carrier_tracking_no="SPXVN-9", event_at=self.ev())
        self.upd(sid, new_status="RETURNED", warehouse_confirmed="1", event_at=self.ev())
        self.assertEqual(self.status(sid), "RETURNED")

    def test_delivered_needs_receiver_and_notifies(self):        # US03 AC2, US05
        sid = self.create(3)["shipment_id"]
        self.upd(sid, new_status="SHIPPING", carrier_tracking_no="SPXVN-9", event_at=self.ev())
        self.upd(sid, new_status="DELIVERED", event_at=self.ev()); self.assertEqual(self.status(sid), "SHIPPING")
        self.upd(sid, new_status="DELIVERED", received_by="An", event_at=self.ev())
        self.assertEqual(self.status(sid), "DELIVERED")
        self.assertEqual(self.q("SELECT order_status FROM Orders WHERE order_id=3")[0][0], "COMPLETED")
        self.assertEqual(len(self.q("SELECT 1 FROM Notifications WHERE shipment_id=? AND user_id=1", sid)), 2)

    def test_duplicate_event_not_recorded_twice(self):           # US03 AC7: giao dịch bị rollback hoàn toàn
        sid = self.create(3)["shipment_id"]
        e = self.ev()
        self.upd(sid, new_status="SHIPPING", carrier_tracking_no="SPXVN-9", event_at=e, carrier_status="Đã lấy")
        self.upd(sid, new_status="FAILED", reason="x", event_at=e, carrier_status="Đã lấy")
        self.assertEqual(self.status(sid), "SHIPPING")
        self.assertEqual(self.q("SELECT attempt_count FROM Shipments WHERE shipment_id=?", sid)[0][0], 0)

    def test_track_public_masks_and_hides_internal(self):        # AT01-AT03
        s = self.create(3); sid = s["shipment_id"]
        self.c.post(f"/staff/shipment/{sid}/note", data={"note": "đã gọi SPX"})
        self.c.post("/logout")
        h = self.c.get("/track?q=" + s["tracking_code"].lower()).get_data(as_text=True)
        self.assertIn("*******567", h); self.assertNotIn("0901234567", h)
        self.assertNotIn("Nguyễn Huệ", h); self.assertNotIn("485000", h); self.assertNotIn("đã gọi SPX", h)
        self.assertNotIn("Nguyễn Văn An", h)
        a = self.c.get("/track?q=BS6-ZZZZZZZZZZ").get_data(as_text=True)
        b = self.c.get("/track?q=1").get_data(as_text=True)       # tra bằng số đơn không còn được
        self.assertIn("Không tìm thấy", a); self.assertIn("Không tìm thấy", b)
        self.login("an"); h = self.c.get("/track?q=" + s["tracking_code"]).get_data(as_text=True)
        self.assertIn("Nguyễn Huệ", h); self.assertNotIn("đã gọi SPX", h)   # chủ đơn thấy địa chỉ, không thấy nội bộ
        self.login("hoa"); h = self.c.get("/track?q=" + s["tracking_code"]).get_data(as_text=True)
        self.assertNotIn("Nguyễn Huệ", h)                                    # khách khác thì không

    def test_internal_note_does_not_reset_stale_clock(self):     # AT05
        before = self.q("SELECT last_update_at FROM Shipments WHERE shipment_id=1")[0][0]
        self.login("kho1"); self.c.post("/staff/shipment/1/note", data={"note": "gọi SPX"})
        self.assertEqual(self.q("SELECT last_update_at FROM Shipments WHERE shipment_id=1")[0][0], before)
        self.assertIn("BS6-K7M2Q9X4TP", self.c.get("/staff").get_data(as_text=True).split("quá 3 ngày")[1].split("</p>")[0])

    def test_permissions(self):
        self.assertEqual(self.c.get("/staff").status_code, 302)
        self.login("an"); self.assertEqual(self.c.get("/staff").status_code, 403)
        self.assertEqual(self.c.post("/staff/create/3").status_code, 403)
        self.assertEqual(self.c.post("/staff/shipment/1/status", data={"new_status": "DELIVERED", "received_by": "x"}).status_code, 403)

    def test_customer_cancel_rules(self):                        # AT06, AT07
        self.create(3); self.login("an")
        self.c.post("/account/order/3/cancel")
        self.assertEqual(self.q("SELECT status FROM Shipments WHERE order_id=3")[0][0], "CANCELLED")
        self.assertEqual(self.q("SELECT order_status FROM Orders WHERE order_id=3")[0][0], "CANCELLED")
        self.c.post("/account/order/1/cancel")                        # đã SHIPPING
        self.assertEqual(self.q("SELECT status FROM Shipments WHERE order_id=1")[0][0], "SHIPPING")
        self.login("hoa"); self.assertEqual(self.c.post("/account/order/1/cancel").status_code, 404)   # đơn người khác
        self.c.post("/account/order/4/cancel")                        # đơn COMPLETED không có quyền hủy
        self.assertEqual(self.q("SELECT order_status FROM Orders WHERE order_id=4")[0][0], "COMPLETED")

    def test_cancel_order_without_shipment_only_if_confirmed(self):
        self.login("hoa"); self.c.post("/account/order/2/cancel")
        self.assertEqual(self.q("SELECT order_status FROM Orders WHERE order_id=2")[0][0], "CANCELLED")

    def test_address_change_same_province_only(self):            # AT10, AT11
        self.create(3); self.login("an")
        d = dict(receiver_name="An", receiver_phone="0901234567", ship_street="1 Mới", ship_ward="P. X", ship_province="TP.HCM")
        self.c.post("/account/order/3/address", data=d)
        r = self.q("SELECT ship_street, cod_amount, shipping_fee FROM Shipments WHERE order_id=3")[0]
        self.assertEqual(tuple(r), ("1 Mới", 485000, 35000))
        self.c.post("/account/order/3/address", data={**d, "ship_province": "Hà Nội", "ship_street": "2 Khác"})
        self.assertEqual(self.q("SELECT ship_street FROM Shipments WHERE order_id=3")[0][0], "1 Mới")
        self.c.post("/account/order/3/address", data={**d, "receiver_phone": "123"})
        self.assertEqual(self.q("SELECT receiver_phone FROM Shipments WHERE order_id=3")[0][0], "0901234567")
        self.login("kho1"); sid = self.q("SELECT shipment_id FROM Shipments WHERE order_id=3")[0][0]
        self.upd(sid, new_status="SHIPPING", carrier_tracking_no="SPXVN-9", event_at=self.ev())
        self.login("an"); self.c.post("/account/order/3/address", data={**d, "ship_street": "3 Muộn"})   # đã bàn giao
        self.assertEqual(self.q("SELECT ship_street FROM Shipments WHERE order_id=3")[0][0], "1 Mới")

    def test_cod_reconcile(self):                                # AT08, AT09
        self.login("kho1")
        self.c.post("/staff/shipment/1/cod", data={"action": "collected"})      # chưa DELIVERED
        self.assertEqual(self.q("SELECT cod_collected FROM Shipments WHERE shipment_id=1")[0][0], 0)
        self.c.post("/staff/shipment/2/cod", data={"action": "remit", "remitted_amount": "120000", "remitted_at": "2026-11-02"})
        self.assertIn("CHECK", self.c.get("/staff/shipment/2").get_data(as_text=True))

    def test_track_lockout_after_repeated_misses(self):          # F04-A2: khóa theo phiên và theo IP
        A.MISS.clear()
        for _ in range(5): self.c.get("/track?q=BS6-ZZZZZZZZZZ")
        h = self.c.get("/track?q=BS6-K7M2Q9X4TP").get_data(as_text=True)     # mã đúng cũng bị khóa
        self.assertIn("quá nhiều lần", h); self.assertNotIn("Mã SPX", h)
        A.MISS.clear()

    def test_ui_shows_books_and_stepper(self):
        self.login("kho1"); h = self.c.get("/staff").get_data(as_text=True)
        self.assertIn("Clean Code", h); self.assertIn("Dế Mèn", h)
        self.login("an"); h = self.c.get("/account").get_data(as_text=True)
        self.assertIn("Mắt biếc", h); self.assertIn('class="steps"', h)
        self.assertEqual(self.c.get("/static/style.css").status_code, 200)

    def test_separate_portals_and_passwords(self):
        for path, user in (("/staff/login", "an"), ("/account/login", "kho1")):      # sai cổng
            self.c.post(path, data={"username": user, "password": "bs6@2026"}); self.assertEqual(self.c.get("/staff").status_code, 302)
            self.assertEqual(self.c.get("/account").status_code, 302)
        self.c.post("/staff/login", data={"username": "kho1", "password": "sai"}); self.assertEqual(self.c.get("/staff").status_code, 302)
        self.c.post("/staff/login?next=//evil.com", data={"username": "kho1", "password": "bs6@2026"})
        r = self.c.post("/staff/login?next=//evil.com", data={"username": "kho1", "password": "bs6@2026"})
        self.assertNotIn("evil.com", r.headers["Location"])
        self.assertEqual(self.c.get("/account").status_code, 403)                     # nhân viên không vào cổng khách
        self.assertIn("/staff/login", self.client_get_redirect("/staff", fresh=True))
        self.assertIn("/account/login", self.client_get_redirect("/account", fresh=True))

    def client_get_redirect(self, path, fresh=False):
        return A.app.test_client().get(path).headers["Location"]

    def test_fast_handover_scan_two_codes(self):
        s = self.create(3)
        r = self.c.post("/staff/handover", data={"tracking_code": s["tracking_code"].lower(), "carrier_tracking_no": " spxvn123 "})
        self.assertEqual(r.status_code, 302)
        row = self.q("SELECT status, carrier_tracking_no FROM Shipments WHERE shipment_id=?", s["shipment_id"])[0]
        self.assertEqual(tuple(row), ("SHIPPING", "SPXVN123"))
        self.c.post("/staff/handover", data={"tracking_code": "BS6-NOPE", "carrier_tracking_no": "X"})       # mã sai: không đổi gì
        self.assertIn("Không tìm thấy", self.c.get("/staff/handover").get_data(as_text=True))
        h = self.c.get("/staff/handover").get_data(as_text=True); self.assertIn("SPXVN123", h)
        self.c.post("/staff/handover", data={"tracking_code": s["tracking_code"], "carrier_tracking_no": "SPXVN999"})  # đã bàn giao
        self.assertEqual(self.q("SELECT carrier_tracking_no FROM Shipments WHERE shipment_id=?", s["shipment_id"])[0][0], "SPXVN123")

    def test_scan_box_finds_by_any_code(self):
        self.login("kho1")
        for code in ("BS6-K7M2Q9X4TP", "spxvn-demo-0001", "0901234567"):
            r = self.c.get("/staff/scan", query_string={"code": code}); self.assertTrue(r.headers["Location"].endswith("/staff/shipment/1"), code)
        self.assertTrue(self.c.get("/staff/scan?code=zzz").headers["Location"].endswith("/staff"))
        self.login("an"); self.assertEqual(self.c.get("/staff/scan?code=x").status_code, 403)

    def test_code39_table_and_label(self):
        pats = A.CODE39
        self.assertEqual(len(set(pats.values())), len(pats))                       # không có hai ký tự trùng mẫu
        for ch, p in pats.items(): self.assertEqual((len(p), p.count("w")), (9, 3), ch)   # Code 39: 9 phần tử, đúng 3 phần tử rộng
        s = self.create(3); h = self.c.get(f"/staff/shipment/{s['shipment_id']}/label").get_data(as_text=True)
        self.assertIn("THU HỘ 485.000", h); self.assertIn("Clean Code", h)
        svg = re.search(r"<svg.*?</svg>", h, re.S).group(0)
        widths = [int(w) for w in re.findall(r'<rect x="\d+" y="0" width="(\d+)"', svg)]
        xs = [int(x) for x in re.findall(r'<rect x="(\d+)"', svg)]
        inv = {v: k for k, v in pats.items()}                                        # giải mã ngược từ các vạch trong SVG
        gaps = [xs[i + 1] - (xs[i] + widths[i]) for i in range(len(xs) - 1)]
        elems = []
        for i, w in enumerate(widths):
            elems.append("w" if w == 6 else "n")
            if i < len(gaps): elems.append("w" if gaps[i] == 6 else "n")
        # mỗi ký tự: 5 vạch + 4 khoảng; giữa hai ký tự là khoảng hẹp (gap=2) nên chuỗi có dạng 9 + 1 + 9 + 1 ...
        chars, i = [], 0
        while i < len(elems):
            chars.append(inv["".join(elems[i:i + 9])]); i += 10
        self.assertEqual("".join(chars), "*" + s["tracking_code"] + "*")
        self.login("an"); self.assertEqual(self.c.get(f"/staff/shipment/{s['shipment_id']}/label").status_code, 403)

    def test_fee_netting_flow(self):                             # F06.2: COD trừ cước đã cấn trừ
        self.login("kho1")
        self.c.post("/staff/shipment/2/cod", data={"action": "fee_settle"})
        self.c.post("/staff/shipment/2/cod", data={"action": "fee_settle"})
        r = self.q("SELECT * FROM v_cod_reconcile WHERE shipment_id=2")[0]
        self.assertEqual((r["fee_state"], r["expected_remit"]), ("NETTED", 111000))     # 128000 - 17000
        self.c.post("/staff/shipment/2/cod", data={"action": "fee", "carrier_fee": "1", "fee_settlement": "NET_FROM_COD"})   # đã quyết toán, không sửa
        self.assertEqual(self.q("SELECT carrier_fee FROM Shipments WHERE shipment_id=2")[0][0], 17000)
        self.c.post("/staff/shipment/2/cod", data={"action": "remit", "remitted_amount": "111000", "remitted_at": "2026-11-02"})
        self.assertEqual(self.q("SELECT cod_state FROM v_cod_reconcile WHERE shipment_id=2")[0][0], "OK")
        self.assertIn("KHỚP", self.c.get("/staff/shipment/2").get_data(as_text=True))

    def test_fee_rules_online_and_returned(self):
        s = self.create(2); sid = s["shipment_id"]                              # đơn online
        self.c.post(f"/staff/handover", data={"tracking_code": s["tracking_code"], "carrier_tracking_no": "SPXVN7"})
        self.upd(sid, new_status="DELIVERED", received_by="Hoa", event_at=self.ev())
        self.c.post(f"/staff/shipment/{sid}/cod", data={"action": "fee", "carrier_fee": "15000", "fee_settlement": "NET_FROM_COD"})
        self.assertIsNone(self.q("SELECT carrier_fee FROM Shipments WHERE shipment_id=?", sid)[0][0])   # online không cấn trừ được
        self.c.post(f"/staff/shipment/{sid}/cod", data={"action": "fee", "carrier_fee": "15000", "fee_settlement": "MONTHLY_TRANSFER"})
        self.c.post(f"/staff/shipment/{sid}/cod", data={"action": "fee_settle"})
        self.assertEqual(self.q("SELECT fee_status FROM Shipments WHERE shipment_id=?", sid)[0][0], "PAID")
        s3 = self.create(3); self.c.post("/staff/handover", data={"tracking_code": s3["tracking_code"], "carrier_tracking_no": "SPXVN8"})
        self.upd(s3["shipment_id"], new_status="RETURNED", warehouse_confirmed="1", event_at=self.ev())
        self.assertEqual(self.q("SELECT fee_settlement FROM Shipments WHERE shipment_id=?", s3["shipment_id"])[0][0], "MONTHLY_TRANSFER")

    def test_reconcile_page(self):
        self.login("kho1"); h = self.c.get("/staff/reconcile").get_data(as_text=True)
        self.assertIn("BS6-R5T8W2N6ZD", h); self.assertIn("Chờ SPX chuyển", h); self.assertIn("Chờ cấn trừ vào COD", h)
        self.login("an"); self.assertEqual(self.c.get("/staff/reconcile").status_code, 403)

    def test_email_simulated_then_smtp_sent_and_failure_isolated(self):
        sid = self.create(3)["shipment_id"]
        self.c.post("/staff/handover", data={"tracking_code": self.q("SELECT tracking_code FROM Shipments WHERE shipment_id=?", sid)[0][0], "carrier_tracking_no": "SPXVN1"})
        m = self.q("SELECT * FROM EmailOutbox")[0]
        self.assertEqual((m["to_addr"], m["status"]), ("an@mail.com", "SIMULATED")); self.assertIn("/track?q=BS6-", m["body"])
        self.assertIn("an@mail.com", self.c.get("/staff/outbox").get_data(as_text=True))
        sent = []
        class OK:
            def __init__(s, *a, **k): pass
            def __enter__(s): return s
            def __exit__(s, *a): pass
            def starttls(s): pass
            def send_message(s, msg): sent.append(msg["To"])
        class Bad(OK):
            def send_message(s, msg): raise OSError("smtp down")
        old, A.os.environ["BS6_SMTP_HOST"] = A.smtplib.SMTP, "smtp.test"
        try:
            A.smtplib.SMTP = OK; self.upd(sid, new_status="DELIVERED", received_by="An", event_at=self.ev())
            self.assertEqual(sent, ["an@mail.com"])
            s2 = self.create(2)
            A.smtplib.SMTP = Bad
            self.c.post("/staff/handover", data={"tracking_code": s2["tracking_code"], "carrier_tracking_no": "SPXVN2"})
            self.assertEqual(self.q("SELECT status FROM Shipments WHERE shipment_id=?", s2["shipment_id"])[0][0], "SHIPPING")   # mail lỗi không làm hỏng cập nhật
            self.assertEqual(self.q("SELECT status FROM EmailOutbox ORDER BY email_id DESC LIMIT 1")[0][0], "FAILED")
        finally:
            A.smtplib.SMTP = old; A.os.environ.pop("BS6_SMTP_HOST")

    def test_at12_cancel_and_handover_at_same_time(self):      # AT12
        import threading
        for _ in range(6):
            A.init_db(); s = self.create(3); res = {}
            def cancel():
                cl = A.app.test_client(); cl.post("/account/login", data={"username": "an", "password": "bs6@2026"}); res["c"] = cl.post("/account/order/3/cancel")
            def hand():
                cl = A.app.test_client(); cl.post("/staff/login", data={"username": "kho1", "password": "bs6@2026"})
                res["h"] = cl.post("/staff/handover", data={"tracking_code": s["tracking_code"], "carrier_tracking_no": "SPXVN5"})
            th = [threading.Thread(target=cancel), threading.Thread(target=hand)]
            [x.start() for x in th]; [x.join() for x in th]
            st = self.q("SELECT status, carrier_tracking_no FROM Shipments WHERE order_id=3")[0]
            order = self.q("SELECT order_status FROM Orders WHERE order_id=3")[0][0]
            self.assertIn((st["status"], order), {("CANCELLED", "CANCELLED"), ("SHIPPING", "SHIPPING")})   # không bao giờ lệch nhau
            self.assertEqual(st["carrier_tracking_no"] is not None, st["status"] == "SHIPPING")

    def test_logs_are_immutable(self):
        d = sqlite3.connect(A.DB_PATH)
        for sql in ("UPDATE ShipmentLogs SET note='x'", "DELETE FROM ShipmentLogs"):
            with self.assertRaises(sqlite3.DatabaseError): d.execute(sql)


if __name__ == "__main__":
    unittest.main()
