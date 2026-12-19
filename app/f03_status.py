"""BS6 - F03 Cap nhat trang thai van don (logic nghiep vu, khong phu thuoc CSDL).

Cai dat cac quy tac o muc 5.1 cua bao cao: bang chuyen trang thai T1-T8, gioi han 3 lan
giao that bai, dieu kien DELIVERED / RETURNED / CANCELLED va viec ghi mot moc hanh trinh.
Ham khong sua doi vao doi tuong dau vao: tra ve ban sao moi va moc hanh trinh.
"""
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Optional

PREPARING, SHIPPING, DELIVERED = "PREPARING", "SHIPPING", "DELIVERED"
FAILED, RETURNED, CANCELLED = "FAILED", "RETURNED", "CANCELLED"
MAX_ATTEMPTS = 3

ALLOWED = {
    PREPARING: {SHIPPING, CANCELLED},
    SHIPPING: {DELIVERED, FAILED, RETURNED},
    FAILED: {SHIPPING, RETURNED},
    DELIVERED: set(), RETURNED: set(), CANCELLED: set(),
}


class InvalidTransition(ValueError):
    """Chuyen trang thai hoac du lieu cap nhat khong hop le."""


@dataclass(frozen=True)
class Shipment:
    status: str = PREPARING
    attempt_count: int = 0
    carrier_tracking_no: Optional[str] = None
    handed_over_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    returned_at: Optional[datetime] = None
    received_by: Optional[str] = None
    last_update_at: Optional[datetime] = None


def _blank(text):
    """Rong, chi co khoang trang hoac khong phai chuoi deu coi la thieu du lieu."""
    return not isinstance(text, str) or not text.strip()


def update_status(shipment, new_status, now, *, carrier_tracking_no=None,
                  received_by=None, reason=None, warehouse_confirmed=False):
    """Tra ve (shipment_moi, moc_hanh_trinh). Nem InvalidTransition neu vi pham quy tac."""
    old = shipment.status
    if not isinstance(old, str) or old not in ALLOWED:
        raise InvalidTransition(f"Trang thai hien tai khong hop le: {old}")
    if not isinstance(new_status, str) or new_status not in ALLOWED:
        raise InvalidTransition(f"Trang thai khong ton tai: {new_status}")
    if (type(shipment.attempt_count) is not int
            or not 0 <= shipment.attempt_count <= MAX_ATTEMPTS):
        raise InvalidTransition("attempt_count phai la so nguyen tu 0 den 3")
    if new_status not in ALLOWED[old]:
        raise InvalidTransition(f"Khong the chuyen {old} -> {new_status}")

    changes = {"status": new_status, "last_update_at": now}
    note = reason

    if old == PREPARING and new_status == SHIPPING:
        number = carrier_tracking_no if carrier_tracking_no is not None else shipment.carrier_tracking_no
        if _blank(number):
            raise InvalidTransition("Ban giao can ma van don SPX")
        changes.update(carrier_tracking_no=number.strip(), handed_over_at=now)
    elif new_status == CANCELLED:
        if _blank(reason):
            raise InvalidTransition("Huy van don can ly do")
    elif new_status == DELIVERED:
        if _blank(received_by):
            raise InvalidTransition("Giao thanh cong can nguoi nhan")
        changes.update(received_by=received_by.strip(), delivered_at=now)
    elif new_status == FAILED:
        if _blank(reason):
            raise InvalidTransition("Giao that bai can ly do")
        if shipment.attempt_count >= MAX_ATTEMPTS:
            raise InvalidTransition("Da dat gioi han 3 lan giao that bai")
        changes["attempt_count"] = shipment.attempt_count + 1
    elif old == FAILED and new_status == SHIPPING:
        if shipment.attempt_count >= MAX_ATTEMPTS:
            raise InvalidTransition("Da that bai 3 lan: chi duoc hoan hang")
    elif new_status == RETURNED:
        if old == SHIPPING and shipment.attempt_count > 0:
            raise InvalidTransition("Da co lan that bai: chuyen FAILED truoc (T8)")
        if not warehouse_confirmed:
            raise InvalidTransition("RETURNED can nhan vien kho xac nhan hang da ve")
        changes["returned_at"] = now

    log = {"status": new_status, "visibility": "PUBLIC", "note": note, "event_at": now}
    return replace(shipment, **changes), log
