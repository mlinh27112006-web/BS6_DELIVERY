"""Nghiep vu giao hang BS6, chia theo chuc nang de nhieu nguoi cung lam khong dung nhau:

  common.py         ham dung chung, hang so, RuleError, ghi nhat ky va thong bao, gia lap BS3
  fees.py           F07  bao phi giao hang theo can nang va vung
  shipments.py      F01  tao van don | F02 ban giao cho SPX | F03 cap nhat trang thai va hanh trinh
  order_changes.py  F05  huy don, doi dia chi khi chua ban giao
  tracking.py       F04  tra cuu hanh trinh va thong bao cho khach
  cod.py            F06  giam sat van don, tien thu ho COD, cuoc SPX
  incidents.py      F08  su co van chuyen va yeu cau boi thuong SPX
  accounts.py       dang ky khach hang (thay cho BS1 Phan quyen)

Noi khac chi can `from app import services as sv` roi goi sv.ten_ham nhu truoc.
Moi ham ghi chay trong mot giao dich do noi goi (views) mo bang db.tx; loi nghiep vu nem RuleError."""
from .common import *                      # noqa: F401,F403
from .common import _same_province         # noqa: F401
from .fees import *                        # noqa: F401,F403
from .shipments import *                   # noqa: F401,F403
from .order_changes import *               # noqa: F401,F403
from .tracking import *                    # noqa: F401,F403
from .cod import *                         # noqa: F401,F403
from .incidents import *                   # noqa: F401,F403
from .accounts import *                    # noqa: F401,F403
