import React, { useState, useMemo, useEffect } from 'react';
import {
  Package,
  Truck,
  Search,
  Bell,
  Activity,
  DollarSign,
  GitPullRequest,
  BookOpen,
  ShieldCheck,
  User,
  UserCheck,
  UserX,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  ArrowRight,
  Plus,
  Lock,
  ExternalLink,
  Info,
  Filter,
  MapPin,
  CreditCard,
  Check,
  AlertCircle,
  Sliders,
  Database
} from 'lucide-react';

// ============================================================================
// HẰNG SỐ & CẤU HÌNH NGHIỆP VỤ MODULE BS6 (THEO TÀI LIỆU ĐẶC TẢ NHÓM 08)
// ============================================================================

// Mốc thời gian chuẩn của hệ thống demo (17/11/2026 10:00:00) để khớp chính xác các ca dữ liệu mẫu chậm 5 ngày & 4 ngày
const DEMO_NOW = new Date('2026-11-17T10:00:00');

const STATUS_META = {
  PREPARING: {
    label: 'Chờ bàn giao',
    code: 'PREPARING',
    bg: 'bg-slate-100',
    text: 'text-slate-700',
    border: 'border-slate-300',
    dot: 'bg-slate-500',
    desc: 'Đã tạo vận đơn, chưa bàn giao cho SPX. Còn hủy hoặc đổi địa chỉ (cùng tỉnh/thành) được.'
  },
  SHIPPING: {
    label: 'Đang giao',
    code: 'SHIPPING',
    bg: 'bg-blue-50',
    text: 'text-blue-700',
    border: 'border-blue-200',
    dot: 'bg-blue-600',
    desc: 'Đã bàn giao cho SPX và đang vận chuyển. Không còn hủy hoặc đổi địa chỉ trên BS6.'
  },
  FAILED: {
    label: 'Giao thất bại',
    code: 'FAILED',
    bg: 'bg-amber-50',
    text: 'text-amber-700',
    border: 'border-amber-200',
    dot: 'bg-amber-500',
    desc: 'SPX giao thất bại (có lý do). Có thể giao lại (về SHIPPING) hoặc hoàn hàng; sau 3 lần chỉ còn RETURNED.'
  },
  DELIVERED: {
    label: 'Giao thành công',
    code: 'DELIVERED',
    bg: 'bg-emerald-50',
    text: 'text-emerald-700',
    border: 'border-emerald-200',
    dot: 'bg-emerald-600',
    desc: 'Trạng thái kết thúc: Giao thành công; bắt buộc có thời điểm giao và người nhận.'
  },
  RETURNED: {
    label: 'Đã hoàn về kho',
    code: 'RETURNED',
    bg: 'bg-purple-50',
    text: 'text-purple-700',
    border: 'border-purple-200',
    dot: 'bg-purple-600',
    desc: 'Trạng thái kết thúc: Hàng đã thực sự về kho của cửa hàng và nhân viên kho đã xác nhận (có returned_at).'
  },
  CANCELLED: {
    label: 'Đã hủy',
    code: 'CANCELLED',
    bg: 'bg-rose-50',
    text: 'text-rose-700',
    border: 'border-rose-200',
    dot: 'bg-rose-600',
    desc: 'Trạng thái kết thúc: Vận đơn bị hủy trước khi bàn giao (từ PREPARING), theo yêu cầu đã được BS3 chấp thuận.'
  }
};

const COD_STATE_META = {
  NOT_COD: { label: 'NOT_COD', desc: 'Đơn thanh toán online', bg: 'bg-slate-100 text-slate-600 border-slate-200' },
  NOT_COLLECTED: { label: 'NOT_COLLECTED', desc: 'SPX chưa thu tiền', bg: 'bg-gray-100 text-gray-700 border-gray-300' },
  WAITING: { label: 'WAITING', desc: 'SPX đã thu, chờ chuyển', bg: 'bg-amber-50 text-amber-700 border-amber-300' },
  OK: { label: 'OK', desc: 'Đã đối soát khớp (lệch = 0)', bg: 'bg-emerald-50 text-emerald-700 border-emerald-300' },
  CHECK: { label: 'CHECK', desc: 'Lệch đối soát - Cần khiếu nại SPX', bg: 'bg-rose-100 text-rose-800 border-rose-300 font-semibold' }
};

const FEE_STATE_META = {
  NO_BILL: { label: 'NO_BILL', desc: 'Chưa có bảng kê cước', bg: 'bg-slate-100 text-slate-600 border-slate-200' },
  TO_NET: { label: 'TO_NET', desc: 'Chờ cấn trừ vào COD', bg: 'bg-sky-50 text-sky-700 border-sky-200' },
  TO_PAY_MONTHLY: { label: 'TO_PAY_MONTHLY', desc: 'Trả theo bảng kê tháng', bg: 'bg-orange-50 text-orange-700 border-orange-200' },
  NETTED: { label: 'NETTED', desc: 'Đã cấn trừ vào COD', bg: 'bg-indigo-50 text-indigo-700 border-indigo-200' },
  PAID: { label: 'PAID', desc: 'Cửa hàng đã trả cước', bg: 'bg-emerald-50 text-emerald-700 border-emerald-200' }
};

const ROLES = [
  { id: 'WAREHOUSE', name: 'Nhân viên kho', short: 'NV Kho', userId: 3, desc: 'Tạo vận đơn, bàn giao SPX, cập nhật trạng thái, đối soát COD' },
  { id: 'ADMIN', name: 'Quản trị viên', short: 'Quản trị viên', userId: 4, desc: 'Kế thừa toàn quyền NV kho + cấu hình ngưỡng cảnh báo chậm' },
  { id: 'CUSTOMER', name: 'Khách hàng (Nguyễn Văn An)', short: 'KH: Nguyễn Văn An', userId: 1, desc: 'Tra cứu đơn của mình, xem thông báo, gửi yêu cầu hủy/đổi địa chỉ' },
  { id: 'GUEST', name: 'Khách vãng lai (Chưa đăng nhập)', short: 'Khách vãng lai', userId: null, desc: 'Tra cứu công khai bị che SĐT, tên, ẩn địa chỉ & COD, giới hạn 5 lần sai' }
];

// ============================================================================
// HÀM TIỆN ÍCH ĐỊNH DẠNG & NGHIỆP VỤ
// ============================================================================

const formatVND = (amount) => {
  if (amount === null || amount === undefined) return '—';
  return new Intl.NumberFormat('vi-VN').format(amount) + ' đ';
};

const formatDateTime = (isoStr) => {
  if (!isoStr) return '—';
  const d = new Date(isoStr);
  if (isNaN(d.getTime())) return isoStr;
  const pad = (n) => String(n).padStart(2, '0');
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
};

const formatDateOnly = (isoStr) => {
  if (!isoStr) return '—';
  const d = new Date(isoStr);
  if (isNaN(d.getTime())) return isoStr;
  const pad = (n) => String(n).padStart(2, '0');
  return `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`;
};

const getDaysSince = (isoStr) => {
  if (!isoStr) return 0;
  const d = new Date(isoStr);
  const diffMs = DEMO_NOW.getTime() - d.getTime();
  return Math.floor(diffMs / (1000 * 60 * 60 * 24));
};

const generateTrackingCode = (existingCodes) => {
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  let code = '';
  do {
    let suffix = '';
    for (let i = 0; i < 10; i++) {
      suffix += chars.charAt(Math.floor(Math.random() * chars.length));
    }
    code = `BS6-${suffix}`;
  } while (existingCodes.includes(code));
  return code;
};

const maskReceiverName = (fullName) => {
  if (!fullName) return '***';
  const parts = fullName.trim().split(/\s+/);
  return `${parts[0]} ***`;
};

const maskPhone = (phone) => {
  if (!phone || phone.length < 3) return '***';
  return `***${phone.slice(-3)}`;
};

const computeReconcileRow = (shipment) => {
  const isCod = shipment.payment_method === 'COD';
  const expected_remit = isCod
    ? shipment.cod_amount - (shipment.fee_status === 'NETTED' && shipment.carrier_fee ? shipment.carrier_fee : 0)
    : null;

  const diff =
    isCod && shipment.cod_remitted === 1 && shipment.remitted_amount !== null
      ? shipment.remitted_amount - expected_remit
      : null;

  let cod_state = 'NOT_COD';
  if (!isCod) {
    cod_state = 'NOT_COD';
  } else if (shipment.cod_collected === 0) {
    cod_state = 'NOT_COLLECTED';
  } else if (shipment.cod_remitted === 0) {
    cod_state = 'WAITING';
  } else if (diff === 0) {
    cod_state = 'OK';
  } else {
    cod_state = 'CHECK';
  }

  let fee_state = 'NO_BILL';
  if (shipment.carrier_fee === null || shipment.carrier_fee === undefined) {
    fee_state = 'NO_BILL';
  } else if (shipment.fee_status === 'NETTED') {
    fee_state = 'NETTED';
  } else if (shipment.fee_status === 'PAID') {
    fee_state = 'PAID';
  } else if (shipment.fee_settlement === 'MONTHLY_TRANSFER') {
    fee_state = 'TO_PAY_MONTHLY';
  } else {
    fee_state = 'TO_NET';
  }

  return {
    ...shipment,
    expected_remit,
    diff,
    cod_state,
    fee_state
  };
};

// ============================================================================
// DỮ LIỆU MẪU KHỞI TẠO SẴN (KHỚP TÀI LIỆU ĐẶC TẢ NHÓM 08)
// ============================================================================

const INITIAL_CONFIRMED_ORDERS = [
  {
    order_id: 1,
    customer_id: 101,
    user_id: 1,
    receiver_name: 'Nguyễn Văn An',
    receiver_phone: '0905123789',
    ship_street: '459 Tôn Đức Thắng',
    ship_ward: 'Phường Hòa Khánh Nam, Quận Liên Chiểu',
    ship_province: 'Đà Nẵng',
    service: 'SPX Tiêu Chuẩn',
    payment_method: 'COD',
    shipping_fee: 22000,
    cod_amount: 297000,
    created_at: '2026-11-17T08:15:00',
    items: [
      { book_id: 'B01', title: 'Nhà Giả Kim (Tái Bản 2024)', author: 'Paulo Coelho', qty: 1, price: 79000 },
      { book_id: 'B02', title: 'Đắc Nhân Tâm (Khổ Lớn)', author: 'Dale Carnegie', qty: 2, price: 98000 }
    ]
  },
  {
    order_id: 2,
    customer_id: 102,
    user_id: 2,
    receiver_name: 'Lê Thị Hoa',
    receiver_phone: '0914888321',
    ship_street: '18 Lê Lợi',
    ship_ward: 'Phường Vĩnh Ninh',
    ship_province: 'Huế',
    service: 'SPX Tiêu Chuẩn',
    payment_method: 'ONLINE',
    shipping_fee: 25000,
    cod_amount: 0,
    created_at: '2026-11-17T08:40:00',
    items: [
      { book_id: 'B03', title: 'Tuổi Trẻ Đáng Giá Bao Nhiêu', author: 'Rosie Nguyễn', qty: 1, price: 95000 },
      { book_id: 'B04', title: 'Mắt Biếc', author: 'Nguyễn Nhật Ánh', qty: 1, price: 110000 }
    ]
  },
  {
    order_id: 3,
    customer_id: 101,
    user_id: 1,
    receiver_name: 'Nguyễn Văn An',
    receiver_phone: '0905123789',
    ship_street: '120 Nguyễn Văn Linh',
    ship_ward: 'Phường Nam Dương, Quận Hải Châu',
    ship_province: 'Đà Nẵng',
    service: 'SPX Nhanh',
    payment_method: 'COD',
    shipping_fee: 18000,
    cod_amount: 165000,
    created_at: '2026-11-17T09:10:00',
    items: [
      { book_id: 'B05', title: 'Cây Cam Ngọt Của Tôi', author: 'José Mauro de Vasconcelos', qty: 1, price: 147000 }
    ]
  }
];

const INITIAL_SHIPMENTS = [
  {
    shipment_id: 1,
    order_id: 101,
    user_id: 1,
    tracking_code: 'BS6-K7M2Q9X4TP',
    carrier_tracking_no: 'SPXVN-DEMO-0001',
    carrier: 'SPX',
    service: 'SPX Tiêu Chuẩn',
    receiver_name: 'Nguyễn Văn An',
    receiver_phone: '0905123789',
    ship_street: '459 Tôn Đức Thắng',
    ship_ward: 'Phường Hòa Khánh Nam, Quận Liên Chiểu',
    ship_province: 'Đà Nẵng',
    payment_method: 'COD',
    shipping_fee: 22000,
    cod_amount: 297000,
    cod_collected: 0,
    cod_remitted: 0,
    remitted_amount: null,
    remitted_at: null,
    carrier_fee: null,
    fee_settlement: 'NET_FROM_COD',
    fee_status: 'UNPAID',
    status: 'SHIPPING',
    attempt_count: 1,
    received_by: null,
    created_by: 3,
    created_at: '2026-11-11T08:30:00',
    handed_over_at: '2026-11-11T09:00:00',
    delivered_at: null,
    returned_at: null,
    last_update_at: '2026-11-12T08:00:00',
    items: [
      { book_id: 'B06', title: 'Clean Code - Mã Sạch', author: 'Robert C. Martin', qty: 1, price: 275000 }
    ]
  },
  {
    shipment_id: 2,
    order_id: 104,
    user_id: 2,
    tracking_code: 'BS6-R5T8W1N6YZ',
    carrier_tracking_no: 'SPXVN-DEMO-0002',
    carrier: 'SPX',
    service: 'SPX Tiêu Chuẩn',
    receiver_name: 'Trần Minh Tuấn',
    receiver_phone: '0935666412',
    ship_street: '72 Bạch Đằng',
    ship_ward: 'Phường Hải Châu 1, Quận Hải Châu',
    ship_province: 'Đà Nẵng',
    payment_method: 'COD',
    shipping_fee: 18000,
    cod_amount: 128000,
    cod_collected: 1,
    cod_remitted: 0,
    remitted_amount: null,
    remitted_at: null,
    carrier_fee: 17000,
    fee_settlement: 'NET_FROM_COD',
    fee_status: 'UNPAID',
    status: 'DELIVERED',
    attempt_count: 1,
    received_by: 'Trần Minh Tuấn',
    created_by: 3,
    created_at: '2026-11-13T10:00:00',
    handed_over_at: '2026-11-13T14:00:00',
    delivered_at: '2026-11-15T10:15:00',
    returned_at: null,
    last_update_at: '2026-11-15T10:15:00',
    items: [
      { book_id: 'B07', title: 'Sapiens: Lược Sử Loài Người', author: 'Yuval Noah Harari', qty: 1, price: 110000 }
    ]
  },
  {
    shipment_id: 3,
    order_id: 105,
    user_id: 1,
    tracking_code: 'BS6-P9L4M2X8VC',
    carrier_tracking_no: 'SPXVN-DEMO-0003',
    carrier: 'SPX',
    service: 'SPX Nhanh',
    receiver_name: 'Nguyễn Văn An',
    receiver_phone: '0905123789',
    ship_street: '459 Tôn Đức Thắng',
    ship_ward: 'Phường Hòa Khánh Nam, Quận Liên Chiểu',
    ship_province: 'Đà Nẵng',
    payment_method: 'COD',
    shipping_fee: 22000,
    cod_amount: 297000,
    cod_collected: 1,
    cod_remitted: 1,
    remitted_amount: 270000,
    remitted_at: '2026-11-16',
    carrier_fee: 17000,
    fee_settlement: 'NET_FROM_COD',
    fee_status: 'NETTED',
    status: 'DELIVERED',
    attempt_count: 0,
    received_by: 'Nguyễn Văn An',
    created_by: 3,
    created_at: '2026-11-12T08:00:00',
    handed_over_at: '2026-11-12T10:30:00',
    delivered_at: '2026-11-14T15:20:00',
    returned_at: null,
    last_update_at: '2026-11-14T15:20:00',
    items: [
      { book_id: 'B08', title: 'Thiết Kế Hệ Thống Dữ Liệu Lớn', author: 'Martin Kleppmann', qty: 1, price: 275000 }
    ]
  },
  {
    shipment_id: 4,
    order_id: 106,
    user_id: 5,
    tracking_code: 'BS6-H3J7K9D2QW',
    carrier_tracking_no: 'SPXVN-DEMO-0004',
    carrier: 'SPX',
    service: 'SPX Tiêu Chuẩn',
    receiver_name: 'Phạm Thu Hà',
    receiver_phone: '0987234561',
    ship_street: '215 Nguyễn Công Trứ',
    ship_ward: 'Phường An Hải Bắc, Quận Sơn Trà',
    ship_province: 'Đà Nẵng',
    payment_method: 'COD',
    shipping_fee: 18000,
    cod_amount: 185000,
    cod_collected: 0,
    cod_remitted: 0,
    remitted_amount: null,
    remitted_at: null,
    carrier_fee: null,
    fee_settlement: 'NET_FROM_COD',
    fee_status: 'UNPAID',
    status: 'FAILED',
    attempt_count: 2,
    received_by: null,
    created_by: 3,
    created_at: '2026-11-11T14:00:00',
    handed_over_at: '2026-11-11T16:00:00',
    delivered_at: null,
    returned_at: null,
    last_update_at: '2026-11-13T09:30:00',
    items: [
      { book_id: 'B09', title: 'Hoàng Tử Bé', author: 'Antoine de Saint-Exupéry', qty: 2, price: 83500 }
    ]
  },
  {
    shipment_id: 5,
    order_id: 107,
    user_id: 6,
    tracking_code: 'BS6-M8N2B5V7CX',
    carrier_tracking_no: 'SPXVN-DEMO-0005',
    carrier: 'SPX',
    service: 'SPX Tiêu Chuẩn',
    receiver_name: 'Hoàng Quốc Bảo',
    receiver_phone: '0909555999',
    ship_street: '88 Hùng Vương',
    ship_ward: 'Phường Phú Hội',
    ship_province: 'Huế',
    payment_method: 'COD',
    shipping_fee: 35000,
    cod_amount: 215000,
    cod_collected: 0,
    cod_remitted: 0,
    remitted_amount: null,
    remitted_at: null,
    carrier_fee: 32000,
    fee_settlement: 'MONTHLY_TRANSFER',
    fee_status: 'UNPAID',
    status: 'RETURNED',
    attempt_count: 3,
    received_by: null,
    created_by: 3,
    created_at: '2026-11-05T09:00:00',
    handed_over_at: '2026-11-05T11:00:00',
    delivered_at: null,
    returned_at: '2026-11-12T16:45:00',
    last_update_at: '2026-11-12T16:45:00',
    items: [
      { book_id: 'B10', title: 'Lập Trình Hướng Đối Tượng Java', author: 'Khoa Toán - Tin', qty: 1, price: 180000 }
    ]
  },
  {
    shipment_id: 6,
    order_id: 108,
    user_id: 1,
    tracking_code: 'BS6-Z4X6C8V1BN',
    carrier_tracking_no: null,
    carrier: 'SPX',
    service: 'SPX Tiêu Chuẩn',
    receiver_name: 'Nguyễn Văn An',
    receiver_phone: '0905123789',
    ship_street: '45 Lê Duẩn',
    ship_ward: 'Phường Hải Châu 1, Quận Hải Châu',
    ship_province: 'Đà Nẵng',
    payment_method: 'ONLINE',
    shipping_fee: 18000,
    cod_amount: 0,
    cod_collected: 0,
    cod_remitted: 0,
    remitted_amount: null,
    remitted_at: null,
    carrier_fee: null,
    fee_settlement: 'MONTHLY_TRANSFER',
    fee_status: 'UNPAID',
    status: 'PREPARING',
    attempt_count: 0,
    received_by: null,
    created_by: 3,
    created_at: '2026-11-17T07:30:00',
    handed_over_at: null,
    delivered_at: null,
    returned_at: null,
    last_update_at: '2026-11-17T07:30:00',
    items: [
      { book_id: 'B11', title: 'Giải Tích Hàm Một Biến', author: 'NXB Giáo Dục', qty: 1, price: 120000 }
    ]
  }
];

const INITIAL_LOGS = [
  { log_id: 101, shipment_id: 1, status: 'PREPARING', visibility: 'PUBLIC', location: 'Kho BookShop Đà Nẵng', note: 'Đã tạo vận đơn từ đơn #101', carrier_status: '', event_at: '2026-11-11T08:30:00', changed_by: 3, created_at: '2026-11-11T08:30:00' },
  { log_id: 102, shipment_id: 1, status: 'SHIPPING', visibility: 'PUBLIC', location: 'Kho BookShop Đà Nẵng', note: 'Đã bàn giao cho SPX (SPXVN-DEMO-0001)', carrier_status: 'Đã lấy hàng thành công', event_at: '2026-11-11T09:00:00', changed_by: 3, created_at: '2026-11-11T09:05:00' },
  { log_id: 103, shipment_id: 1, status: 'FAILED', visibility: 'PUBLIC', location: 'Bưu cục Liên Chiểu - Đà Nẵng', note: 'Khách không nghe máy', carrier_status: 'Giao hàng không thành công - Không liên lạc được', event_at: '2026-11-11T14:20:00', changed_by: 3, created_at: '2026-11-11T15:00:00' },
  { log_id: 104, shipment_id: 1, status: 'SHIPPING', visibility: 'PUBLIC', location: 'Bưu cục Liên Chiểu - Đà Nẵng', note: 'SPX giao lại', carrier_status: 'Đang giao hàng lần 2', event_at: '2026-11-12T08:00:00', changed_by: 3, created_at: '2026-11-12T08:10:00' },
  { log_id: 105, shipment_id: 1, status: 'SHIPPING', visibility: 'INTERNAL', location: 'CSKH / Kho BookShop', note: 'Đã gọi tổng đài SPX hối giao gấp vì đơn chậm cập nhật', carrier_status: 'Ghi chú nội bộ kho', event_at: '2026-11-16T10:00:00', changed_by: 3, created_at: '2026-11-16T10:00:00' },
  { log_id: 201, shipment_id: 2, status: 'PREPARING', visibility: 'PUBLIC', location: 'Kho BookShop Đà Nẵng', note: 'Đã tạo vận đơn từ đơn #104', carrier_status: '', event_at: '2026-11-13T10:00:00', changed_by: 3, created_at: '2026-11-13T10:00:00' },
  { log_id: 202, shipment_id: 2, status: 'SHIPPING', visibility: 'PUBLIC', location: 'Kho BookShop Đà Nẵng', note: 'Đã bàn giao cho SPX (SPXVN-DEMO-0002)', carrier_status: 'Đã lấy hàng', event_at: '2026-11-13T14:00:00', changed_by: 3, created_at: '2026-11-13T14:05:00' },
  { log_id: 203, shipment_id: 2, status: 'FAILED', visibility: 'PUBLIC', location: 'Bưu cục Hải Châu - Đà Nẵng', note: 'Khách hẹn giao giờ hành chính hôm sau', carrier_status: 'Giao không thành công - Khách hẹn lại', event_at: '2026-11-14T17:30:00', changed_by: 3, created_at: '2026-11-14T18:00:00' },
  { log_id: 204, shipment_id: 2, status: 'DELIVERED', visibility: 'PUBLIC', location: '72 Bạch Đằng, Hải Châu, Đà Nẵng', note: 'Giao thành công cho Trần Minh Tuấn', carrier_status: 'Giao hàng thành công', event_at: '2026-11-15T10:15:00', changed_by: 3, created_at: '2026-11-15T10:20:00' },
  { log_id: 301, shipment_id: 3, status: 'PREPARING', visibility: 'PUBLIC', location: 'Kho BookShop Đà Nẵng', note: 'Đã tạo vận đơn từ đơn #105', carrier_status: '', event_at: '2026-11-12T08:00:00', changed_by: 3, created_at: '2026-11-12T08:00:00' },
  { log_id: 302, shipment_id: 3, status: 'SHIPPING', visibility: 'PUBLIC', location: 'Kho BookShop Đà Nẵng', note: 'Đã bàn giao cho SPX (SPXVN-DEMO-0003)', carrier_status: 'Đã nhận hàng từ người gửi', event_at: '2026-11-12T10:30:00', changed_by: 3, created_at: '2026-11-12T10:35:00' },
  { log_id: 303, shipment_id: 3, status: 'DELIVERED', visibility: 'PUBLIC', location: '459 Tôn Đức Thắng, Liên Chiểu, Đà Nẵng', note: 'Giao thành công cho Nguyễn Văn An', carrier_status: 'Giao hàng thành công', event_at: '2026-11-14T15:20:00', changed_by: 3, created_at: '2026-11-14T15:30:00' },
  { log_id: 401, shipment_id: 4, status: 'PREPARING', visibility: 'PUBLIC', location: 'Kho BookShop Đà Nẵng', note: 'Đã tạo vận đơn từ đơn #106', carrier_status: '', event_at: '2026-11-11T14:00:00', changed_by: 3, created_at: '2026-11-11T14:00:00' },
  { log_id: 402, shipment_id: 4, status: 'SHIPPING', visibility: 'PUBLIC', location: 'Kho BookShop Đà Nẵng', note: 'Đã bàn giao cho SPX (SPXVN-DEMO-0004)', carrier_status: 'Đã lấy hàng', event_at: '2026-11-11T16:00:00', changed_by: 3, created_at: '2026-11-11T16:05:00' },
  { log_id: 403, shipment_id: 4, status: 'FAILED', visibility: 'PUBLIC', location: 'Bưu cục Sơn Trà - Đà Nẵng', note: 'Thuê bao quý khách vừa gọi tạm thời không liên lạc được', carrier_status: 'Giao thất bại lần 1', event_at: '2026-11-12T11:00:00', changed_by: 3, created_at: '2026-11-12T11:15:00' },
  { log_id: 404, shipment_id: 4, status: 'SHIPPING', visibility: 'PUBLIC', location: 'Bưu cục Sơn Trà - Đà Nẵng', note: 'SPX tiếp tục giao lại lần 2', carrier_status: 'Đang giao hàng', event_at: '2026-11-13T08:00:00', changed_by: 3, created_at: '2026-11-13T08:05:00' },
  { log_id: 405, shipment_id: 4, status: 'FAILED', visibility: 'PUBLIC', location: 'Bưu cục Sơn Trà - Đà Nẵng', note: 'Khách hẹn giao lại vào ngày mai nhưng không nghe máy', carrier_status: 'Giao thất bại lần 2', event_at: '2026-11-13T09:30:00', changed_by: 3, created_at: '2026-11-13T09:45:00' },
  { log_id: 501, shipment_id: 5, status: 'PREPARING', visibility: 'PUBLIC', location: 'Kho BookShop Đà Nẵng', note: 'Đã tạo vận đơn từ đơn #107', carrier_status: '', event_at: '2026-11-05T09:00:00', changed_by: 3, created_at: '2026-11-05T09:00:00' },
  { log_id: 502, shipment_id: 5, status: 'SHIPPING', visibility: 'PUBLIC', location: 'Kho BookShop Đà Nẵng', note: 'Đã bàn giao cho SPX (SPXVN-DEMO-0005)', carrier_status: 'Đã lấy hàng', event_at: '2026-11-05T11:00:00', changed_by: 3, created_at: '2026-11-05T11:05:00' },
  { log_id: 503, shipment_id: 5, status: 'FAILED', visibility: 'PUBLIC', location: 'Bưu cục Phú Hội - Huế', note: 'Người nhận từ chối nhận hàng (lần 3/3)', carrier_status: 'Giao thất bại lần 3 - Người nhận từ bỏ hàng', event_at: '2026-11-09T15:00:00', changed_by: 3, created_at: '2026-11-09T15:10:00' },
  { log_id: 504, shipment_id: 5, status: 'RETURNED', visibility: 'PUBLIC', location: 'Kho BookShop Đà Nẵng', note: 'Nhân viên kho đã nhận lại hàng hoàn nguyên vẹn từ SPX', carrier_status: 'Hoàn hàng thành công', event_at: '2026-11-12T16:45:00', changed_by: 3, created_at: '2026-11-12T16:45:00' },
  { log_id: 601, shipment_id: 6, status: 'PREPARING', visibility: 'PUBLIC', location: 'Kho BookShop Đà Nẵng', note: 'Đã tạo vận đơn từ đơn #108 (Thanh toán ONLINE)', carrier_status: '', event_at: '2026-11-17T07:30:00', changed_by: 3, created_at: '2026-11-17T07:30:00' }
];

const INITIAL_NOTIFICATIONS = [
  { notification_id: 1, user_id: 1, shipment_id: 3, tracking_code: 'BS6-P9L4M2X8VC', order_id: 105, status: 'DELIVERED', message: 'Đơn #105 (BS6-P9L4M2X8VC) đã giao thành công cho Nguyễn Văn An.', channel: 'WEB', is_read: 0, created_at: '2026-11-14T15:30:00' },
  { notification_id: 2, user_id: 1, shipment_id: 1, tracking_code: 'BS6-K7M2Q9X4TP', order_id: 101, status: 'SHIPPING', message: 'Đơn #101 (BS6-K7M2Q9X4TP) đang được SPX giao lại lần 2.', channel: 'WEB', is_read: 0, created_at: '2026-11-12T08:10:00' },
  { notification_id: 3, user_id: 1, shipment_id: 1, tracking_code: 'BS6-K7M2Q9X4TP', order_id: 101, status: 'FAILED', message: 'Đơn #101 (BS6-K7M2Q9X4TP) giao không thành công (Khách không nghe máy), SPX sẽ giao lại.', channel: 'WEB', is_read: 1, created_at: '2026-11-11T15:00:00' },
  { notification_id: 4, user_id: 1, shipment_id: 1, tracking_code: 'BS6-K7M2Q9X4TP', order_id: 101, status: 'SHIPPING', message: 'Đơn #101 (BS6-K7M2Q9X4TP) đã bàn giao cho SPX (SPXVN-DEMO-0001).', channel: 'WEB', is_read: 1, created_at: '2026-11-11T09:05:00' }
];

const INITIAL_BS3_REQUESTS = [
  {
    req_id: 'REQ-01',
    order_id: 108,
    tracking_code: 'BS6-Z4X6C8V1BN',
    type: 'CHANGE_ADDRESS',
    bs3_approved: true,
    new_receiver_name: 'Nguyễn Văn An',
    new_receiver_phone: '0905123789',
    new_street: '120 Nguyễn Văn Linh',
    new_ward: 'Phường Nam Dương, Quận Hải Châu',
    new_province: 'Đà Nẵng',
    reason: 'Khách chuyển sang nhận tại văn phòng công ty trong ngày',
    result_status: 'PENDING',
    result_note: '',
    created_at: '2026-11-17T08:50:00'
  },
  {
    req_id: 'REQ-02',
    order_id: 101,
    tracking_code: 'BS6-K7M2Q9X4TP',
    type: 'CANCEL_ORDER',
    bs3_approved: true,
    new_receiver_name: '',
    new_receiver_phone: '',
    new_street: '',
    new_ward: '',
    new_province: '',
    reason: 'Khách đổi ý muốn hủy đơn hàng',
    result_status: 'REJECTED',
    result_note: 'Từ chối: đã bàn giao cho SPX (SHIPPING). Vui lòng liên hệ cửa hàng để được hỗ trợ.',
    created_at: '2026-11-16T14:20:00'
  },
  {
    req_id: 'REQ-03',
    order_id: 108,
    tracking_code: 'BS6-Z4X6C8V1BN',
    type: 'CHANGE_ADDRESS',
    bs3_approved: true,
    new_receiver_name: 'Nguyễn Văn An',
    new_receiver_phone: '0905123789',
    new_street: '25 Lê Lợi',
    new_ward: 'Phường Vĩnh Ninh',
    new_province: 'Huế',
    reason: 'Khách đi công tác đột xuất tại Huế',
    result_status: 'REJECTED',
    result_note: 'Từ chối: Địa chỉ mới khác tỉnh/thành (Đà Nẵng → Huế). Gợi ý hủy đơn rồi đặt lại để chốt lại phí giao.',
    created_at: '2026-11-17T08:10:00'
  }
];

const StatusBadge = ({ status, size = 'sm' }) => {
  const meta = STATUS_META[status] || STATUS_META.PREPARING;
  const sizeClass = size === 'lg' ? 'px-3 py-1 text-sm' : 'px-2.5 py-0.5 text-xs';
  return (
    <span className={`inline-flex items-center gap-1.5 font-medium rounded-full border ${meta.bg} ${meta.text} ${meta.border} ${sizeClass}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${meta.dot}`} />
      <span>{meta.code}</span>
      <span className="opacity-75 font-normal hidden sm:inline">({meta.label})</span>
    </span>
  );
};


export default function App() {
  const [currentRole, setCurrentRole] = useState('WAREHOUSE');
  const [activeTab, setActiveTab] = useState('F01');
  const [selectedShipmentId, setSelectedShipmentId] = useState(1);

  const [confirmedOrders, setConfirmedOrders] = useState(INITIAL_CONFIRMED_ORDERS);
  const [shipments, setShipments] = useState(INITIAL_SHIPMENTS);
  const [logs, setLogs] = useState(INITIAL_LOGS);
  const [notifications, setNotifications] = useState(INITIAL_NOTIFICATIONS);
  const [bs3Requests, setBs3Requests] = useState(INITIAL_BS3_REQUESTS);

  const [slowThresholdDays, setSlowThresholdDays] = useState(3);
  const [toast, setToast] = useState(null);
  const showToast = (type, title, detail) => {
    setToast({ type, title, detail, id: Date.now() });
  };

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 5000);
    return () => clearTimeout(timer);
  }, [toast]);

  const [bookModalOrder, setBookModalOrder] = useState(null);
  const [showSpecModal, setShowSpecModal] = useState(false);

  const handleRoleChange = (newRole) => {
    setCurrentRole(newRole);
    if (newRole === 'GUEST') {
      setActiveTab('F04_TRACK');
    } else if (newRole === 'CUSTOMER') {
      if (!['F04_TRACK', 'F04_NOTIF'].includes(activeTab)) {
        setActiveTab('F04_TRACK');
      }
    } else {
      if (activeTab === 'F04_NOTIF') {
        setActiveTab('F06_1');
      }
    }
    const roleObj = ROLES.find((r) => r.id === newRole);
    showToast('info', `Đã chuyển vai trò: ${roleObj?.name}`, roleObj?.desc);
  };

  const customerUnreadCount = useMemo(() => {
    return notifications.filter((n) => n.user_id === 1 && n.is_read === 0).length;
  }, [notifications]);

  const pushNotification = (shipment, newStatus, customMsg) => {
    if (!shipment.user_id) return;
    const defaultMsgs = {
      PREPARING: `Đơn #${shipment.order_id} (${shipment.tracking_code}) đã được tạo vận đơn và đang chuẩn bị hàng.`,
      SHIPPING: `Đơn #${shipment.order_id} (${shipment.tracking_code}) đã bàn giao cho SPX (${shipment.carrier_tracking_no || 'đang cập nhật'}).`,
      DELIVERED: `Đơn #${shipment.order_id} (${shipment.tracking_code}) đã giao thành công.`,
      FAILED: `Đơn #${shipment.order_id} (${shipment.tracking_code}) giao không thành công, SPX sẽ sắp xếp giao lại.`,
      RETURNED: `Đơn #${shipment.order_id} (${shipment.tracking_code}) đã hoàn về kho cửa hàng.`,
      CANCELLED: `Đơn #${shipment.order_id} (${shipment.tracking_code}) đã được hủy theo yêu cầu.`
    };
    const newNotif = {
      notification_id: Date.now() + Math.floor(Math.random() * 1000),
      user_id: shipment.user_id,
      shipment_id: shipment.shipment_id,
      tracking_code: shipment.tracking_code,
      order_id: shipment.order_id,
      status: newStatus,
      message: customMsg || defaultMsgs[newStatus],
      channel: 'WEB',
      is_read: 0,
      created_at: new Date().toISOString()
    };
    setNotifications((prev) => [newNotif, ...prev]);
  };

  // F01
  const [f01Search, setF01Search] = useState('');
  const filteredConfirmedOrders = useMemo(() => {
    const q = f01Search.trim().toLowerCase();
    return confirmedOrders.filter((o) => {
      if (!q) return true;
      return (
        `#${o.order_id}`.includes(q) ||
        String(o.order_id).includes(q) ||
        o.receiver_name.toLowerCase().includes(q) ||
        o.receiver_phone.includes(q)
      );
    });
  }, [confirmedOrders, f01Search]);

  const handleCreateShipment = (order) => {
    if (shipments.some((s) => s.order_id === order.order_id)) {
      showToast('error', 'Từ chối tạo vận đơn (UNIQUE order_id)', `Đơn #${order.order_id} đã có vận đơn trong hệ thống.`);
      return;
    }
    if (!/^0[0-9]{9}$/.test(order.receiver_phone)) {
      showToast('error', 'Vi phạm ck_ship_phone', 'Số điện thoại người nhận không đúng 10 chữ số bắt đầu bằng 0.');
      return;
    }

    const nowIso = new Date().toISOString();
    const newTrackingCode = generateTrackingCode(shipments.map((s) => s.tracking_code));
    const newShipmentId = Math.max(0, ...shipments.map((s) => s.shipment_id)) + 1;

    const newShipment = {
      shipment_id: newShipmentId,
      order_id: order.order_id,
      user_id: order.user_id,
      tracking_code: newTrackingCode,
      carrier_tracking_no: null,
      carrier: 'SPX',
      service: order.service,
      receiver_name: order.receiver_name,
      receiver_phone: order.receiver_phone,
      ship_street: order.ship_street,
      ship_ward: order.ship_ward,
      ship_province: order.ship_province,
      payment_method: order.payment_method,
      shipping_fee: order.shipping_fee,
      cod_amount: order.payment_method === 'COD' ? order.cod_amount : 0,
      cod_collected: 0,
      cod_remitted: 0,
      remitted_amount: null,
      remitted_at: null,
      carrier_fee: null,
      fee_settlement: order.payment_method === 'COD' ? 'NET_FROM_COD' : 'MONTHLY_TRANSFER',
      fee_status: 'UNPAID',
      status: 'PREPARING',
      attempt_count: 0,
      received_by: null,
      created_by: currentRole === 'ADMIN' ? 4 : 3,
      created_at: nowIso,
      handed_over_at: null,
      delivered_at: null,
      returned_at: null,
      last_update_at: nowIso,
      items: order.items
    };

    const initialLog = {
      log_id: Date.now(),
      shipment_id: newShipmentId,
      status: 'PREPARING',
      visibility: 'PUBLIC',
      location: 'Kho BookShop Đà Nẵng',
      note: `Tạo vận đơn từ đơn đã xác nhận #${order.order_id} (Sao chép thông tin từ BS3)`,
      carrier_status: '',
      event_at: nowIso,
      changed_by: currentRole === 'ADMIN' ? 4 : 3,
      created_at: nowIso
    };

    setShipments((prev) => [newShipment, ...prev]);
    setLogs((prev) => [...prev, initialLog]);
    setConfirmedOrders((prev) => prev.filter((o) => o.order_id !== order.order_id));
    pushNotification(newShipment, 'PREPARING');

    setSelectedShipmentId(newShipmentId);
    setActiveTab('F02_03');
    showToast(
      'success',
      `Tạo vận đơn ${newTrackingCode} thành công (F01)`,
      `Đơn #${order.order_id} đã chuyển sang trạng thái PREPARING. Đang mở Chi tiết vận đơn.`
    );
  };

  // F02 & F03
  const currentShipment = useMemo(() => {
    return shipments.find((s) => s.shipment_id === selectedShipmentId) || shipments[0];
  }, [shipments, selectedShipmentId]);

  const currentShipmentLogs = useMemo(() => {
    if (!currentShipment) return [];
    return logs
      .filter((l) => l.shipment_id === currentShipment.shipment_id)
      .sort((a, b) => new Date(a.event_at).getTime() - new Date(b.event_at).getTime());
  }, [logs, currentShipment]);

  const [spxCodeInput, setSpxCodeInput] = useState('');
  const [cancelReasonInput, setCancelReasonInput] = useState('');
  const [showCancelBox, setShowCancelBox] = useState(false);

  const [f03NewStatus, setF03NewStatus] = useState('DELIVERED');
  const [f03CarrierStatus, setF03CarrierStatus] = useState('');
  const [f03EventAt, setF03EventAt] = useState('2026-11-17T09:45');
  const [f03Location, setF03Location] = useState('Bưu cục SPX Đà Nẵng');
  const [f03Visibility, setF03Visibility] = useState('PUBLIC');
  const [f03ReceivedBy, setF03ReceivedBy] = useState('');
  const [f03Note, setF03Note] = useState('');

  useEffect(() => {
    if (!currentShipment) return;
    setSpxCodeInput('');
    setShowCancelBox(false);
    setCancelReasonInput('');
    if (currentShipment.status === 'SHIPPING') {
      setF03NewStatus('DELIVERED');
      setF03ReceivedBy(currentShipment.receiver_name);
    } else if (currentShipment.status === 'FAILED') {
      if (currentShipment.attempt_count >= 3) {
        setF03NewStatus('RETURNED');
      } else {
        setF03NewStatus('SHIPPING');
      }
      setF03ReceivedBy('');
    }
    setF03CarrierStatus('');
    setF03Note('');
    setF03Visibility('PUBLIC');
  }, [currentShipment?.shipment_id, currentShipment?.status]);

  const handleHandoverToSPX = (e) => {
    e.preventDefault();
    if (!currentShipment) return;
    if (currentShipment.status !== 'PREPARING') {
      showToast('error', 'Lỗi máy trạng thái (trg_ship_rules)', 'Chỉ vận đơn ở trạng thái PREPARING mới được bàn giao cho SPX.');
      return;
    }
    const trimmedCode = spxCodeInput.trim().toUpperCase();
    if (!trimmedCode) {
      showToast('error', 'Vi phạm ck_ship_carrier', 'Mã vận đơn SPX (carrier_tracking_no) không được để trống.');
      return;
    }
    if (shipments.some((s) => s.carrier_tracking_no && s.carrier_tracking_no.toUpperCase() === trimmedCode)) {
      showToast('error', 'Vi phạm UNIQUE carrier_tracking_no (Lỗi 1062)', `Mã vận đơn SPX "${trimmedCode}" đã tồn tại ở vận đơn khác.`);
      return;
    }

    const nowIso = new Date().toISOString();
    const updated = {
      ...currentShipment,
      status: 'SHIPPING',
      carrier_tracking_no: trimmedCode,
      handed_over_at: nowIso,
      last_update_at: nowIso
    };
    const newLog = {
      log_id: Date.now(),
      shipment_id: currentShipment.shipment_id,
      status: 'SHIPPING',
      visibility: 'PUBLIC',
      location: 'Kho BookShop Đà Nẵng',
      note: `Đã bàn giao cho SPX (${trimmedCode})`,
      carrier_status: 'Đã lấy hàng thành công',
      event_at: nowIso,
      changed_by: currentRole === 'ADMIN' ? 4 : 3,
      created_at: nowIso
    };

    setShipments((prev) => prev.map((s) => (s.shipment_id === currentShipment.shipment_id ? updated : s)));
    setLogs((prev) => [...prev, newLog]);
    pushNotification(updated, 'SHIPPING');
    setSpxCodeInput('');

    showToast(
      'success',
      'Bàn giao cho SPX thành công (T2)',
      `Vận đơn ${currentShipment.tracking_code} đã chuyển sang SHIPPING với mã ${trimmedCode}. Đã gửi thông báo cho khách & báo BS3.`
    );
  };

  const handleCancelPreparingShipment = () => {
    if (!currentShipment || currentShipment.status !== 'PREPARING') {
      showToast('error', 'Lỗi trg_ship_rules (T3)', 'Chỉ có thể hủy vận đơn khi còn trạng thái PREPARING.');
      return;
    }
    const reason = cancelReasonInput.trim();
    if (!reason) {
      showToast('error', 'Vi phạm ck_log_reason', 'Mốc CANCELLED bắt buộc phải nhập lý do hủy.');
      return;
    }

    const nowIso = new Date().toISOString();
    const updated = {
      ...currentShipment,
      status: 'CANCELLED',
      last_update_at: nowIso
    };
    const newLog = {
      log_id: Date.now(),
      shipment_id: currentShipment.shipment_id,
      status: 'CANCELLED',
      visibility: 'PUBLIC',
      location: 'Kho BookShop Đà Nẵng',
      note: reason,
      carrier_status: '',
      event_at: nowIso,
      changed_by: currentRole === 'ADMIN' ? 4 : 3,
      created_at: nowIso
    };

    setShipments((prev) => prev.map((s) => (s.shipment_id === currentShipment.shipment_id ? updated : s)));
    setLogs((prev) => [...prev, newLog]);
    pushNotification(updated, 'CANCELLED', `Đơn #${updated.order_id} (${updated.tracking_code}) đã hủy. Lý do: ${reason}`);
    setShowCancelBox(false);
    setCancelReasonInput('');

    showToast('success', 'Đã hủy vận đơn (T3)', `Vận đơn ${currentShipment.tracking_code} đã chuyển sang CANCELLED.`);
  };

  const handleUpdateStatusF03 = (e) => {
    e.preventDefault();
    if (!currentShipment) return;
    const oldStatus = currentShipment.status;
    const newStatus = f03NewStatus;

    if (!['SHIPPING', 'FAILED'].includes(oldStatus)) {
      showToast('error', 'Trạng thái kết thúc', `Vận đơn đang ở trạng thái ${oldStatus}, không thể cập nhật thêm.`);
      return;
    }

    const isValidTransition =
      (oldStatus === 'SHIPPING' && ['DELIVERED', 'FAILED', 'RETURNED'].includes(newStatus)) ||
      (oldStatus === 'FAILED' && ['SHIPPING', 'RETURNED'].includes(newStatus));

    if (!isValidTransition) {
      showToast('error', 'Lỗi trg_ship_rules (SQLSTATE 45000)', `Chuyển trạng thái từ ${oldStatus} sang ${newStatus} không hợp lệ theo bảng 5.1.`);
      return;
    }

    if (oldStatus === 'SHIPPING' && newStatus === 'RETURNED' && currentShipment.attempt_count > 0) {
      showToast(
        'error',
        'Vi phạm quy tắc T8 (trg_ship_rules)',
        `Vận đơn đã có ${currentShipment.attempt_count} lần giao thất bại: phải chuyển qua FAILED trước rồi mới được RETURNED.`
      );
      return;
    }

    if (oldStatus === 'FAILED' && newStatus === 'SHIPPING' && currentShipment.attempt_count >= 3) {
      showToast(
        'error',
        'Vi phạm quy tắc quá 3 lần thất bại (trg_ship_rules)',
        'Đã giao thất bại đủ 3/3 lần (người nhận bị coi là từ bỏ hàng): chỉ được chuyển sang RETURNED.'
      );
      return;
    }

    if (newStatus === 'DELIVERED' && !f03ReceivedBy.trim()) {
      showToast('error', 'Vi phạm ck_ship_delivered', 'Trạng thái DELIVERED bắt buộc phải nhập Người nhận hàng thực tế (received_by).');
      return;
    }

    if (newStatus === 'FAILED' && !f03Note.trim()) {
      showToast('error', 'Vi phạm ck_log_reason', 'Mốc FAILED bắt buộc phải nhập lý do giao thất bại vào ghi chú.');
      return;
    }

    const eventIso = f03EventAt ? new Date(f03EventAt).toISOString() : new Date().toISOString();
    const carrierStatusClean = f03CarrierStatus.trim();

    const isDuplicateEvent = logs.some(
      (l) =>
        l.shipment_id === currentShipment.shipment_id &&
        new Date(l.event_at).getTime() === new Date(eventIso).getTime() &&
        l.carrier_status === carrierStatusClean
    );

    if (isDuplicateEvent) {
      showToast(
        'error',
        'Trùng sự kiện SPX (UNIQUE uq_log_event - Lỗi 1062)',
        'Sự kiện này (cùng vận đơn, thời điểm sự kiện và trạng thái SPX) đã được ghi nhận trước đó.'
      );
      return;
    }

    const nowIso = new Date().toISOString();
    const isInternal = f03Visibility === 'INTERNAL';
    const nextAttemptCount =
      newStatus === 'FAILED' && oldStatus !== 'FAILED'
        ? currentShipment.attempt_count + 1
        : currentShipment.attempt_count;

    const nextFeeSettlement = newStatus === 'RETURNED' ? 'MONTHLY_TRANSFER' : currentShipment.fee_settlement;

    const updated = {
      ...currentShipment,
      status: newStatus,
      attempt_count: nextAttemptCount,
      received_by: newStatus === 'DELIVERED' ? f03ReceivedBy.trim() : currentShipment.received_by,
      delivered_at: newStatus === 'DELIVERED' ? eventIso : currentShipment.delivered_at,
      returned_at: newStatus === 'RETURNED' ? eventIso : currentShipment.returned_at,
      fee_settlement: nextFeeSettlement,
      last_update_at: isInternal ? currentShipment.last_update_at : nowIso
    };

    const defaultNoteMap = {
      DELIVERED: `Đã giao thành công cho ${f03ReceivedBy.trim()}`,
      SHIPPING: 'SPX tiếp tục giao lại',
      RETURNED: 'Nhân viên kho xác nhận hàng đã hoàn về kho cửa hàng'
    };

    const newLog = {
      log_id: Date.now(),
      shipment_id: currentShipment.shipment_id,
      status: newStatus,
      visibility: f03Visibility,
      location: f03Location.trim() || 'Bưu cục SPX',
      note: f03Note.trim() || defaultNoteMap[newStatus] || 'Cập nhật trạng thái theo SPX',
      carrier_status: carrierStatusClean,
      event_at: eventIso,
      changed_by: currentRole === 'ADMIN' ? 4 : 3,
      created_at: nowIso
    };

    setShipments((prev) => prev.map((s) => (s.shipment_id === currentShipment.shipment_id ? updated : s)));
    setLogs((prev) => [...prev, newLog]);

    if (!isInternal && newStatus !== oldStatus) {
      pushNotification(updated, newStatus);
    }

    setF03Note('');
    setF03CarrierStatus('');

    showToast(
      'success',
      `Đã cập nhật vận đơn sang ${newStatus}`,
      isInternal
        ? 'Đã ghi mốc INTERNAL (Không làm mới đồng hồ cảnh báo chậm 3 ngày).'
        : 'Đã cập nhật hành trình PUBLIC và gửi thông báo cho khách hàng.'
    );
  };

  const handleRecordReturningInTransit = () => {
    if (!currentShipment || !['SHIPPING', 'FAILED'].includes(currentShipment.status)) return;
    const nowIso = new Date().toISOString();
    const newLog = {
      log_id: Date.now(),
      shipment_id: currentShipment.shipment_id,
      status: currentShipment.status,
      visibility: 'PUBLIC',
      location: 'Trung tâm trung chuyển SPX',
      note: 'SPX báo đang chuyển hoàn về kho cửa hàng (chưa về tới kho)',
      carrier_status: 'Đang hoàn hàng về người gửi',
      event_at: nowIso,
      changed_by: currentRole === 'ADMIN' ? 4 : 3,
      created_at: nowIso
    };
    setLogs((prev) => [...prev, newLog]);
    setShipments((prev) =>
      prev.map((s) => (s.shipment_id === currentShipment.shipment_id ? { ...s, last_update_at: nowIso } : s))
    );
    showToast(
      'info',
      'Đã ghi mốc "SPX đang hoàn hàng" (Quy tắc A5)',
      'Chỉ thêm mốc hành trình, vận đơn chưa đổi sang RETURNED cho đến khi kho nhận được hàng thực tế.'
    );
  };

  const handleConfirmReturnedToWarehouse = () => {
    if (!currentShipment) return;
    if (currentShipment.status === 'SHIPPING' && currentShipment.attempt_count > 0) {
      showToast(
        'error',
        'Bị chặn bởi trigger T8',
        `Vận đơn đã có ${currentShipment.attempt_count} lần giao thất bại. Hãy cập nhật sang FAILED trước khi xác nhận hoàn kho.`
      );
      return;
    }
    if (!['SHIPPING', 'FAILED'].includes(currentShipment.status)) return;

    const nowIso = new Date().toISOString();
    const updated = {
      ...currentShipment,
      status: 'RETURNED',
      returned_at: nowIso,
      fee_settlement: 'MONTHLY_TRANSFER',
      last_update_at: nowIso
    };
    const newLog = {
      log_id: Date.now(),
      shipment_id: currentShipment.shipment_id,
      status: 'RETURNED',
      visibility: 'PUBLIC',
      location: 'Kho BookShop Đà Nẵng',
      note: 'Nhân viên kho đã xác nhận hàng hoàn về kho an toàn',
      carrier_status: 'Hoàn hàng thành công',
      event_at: nowIso,
      changed_by: currentRole === 'ADMIN' ? 4 : 3,
      created_at: nowIso
    };
    setShipments((prev) => prev.map((s) => (s.shipment_id === currentShipment.shipment_id ? updated : s)));
    setLogs((prev) => [...prev, newLog]);
    pushNotification(updated, 'RETURNED');
    showToast(
      'success',
      'Đã xác nhận hàng hoàn về kho (RETURNED)',
      'Đã lưu returned_at và chuyển cách trả cước về MONTHLY_TRANSFER theo quy tắc ck_ship_fee_return.'
    );
  };

  // F04
  const [trackInput, setTrackInput] = useState('BS6-K7M2Q9X4TP');
  const [trackedResult, setTrackedResult] = useState(null);
  const [trackErrorMsg, setTrackErrorMsg] = useState('');
  const [failedTrackAttempts, setFailedTrackAttempts] = useState(0);
  const [lockoutUntil, setLockoutUntil] = useState(null);

  const isTrackLocked = lockoutUntil && Date.now() < lockoutUntil;

  const handleTrackShipment = (codeOverride) => {
    const codeToSearch = (typeof codeOverride === 'string' ? codeOverride : trackInput).trim().toUpperCase();
    if (typeof codeOverride === 'string') {
      setTrackInput(codeToSearch);
    }

    if (isTrackLocked) {
      setTrackedResult(null);
      setTrackErrorMsg('Bạn đã tra cứu sai 5 lần liên tiếp trong 10 phút. Chức năng tạm khóa 15 phút để chống dò mã (NFR03 / V04).');
      return;
    }

    if (!codeToSearch) {
      setTrackedResult(null);
      setTrackErrorMsg('Vui lòng nhập mã tra cứu định dạng BS6-XXXXXXXXXX.');
      return;
    }

    const found = shipments.find((s) => s.tracking_code.toUpperCase() === codeToSearch);
    const isUnauthorizedCustomer = currentRole === 'CUSTOMER' && found && found.user_id !== 1;

    if (!found || isUnauthorizedCustomer) {
      const nextFails = failedTrackAttempts + 1;
      setFailedTrackAttempts(nextFails);
      setTrackedResult(null);
      if (nextFails >= 5) {
        const lockTime = Date.now() + 15 * 60 * 1000;
        setLockoutUntil(lockTime);
        setTrackErrorMsg('Không tìm thấy. Hệ thống đã tạm khóa tra cứu trong 15 phút do nhập sai 5 lần liên tiếp (Ca kiểm thử V04).');
      } else {
        setTrackErrorMsg(`Không tìm thấy. (Cảnh báo bảo mật: sai ${nextFails}/5 lần trước khi tạm khóa 15 phút)`);
      }
      return;
    }

    setFailedTrackAttempts(0);
    setTrackErrorMsg('');
    setTrackedResult(found);
  };

  useEffect(() => {
    if (activeTab === 'F04_TRACK' && !trackedResult && !trackErrorMsg && !isTrackLocked) {
      const defaultShip = shipments.find((s) => s.tracking_code === 'BS6-K7M2Q9X4TP');
      if (defaultShip) setTrackedResult(defaultShip);
    }
  }, [activeTab]);

  // US05 Notifications
  const customerNotifications = useMemo(() => {
    return notifications
      .filter((n) => n.user_id === 1)
      .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
  }, [notifications]);

  const handleMarkNotifRead = (notifId) => {
    setNotifications((prev) =>
      prev.map((n) => (n.notification_id === notifId ? { ...n, is_read: 1 } : n))
    );
  };

  const handleMarkAllNotifsRead = () => {
    setNotifications((prev) =>
      prev.map((n) => (n.user_id === 1 ? { ...n, is_read: 1 } : n))
    );
    showToast('success', 'Đã đánh dấu tất cả thông báo là đã đọc', 'Số thông báo chưa đọc đã giảm về 0.');
  };

  // F06.1
  const [f06StatusFilter, setF06StatusFilter] = useState('ALL');
  const [f06SearchQuery, setF06SearchQuery] = useState('');

  const statusCounts = useMemo(() => {
    const counts = { PREPARING: 0, SHIPPING: 0, FAILED: 0, DELIVERED: 0, RETURNED: 0, CANCELLED: 0 };
    shipments.forEach((s) => {
      if (counts[s.status] !== undefined) counts[s.status]++;
    });
    return counts;
  }, [shipments]);

  const slowShipments = useMemo(() => {
    return shipments
      .filter((s) => ['SHIPPING', 'FAILED'].includes(s.status))
      .map((s) => {
        const daysLate = getDaysSince(s.last_update_at);
        const sLogs = logs
          .filter((l) => l.shipment_id === s.shipment_id && l.status === 'FAILED')
          .sort((a, b) => new Date(b.event_at).getTime() - new Date(a.event_at).getTime());
        return {
          ...s,
          daysLate,
          latestFailReason: sLogs[0]?.note || null
        };
      })
      .filter((s) => s.daysLate >= slowThresholdDays)
      .sort((a, b) => b.daysLate - a.daysLate);
  }, [shipments, logs, slowThresholdDays]);

  const filteredAllShipments = useMemo(() => {
    const q = f06SearchQuery.trim().toLowerCase();
    return shipments.filter((s) => {
      if (f06StatusFilter !== 'ALL' && s.status !== f06StatusFilter) return false;
      if (!q) return true;
      return (
        s.tracking_code.toLowerCase().includes(q) ||
        (s.carrier_tracking_no && s.carrier_tracking_no.toLowerCase().includes(q)) ||
        s.receiver_phone.includes(q) ||
        s.receiver_name.toLowerCase().includes(q) ||
        `#${s.order_id}`.includes(q)
      );
    });
  }, [shipments, f06StatusFilter, f06SearchQuery]);

  // F06.2
  const [codFilter, setCodFilter] = useState('ALL');
  const [feeFilter, setFeeFilter] = useState('ALL');
  const [selectedReconcileId, setSelectedReconcileId] = useState(2);

  const reconcileRows = useMemo(() => {
    return shipments.map(computeReconcileRow);
  }, [shipments]);

  const filteredReconcileRows = useMemo(() => {
    return reconcileRows.filter((r) => {
      if (codFilter === 'WAITING_CHECK' && !['WAITING', 'CHECK'].includes(r.cod_state)) return false;
      if (codFilter !== 'ALL' && codFilter !== 'WAITING_CHECK' && r.cod_state !== codFilter) return false;

      if (feeFilter === 'UNSETTLED' && !['TO_NET', 'TO_PAY_MONTHLY'].includes(r.fee_state)) return false;
      if (feeFilter !== 'ALL' && feeFilter !== 'UNSETTLED' && r.fee_state !== feeFilter) return false;

      return true;
    });
  }, [reconcileRows, codFilter, feeFilter]);

  const selectedReconcileRow = useMemo(() => {
    return reconcileRows.find((r) => r.shipment_id === selectedReconcileId) || reconcileRows[0];
  }, [reconcileRows, selectedReconcileId]);

  const [recRemitDate, setRecRemitDate] = useState('2026-11-17');
  const [recRemitAmount, setRecRemitAmount] = useState('');
  const [recCarrierFee, setRecCarrierFee] = useState('');
  const [recFeeSettlement, setRecFeeSettlement] = useState('NET_FROM_COD');
  const [recFeeStatus, setRecFeeStatus] = useState('UNPAID');

  useEffect(() => {
    if (!selectedReconcileRow) return;
    setRecRemitDate(selectedReconcileRow.remitted_at || '2026-11-17');
    setRecRemitAmount(
      selectedReconcileRow.remitted_amount !== null && selectedReconcileRow.remitted_amount !== undefined
        ? String(selectedReconcileRow.remitted_amount)
        : ''
    );
    setRecCarrierFee(
      selectedReconcileRow.carrier_fee !== null && selectedReconcileRow.carrier_fee !== undefined
        ? String(selectedReconcileRow.carrier_fee)
        : ''
    );
    setRecFeeSettlement(selectedReconcileRow.fee_settlement);
    setRecFeeStatus(selectedReconcileRow.fee_status);
  }, [selectedReconcileRow?.shipment_id]);

  const handleMarkCodCollected = () => {
    if (!selectedReconcileRow) return;
    if (selectedReconcileRow.payment_method !== 'COD') {
      showToast('error', 'Vi phạm ck_ship_cod_flags', 'Đơn thanh toán ONLINE không có tiền thu hộ COD.');
      return;
    }
    if (selectedReconcileRow.status !== 'DELIVERED') {
      showToast('error', 'Vi phạm ck_ship_cod_flags', 'Chỉ đơn COD đã giao thành công (DELIVERED) mới được đánh dấu SPX đã thu tiền.');
      return;
    }
    if (selectedReconcileRow.cod_collected === 1) {
      showToast('info', 'Đã ghi nhận trước đó', 'Vận đơn này đã được đánh dấu SPX thu tiền.');
      return;
    }

    setShipments((prev) =>
      prev.map((s) => (s.shipment_id === selectedReconcileRow.shipment_id ? { ...s, cod_collected: 1 } : s))
    );
    showToast(
      'success',
      `Đã bật cờ SPX thu tiền (${selectedReconcileRow.tracking_code})`,
      `Trạng thái tiền hàng chuyển sang WAITING (${formatVND(selectedReconcileRow.cod_amount)}).`
    );
  };

  const handleSaveReconcile = (e) => {
    e.preventDefault();
    if (!selectedReconcileRow) return;

    const feeVal = recCarrierFee.trim() === '' ? null : Number(recCarrierFee);
    if (feeVal !== null && (isNaN(feeVal) || feeVal < 0)) {
      showToast('error', 'Vi phạm ck_ship_carrier_fee', 'Cước SPX phải là số >= 0.');
      return;
    }

    if (recFeeStatus !== 'UNPAID' && feeVal === null) {
      showToast('error', 'Vi phạm ck_ship_carrier_fee', 'Chưa nhập cước SPX (carrier_fee IS NULL) thì trạng thái cước bắt buộc là UNPAID.');
      return;
    }

    if (recFeeSettlement === 'NET_FROM_COD') {
      if (selectedReconcileRow.payment_method !== 'COD') {
        showToast('error', 'Vi phạm ck_ship_fee_online', 'Đơn ONLINE không thể cấn trừ vào COD, bắt buộc chọn MONTHLY_TRANSFER.');
        return;
      }
      if (selectedReconcileRow.status === 'RETURNED') {
        showToast('error', 'Vi phạm ck_ship_fee_return', 'Đơn hoàn về (RETURNED) không thu được COD, bắt buộc trả cước theo MONTHLY_TRANSFER.');
        return;
      }
      if (recFeeStatus === 'NETTED' && selectedReconcileRow.cod_collected !== 1) {
        showToast('error', 'Vi phạm ck_ship_fee_net', 'Chỉ được đánh dấu cước NETTED sau khi SPX đã thu tiền COD (cod_collected = 1).');
        return;
      }
    }

    if (recFeeStatus === 'NETTED' && recFeeSettlement !== 'NET_FROM_COD') {
      showToast('error', 'Vi phạm ck_ship_carrier_fee', 'Trạng thái NETTED chỉ đi cùng cách trả cước NET_FROM_COD.');
      return;
    }

    const hasRemitInput = recRemitAmount.trim() !== '';
    let nextCodRemitted = selectedReconcileRow.cod_remitted;
    let nextRemitAmount = selectedReconcileRow.remitted_amount;
    let nextRemitDate = selectedReconcileRow.remitted_at;

    if (hasRemitInput) {
      if (selectedReconcileRow.payment_method !== 'COD' || selectedReconcileRow.cod_collected !== 1) {
        showToast('error', 'Vi phạm ck_ship_cod_flags / ck_ship_remit', 'Chỉ nhập số tiền thực chuyển khi là đơn COD và SPX đã thu tiền (cod_collected = 1).');
        return;
      }
      const remitNum = Number(recRemitAmount);
      if (isNaN(remitNum) || remitNum < 0 || remitNum > selectedReconcileRow.cod_amount) {
        showToast(
          'error',
          'Vi phạm ck_ship_remit',
          `Số tiền thực nhận phải nằm trong khoảng 0 đến ${formatVND(selectedReconcileRow.cod_amount)}.`
        );
        return;
      }
      if (!recRemitDate) {
        showToast('error', 'Vi phạm ck_ship_remit', 'Vui lòng chọn ngày SPX chuyển tiền đối soát (remitted_at).');
        return;
      }
      nextCodRemitted = 1;
      nextRemitAmount = remitNum;
      nextRemitDate = recRemitDate;
    }

    const updatedObj = {
      ...selectedReconcileRow,
      carrier_fee: feeVal,
      fee_settlement: recFeeSettlement,
      fee_status: recFeeStatus,
      cod_remitted: nextCodRemitted,
      remitted_amount: nextRemitAmount,
      remitted_at: nextRemitDate
    };

    const computedCheck = computeReconcileRow(updatedObj);

    setShipments((prev) =>
      prev.map((s) => (s.shipment_id === selectedReconcileRow.shipment_id ? updatedObj : s))
    );

    if (computedCheck.cod_state === 'CHECK') {
      showToast(
        'warning',
        `Cảnh báo lệch đối soát: ${formatVND(computedCheck.diff)} (CHECK)`,
        'Số thực nhận khác số dự kiến! Nhân viên cần gửi email khiếu nại SPX trong vòng 3 ngày kể từ ngày nhận đối soát.'
      );
    } else {
      showToast(
        'success',
        `Đã lưu đối soát vận đơn ${selectedReconcileRow.tracking_code}`,
        `Trạng thái tiền hàng: ${computedCheck.cod_state} | Trạng thái cước: ${computedCheck.fee_state}.`
      );
    }
  };

  // F05
  const [showSimReqModal, setShowSimReqModal] = useState(false);
  const [simReqTracking, setSimReqTracking] = useState('BS6-Z4X6C8V1BN');
  const [simReqType, setSimReqType] = useState('CHANGE_ADDRESS');
  const [simReqStreet, setSimReqStreet] = useState('99 Trần Phú');
  const [simReqWard, setSimReqWard] = useState('Phường Hải Châu 1, Quận Hải Châu');
  const [simReqProvince, setSimReqProvince] = useState('Đà Nẵng');
  const [simReqReason, setSimReqReason] = useState('Khách cập nhật địa chỉ nhận hàng mới');

  const handleProcessF05Request = (req) => {
    const targetShip = shipments.find((s) => s.tracking_code === req.tracking_code);
    if (!targetShip) {
      showToast('error', 'Không tìm thấy vận đơn', `Mã vận đơn ${req.tracking_code} không tồn tại.`);
      return;
    }

    if (targetShip.status !== 'PREPARING') {
      const rejectMsg = `Từ chối: vận đơn đã ở trạng thái ${targetShip.status} (đã bàn giao cho SPX). Hướng dẫn khách liên hệ cửa hàng.`;
      setBs3Requests((prev) =>
        prev.map((r) => (r.req_id === req.req_id ? { ...r, result_status: 'REJECTED', result_note: rejectMsg } : r))
      );
      showToast('error', 'Từ chối yêu cầu (trg_ship_rules)', rejectMsg);
      return;
    }

    const nowIso = new Date().toISOString();

    if (req.type === 'CHANGE_ADDRESS') {
      if (req.new_province.trim().toLowerCase() !== targetShip.ship_province.trim().toLowerCase()) {
        const rejectMsg = `Từ chối: Địa chỉ mới khác tỉnh/thành (${targetShip.ship_province} → ${req.new_province}). Gợi ý hủy đơn rồi đặt lại.`;
        setBs3Requests((prev) =>
          prev.map((r) => (r.req_id === req.req_id ? { ...r, result_status: 'REJECTED', result_note: rejectMsg } : r))
        );
        showToast('error', 'Từ chối đổi địa chỉ khác tỉnh/thành', rejectMsg);
        return;
      }

      const updated = {
        ...targetShip,
        receiver_name: req.new_receiver_name || targetShip.receiver_name,
        receiver_phone: req.new_receiver_phone || targetShip.receiver_phone,
        ship_street: req.new_street,
        ship_ward: req.new_ward,
        ship_province: req.new_province
      };

      const newLog = {
        log_id: Date.now(),
        shipment_id: targetShip.shipment_id,
        status: 'PREPARING',
        visibility: 'PUBLIC',
        location: 'Kho BookShop Đà Nẵng',
        note: `Đã cập nhật địa chỉ giao hàng mới trong cùng ${req.new_province} theo yêu cầu từ BS3 (giữ nguyên phí & COD)`,
        carrier_status: '',
        event_at: nowIso,
        changed_by: currentRole === 'ADMIN' ? 4 : 3,
        created_at: nowIso
      };

      setShipments((prev) => prev.map((s) => (s.shipment_id === targetShip.shipment_id ? updated : s)));
      setLogs((prev) => [...prev, newLog]);
      setBs3Requests((prev) =>
        prev.map((r) =>
          r.req_id === req.req_id
            ? { ...r, result_status: 'APPROVED_DONE', result_note: 'Đã cập nhật bản sao địa chỉ trong Shipments & báo kết quả về BS3.' }
            : r
        )
      );
      showToast(
        'success',
        `Đã đổi địa chỉ cho ${targetShip.tracking_code}`,
        'Địa chỉ giao mới đã lưu vào Shipments, phí giao và COD giữ nguyên. Đã báo kết quả về BS3.'
      );
    } else if (req.type === 'CANCEL_ORDER') {
      const reasonText = req.reason?.trim() || 'Hủy đơn theo yêu cầu của khách được BS3 chấp thuận';
      const updated = {
        ...targetShip,
        status: 'CANCELLED',
        last_update_at: nowIso
      };
      const newLog = {
        log_id: Date.now(),
        shipment_id: targetShip.shipment_id,
        status: 'CANCELLED',
        visibility: 'PUBLIC',
        location: 'Kho BookShop Đà Nẵng',
        note: reasonText,
        carrier_status: '',
        event_at: nowIso,
        changed_by: currentRole === 'ADMIN' ? 4 : 3,
        created_at: nowIso
      };

      setShipments((prev) => prev.map((s) => (s.shipment_id === targetShip.shipment_id ? updated : s)));
      setLogs((prev) => [...prev, newLog]);
      pushNotification(updated, 'CANCELLED', `Đơn #${updated.order_id} (${updated.tracking_code}) đã được hủy. Lý do: ${reasonText}`);
      setBs3Requests((prev) =>
        prev.map((r) =>
          r.req_id === req.req_id
            ? { ...r, result_status: 'APPROVED_DONE', result_note: 'Đã chuyển vận đơn sang CANCELLED & báo BS3 hoàn tiền/tồn kho.' }
            : r
        )
      );
      showToast(
        'success',
        `Đã hủy vận đơn ${targetShip.tracking_code} (T3)`,
        'Vận đơn chuyển sang CANCELLED, đã thông báo cho khách và trả kết quả về BS3.'
      );
    }
  };

  const handleCreateSimulatedBs3Request = (e) => {
    e.preventDefault();
    const targetShip = shipments.find((s) => s.tracking_code === simReqTracking);
    if (!targetShip) return;

    const newReq = {
      req_id: `REQ-${String(bs3Requests.length + 1).padStart(2, '0')}`,
      order_id: targetShip.order_id,
      tracking_code: targetShip.tracking_code,
      type: simReqType,
      bs3_approved: true,
      new_receiver_name: targetShip.receiver_name,
      new_receiver_phone: targetShip.receiver_phone,
      new_street: simReqStreet,
      new_ward: simReqWard,
      new_province: simReqProvince,
      reason: simReqReason,
      result_status: 'PENDING',
      result_note: '',
      created_at: new Date().toISOString()
    };

    setBs3Requests((prev) => [newReq, ...prev]);
    setShowSimReqModal(false);
    setActiveTab('F05');
    showToast(
      'info',
      `Đã tiếp nhận yêu cầu ${newReq.req_id} từ BS3`,
      `Yêu cầu ${simReqType === 'CANCEL_ORDER' ? 'Hủy đơn' : 'Đổi địa chỉ'} cho ${targetShip.tracking_code} đã được thêm vào hàng đợi.`
    );
  };

  const navItems = useMemo(() => {
    const all = [
      { id: 'F01', label: 'Đơn chờ tạo vận đơn', code: 'F01', icon: Plus, badge: confirmedOrders.length, roles: ['WAREHOUSE', 'ADMIN'] },
      { id: 'F02_03', label: 'Chi tiết & Cập nhật vận đơn', code: 'F02/03', icon: Truck, roles: ['WAREHOUSE', 'ADMIN'] },
      { id: 'F06_1', label: 'Theo dõi & Cảnh báo chậm', code: 'F06.1', icon: Activity, badge: slowShipments.length, badgeColor: 'bg-rose-600 text-white', roles: ['WAREHOUSE', 'ADMIN'] },
      { id: 'F06_2', label: 'Đối soát COD & Cước SPX', code: 'F06.2', icon: DollarSign, roles: ['WAREHOUSE', 'ADMIN'] },
      { id: 'F05', label: 'Yêu cầu Hủy / Đổi địa chỉ', code: 'F05', icon: GitPullRequest, badge: bs3Requests.filter((r) => r.result_status === 'PENDING').length, roles: ['WAREHOUSE', 'ADMIN'] },
      { id: 'F04_TRACK', label: 'Tra cứu hành trình', code: 'F04', icon: Search, roles: ['WAREHOUSE', 'ADMIN', 'CUSTOMER', 'GUEST'] },
      { id: 'F04_NOTIF', label: 'Thông báo của tôi', code: 'US05', icon: Bell, badge: customerUnreadCount, badgeColor: 'bg-[#EE4D2D] text-white', roles: ['CUSTOMER'] }
    ];
    return all.filter((item) => item.roles.includes(currentRole));
  }, [currentRole, confirmedOrders.length, slowShipments.length, bs3Requests, customerUnreadCount]);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-800 flex flex-col font-sans">
      <header className="bg-slate-900 text-white shadow-md sticky top-0 z-30 border-b border-slate-800">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between py-3 gap-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#EE4D2D] to-orange-500 flex items-center justify-center shadow-lg shadow-orange-950/40 shrink-0">
                  <Package className="w-6 h-6 text-white" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-base sm:text-lg tracking-tight text-white">BookShop</span>
                    <span className="text-xs font-semibold px-2 py-0.5 rounded bg-[#EE4D2D]/20 text-orange-300 border border-[#EE4D2D]/40">
                      Module BS6 · Giao hàng SPX
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 hidden sm:block">
                    ĐH Sư phạm - ĐH Đà Nẵng · Công nghệ phần mềm (Nhóm 08) · Mốc hệ thống: 17/11/2026
                  </p>
                </div>
              </div>

              <button
                onClick={() => setShowSpecModal(true)}
                className="md:hidden inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-200 border border-slate-700"
              >
                <Database className="w-3.5 h-3.5 text-orange-400" />
                <span>Sơ đồ & Quy tắc</span>
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="flex items-center bg-slate-800/90 p-1 rounded-xl border border-slate-700/80 overflow-x-auto max-w-full">
                {ROLES.map((role) => {
                  const active = currentRole === role.id;
                  return (
                    <button
                      key={role.id}
                      onClick={() => handleRoleChange(role.id)}
                      className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium transition-all whitespace-nowrap ${
                        active
                          ? 'bg-[#EE4D2D] text-white shadow-sm'
                          : 'text-slate-300 hover:text-white hover:bg-slate-700/60'
                      }`}
                    >
                      {role.id === 'WAREHOUSE' && <Package className="w-3.5 h-3.5" />}
                      {role.id === 'ADMIN' && <ShieldCheck className="w-3.5 h-3.5" />}
                      {role.id === 'CUSTOMER' && <UserCheck className="w-3.5 h-3.5" />}
                      {role.id === 'GUEST' && <UserX className="w-3.5 h-3.5" />}
                      <span>{role.short}</span>
                      {role.id === 'CUSTOMER' && customerUnreadCount > 0 && (
                        <span className="ml-0.5 px-1.5 py-0.2 bg-white text-[#EE4D2D] rounded-full text-[10px] font-bold">
                          {customerUnreadCount}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>

              <button
                onClick={() => setShowSpecModal(true)}
                className="hidden md:inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-200 border border-slate-700 transition-colors"
                title="Xem sơ đồ chuyển trạng thái T1–T8, quy tắc đối soát SPX & từ điển ràng buộc CSDL"
              >
                <Database className="w-4 h-4 text-orange-400" />
                <span>Sơ đồ & Quy tắc BS6</span>
              </button>
            </div>
          </div>

          <nav className="flex items-center gap-1 overflow-x-auto pb-2 pt-1 scrollbar-none">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs sm:text-sm font-medium transition-all whitespace-nowrap ${
                    isActive
                      ? 'bg-white text-slate-900 shadow-sm'
                      : 'text-slate-300 hover:text-white hover:bg-slate-800'
                  }`}
                >
                  <Icon className={`w-4 h-4 ${isActive ? 'text-[#EE4D2D]' : 'text-slate-400'}`} />
                  <span>{item.label}</span>
                  <span
                    className={`text-[10px] px-1.5 py-0.5 rounded font-mono ${
                      isActive ? 'bg-slate-100 text-slate-600' : 'bg-slate-800 text-slate-400'
                    }`}
                  >
                    {item.code}
                  </span>
                  {item.badge > 0 && (
                    <span
                      className={`px-1.5 py-0.5 text-[11px] font-bold rounded-full ${
                        item.badgeColor || (isActive ? 'bg-[#EE4D2D] text-white' : 'bg-slate-700 text-slate-200')
                      }`}
                    >
                      {item.badge}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      <div className="bg-white border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-2 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2 text-slate-600">
            <span className="font-semibold text-slate-800">Phiên làm việc hiện tại:</span>
            <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-800 font-medium border border-slate-200">
              {ROLES.find((r) => r.id === currentRole)?.name}
            </span>
            <span className="hidden md:inline text-slate-500">
              — {ROLES.find((r) => r.id === currentRole)?.desc}
            </span>
          </div>
          {currentRole === 'CUSTOMER' && (
            <button
              onClick={() => setShowSimReqModal(true)}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-orange-50 text-[#EE4D2D] hover:bg-orange-100 border border-orange-200 font-medium transition-colors"
            >
              <GitPullRequest className="w-3.5 h-3.5" />
              <span>Gửi yêu cầu Hủy / Đổi địa chỉ qua BS3</span>
            </button>
          )}
        </div>
      </div>

      {toast && (
        <div className="fixed bottom-5 right-5 z-50 max-w-md w-full px-4 sm:px-0 animate-fade-in">
          <div
            className={`rounded-xl shadow-xl border p-4 flex items-start gap-3 bg-white ${
              toast.type === 'error'
                ? 'border-rose-300 ring-4 ring-rose-500/10'
                : toast.type === 'warning'
                ? 'border-amber-300 ring-4 ring-amber-500/10'
                : toast.type === 'success'
                ? 'border-emerald-300 ring-4 ring-emerald-500/10'
                : 'border-slate-300 ring-4 ring-slate-500/10'
            }`}
          >
            {toast.type === 'error' && <XCircle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />}
            {toast.type === 'warning' && <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />}
            {toast.type === 'success' && <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />}
            {toast.type === 'info' && <Info className="w-5 h-5 text-blue-600 shrink-0 mt-0.5" />}
            <div className="flex-1 min-w-0">
              <p className="text-sm font-semibold text-slate-900">{toast.title}</p>
              <p className="text-xs text-slate-600 mt-0.5 leading-relaxed">{toast.detail}</p>
            </div>
            <button onClick={() => setToast(null)} className="text-slate-400 hover:text-slate-600 text-xs font-medium">
              Đóng
            </button>
          </div>
        </div>
      )}

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6">
        {activeTab === 'F01' && (
          <div className="space-y-5">
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="px-6 py-4 bg-slate-50 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h1 className="text-lg font-bold text-slate-900 flex items-center gap-2">
                    <span>Danh sách đơn chờ tạo vận đơn (F01)</span>
                    <span className="text-xs font-normal px-2 py-0.5 rounded-full bg-blue-100 text-blue-800">
                      Nguồn: Module BS3 (CONFIRMED)
                    </span>
                  </h1>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Chỉ hiển thị đơn trạng thái CONFIRMED chưa có vận đơn. Khi tạo sẽ sinh mã BS6-XXXXXXXXXX và chuyển sang Chi tiết vận đơn.
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <div className="relative">
                    <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      value={f01Search}
                      onChange={(e) => setF01Search(e.target.value)}
                      placeholder="Tìm mã đơn (#1), tên, SĐT..."
                      className="pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#EE4D2D]/30 focus:border-[#EE4D2D] w-64"
                    />
                  </div>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-slate-100/80 border-b border-slate-200 text-xs font-semibold text-slate-600 uppercase tracking-wider">
                      <th className="py-3.5 px-4">Mã đơn</th>
                      <th className="py-3.5 px-4">Người nhận & SĐT</th>
                      <th className="py-3.5 px-4">Địa chỉ giao (BS3)</th>
                      <th className="py-3.5 px-4">Tỉnh/thành</th>
                      <th className="py-3.5 px-4">Dịch vụ</th>
                      <th className="py-3.5 px-4">Thanh toán</th>
                      <th className="py-3.5 px-4 text-right">Tiền thu hộ (COD)</th>
                      <th className="py-3.5 px-4 text-right">Thao tác</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 text-sm">
                    {filteredConfirmedOrders.length === 0 ? (
                      <tr>
                        <td colSpan={8} className="py-10 text-center text-slate-500">
                          Không còn đơn CONFIRMED nào chờ tạo vận đơn khớp bộ lọc.
                        </td>
                      </tr>
                    ) : (
                      filteredConfirmedOrders.map((order) => (
                        <tr key={order.order_id} className="hover:bg-slate-50/90 transition-colors">
                          <td className="py-3.5 px-4 font-bold text-slate-900">#{order.order_id}</td>
                          <td className="py-3.5 px-4">
                            <div className="font-medium text-slate-900">{order.receiver_name}</div>
                            <div className="text-xs text-slate-500 font-mono">{order.receiver_phone}</div>
                          </td>
                          <td className="py-3.5 px-4 text-slate-600 max-w-xs">
                            <div className="truncate" title={`${order.ship_street}, ${order.ship_ward}`}>
                              {order.ship_street}, {order.ship_ward}
                            </div>
                          </td>
                          <td className="py-3.5 px-4 font-medium text-slate-800">{order.ship_province}</td>
                          <td className="py-3.5 px-4 text-xs text-slate-600">{order.service}</td>
                          <td className="py-3.5 px-4">
                            <span
                              className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold ${
                                order.payment_method === 'COD'
                                  ? 'bg-amber-100 text-amber-800'
                                  : 'bg-emerald-100 text-emerald-800'
                              }`}
                            >
                              {order.payment_method}
                            </span>
                          </td>
                          <td className="py-3.5 px-4 text-right font-semibold text-slate-900">
                            {order.payment_method === 'COD' ? formatVND(order.cod_amount) : '0 đ'}
                          </td>
                          <td className="py-3.5 px-4 text-right">
                            <div className="inline-flex items-center gap-2">
                              <button
                                onClick={() => setBookModalOrder(order)}
                                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-100 text-slate-700 text-xs font-medium transition-colors"
                              >
                                <BookOpen className="w-3.5 h-3.5 text-slate-500" />
                                <span>Xem sách ({order.items.length})</span>
                              </button>
                              <button
                                onClick={() => handleCreateShipment(order)}
                                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#EE4D2D] hover:bg-[#d93f21] text-white text-xs font-semibold shadow-sm transition-colors"
                              >
                                <Plus className="w-3.5 h-3.5" />
                                <span>Tạo vận đơn</span>
                              </button>
                            </div>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>

              <div className="px-6 py-3 bg-slate-50 border-t border-slate-200 text-xs text-slate-500 flex flex-wrap items-center justify-between gap-2">
                <span>
                  Quy tắc BS6 (Mục 4.1): BS6 sao chép nguyên vẹn người nhận, địa chỉ, phí giao và COD từ BS3; không tự tính lại phí.
                </span>
                <span>Ràng buộc: UNIQUE(order_id), trigger trg_ship_insert chỉ cho tạo PREPARING.</span>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'F02_03' && currentShipment && (
          <div className="space-y-5">
            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-2 text-sm">
                <span className="font-semibold text-slate-700">Chọn vận đơn thao tác:</span>
                <select
                  value={currentShipment.shipment_id}
                  onChange={(e) => setSelectedShipmentId(Number(e.target.value))}
                  className="border border-slate-300 rounded-xl px-3 py-1.5 text-sm font-medium text-slate-900 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-[#EE4D2D]/30"
                >
                  {shipments.map((s) => (
                    <option key={s.shipment_id} value={s.shipment_id}>
                      {s.tracking_code} — Đơn #{s.order_id} ({s.receiver_name}) [{s.status}]
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setBookModalOrder(currentShipment)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700"
                >
                  <BookOpen className="w-3.5 h-3.5 text-slate-500" />
                  <span>Xem danh sách sách trong đơn</span>
                </button>
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="px-6 py-4 bg-slate-900 text-white flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <h1 className="text-base sm:text-lg font-bold tracking-tight">
                    Chi tiết vận đơn <span className="font-mono text-orange-400">{currentShipment.tracking_code}</span>
                  </h1>
                  <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                    Đơn #{currentShipment.order_id} · F02, F03
                  </span>
                </div>
                <StatusBadge status={currentShipment.status} size="lg" />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-slate-200 border-b border-slate-200">
                <div className="p-5 space-y-2.5 text-sm">
                  <div className="flex items-start gap-2">
                    <User className="w-4 h-4 text-slate-400 mt-0.5 shrink-0" />
                    <div>
                      <span className="font-semibold text-slate-700">Người nhận: </span>
                      <span className="text-slate-900 font-medium">{currentShipment.receiver_name}</span>
                      <span className="mx-1.5 text-slate-300">·</span>
                      <span className="font-mono text-slate-700">{currentShipment.receiver_phone}</span>
                    </div>
                  </div>
                  <div className="flex items-start gap-2">
                    <MapPin className="w-4 h-4 text-slate-400 mt-0.5 shrink-0" />
                    <div>
                      <span className="font-semibold text-slate-700">Địa chỉ: </span>
                      <span className="text-slate-800">
                        {currentShipment.ship_street}, {currentShipment.ship_ward}, <strong>{currentShipment.ship_province}</strong>
                      </span>
                    </div>
                  </div>
                  <div className="flex items-start gap-2">
                    <CreditCard className="w-4 h-4 text-slate-400 mt-0.5 shrink-0" />
                    <div>
                      <span className="font-semibold text-slate-700">Thanh toán: </span>
                      <span className="font-semibold text-slate-900">{currentShipment.payment_method}</span>
                      <span className="mx-1.5 text-slate-300">·</span>
                      <span>
                        Thu hộ: <strong className="text-[#EE4D2D]">{formatVND(currentShipment.cod_amount)}</strong>
                      </span>
                      <span className="mx-1.5 text-slate-300">·</span>
                      <span className="text-slate-500 text-xs">Phí giao khách trả: {formatVND(currentShipment.shipping_fee)}</span>
                    </div>
                  </div>
                </div>

                <div className="p-5 space-y-2.5 text-sm bg-slate-50/50">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-700">Mã vận đơn SPX:</span>
                    {currentShipment.carrier_tracking_no ? (
                      <span className="font-mono font-bold text-blue-700 bg-blue-50 px-2.5 py-0.5 rounded border border-blue-200">
                        {currentShipment.carrier_tracking_no}
                      </span>
                    ) : (
                      <span className="text-xs italic text-slate-400">Chưa bàn giao (NULL)</span>
                    )}
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-700">Bàn giao lúc (handed_over_at):</span>
                    <span className="text-slate-800">{formatDateTime(currentShipment.handed_over_at)}</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-700">Số lần giao thất bại:</span>
                    <span
                      className={`font-bold px-2 py-0.5 rounded text-xs ${
                        currentShipment.attempt_count >= 3
                          ? 'bg-rose-100 text-rose-800'
                          : currentShipment.attempt_count > 0
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-slate-100 text-slate-700'
                      }`}
                    >
                      {currentShipment.attempt_count} / 3
                    </span>
                  </div>
                  {currentShipment.status === 'DELIVERED' && (
                    <div className="flex items-center justify-between text-emerald-700">
                      <span className="font-semibold">Người nhận thực tế / Lúc giao:</span>
                      <span className="font-medium">
                        {currentShipment.received_by} ({formatDateTime(currentShipment.delivered_at)})
                      </span>
                    </div>
                  )}
                  {currentShipment.status === 'RETURNED' && (
                    <div className="flex items-center justify-between text-purple-700">
                      <span className="font-semibold">Xác nhận hoàn kho lúc:</span>
                      <span className="font-medium">{formatDateTime(currentShipment.returned_at)}</span>
                    </div>
                  )}
                </div>
              </div>

              <div className="p-6 space-y-5 bg-white">
                {currentShipment.status === 'PREPARING' && (
                  <div className="rounded-xl border-2 border-dashed border-orange-300 bg-orange-50/40 p-4 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-sm font-bold text-slate-900">
                        Bàn giao cho SPX (F02 · Chuyển T2: PREPARING → SHIPPING)
                      </h3>
                      <span className="text-xs text-slate-500">Bắt buộc nhập mã vận đơn do SPX cấp</span>
                    </div>

                    <form onSubmit={handleHandoverToSPX} className="flex flex-wrap items-center gap-3">
                      <div className="flex-1 min-w-[220px]">
                        <input
                          type="text"
                          value={spxCodeInput}
                          onChange={(e) => setSpxCodeInput(e.target.value)}
                          placeholder="Nhập mã vận đơn SPX (VD: SPXVN-DEMO-0006)"
                          className="w-full px-3.5 py-2 text-sm font-mono border border-slate-300 rounded-xl bg-white focus:outline-none focus:ring-2 focus:ring-[#EE4D2D]/30 focus:border-[#EE4D2D]"
                        />
                      </div>
                      <button
                        type="submit"
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#EE4D2D] hover:bg-[#d93f21] text-white text-sm font-semibold shadow-sm transition-colors"
                      >
                        <Truck className="w-4 h-4" />
                        <span>Bàn giao</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setShowCancelBox(!showCancelBox)}
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-rose-300 bg-white hover:bg-rose-50 text-rose-700 text-sm font-medium transition-colors"
                      >
                        <XCircle className="w-4 h-4" />
                        <span>Hủy vận đơn (T3)</span>
                      </button>
                    </form>

                    {showCancelBox && (
                      <div className="pt-3 border-t border-orange-200 flex flex-col sm:flex-row items-stretch sm:items-center gap-2">
                        <input
                          type="text"
                          value={cancelReasonInput}
                          onChange={(e) => setCancelReasonInput(e.target.value)}
                          placeholder="Nhập lý do hủy vận đơn (Bắt buộc theo ck_log_reason)..."
                          className="flex-1 px-3 py-2 text-sm border border-rose-300 rounded-xl bg-white focus:outline-none"
                        />
                        <button
                          type="button"
                          onClick={handleCancelPreparingShipment}
                          className="px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-sm font-semibold"
                        >
                          Xác nhận hủy
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {['SHIPPING', 'FAILED'].includes(currentShipment.status) && (
                  <div className="rounded-xl border border-slate-300 bg-slate-50/70 p-5 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
                      <div>
                        <h3 className="text-sm font-bold text-slate-900">
                          Cập nhật trạng thái theo SPX (F03 · Bảng chuyển trạng thái 5.1)
                        </h3>
                        <p className="text-xs text-slate-500">
                          Trạng thái hiện tại: <strong>{currentShipment.status}</strong> · Số lần thất bại: <strong>{currentShipment.attempt_count}/3</strong>
                        </p>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          onClick={handleRecordReturningInTransit}
                          className="px-3 py-1.5 rounded-lg border border-amber-300 bg-amber-50 hover:bg-amber-100 text-amber-800 text-xs font-medium transition-colors"
                          title="Quy tắc A5: SPX mới báo đang hoàn hàng thì chỉ ghi mốc hành trình, chưa đổi sang RETURNED"
                        >
                          Ghi nhận SPX báo "đang hoàn hàng"
                        </button>
                        <button
                          type="button"
                          onClick={handleConfirmReturnedToWarehouse}
                          className="px-3 py-1.5 rounded-lg border border-purple-300 bg-purple-50 hover:bg-purple-100 text-purple-800 text-xs font-semibold transition-colors"
                        >
                          Xác nhận hàng đã về kho (RETURNED)
                        </button>
                      </div>
                    </div>

                    <form onSubmit={handleUpdateStatusF03} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1">
                          Trạng thái mới (Bảng 5.1) *
                        </label>
                        <select
                          value={f03NewStatus}
                          onChange={(e) => setF03NewStatus(e.target.value)}
                          className="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl bg-white font-medium focus:outline-none focus:ring-2 focus:ring-[#EE4D2D]/30"
                        >
                          {currentShipment.status === 'SHIPPING' && (
                            <>
                              <option value="DELIVERED">DELIVERED (T4 - Giao thành công)</option>
                              <option value="FAILED">FAILED (T5 - Giao thất bại, +1 lần)</option>
                              <option value="RETURNED">
                                RETURNED (T8 - Hoàn hàng ngay {currentShipment.attempt_count > 0 ? '[Bị chặn do attempt > 0]' : ''})
                              </option>
                            </>
                          )}
                          {currentShipment.status === 'FAILED' && (
                            <>
                              <option value="SHIPPING">
                                SHIPPING (T6 - SPX giao lại {currentShipment.attempt_count >= 3 ? '[Bị chặn do đủ 3 lần]' : ''})
                              </option>
                              <option value="RETURNED">RETURNED (T7 - Hàng đã về kho)</option>
                            </>
                          )}
                        </select>
                      </div>

                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1">
                          Trạng thái SPX nguyên văn (carrier_status)
                        </label>
                        <input
                          type="text"
                          value={f03CarrierStatus}
                          onChange={(e) => setF03CarrierStatus(e.target.value)}
                          placeholder="VD: Giao hàng thành công"
                          className="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl bg-white"
                        />
                      </div>

                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1">
                          Thời điểm sự kiện (event_at) *
                        </label>
                        <input
                          type="datetime-local"
                          value={f03EventAt}
                          onChange={(e) => setF03EventAt(e.target.value)}
                          className="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl bg-white"
                          required
                        />
                      </div>

                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1">Vị trí / Bưu cục</label>
                        <input
                          type="text"
                          value={f03Location}
                          onChange={(e) => setF03Location(e.target.value)}
                          placeholder="VD: Bưu cục Liên Chiểu - Đà Nẵng"
                          className="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl bg-white"
                        />
                      </div>

                      <div>
                        <label className="block text-xs font-semibold text-slate-700 mb-1">
                          Mức hiển thị mốc hành trình
                        </label>
                        <select
                          value={f03Visibility}
                          onChange={(e) => setF03Visibility(e.target.value)}
                          className="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl bg-white"
                        >
                          <option value="PUBLIC">PUBLIC (Khách hàng thấy)</option>
                          <option value="INTERNAL">INTERNAL (Nội bộ - không reset đồng hồ chậm)</option>
                        </select>
                      </div>

                      {f03NewStatus === 'DELIVERED' ? (
                        <div>
                          <label className="block text-xs font-semibold text-emerald-700 mb-1">
                            Người nhận hàng thực tế (received_by) *
                          </label>
                          <input
                            type="text"
                            value={f03ReceivedBy}
                            onChange={(e) => setF03ReceivedBy(e.target.value)}
                            placeholder="Nhập tên người ký nhận"
                            className="w-full px-3 py-2 text-sm border border-emerald-300 rounded-xl bg-white"
                          />
                        </div>
                      ) : (
                        <div>
                          <label className="block text-xs font-semibold text-slate-700 mb-1">
                            Ghi chú / Lý do {f03NewStatus === 'FAILED' ? '(Bắt buộc khi FAILED) *' : ''}
                          </label>
                          <input
                            type="text"
                            value={f03Note}
                            onChange={(e) => setF03Note(e.target.value)}
                            placeholder={
                              f03NewStatus === 'FAILED'
                                ? 'VD: Khách không nghe máy / Sai địa chỉ'
                                : 'Ghi chú hành trình...'
                            }
                            className={`w-full px-3 py-2 text-sm border rounded-xl bg-white ${
                              f03NewStatus === 'FAILED' ? 'border-amber-400' : 'border-slate-300'
                            }`}
                          />
                        </div>
                      )}

                      {f03NewStatus === 'DELIVERED' && (
                        <div className="sm:col-span-2 lg:col-span-3">
                          <label className="block text-xs font-semibold text-slate-700 mb-1">Ghi chú bổ sung</label>
                          <input
                            type="text"
                            value={f03Note}
                            onChange={(e) => setF03Note(e.target.value)}
                            placeholder="VD: Đã giao tận tay khách hàng"
                            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl bg-white"
                          />
                        </div>
                      )}

                      <div className="sm:col-span-2 lg:col-span-3 flex items-center justify-end gap-3 pt-1">
                        <button
                          type="submit"
                          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-semibold shadow-sm transition-colors"
                        >
                          <Check className="w-4 h-4 text-orange-400" />
                          <span>Cập nhật trạng thái & Ghi hành trình</span>
                        </button>
                      </div>
                    </form>
                  </div>
                )}

                {['DELIVERED', 'RETURNED', 'CANCELLED'].includes(currentShipment.status) && (
                  <div className="rounded-xl bg-slate-100 border border-slate-200 p-4 flex items-center justify-between">
                    <div className="flex items-center gap-2.5 text-sm text-slate-700">
                      <Lock className="w-4 h-4 text-slate-500" />
                      <span>
                        Vận đơn đang ở trạng thái kết thúc <strong>{currentShipment.status}</strong>. Máy trạng thái (trg_ship_rules) khóa mọi thay đổi trạng thái tiếp theo.
                      </span>
                    </div>
                    {currentShipment.payment_method === 'COD' && currentShipment.status === 'DELIVERED' && (
                      <button
                        onClick={() => {
                          setSelectedReconcileId(currentShipment.shipment_id);
                          setActiveTab('F06_2');
                        }}
                        className="text-xs font-semibold text-[#EE4D2D] hover:underline flex items-center gap-1"
                      >
                        <span>Chuyển sang đối soát COD</span>
                        <ArrowRight className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                )}

                <div className="space-y-3 pt-2">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                      <span>Hành trình vận đơn (ShipmentLogs)</span>
                      <span className="text-xs font-normal px-2 py-0.5 rounded bg-slate-100 text-slate-600 border border-slate-200">
                        Bất biến: Chỉ được thêm (Trigger chặn UPDATE / DELETE)
                      </span>
                    </h3>
                    <span className="text-xs text-slate-500">Tổng số: {currentShipmentLogs.length} mốc</span>
                  </div>

                  <div className="overflow-x-auto border border-slate-200 rounded-xl">
                    <table className="w-full text-left border-collapse text-sm">
                      <thead>
                        <tr className="bg-slate-100 border-b border-slate-200 text-xs font-semibold text-slate-600">
                          <th className="py-2.5 px-3">Sự kiện (event_at)</th>
                          <th className="py-2.5 px-3">Trạng thái</th>
                          <th className="py-2.5 px-3">Vị trí</th>
                          <th className="py-2.5 px-3">Trạng thái SPX</th>
                          <th className="py-2.5 px-3">Ghi chú</th>
                          <th className="py-2.5 px-3">Hiển thị</th>
                          <th className="py-2.5 px-3">Ghi lúc (created_at)</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200">
                        {currentShipmentLogs.map((log) => (
                          <tr key={log.log_id} className={log.visibility === 'INTERNAL' ? 'bg-amber-50/40' : 'bg-white'}>
                            <td className="py-2.5 px-3 font-mono text-xs text-slate-800 whitespace-nowrap">
                              {formatDateTime(log.event_at)}
                            </td>
                            <td className="py-2.5 px-3 whitespace-nowrap">
                              <StatusBadge status={log.status} />
                            </td>
                            <td className="py-2.5 px-3 text-xs text-slate-700">{log.location}</td>
                            <td className="py-2.5 px-3 text-xs text-slate-500 italic">
                              {log.carrier_status || '—'}
                            </td>
                            <td className="py-2.5 px-3 text-xs text-slate-800 font-medium">{log.note}</td>
                            <td className="py-2.5 px-3 whitespace-nowrap">
                              <span
                                className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold ${
                                  log.visibility === 'PUBLIC'
                                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                    : 'bg-amber-100 text-amber-800 border border-amber-300'
                                }`}
                              >
                                {log.visibility}
                              </span>
                            </td>
                            <td className="py-2.5 px-3 font-mono text-xs text-slate-500 whitespace-nowrap">
                              {formatDateTime(log.created_at)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'F04_TRACK' && (
          <div className="max-w-4xl mx-auto space-y-5">
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="px-6 py-4 bg-slate-900 text-white flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h1 className="text-lg font-bold">Tra cứu hành trình vận đơn (F04)</h1>
                  <p className="text-xs text-slate-400">
                    {currentRole === 'GUEST'
                      ? 'Chế độ Khách vãng lai (Chưa đăng nhập): Che thông tin nhạy cảm theo NFR02'
                      : currentRole === 'CUSTOMER'
                      ? 'Chế độ Khách hàng đã đăng nhập (Nguyễn Văn An): Hiển thị chi tiết đơn của bạn'
                      : 'Chế độ Nhân viên / Quản trị viên: Xem toàn bộ hành trình kể cả mốc INTERNAL'}
                  </p>
                </div>
                <span className="text-xs px-2.5 py-1 rounded-full bg-slate-800 text-orange-300 border border-slate-700">
                  {currentRole === 'GUEST' ? 'Không cần đăng nhập' : ROLES.find((r) => r.id === currentRole)?.short}
                </span>
              </div>

              <div className="p-6 space-y-5">
                <div className="flex flex-col sm:flex-row gap-3">
                  <div className="relative flex-1">
                    <Search className="w-5 h-5 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      value={trackInput}
                      onChange={(e) => setTrackInput(e.target.value)}
                      onKeyDown={(e) => e.key === 'Enter' && handleTrackShipment()}
                      placeholder="Nhập mã tra cứu (VD: BS6-K7M2Q9X4TP)"
                      className="w-full pl-11 pr-4 py-3 text-sm font-mono uppercase border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#EE4D2D]/30 focus:border-[#EE4D2D]"
                    />
                  </div>
                  <button
                    onClick={() => handleTrackShipment()}
                    className="px-6 py-3 rounded-xl bg-[#EE4D2D] hover:bg-[#d93f21] text-white text-sm font-semibold shadow-sm transition-colors"
                  >
                    Tra cứu
                  </button>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 text-xs bg-slate-50 p-3 rounded-xl border border-slate-200">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-slate-500 font-medium">Mã mẫu thử nhanh:</span>
                    {['BS6-K7M2Q9X4TP', 'BS6-R5T8W1N6YZ', 'BS6-P9L4M2X8VC', 'BS6-M8N2B5V7CX', 'BS6-Z4X6C8V1BN'].map((code) => (
                      <button
                        key={code}
                        onClick={() => handleTrackShipment(code)}
                        className="px-2 py-1 rounded bg-white hover:bg-orange-50 text-slate-700 hover:text-[#EE4D2D] border border-slate-200 font-mono transition-colors"
                      >
                        {code}
                      </button>
                    ))}
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => handleTrackShipment('BS6-SAI0000000')}
                      className="px-2 py-1 rounded bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 font-medium"
                      title="Kiểm thử ca V04: nhập sai 5 lần liên tiếp để kích hoạt khóa 15 phút"
                    >
                      Thử nhập sai ({failedTrackAttempts}/5)
                    </button>
                    {isTrackLocked && (
                      <button
                        onClick={() => {
                          setLockoutUntil(null);
                          setFailedTrackAttempts(0);
                          setTrackErrorMsg('');
                        }}
                        className="px-2 py-1 rounded bg-slate-800 text-white font-medium"
                      >
                        Mở khóa demo
                      </button>
                    )}
                  </div>
                </div>

                {trackErrorMsg && (
                  <div className="rounded-xl bg-rose-50 border border-rose-200 p-4 flex items-center gap-3 text-rose-800 text-sm">
                    <AlertCircle className="w-5 h-5 text-rose-600 shrink-0" />
                    <div>
                      <p className="font-semibold">{trackErrorMsg}</p>
                      <p className="text-xs text-rose-600 mt-0.5">
                        Quy tắc NFR03: Mã không tồn tại hoặc đơn không thuộc người xem đều trả cùng thông báo "Không tìm thấy".
                      </p>
                    </div>
                  </div>
                )}

                {trackedResult && !trackErrorMsg && (
                  <div className="space-y-5 pt-2">
                    <div className="rounded-xl border-2 border-dashed border-slate-300 bg-slate-50/70 p-5 space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-200">
                        <div className="flex items-center gap-2.5">
                          <span className="text-sm font-semibold text-slate-700">Trạng thái hiện tại:</span>
                          <StatusBadge status={trackedResult.status} size="lg" />
                        </div>
                        <div className="flex items-center gap-2 text-xs">
                          <span className="text-slate-500">Mã SPX:</span>
                          <span className="font-mono font-bold text-slate-800">
                            {trackedResult.carrier_tracking_no || 'Chưa bàn giao'}
                          </span>
                          {trackedResult.carrier_tracking_no && (
                            <a
                              href={`https://spx.vn/detail/${trackedResult.carrier_tracking_no}`}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 text-[#EE4D2D] hover:underline font-medium"
                            >
                              <span>Xem trên trang SPX</span>
                              <ExternalLink className="w-3 h-3" />
                            </a>
                          )}
                        </div>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
                        <div>
                          <span className="text-slate-500">Người nhận: </span>
                          <strong className="text-slate-900">
                            {currentRole === 'GUEST' ? maskReceiverName(trackedResult.receiver_name) : trackedResult.receiver_name}
                          </strong>
                          <span className="mx-1.5 text-slate-300">·</span>
                          <span className="font-mono text-slate-800">
                            SĐT {currentRole === 'GUEST' ? maskPhone(trackedResult.receiver_phone) : trackedResult.receiver_phone}
                          </span>
                        </div>

                        {currentRole !== 'GUEST' ? (
                          <div>
                            <span className="text-slate-500">Tiền thu hộ COD: </span>
                            <strong className="text-[#EE4D2D]">
                              {trackedResult.payment_method === 'COD' ? formatVND(trackedResult.cod_amount) : '0 đ (Đã thanh toán ONLINE)'}
                            </strong>
                          </div>
                        ) : (
                          <div className="text-xs text-slate-400 italic flex items-center gap-1">
                            <Lock className="w-3.5 h-3.5" />
                            <span>Địa chỉ chi tiết & tiền thu hộ COD được ẩn với khách chưa đăng nhập</span>
                          </div>
                        )}

                        {currentRole !== 'GUEST' && (
                          <div className="sm:col-span-2">
                            <span className="text-slate-500">Địa chỉ giao hàng: </span>
                            <span className="text-slate-800 font-medium">
                              {trackedResult.ship_street}, {trackedResult.ship_ward}, {trackedResult.ship_province}
                            </span>
                          </div>
                        )}
                      </div>

                      {currentRole !== 'GUEST' && trackedResult.items && (
                        <div className="pt-2 border-t border-slate-200">
                          <p className="text-xs font-semibold text-slate-600 mb-1.5">Sản phẩm trong đơn #{trackedResult.order_id}:</p>
                          <div className="flex flex-wrap gap-2">
                            {trackedResult.items.map((item, idx) => (
                              <span key={idx} className="text-xs bg-white px-2.5 py-1 rounded-lg border border-slate-200 text-slate-700">
                                {item.title} <strong>×{item.qty}</strong>
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>

                    <div>
                      <h3 className="text-sm font-bold text-slate-900 mb-3">
                        Lịch sử hành trình ({['WAREHOUSE', 'ADMIN'].includes(currentRole) ? 'Bao gồm mốc PUBLIC & INTERNAL' : 'Các mốc công khai PUBLIC'})
                      </h3>
                      <div className="border border-slate-200 rounded-xl overflow-hidden">
                        <table className="w-full text-left border-collapse text-sm">
                          <thead>
                            <tr className="bg-slate-100 border-b border-slate-200 text-xs font-semibold text-slate-600">
                              <th className="py-3 px-4">Thời gian (event_at)</th>
                              <th className="py-3 px-4">Trạng thái</th>
                              <th className="py-3 px-4">Vị trí</th>
                              <th className="py-3 px-4">Nội dung</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-200">
                            {logs
                              .filter((l) => l.shipment_id === trackedResult.shipment_id)
                              .filter((l) => ['WAREHOUSE', 'ADMIN'].includes(currentRole) || l.visibility === 'PUBLIC')
                              .sort((a, b) => new Date(b.event_at).getTime() - new Date(a.event_at).getTime())
                              .map((log) => (
                                <tr key={log.log_id} className={log.visibility === 'INTERNAL' ? 'bg-amber-50/50' : 'bg-white'}>
                                  <td className="py-3 px-4 font-mono text-xs text-slate-700 whitespace-nowrap">
                                    {formatDateTime(log.event_at)}
                                  </td>
                                  <td className="py-3 px-4 whitespace-nowrap">
                                    <div className="flex items-center gap-1.5">
                                      <StatusBadge status={log.status} />
                                      {log.visibility === 'INTERNAL' && (
                                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-200 text-amber-900 font-bold">
                                          INTERNAL
                                        </span>
                                      )}
                                    </div>
                                  </td>
                                  <td className="py-3 px-4 text-xs text-slate-600">{log.location}</td>
                                  <td className="py-3 px-4 text-slate-800">{log.note}</td>
                                </tr>
                              ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {activeTab === 'F04_NOTIF' && (
          <div className="max-w-4xl mx-auto">
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="px-6 py-4 bg-slate-900 text-white flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h1 className="text-lg font-bold">Thông báo của tôi (F04 / US05)</h1>
                  <p className="text-xs text-slate-400">
                    Khách hàng: Nguyễn Văn An · Chưa đọc: {customerUnreadCount} thông báo
                  </p>
                </div>
                {customerUnreadCount > 0 && (
                  <button
                    onClick={handleMarkAllNotifsRead}
                    className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium text-white border border-slate-700"
                  >
                    Đánh dấu tất cả đã đọc
                  </button>
                )}
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="bg-slate-100 border-b border-slate-200 text-xs font-semibold text-slate-600">
                      <th className="py-3 px-4">Thời gian</th>
                      <th className="py-3 px-4">Nội dung thông báo</th>
                      <th className="py-3 px-4">Trạng thái</th>
                      <th className="py-3 px-4 text-right">Thao tác</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200">
                    {customerNotifications.map((notif) => (
                      <tr
                        key={notif.notification_id}
                        className={notif.is_read === 0 ? 'bg-orange-50/40' : 'bg-white'}
                      >
                        <td className="py-3.5 px-4 font-mono text-xs text-slate-600 whitespace-nowrap">
                          {formatDateTime(notif.created_at)}
                        </td>
                        <td className={`py-3.5 px-4 ${notif.is_read === 0 ? 'font-bold text-slate-900' : 'text-slate-700'}`}>
                          <div>{notif.message}</div>
                          <button
                            onClick={() => {
                              setTrackInput(notif.tracking_code);
                              handleTrackShipment(notif.tracking_code);
                              setActiveTab('F04_TRACK');
                            }}
                            className="text-xs font-normal text-[#EE4D2D] hover:underline mt-0.5 inline-flex items-center gap-1"
                          >
                            <span>Tra cứu {notif.tracking_code}</span>
                            <ArrowRight className="w-3 h-3" />
                          </button>
                        </td>
                        <td className="py-3.5 px-4 whitespace-nowrap">
                          {notif.is_read === 0 ? (
                            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold bg-orange-100 text-[#EE4D2D]">
                              Chưa đọc
                            </span>
                          ) : (
                            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-slate-100 text-slate-500">
                              Đã đọc
                            </span>
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-right whitespace-nowrap">
                          {notif.is_read === 0 && (
                            <button
                              onClick={() => handleMarkNotifRead(notif.notification_id)}
                              className="px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-100 text-xs font-medium text-slate-800 shadow-xs"
                            >
                              Đánh dấu đã đọc
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'F06_1' && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
              {Object.keys(STATUS_META).map((stKey) => {
                const meta = STATUS_META[stKey];
                const isSelected = f06StatusFilter === stKey;
                return (
                  <button
                    key={stKey}
                    onClick={() => setF06StatusFilter(isSelected ? 'ALL' : stKey)}
                    className={`p-4 rounded-2xl border text-left transition-all ${
                      isSelected
                        ? 'border-slate-900 bg-slate-900 text-white shadow-md scale-[1.01]'
                        : 'border-slate-200 bg-white hover:border-slate-300 shadow-xs'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className={`text-xs font-bold tracking-wide ${isSelected ? 'text-orange-400' : meta.text}`}>
                        {stKey}
                      </span>
                      <span className={`w-2 h-2 rounded-full ${meta.dot}`} />
                    </div>
                    <div className="text-2xl font-extrabold mt-2">{statusCounts[stKey]}</div>
                    <div className={`text-xs mt-0.5 ${isSelected ? 'text-slate-300' : 'text-slate-500'}`}>
                      {meta.label}
                    </div>
                  </button>
                );
              })}
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="flex flex-wrap items-center gap-2 flex-1">
                <div className="relative flex-1 min-w-[240px] max-w-md">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    value={f06SearchQuery}
                    onChange={(e) => setF06SearchQuery(e.target.value)}
                    placeholder="Tìm theo mã tra cứu (BS6-...), mã SPX, SĐT..."
                    className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#EE4D2D]/30"
                  />
                </div>
                {f06StatusFilter !== 'ALL' && (
                  <button
                    onClick={() => setF06StatusFilter('ALL')}
                    className="px-3 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 text-xs font-medium text-slate-700"
                  >
                    Đang lọc: {f06StatusFilter} (Bỏ lọc)
                  </button>
                )}
              </div>

              <div className="flex items-center gap-2.5 bg-slate-50 px-3.5 py-2 rounded-xl border border-slate-200">
                <Sliders className="w-4 h-4 text-slate-500" />
                <span className="text-xs font-medium text-slate-700">Ngưỡng cảnh báo chậm:</span>
                {currentRole === 'ADMIN' ? (
                  <div className="flex items-center gap-1.5">
                    <input
                      type="number"
                      min={1}
                      max={30}
                      value={slowThresholdDays}
                      onChange={(e) => setSlowThresholdDays(Math.max(1, Number(e.target.value)))}
                      className="w-14 px-2 py-1 text-xs font-bold text-center border border-slate-300 rounded-lg bg-white"
                    />
                    <span className="text-xs text-slate-600">ngày (Admin)</span>
                  </div>
                ) : (
                  <span className="text-xs font-bold text-slate-900">{slowThresholdDays} ngày</span>
                )}
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-rose-200 shadow-sm overflow-hidden">
              <div className="px-6 py-3.5 bg-rose-50 border-b border-rose-200 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <AlertTriangle className="w-5 h-5 text-rose-600" />
                  <h2 className="text-sm sm:text-base font-bold text-rose-950">
                    Cảnh báo: chậm cập nhật quá {slowThresholdDays} ngày ({slowShipments.length} vận đơn)
                  </h2>
                </div>
                <span className="text-xs text-rose-700">
                  Lọc SHIPPING / FAILED tính từ last_update_at (ghi chú INTERNAL không làm mới đồng hồ)
                </span>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-600">
                      <th className="py-3 px-4">Mã tra cứu</th>
                      <th className="py-3 px-4">Mã SPX</th>
                      <th className="py-3 px-4">Trạng thái</th>
                      <th className="py-3 px-4">Cập nhật lần cuối</th>
                      <th className="py-3 px-4">Thất bại / Lý do gần nhất</th>
                      <th className="py-3 px-4 text-right">Thao tác</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200">
                    {slowShipments.length === 0 ? (
                      <tr>
                        <td colSpan={6} className="py-6 text-center text-slate-500 text-xs">
                          Không có vận đơn nào chậm cập nhật quá {slowThresholdDays} ngày.
                        </td>
                      </tr>
                    ) : (
                      slowShipments.map((s) => (
                        <tr key={s.shipment_id} className="hover:bg-rose-50/30">
                          <td className="py-3 px-4 font-mono font-bold text-slate-900">{s.tracking_code}</td>
                          <td className="py-3 px-4 font-mono text-xs text-slate-700">{s.carrier_tracking_no || '—'}</td>
                          <td className="py-3 px-4">
                            <StatusBadge status={s.status} />
                          </td>
                          <td className="py-3 px-4">
                            <span className="inline-flex items-center px-2.5 py-0.5 rounded border border-rose-300 bg-rose-50 text-rose-700 font-bold text-xs">
                              {s.daysLate} ngày trước
                            </span>
                            <div className="text-[11px] text-slate-400 mt-0.5">{formatDateTime(s.last_update_at)}</div>
                          </td>
                          <td className="py-3 px-4 text-xs text-slate-700">
                            <span className="font-semibold">{s.attempt_count} lần</span>
                            {s.latestFailReason && <span className="text-slate-500"> ({s.latestFailReason})</span>}
                          </td>
                          <td className="py-3 px-4 text-right">
                            <button
                              onClick={() => {
                                setSelectedShipmentId(s.shipment_id);
                                setActiveTab('F02_03');
                              }}
                              className="px-3 py-1.5 rounded-lg border border-slate-300 bg-white hover:bg-slate-100 text-xs font-semibold text-slate-800"
                            >
                              Xem hành trình
                            </button>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="px-6 py-3.5 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
                <h2 className="text-sm font-bold text-slate-900">
                  Danh sách toàn bộ vận đơn ({filteredAllShipments.length})
                </h2>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="bg-slate-100/70 border-b border-slate-200 text-xs font-semibold text-slate-600">
                      <th className="py-3 px-4">Mã tra cứu</th>
                      <th className="py-3 px-4">Đơn hàng</th>
                      <th className="py-3 px-4">Mã SPX</th>
                      <th className="py-3 px-4">Người nhận & SĐT</th>
                      <th className="py-3 px-4">Trạng thái</th>
                      <th className="py-3 px-4 text-center">Thất bại</th>
                      <th className="py-3 px-4 text-right">COD</th>
                      <th className="py-3 px-4 text-right">Thao tác</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200">
                    {filteredAllShipments.map((s) => (
                      <tr key={s.shipment_id} className="hover:bg-slate-50">
                        <td className="py-3 px-4 font-mono font-bold text-slate-900">{s.tracking_code}</td>
                        <td className="py-3 px-4 font-medium text-slate-700">#{s.order_id}</td>
                        <td className="py-3 px-4 font-mono text-xs text-slate-600">{s.carrier_tracking_no || '—'}</td>
                        <td className="py-3 px-4">
                          <div className="font-medium text-slate-900">{s.receiver_name}</div>
                          <div className="text-xs font-mono text-slate-500">{s.receiver_phone}</div>
                        </td>
                        <td className="py-3 px-4">
                          <StatusBadge status={s.status} />
                        </td>
                        <td className="py-3 px-4 text-center font-mono text-xs">{s.attempt_count}/3</td>
                        <td className="py-3 px-4 text-right font-medium text-slate-800">
                          {s.payment_method === 'COD' ? formatVND(s.cod_amount) : <span className="text-xs text-slate-400">ONLINE</span>}
                        </td>
                        <td className="py-3 px-4 text-right">
                          <button
                            onClick={() => {
                              setSelectedShipmentId(s.shipment_id);
                              setActiveTab('F02_03');
                            }}
                            className="px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium"
                          >
                            Chi tiết
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'F06_2' && (
          <div className="space-y-5">
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="px-6 py-4 bg-slate-900 text-white flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h1 className="text-lg font-bold">Đối soát COD và cước SPX (F06.2 · View v_cod_reconcile)</h1>
                  <p className="text-xs text-slate-400">
                    Chu kỳ đối soát SPX: Thứ Hai, Tư, Sáu hằng tuần (Điều 4.1) · Khiếu nại chênh lệch trong 3 ngày, tối đa 30 ngày (Điều 4.4)
                  </p>
                </div>
              </div>

              <div className="px-6 py-3.5 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center gap-4 text-sm">
                <div className="flex items-center gap-2">
                  <Filter className="w-4 h-4 text-slate-500" />
                  <span className="font-semibold text-slate-700">Tiền hàng (cod_state):</span>
                  <select
                    value={codFilter}
                    onChange={(e) => setCodFilter(e.target.value)}
                    className="border border-slate-300 rounded-xl px-3 py-1.5 text-xs font-medium bg-white"
                  >
                    <option value="ALL">Tất cả trạng thái tiền hàng</option>
                    <option value="WAITING_CHECK">WAITING, CHECK (Cần xử lý)</option>
                    <option value="NOT_COD">NOT_COD (Online)</option>
                    <option value="NOT_COLLECTED">NOT_COLLECTED (Chưa thu)</option>
                    <option value="WAITING">WAITING (Chờ SPX chuyển)</option>
                    <option value="OK">OK (Đã khớp)</option>
                    <option value="CHECK">CHECK (Lệch đối soát)</option>
                  </select>
                </div>

                <div className="flex items-center gap-2">
                  <span className="font-semibold text-slate-700">Cước SPX (fee_state):</span>
                  <select
                    value={feeFilter}
                    onChange={(e) => setFeeFilter(e.target.value)}
                    className="border border-slate-300 rounded-xl px-3 py-1.5 text-xs font-medium bg-white"
                  >
                    <option value="ALL">Tất cả trạng thái cước</option>
                    <option value="UNSETTLED">TO_NET, TO_PAY_MONTHLY (Chưa quyết toán)</option>
                    <option value="NO_BILL">NO_BILL (Chưa có bảng kê)</option>
                    <option value="TO_NET">TO_NET (Chờ cấn trừ COD)</option>
                    <option value="TO_PAY_MONTHLY">TO_PAY_MONTHLY (Trả bảng kê tháng)</option>
                    <option value="NETTED">NETTED (Đã cấn trừ)</option>
                    <option value="PAID">PAID (Đã trả cước)</option>
                  </select>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="bg-slate-100 border-b border-slate-200 text-xs font-semibold text-slate-600">
                      <th className="py-3 px-3">Chọn</th>
                      <th className="py-3 px-3">Mã vận đơn</th>
                      <th className="py-3 px-3">Trạng thái</th>
                      <th className="py-3 px-3 text-right">Thu hộ (COD)</th>
                      <th className="py-3 px-3 text-right">Cước SPX</th>
                      <th className="py-3 px-3 text-right">Dự kiến nhận</th>
                      <th className="py-3 px-3 text-right">Thực nhận</th>
                      <th className="py-3 px-3 text-right">Chênh lệch</th>
                      <th className="py-3 px-3">Tiền hàng</th>
                      <th className="py-3 px-3">Cước</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200">
                    {filteredReconcileRows.map((row) => {
                      const isSelected = selectedReconcileRow?.shipment_id === row.shipment_id;
                      const codBadge = COD_STATE_META[row.cod_state];
                      const feeBadge = FEE_STATE_META[row.fee_state];
                      return (
                        <tr
                          key={row.shipment_id}
                          onClick={() => setSelectedReconcileId(row.shipment_id)}
                          className={`cursor-pointer transition-colors ${
                            isSelected ? 'bg-orange-50/70' : 'hover:bg-slate-50'
                          }`}
                        >
                          <td className="py-3 px-3 text-center">
                            <input
                              type="radio"
                              checked={isSelected}
                              onChange={() => setSelectedReconcileId(row.shipment_id)}
                              className="accent-[#EE4D2D]"
                            />
                          </td>
                          <td className="py-3 px-3 font-mono font-bold text-slate-900 whitespace-nowrap">
                            {row.tracking_code}
                            <div className="text-[11px] font-sans font-normal text-slate-500">
                              {row.payment_method} · {row.fee_settlement}
                            </div>
                          </td>
                          <td className="py-3 px-3 whitespace-nowrap">
                            <StatusBadge status={row.status} />
                          </td>
                          <td className="py-3 px-3 text-right font-medium text-slate-900 whitespace-nowrap">
                            {row.payment_method === 'COD' ? formatVND(row.cod_amount) : '0 đ'}
                          </td>
                          <td className="py-3 px-3 text-right text-slate-700 whitespace-nowrap">
                            {formatVND(row.carrier_fee)}
                          </td>
                          <td className="py-3 px-3 text-right font-semibold text-slate-900 whitespace-nowrap">
                            {formatVND(row.expected_remit)}
                          </td>
                          <td className="py-3 px-3 text-right font-medium text-slate-800 whitespace-nowrap">
                            {formatVND(row.remitted_amount)}
                            {row.remitted_at && (
                              <div className="text-[10px] text-slate-400">{formatDateOnly(row.remitted_at)}</div>
                            )}
                          </td>
                          <td className="py-3 px-3 text-right whitespace-nowrap">
                            {row.diff === null ? (
                              '—'
                            ) : row.diff !== 0 ? (
                              <span className="px-2 py-0.5 rounded border border-rose-300 bg-rose-50 text-rose-700 font-bold text-xs">
                                {formatVND(row.diff)}
                              </span>
                            ) : (
                              <span className="text-emerald-700 font-semibold text-xs">0 đ</span>
                            )}
                          </td>
                          <td className="py-3 px-3 whitespace-nowrap">
                            <span className={`px-2 py-0.5 rounded border text-[11px] ${codBadge.bg}`}>
                              {codBadge.label}
                            </span>
                          </td>
                          <td className="py-3 px-3 whitespace-nowrap">
                            <span className={`px-2 py-0.5 rounded border text-[11px] ${feeBadge.bg}`}>
                              {feeBadge.label}
                            </span>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              {selectedReconcileRow && (
                <div className="p-6 bg-slate-50 border-t border-slate-200 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-bold text-slate-900">
                        Ghi nhận đối soát cho vận đơn đang chọn:{' '}
                        <span className="font-mono text-[#EE4D2D]">{selectedReconcileRow.tracking_code}</span>
                      </h3>
                      <p className="text-xs text-slate-500">
                        Công thức: expected_remit = cod_amount - IF(fee_status = 'NETTED', carrier_fee, 0)
                      </p>
                    </div>

                    <button
                      type="button"
                      onClick={handleMarkCodCollected}
                      className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold border transition-colors ${
                        selectedReconcileRow.cod_collected === 1
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-300'
                          : 'bg-white hover:bg-amber-50 text-slate-800 border-slate-300 shadow-xs'
                      }`}
                    >
                      <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                      <span>
                        {selectedReconcileRow.cod_collected === 1
                          ? 'SPX đã thu tiền (cod_collected = 1)'
                          : 'Đánh dấu: SPX đã thu tiền'}
                      </span>
                    </button>
                  </div>

                  {selectedReconcileRow.cod_state === 'CHECK' && (
                    <div className="rounded-xl bg-rose-50 border border-rose-300 p-3.5 flex items-start gap-2.5 text-xs text-rose-800">
                      <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
                      <div>
                        <strong>Cảnh báo lệch đối soát ({formatVND(selectedReconcileRow.diff)}): </strong>
                        Theo Điều 4.4 Hợp đồng SPX, cửa hàng cần gửi email phản hồi chênh lệch cho SPX trong vòng{' '}
                        <strong>3 ngày</strong> kể từ ngày SPX gửi bảng đối soát (giới hạn khiếu nại tối đa 30 ngày).
                      </div>
                    </div>
                  )}

                  <form onSubmit={handleSaveReconcile} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Ngày chuyển (remitted_at)</label>
                      <input
                        type="date"
                        value={recRemitDate}
                        onChange={(e) => setRecRemitDate(e.target.value)}
                        className="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl bg-white"
                      />
                    </div>

                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">
                        Số tiền thực nhận (VNĐ)
                      </label>
                      <input
                        type="number"
                        value={recRemitAmount}
                        onChange={(e) => setRecRemitAmount(e.target.value)}
                        placeholder={
                          selectedReconcileRow.payment_method === 'COD'
                            ? `VD: ${selectedReconcileRow.cod_amount - (Number(recCarrierFee) || 0)}`
                            : 'Đơn ONLINE = NULL'
                        }
                        className="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl bg-white"
                      />
                    </div>

                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">
                        Cước SPX thực tế (carrier_fee)
                      </label>
                      <input
                        type="number"
                        value={recCarrierFee}
                        onChange={(e) => setRecCarrierFee(e.target.value)}
                        placeholder="VD: 17000"
                        className="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl bg-white"
                      />
                    </div>

                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Cách trả cước</label>
                      <select
                        value={recFeeSettlement}
                        onChange={(e) => setRecFeeSettlement(e.target.value)}
                        className="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl bg-white"
                      >
                        <option value="NET_FROM_COD">NET_FROM_COD (Cấn trừ COD)</option>
                        <option value="MONTHLY_TRANSFER">MONTHLY_TRANSFER (Bảng kê tháng)</option>
                      </select>
                    </div>

                    <div className="flex items-center gap-2">
                      <div className="flex-1">
                        <label className="block text-xs font-semibold text-slate-700 mb-1">Trạng thái cước</label>
                        <select
                          value={recFeeStatus}
                          onChange={(e) => setRecFeeStatus(e.target.value)}
                          className="w-full px-3 py-2 text-sm border border-slate-300 rounded-xl bg-white"
                        >
                          <option value="UNPAID">UNPAID</option>
                          <option value="NETTED">NETTED</option>
                          <option value="PAID">PAID</option>
                        </select>
                      </div>
                      <button
                        type="submit"
                        className="px-4 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-semibold shadow-sm"
                      >
                        Lưu
                      </button>
                    </div>
                  </form>
                </div>
              )}
            </div>
          </div>
        )}

        {activeTab === 'F05' && (
          <div className="space-y-5">
            <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="px-6 py-4 bg-slate-900 text-white flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h1 className="text-lg font-bold">Xử lý yêu cầu hủy đơn / đổi địa chỉ (F05)</h1>
                  <p className="text-xs text-slate-400">
                    Các yêu cầu từ khách hàng đã được module BS3 chấp thuận chuyển sang BS6 kiểm tra điều kiện vận đơn
                  </p>
                </div>
                <button
                  onClick={() => setShowSimReqModal(true)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#EE4D2D] hover:bg-[#d93f21] text-white text-xs font-semibold shadow-sm"
                >
                  <Plus className="w-4 h-4" />
                  <span>Mô phỏng yêu cầu mới từ BS3</span>
                </button>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="bg-slate-100 border-b border-slate-200 text-xs font-semibold text-slate-600">
                      <th className="py-3.5 px-4">Đơn / Vận đơn</th>
                      <th className="py-3.5 px-4">Loại yêu cầu</th>
                      <th className="py-3.5 px-4">Nội dung / Địa chỉ mới</th>
                      <th className="py-3.5 px-4">Trạng thái vận đơn</th>
                      <th className="py-3.5 px-4">Thao tác / Kết quả trả về BS3</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200">
                    {bs3Requests.map((req) => {
                      const ship = shipments.find((s) => s.tracking_code === req.tracking_code);
                      const liveStatus = ship ? ship.status : 'UNKNOWN';
                      return (
                        <tr key={req.req_id} className="hover:bg-slate-50">
                          <td className="py-3.5 px-4">
                            <div className="font-bold text-slate-900">Đơn #{req.order_id}</div>
                            <div className="font-mono text-xs text-slate-600">{req.tracking_code}</div>
                          </td>
                          <td className="py-3.5 px-4">
                            <span
                              className={`inline-flex items-center px-2.5 py-0.5 rounded-md text-xs font-semibold ${
                                req.type === 'CHANGE_ADDRESS'
                                  ? 'bg-blue-50 text-blue-700 border border-blue-200'
                                  : 'bg-rose-50 text-rose-700 border border-rose-200'
                              }`}
                            >
                              {req.type === 'CHANGE_ADDRESS' ? 'Đổi địa chỉ' : 'Hủy đơn'}
                            </span>
                          </td>
                          <td className="py-3.5 px-4 text-xs text-slate-700 max-w-sm">
                            {req.type === 'CHANGE_ADDRESS' ? (
                              <div>
                                <div className="font-semibold text-slate-900">
                                  {req.new_street}, {req.new_ward}, <span className="text-[#EE4D2D]">{req.new_province}</span>
                                </div>
                                {ship && (
                                  <div className="text-slate-400 mt-0.5">
                                    Cũ: {ship.ship_street}, {ship.ship_province}
                                  </div>
                                )}
                              </div>
                            ) : (
                              <div>{req.reason}</div>
                            )}
                          </td>
                          <td className="py-3.5 px-4 whitespace-nowrap">
                            <StatusBadge status={liveStatus} />
                          </td>
                          <td className="py-3.5 px-4">
                            {req.result_status === 'PENDING' ? (
                              <button
                                onClick={() => handleProcessF05Request(req)}
                                className="px-3.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold shadow-xs"
                              >
                                Thực hiện
                              </button>
                            ) : req.result_status === 'APPROVED_DONE' ? (
                              <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium">
                                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                                <span>{req.result_note}</span>
                              </div>
                            ) : (
                              <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-50 border border-rose-300 text-rose-700 text-xs font-semibold">
                                <XCircle className="w-4 h-4 text-rose-600 shrink-0" />
                                <span>{req.result_note}</span>
                              </div>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <div className="px-6 py-3 bg-slate-50 border-t border-slate-200 text-xs text-slate-500">
                Quy tắc F05 (trg_ship_rules): Chỉ thực hiện hủy hoặc đổi địa chỉ khi vận đơn còn PREPARING và đổi địa chỉ phải trong cùng tỉnh/thành (giữ nguyên phí & COD).
              </div>
            </div>
          </div>
        )}
      </main>

      {bookModalOrder && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full shadow-2xl border border-slate-200 overflow-hidden">
            <div className="px-5 py-4 bg-slate-900 text-white flex items-center justify-between">
              <div className="flex items-center gap-2">
                <BookOpen className="w-5 h-5 text-orange-400" />
                <h3 className="font-bold text-base">Danh sách sách đối chiếu — Đơn #{bookModalOrder.order_id}</h3>
              </div>
              <button onClick={() => setBookModalOrder(null)} className="text-slate-400 hover:text-white text-sm">
                Đóng
              </button>
            </div>
            <div className="p-5 space-y-4">
              <div className="text-xs text-slate-600 bg-slate-50 p-3 rounded-xl border border-slate-200">
                <div>
                  <strong>Người nhận:</strong> {bookModalOrder.receiver_name} ({bookModalOrder.receiver_phone})
                </div>
                <div className="mt-1">
                  <strong>Địa chỉ:</strong> {bookModalOrder.ship_street}, {bookModalOrder.ship_ward}, {bookModalOrder.ship_province}
                </div>
              </div>

              <div className="border border-slate-200 rounded-xl overflow-hidden">
                <table className="w-full text-left text-sm">
                  <thead className="bg-slate-100 text-xs text-slate-600">
                    <tr>
                      <th className="py-2 px-3">Mã sách</th>
                      <th className="py-2 px-3">Tên sách</th>
                      <th className="py-2 px-3 text-center">SL</th>
                      <th className="py-2 px-3 text-right">Đơn giá</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200">
                    {(bookModalOrder.items || []).map((item, i) => (
                      <tr key={i}>
                        <td className="py-2 px-3 font-mono text-xs text-slate-500">{item.book_id}</td>
                        <td className="py-2 px-3 font-medium text-slate-900">{item.title}</td>
                        <td className="py-2 px-3 text-center font-bold">{item.qty}</td>
                        <td className="py-2 px-3 text-right text-slate-700">{formatVND(item.price)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="flex items-center justify-between text-sm pt-2 border-t border-slate-200">
                <span className="text-slate-600">Phí giao BS3 chốt: {formatVND(bookModalOrder.shipping_fee)}</span>
                <span className="font-bold text-[#EE4D2D]">
                  Thu hộ COD: {bookModalOrder.payment_method === 'COD' ? formatVND(bookModalOrder.cod_amount) : '0 đ (ONLINE)'}
                </span>
              </div>
            </div>
          </div>
        </div>
      )}

      {showSimReqModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-lg w-full shadow-2xl border border-slate-200 overflow-hidden">
            <div className="px-5 py-4 bg-slate-900 text-white flex items-center justify-between">
              <h3 className="font-bold text-base">Mô phỏng yêu cầu đã được BS3 chấp thuận (F05)</h3>
              <button onClick={() => setShowSimReqModal(false)} className="text-slate-400 hover:text-white text-sm">
                Đóng
              </button>
            </div>
            <form onSubmit={handleCreateSimulatedBs3Request} className="p-5 space-y-4 text-sm">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Chọn vận đơn</label>
                <select
                  value={simReqTracking}
                  onChange={(e) => setSimReqTracking(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white"
                >
                  {shipments.map((s) => (
                    <option key={s.shipment_id} value={s.tracking_code}>
                      {s.tracking_code} — Đơn #{s.order_id} ({s.receiver_name}) [{s.status}]
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Loại yêu cầu</label>
                <select
                  value={simReqType}
                  onChange={(e) => setSimReqType(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white"
                >
                  <option value="CHANGE_ADDRESS">Đổi địa chỉ giao hàng</option>
                  <option value="CANCEL_ORDER">Hủy đơn hàng</option>
                </select>
              </div>

              {simReqType === 'CHANGE_ADDRESS' && (
                <div className="space-y-3 p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Số nhà, tên đường mới</label>
                    <input
                      type="text"
                      value={simReqStreet}
                      onChange={(e) => setSimReqStreet(e.target.value)}
                      className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white"
                      required
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Phường/Xã</label>
                      <input
                        type="text"
                        value={simReqWard}
                        onChange={(e) => setSimReqWard(e.target.value)}
                        className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white"
                        required
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">Tỉnh/Thành phố</label>
                      <select
                        value={simReqProvince}
                        onChange={(e) => setSimReqProvince(e.target.value)}
                        className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white"
                      >
                        <option value="Đà Nẵng">Đà Nẵng (Cùng tỉnh nếu đơn ở ĐN)</option>
                        <option value="Huế">Huế (Khác tỉnh nếu đơn ở ĐN)</option>
                        <option value="Hà Nội">Hà Nội</option>
                        <option value="TP. Hồ Chí Minh">TP. Hồ Chí Minh</option>
                      </select>
                    </div>
                  </div>
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Lý do yêu cầu</label>
                <input
                  type="text"
                  value={simReqReason}
                  onChange={(e) => setSimReqReason(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-xl bg-white"
                  required
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowSimReqModal(false)}
                  className="px-4 py-2 rounded-xl border border-slate-300 text-slate-700 font-medium"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-[#EE4D2D] text-white font-semibold"
                >
                  Gửi yêu cầu sang BS6
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {showSpecModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-4xl w-full max-h-[90vh] flex flex-col shadow-2xl border border-slate-200 overflow-hidden">
            <div className="px-6 py-4 bg-slate-900 text-white flex items-center justify-between shrink-0">
              <div className="flex items-center gap-2.5">
                <Database className="w-5 h-5 text-orange-400" />
                <h3 className="font-bold text-base">Sơ đồ trạng thái T1–T8, Hợp đồng SPX & Ràng buộc CSDL (Nhóm 08)</h3>
              </div>
              <button onClick={() => setShowSpecModal(false)} className="text-slate-400 hover:text-white text-sm font-medium">
                Đóng
              </button>
            </div>

            <div className="p-6 overflow-y-auto space-y-6 text-sm">
              <div>
                <h4 className="font-bold text-slate-900 mb-2">1. Máy trạng thái vận đơn (Bảng 5.1 · Trigger trg_ship_rules)</h4>
                <div className="border border-slate-200 rounded-xl overflow-hidden">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-100 text-slate-700 font-semibold">
                      <tr>
                        <th className="py-2 px-3">Mã</th>
                        <th className="py-2 px-3">Từ trạng thái</th>
                        <th className="py-2 px-3">Sang trạng thái</th>
                        <th className="py-2 px-3">Điều kiện ràng buộc</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200">
                      <tr><td className="py-2 px-3 font-bold">T1</td><td>(Tạo mới)</td><td>PREPARING</td><td>Đơn CONFIRMED từ BS3, chưa có vận đơn</td></tr>
                      <tr><td className="py-2 px-3 font-bold">T2</td><td>PREPARING</td><td>SHIPPING</td><td>Có mã vận đơn SPX (UNIQUE) và handed_over_at</td></tr>
                      <tr><td className="py-2 px-3 font-bold">T3</td><td>PREPARING</td><td>CANCELLED</td><td>Có lý do hủy trong ShipmentLogs.note (ck_log_reason)</td></tr>
                      <tr><td className="py-2 px-3 font-bold">T4</td><td>SHIPPING</td><td>DELIVERED</td><td>Có delivered_at và received_by (ck_ship_delivered)</td></tr>
                      <tr><td className="py-2 px-3 font-bold">T5</td><td>SHIPPING</td><td>FAILED</td><td>Có lý do thất bại; attempt_count tăng đúng +1 (tối đa 3)</td></tr>
                      <tr><td className="py-2 px-3 font-bold">T6</td><td>FAILED</td><td>SHIPPING</td><td>SPX giao lại (bị chặn nếu attempt_count &gt;= 3)</td></tr>
                      <tr><td className="py-2 px-3 font-bold">T7</td><td>FAILED</td><td>RETURNED</td><td>Hàng đã thực sự về kho, có returned_at</td></tr>
                      <tr><td className="py-2 px-3 font-bold">T8</td><td>SHIPPING</td><td>RETURNED</td><td>Chỉ khi attempt_count = 0 (nếu &gt; 0 phải qua FAILED)</td></tr>
                    </tbody>
                  </table>
                </div>
              </div>

              <div>
                <h4 className="font-bold text-slate-900 mb-2">2. Quy chuẩn dòng tiền & đối soát SPX (Mục 5.5)</h4>
                <ul className="space-y-1.5 text-xs text-slate-700 list-disc pl-5">
                  <li><strong>Chu kỳ đối soát COD (Điều 4.1, 4.2):</strong> Thứ Hai, Tư, Sáu hằng tuần.</li>
                  <li><strong>Cấn trừ cước (Điều 5.2.1):</strong> Chỉ áp dụng cho đơn COD đã thu tiền của chính vận đơn đó (<code>NET_FROM_COD</code>). Đơn ONLINE và đơn hoàn về (<code>RETURNED</code>) bắt buộc trả theo bảng kê tháng (<code>MONTHLY_TRANSFER</code>).</li>
                  <li><strong>Xử lý chênh lệch (Điều 4.4):</strong> Khi <code>diff ≠ 0</code> (<code>cod_state = CHECK</code>), cửa hàng gửi email phản hồi trong vòng <strong>3 ngày</strong> kể từ ngày SPX gửi đối soát (giới hạn khiếu nại tối đa <strong>30 ngày</strong>).</li>
                  <li><strong>Từ bỏ hàng (Phụ lục 1):</strong> Giao trả 3 lần không thành công thì người nhận bị coi là từ bỏ hàng (<code>attempt_count ≤ 3</code>).</li>
                </ul>
              </div>

              <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 text-xs text-emerald-900">
                <strong>Kiểm thử tầng cơ sở dữ liệu MySQL 8.0.16+ (Mục 7.7):</strong> Đã kiểm thử 75/75 ca (T01–T75) bao gồm đầy đủ ràng buộc CHECK, UNIQUE, FK và Trigger (<code>trg_ship_insert</code>, <code>trg_ship_rules</code>, <code>trg_logs_no_update</code>, <code>trg_logs_no_delete</code>) với kết quả <strong>75 đạt / 0 không đạt</strong>.
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
