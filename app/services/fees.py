"""F07 Bao phi giao hang theo can nang va vung (dich vu BS6 cung cap cho BS3)."""
import math
from .common import RuleError, _same_province


# ------------------------------------------------------------------ Bao phi giao hang theo can nang va vung (gia lap bang gia SPX)
SERVICES = ('Tiêu chuẩn', 'Nhanh')
# Phi co ban cho kien toi da 500 g: (noi tinh, lien tinh). Moi 500 g tiep theo (tinh tron len) cong them FEE_EXTRA.
FEE_BASE = {'Tiêu chuẩn': (18000, 25000), 'Nhanh': (32000, 47000)}
FEE_EXTRA = {'Tiêu chuẩn': 4000, 'Nhanh': 6000}
MAX_WEIGHT_G = 20000


def order_weight(items):
    """Tong can nang (gam) cua mot danh sach dong hang co weight_g va quantity."""
    return sum(int(i['weight_g']) * int(i['quantity']) for i in items)


def quote_fee(service, province, weight_g, shop_province='TP.HCM'):
    """Phi giao hang = phi co ban theo goi va vung (noi tinh / lien tinh) + phu phi theo tung 500 g vuot 500 g dau."""
    if service not in FEE_BASE:
        raise RuleError('Gói giao hàng không hợp lệ.')
    if weight_g <= 0:
        raise RuleError('Đơn hàng phải có ít nhất một cuốn sách.')
    if weight_g > MAX_WEIGHT_G:
        raise RuleError(f'Đơn nặng quá {MAX_WEIGHT_G // 1000} kg, vui lòng tách thành nhiều đơn.')
    base = FEE_BASE[service][0 if _same_province(province, shop_province) else 1]
    return base + max(math.ceil(weight_g / 500) - 1, 0) * FEE_EXTRA[service]


def quote_all(province, weight_g, shop_province='TP.HCM'):
    """Bao phi cho moi goi giao hang - day la dich vu Module 6 cung cap cho trang dat hang (BS3) goi vao."""
    return {svc: quote_fee(svc, province, weight_g, shop_province) for svc in SERVICES}
