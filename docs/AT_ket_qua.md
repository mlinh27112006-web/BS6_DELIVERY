# Kết quả kiểm thử ứng dụng (mục 7.8) – chạy tự động bằng `app/test_app.py`

Chạy: `cd app && python -m unittest test_app -v` → **26 ca, tất cả đạt** (SQLite, Python 3.12, Flask 3.1).
Các ca AT dưới đây ánh xạ theo nội dung nghiệp vụ; hãy đối chiếu tên AT với bảng 7.8 trong báo cáo trước khi dán.

| Nội dung kiểm thử | Test | Kết quả |
|---|---|---|
| Tra cứu công khai che SĐT/tên, không lộ địa chỉ, COD, ghi chú nội bộ | `test_track_public_masks_and_hides_internal` | Đạt |
| Tra bằng số đơn hoặc mã sai: cùng một thông báo, không lộ đơn tồn tại | cùng test | Đạt |
| Khóa tra cứu sau 5 lần sai (theo phiên và IP) | `test_track_lockout_after_repeated_misses` | Đạt |
| Chủ đơn thấy địa chỉ, khách khác thì không | `test_track_public_masks...` | Đạt |
| Ghi chú nội bộ không làm đồng hồ cảnh báo 3 ngày chạy lại | `test_internal_note_does_not_reset_stale_clock` | Đạt |
| Hủy đơn: chỉ khi chưa bàn giao; không hủy đơn người khác hoặc đơn đã hoàn tất | `test_customer_cancel_rules` | Đạt |
| Đổi địa chỉ: chỉ cùng tỉnh, chỉ khi PREPARING, SĐT hợp lệ, không đổi COD/phí | `test_address_change_same_province_only` | Đạt |
| COD: chỉ thu khi đã giao; ghi nhận chuyển tiền; báo CHECK khi lệch | `test_cod_reconcile` | Đạt |
| Cước SPX: cấn trừ vào COD, dự kiến nhận = COD − cước, khớp khi đủ | `test_fee_netting_flow` | Đạt |
| Cước: đơn online không cấn trừ; đơn hoàn buộc trả theo bảng kê tháng | `test_fee_rules_online_and_returned` | Đạt |
| Phân quyền hai cổng, sai cổng bị từ chối, `next` không chuyển ra ngoài | `test_separate_portals_and_passwords`, `test_permissions` | Đạt |
| Bàn giao nhanh quét hai mã; ô quét tìm theo mã BS6/SPX/SĐT | `test_fast_handover_scan_two_codes`, `test_scan_box_finds_by_any_code` | Đạt |
| Mã vạch Code 39 sinh ra giải mã ngược đúng mã BS6 | `test_code39_table_and_label` | Đạt (*) |
| Email: mô phỏng khi chưa có SMTP; gửi qua SMTP; lỗi mail không làm hỏng cập nhật | `test_email_simulated_then_smtp_sent_and_failure_isolated` | Đạt |
| **AT12** hủy đơn và bàn giao đồng thời: trạng thái vận đơn và đơn luôn khớp nhau | `test_at12_cancel_and_handover_at_same_time` (6 vòng, 2 luồng) | Đạt |
| Nhật ký hành trình không sửa, không xóa | `test_logs_are_immutable` | Đạt |

(*) Test chỉ chứng minh mã hóa và giải mã nhất quán, và bảng Code 39 hợp lệ về cấu trúc (9 phần tử, đúng 3 rộng, không trùng). Cần **quét thử bằng súng quét hoặc app quét mã** trên bản in thật trước khi dùng ở kho.
