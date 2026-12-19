"""Unit test (pytest) cho BS6 - F03 Cap nhat trang thai. Chay: pytest -v"""
from datetime import datetime
import pytest
from f03_status import (Shipment, InvalidTransition, update_status, ALLOWED,
                        PREPARING, SHIPPING, DELIVERED, FAILED, RETURNED, CANCELLED)

NOW = datetime(2026, 11, 14, 9, 0, 0)
STATES = [PREPARING, SHIPPING, DELIVERED, FAILED, RETURNED, CANCELLED]


def ship(status=PREPARING, **kw):
    base = dict(status=status)
    if status != PREPARING and status != CANCELLED:
        base.update(carrier_tracking_no="SPXVN-0001", handed_over_at=datetime(2026, 11, 1))
    base.update(kw)
    return Shipment(**base)


# ---------- Chuyen hop le (T2 - T8) ----------
def test_t2_prepare_to_shipping_sets_handover_and_number():
    s, log = update_status(ship(PREPARING), SHIPPING, NOW, carrier_tracking_no=" SPXVN-9 ")
    assert (s.status, s.carrier_tracking_no, s.handed_over_at) == (SHIPPING, "SPXVN-9", NOW)
    assert log["status"] == SHIPPING and log["visibility"] == "PUBLIC"


def test_t3_prepare_to_cancelled_with_reason():
    s, log = update_status(ship(PREPARING), CANCELLED, NOW, reason="Khach doi y")
    assert s.status == CANCELLED and log["note"] == "Khach doi y"


def test_t4_shipping_to_delivered_records_receiver_and_time():
    s, _ = update_status(ship(SHIPPING), DELIVERED, NOW, received_by="Nguyen Van An")
    assert (s.status, s.received_by, s.delivered_at) == (DELIVERED, "Nguyen Van An", NOW)


def test_t5_shipping_to_failed_increments_attempt_by_one():
    s, log = update_status(ship(SHIPPING, attempt_count=1), FAILED, NOW, reason="Khach vang nha")
    assert s.attempt_count == 2 and log["note"] == "Khach vang nha"


def test_t6_failed_to_shipping_keeps_attempt_count():
    s, _ = update_status(ship(FAILED, attempt_count=2), SHIPPING, NOW)
    assert s.status == SHIPPING and s.attempt_count == 2


def test_t7_failed_to_returned_needs_warehouse_confirmation():
    s, _ = update_status(ship(FAILED, attempt_count=3), RETURNED, NOW, warehouse_confirmed=True)
    assert s.status == RETURNED and s.returned_at == NOW


def test_t8_shipping_to_returned_only_when_no_failed_attempt():
    s, _ = update_status(ship(SHIPPING, attempt_count=0), RETURNED, NOW, warehouse_confirmed=True)
    assert s.status == RETURNED
    with pytest.raises(InvalidTransition, match="T8"):
        update_status(ship(SHIPPING, attempt_count=1), RETURNED, NOW, warehouse_confirmed=True)


# ---------- Bang chuyen: moi cap (tu, sang) khong thuoc T1-T8 deu bi tu choi ----------
# Bang ky vong viet doc lap theo muc 5.1 cua bao cao (khong lay tu ma nguon).
# Doi chieu: PREPARING->SHIPPING (T2), PREPARING->CANCELLED (T3), SHIPPING->DELIVERED (T4),
# SHIPPING->FAILED (T5), FAILED->SHIPPING (T6), FAILED->RETURNED (T7), SHIPPING->RETURNED (T8);
# T1 la buoc tao van don nen khong nam trong bang chuyen. Khop trigger trg_ship_rules.
EXPECTED_ALLOWED = {
    PREPARING: {SHIPPING, CANCELLED},
    SHIPPING: {DELIVERED, FAILED, RETURNED},
    FAILED: {SHIPPING, RETURNED},
    DELIVERED: set(), RETURNED: set(), CANCELLED: set(),
}
ILLEGAL = [(a, b) for a in STATES for b in STATES if b not in EXPECTED_ALLOWED[a]]


def test_allowed_transitions_match_requirement():
    assert ALLOWED == EXPECTED_ALLOWED


@pytest.mark.parametrize("old,new", ILLEGAL)
def test_every_illegal_pair_is_rejected(old, new):
    with pytest.raises(InvalidTransition):
        update_status(ship(old), new, NOW, carrier_tracking_no="X", received_by="A",
                      reason="r", warehouse_confirmed=True)


@pytest.mark.parametrize("final", [DELIVERED, RETURNED, CANCELLED])
def test_final_states_have_no_exit(final):
    assert ALLOWED[final] == set()


def test_failed_is_not_final():
    assert ALLOWED[FAILED] == {SHIPPING, RETURNED}


def test_unknown_status_rejected():
    with pytest.raises(InvalidTransition, match="khong ton tai"):
        update_status(ship(SHIPPING), "LOST", NOW)


# ---------- Dieu kien bat buoc ----------
@pytest.mark.parametrize("number", [None, "", "   "])
def test_handover_requires_spx_number(number):
    with pytest.raises(InvalidTransition, match="ma van don SPX"):
        update_status(ship(PREPARING), SHIPPING, NOW, carrier_tracking_no=number)


@pytest.mark.parametrize("reason", [None, "", "  "])
def test_failed_requires_reason(reason):
    with pytest.raises(InvalidTransition, match="ly do"):
        update_status(ship(SHIPPING), FAILED, NOW, reason=reason)


def test_cancel_requires_reason():
    with pytest.raises(InvalidTransition, match="ly do"):
        update_status(ship(PREPARING), CANCELLED, NOW)


@pytest.mark.parametrize("who", [None, "", " "])
def test_delivered_requires_receiver(who):
    with pytest.raises(InvalidTransition, match="nguoi nhan"):
        update_status(ship(SHIPPING), DELIVERED, NOW, received_by=who)


def test_returned_requires_warehouse_confirmation():
    with pytest.raises(InvalidTransition, match="xac nhan"):
        update_status(ship(FAILED, attempt_count=1), RETURNED, NOW)


# ---------- Gioi han 3 lan giao that bai ----------
def test_third_failure_reaches_limit_then_only_returned():
    s = ship(SHIPPING)
    for i in range(1, 4):
        s, _ = update_status(s, FAILED, NOW, reason=f"lan {i}")
        assert s.attempt_count == i
        if i < 3:
            s, _ = update_status(s, SHIPPING, NOW)
    with pytest.raises(InvalidTransition, match="3 lan"):
        update_status(s, SHIPPING, NOW)
    s, _ = update_status(s, RETURNED, NOW, warehouse_confirmed=True)
    assert s.status == RETURNED


# ---------- Tinh chat chung ----------
def test_input_is_not_mutated():
    before = ship(SHIPPING, attempt_count=1)
    update_status(before, FAILED, NOW, reason="x")
    assert before.status == SHIPPING and before.attempt_count == 1


def test_rejected_update_leaves_shipment_unchanged():
    before = ship(SHIPPING)
    with pytest.raises(InvalidTransition):
        update_status(before, PREPARING, NOW)
    assert before.status == SHIPPING and before.last_update_at is None


def test_last_update_at_is_set_on_every_valid_update():
    s, _ = update_status(ship(SHIPPING), DELIVERED, NOW, received_by="A")
    assert s.last_update_at == NOW


def test_log_entry_is_public_and_timestamped():
    _, log = update_status(ship(SHIPPING), DELIVERED, NOW, received_by="A")
    assert log == {"status": DELIVERED, "visibility": "PUBLIC", "note": None, "event_at": NOW}


# ---------- Du lieu dau vao sai (kieu, gia tri la) ----------
def test_unknown_current_status_rejected_not_keyerror():
    with pytest.raises(InvalidTransition):
        update_status(Shipment(status="UNKNOWN"), SHIPPING, NOW, carrier_tracking_no="SPXVN-1")


@pytest.mark.parametrize("number", [12345, 1.5, ["SPXVN-1"]])
def test_handover_rejects_non_string_number(number):
    with pytest.raises(InvalidTransition):
        update_status(ship(PREPARING), SHIPPING, NOW, carrier_tracking_no=number)


@pytest.mark.parametrize("who", [123, ["An"]])
def test_delivered_rejects_non_string_receiver(who):
    with pytest.raises(InvalidTransition):
        update_status(ship(SHIPPING), DELIVERED, NOW, received_by=who)


@pytest.mark.parametrize("n", [-1, 4, "1", None, True, False])
def test_attempt_count_out_of_range_or_wrong_type_rejected(n):
    with pytest.raises(InvalidTransition):
        update_status(ship(SHIPPING, attempt_count=n), FAILED, NOW, reason="Khong lien lac duoc")


def test_cannot_exceed_three_failed_attempts():
    with pytest.raises(InvalidTransition):
        update_status(ship(SHIPPING, attempt_count=3), FAILED, NOW, reason="Khach vang nha")


@pytest.mark.parametrize("bad", [None, 123, []])
def test_new_status_wrong_type_rejected(bad):
    with pytest.raises(InvalidTransition):
        update_status(ship(SHIPPING), bad, NOW)


def test_current_status_unhashable_rejected():
    with pytest.raises(InvalidTransition):
        update_status(Shipment(status=[]), SHIPPING, NOW, carrier_tracking_no="SPXVN-1")


@pytest.mark.parametrize("bad", [123, ["Khach vang nha"]])
@pytest.mark.parametrize("old,new", [(SHIPPING, FAILED), (PREPARING, CANCELLED)])
def test_reason_wrong_type_rejected(old, new, bad):
    with pytest.raises(InvalidTransition):
        update_status(ship(old), new, NOW, reason=bad)
