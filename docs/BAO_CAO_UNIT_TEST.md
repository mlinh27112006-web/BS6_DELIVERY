# Báo cáo kiểm thử đơn vị (Unit Test) – Module BS6 Giao hàng

Nhóm 08, học phần Công nghệ phần mềm. Báo cáo này ghi lại kết quả chạy bộ kiểm thử tự động của mã nguồn trong thư mục `tests/`.

## 1. Cách chạy

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m unittest discover -s tests -t . -v
```

Bộ kiểm thử chạy bằng SQLite trong thư mục tạm nên **không cần cài PostgreSQL**. Mỗi ca tự tạo CSDL mới từ script của dự án, nạp dữ liệu mẫu rồi xóa đi, nên các ca không ảnh hưởng nhau. Việc kiểm tra trên PostgreSQL thật do `scripts/pg_check.py` thực hiện trong workflow CI của GitHub (`.github/workflows/ci.yml`).

## 2. Môi trường và kết quả

| Mục | Giá trị |
|---|---|
| Python | 3.12.3 |
| Flask | 3.1.3 |
| Cơ sở dữ liệu khi chạy test | SQLite |
| Số ca kiểm thử | **87** |
| Đạt | **87** |
| Không đạt | **0** |
| Thời gian chạy | khoảng 23 giây |

Dòng kết quả cuối cùng khi chạy:

```
Ran 87 tests in 22.895s

OK
```

## 3. Phạm vi theo chức năng

| Tệp kiểm thử | Chức năng được kiểm | Số ca |
|---|---|---|
| `tests/test_fees.py` | F07 báo phí giao hàng theo cân nặng và vùng | 5 |
| `tests/test_flow.py` | F01 tạo vận đơn, F02 gửi đơn cho SPX, F03 cập nhật trạng thái và hành trình | 16 |
| `tests/test_incidents.py` | F08 sự cố vận chuyển và yêu cầu bồi thường | 4 |
| `tests/test_more.py` | F04 tra cứu và thông báo, F05 hủy đơn và đổi địa chỉ, F06 giám sát và đối soát COD, phân quyền, đăng ký | 34 |
| `tests/test_spx_sim.py` | SPX giả lập, API đăng đơn, webhook, một mã vận đơn, nâng cấp CSDL, dữ liệu demo | 18 |
| `tests/test_ui.py` | Giao diện chung, đăng nhập hai cổng, CSRF khi mở nhiều tab, không có gợi ý trong ô nhập | 7 |
| `tests/test_warehouse_pages.py` | Trang kho và quyền truy cập, xác nhận đã bỏ chức năng in phiếu | 3 |
| **Tổng** | | **87** |

Các nhóm ca chính cho từng chức năng:

- **Luồng chuẩn:** tạo vận đơn, gửi đơn cho SPX và nhận mã, đi giao, giao thành công, giao lỗi rồi giao lại, hoàn hàng, hủy đơn, đổi địa chỉ.
- **Luật nghiệp vụ:** bảng chuyển trạng thái, tối đa 3 lần giao lỗi, không hủy hoặc đổi địa chỉ sau khi đã gửi SPX, giá trị yêu cầu bồi thường không vượt giá trị đơn, mỗi vận đơn một sự cố đang xử lý.
- **Bảo mật và phân quyền:** khách, nhân viên kho và quản trị viên chỉ vào đúng cổng của mình; kiểm tra chữ ký HMAC của webhook và API đăng đơn; mã CSRF; tra cứu công khai che thông tin cá nhân.
- **Tích hợp SPX:** cổng webhook, sự kiện trùng bị bỏ qua, API đăng đơn trả cùng một mã cho cùng một đơn, nhận diện đơn bằng mã SPX hoặc mã của shop.
- **Đối soát tiền:** tiền thu hộ COD, phí SPX trừ vào COD hoặc trả hằng tháng, khoản chuyển bị lệch, xuất CSV.
- **Tính bền vững:** CSDL cũ tự được thêm bảng còn thiếu, trang lỗi 500 thân thiện, cookie phiên riêng.

## 4. Danh sách từng ca

### `tests/test_fees.py` (5 ca)

| Lớp | Ca kiểm thử | Kết quả |
|---|---|---|
| TestFeeQuote | `test_checkout_charges_server_side_fee` | Đạt |
| TestFeeQuote | `test_checkout_rejects_too_heavy` | Đạt |
| TestFeeQuote | `test_rejects_bad_input` | Đạt |
| TestFeeQuote | `test_zones_and_weight_steps` | Đạt |
| TestShippingQuoteApiAndUi | `test_quote_api` | Đạt |

### `tests/test_flow.py` (16 ca)

| Lớp | Ca kiểm thử | Kết quả |
|---|---|---|
| TestF01Create | `test_create_copies_snapshot_and_logs` | Đạt |
| TestF01Create | `test_duplicate_wrong_state_and_roles` | Đạt |
| TestF01Create | `test_online_order_has_zero_cod` | Đạt |
| TestF01Create | `test_tracking_codes_are_unique_random` | Đạt |
| TestF02Handover | `test_handover_sets_state_order_and_notification` | Đạt |
| TestF02Handover | `test_rejects_bad_number_duplicate_number_and_second_handover` | Đạt |
| TestF03Status | `test_delivered_cod_sets_collected_and_completes_order` | Đạt |
| TestF03Status | `test_delivered_online_has_no_cod_flag` | Đạt |
| TestF03Status | `test_failed_needs_note_counts_attempts_and_limits_redelivery` | Đạt |
| TestF03Status | `test_intermediate_event_and_idempotent_duplicate` | Đạt |
| TestF03Status | `test_only_warehouse_updates_status` | Đạt |
| TestF03Status | `test_returned_forces_monthly_fee_settlement` | Đạt |
| TestF03Status | `test_terminal_and_preparing_reject_events_and_future_time` | Đạt |
| TestWebhook | `test_failed_then_redelivery_then_info_event` | Đạt |
| TestWebhook | `test_signature_and_state_changes` | Đạt |
| TestWebhook | `test_unknown_number_and_invalid_transition` | Đạt |

### `tests/test_incidents.py` (4 ca)

| Lớp | Ca kiểm thử | Kết quả |
|---|---|---|
| TestIncidents | `test_full_flow_with_compensation` | Đạt |
| TestIncidents | `test_lost_shipment_not_in_late_alert` | Đạt |
| TestIncidents | `test_reject_requires_note_and_single_open` | Đạt |
| TestIncidents | `test_rules_and_permissions` | Đạt |

### `tests/test_more.py` (34 ca)

| Lớp | Ca kiểm thử | Kết quả |
|---|---|---|
| AdminReportTests | `test_cod_csv_export` | Đạt |
| AdminReportTests | `test_cod_csv_requires_admin` | Đạt |
| AdminReportTests | `test_dashboard_kpi_and_cod_filters` | Đạt |
| AdminReportTests | `test_home_has_faq` | Đạt |
| TestDatabaseRules | `test_constraints_reject_bad_rows` | Đạt |
| TestDatabaseRules | `test_logs_are_immutable` | Đạt |
| TestDatabaseRules | `test_no_empty_note_on_failed_log` | Đạt |
| TestDemoDefault | `test_simulator_available_by_default_without_env` | Đạt |
| TestF04Tracking | `test_every_status_change_notifies_the_customer` | Đạt |
| TestF04Tracking | `test_not_found_and_rate_limit` | Đạt |
| TestF04Tracking | `test_notifications_read_flow` | Đạt |
| TestF04Tracking | `test_public_owner_staff_views` | Đạt |
| TestF05CancelAddress | `test_cancel_by_customer_and_warehouse_only_before_handover` | Đạt |
| TestF05CancelAddress | `test_cancel_order_without_shipment_and_other_customer` | Đạt |
| TestF05CancelAddress | `test_cannot_cancel_after_handover` | Đạt |
| TestF05CancelAddress | `test_change_address_rejects_other_province_bad_phone_and_after_handover` | Đạt |
| TestF05CancelAddress | `test_change_address_same_province_logged_internally` | Đạt |
| TestF06Cod | `test_monitoring_dashboard_only_for_admin` | Đạt |
| TestF06Cod | `test_monthly_fee_paid_flow` | Đạt |
| TestF06Cod | `test_net_from_cod_needs_fee_and_marks_netted` | Đạt |
| TestF06Cod | `test_overdue_cod_alert` | Đạt |
| TestF06Cod | `test_remit_rules_and_difference` | Đạt |
| TestSchemaScripts | `test_pg_script_declares_every_column_the_sqlite_copy_has` | Đạt |
| TestSeparatedRolePages | `test_customer_registration_and_login` | Đạt |
| TestSeparatedRolePages | `test_login_redirects_each_role_to_own_portal` | Đạt |
| TestSeparatedRolePages | `test_strict_role_page_isolation` | Đạt |
| TestSeparatedRolePages | `test_wrong_password` | Đạt |
| TestShopImprovements | `test_batch_create_makes_several_shipments` | Đạt |
| TestShopImprovements | `test_batch_create_partial_failure_does_not_block_others` | Đạt |
| TestShopImprovements | `test_batch_create_requires_selection_and_role` | Đạt |
| TestShopImprovements | `test_eta_none_when_not_shipping` | Đạt |
| TestShopImprovements | `test_in_shop_simulator_removed` | Đạt |
| TestShopImprovements | `test_nav_has_no_missing_icon` | Đạt |
| TestShopImprovements | `test_tracking_shows_headline_eta_and_spx_link` | Đạt |

### `tests/test_spx_sim.py` (18 ca)

| Lớp | Ca kiểm thử | Kết quả |
|---|---|---|
| TestPlatformRobustness | `test_friendly_500_page` | Đạt |
| TestPlatformRobustness | `test_old_database_is_upgraded_on_startup` | Đạt |
| TestPlatformRobustness | `test_session_cookie_has_its_own_name` | Đạt |
| TestPlatformRobustness | `test_upgrade_is_idempotent` | Đạt |
| TestRichDemoData | `test_rich_seed_loads_and_pages_render` | Đạt |
| TestSpxCreateOrder | `test_create_order_api_is_signed_and_idempotent` | Đạt |
| TestSpxCreateOrder | `test_customer_sees_one_tracking_code_and_can_look_up_by_it` | Đạt |
| TestSpxCreateOrder | `test_handover_without_typing_a_code` | Đạt |
| TestSpxCreateOrder | `test_manual_code_is_still_accepted_as_fallback` | Đạt |
| TestSpxCreateOrder | `test_without_spx_connection_nothing_changes` | Đạt |
| TestSpxInApp | `test_cannot_skip_steps` | Đạt |
| TestSpxInApp | `test_failed_delivery_needs_a_reason_then_retry_then_success` | Đạt |
| TestSpxInApp | `test_failed_then_return_to_shop` | Đạt |
| TestSpxInApp | `test_lists_only_sent_shipments` | Đạt |
| TestSpxInApp | `test_only_the_next_valid_step_is_offered` | Đạt |
| TestSpxInApp | `test_page_has_no_free_text_event_or_location_inputs` | Đạt |
| TestSpxInApp | `test_requires_csrf_and_demo_mode` | Đạt |
| TestSpxInApp | `test_warehouse_menu_links_to_in_app_simulator` | Đạt |

### `tests/test_ui.py` (7 ca)

| Lớp | Ca kiểm thử | Kết quả |
|---|---|---|
| TestUi | `test_customer_session_does_not_block_staff_login` | Đạt |
| TestUi | `test_no_placeholder_hints_in_forms` | Đạt |
| TestUi | `test_notifications_page_uses_wrapping_cards` | Đạt |
| TestUi | `test_other_open_tab_still_works_after_login_in_this_tab` | Đạt |
| TestUi | `test_same_portal_still_redirects_home` | Đạt |
| TestUi | `test_staff_session_does_not_block_customer_login` | Đạt |
| TestUi | `test_warehouse_nav_links_to_spx_sim` | Đạt |

### `tests/test_warehouse_pages.py` (3 ca)

| Lớp | Ca kiểm thử | Kết quả |
|---|---|---|
| TestWarehousePages | `test_dashboard_and_detail_render` | Đạt |
| TestWarehousePages | `test_label_printing_was_removed` | Đạt |
| TestWarehousePages | `test_staff_only` | Đạt |

## 5. Kiểm thử tầng cơ sở dữ liệu MySQL

Ngoài bộ kiểm thử ứng dụng ở trên, nhóm có kiểm thử riêng cho script MySQL (mục 7.7 của báo cáo yêu cầu và thiết kế):

- `mysql/04_bs6_tests.sql`: 75 ca T01 đến T75, chạy trên MySQL 8.0, tự ROLLBACK.
- `mysql/06_bs6_incidents.sql`: tạo bảng Incidents và 10 ca T76 đến T85 cho các ràng buộc của bảng này. Tệp này chạy sau 01, 02, 03 và in dòng tổng kết `dat / khong_dat / tong`.

## 6. Hạn chế

- Các ca chạy trên SQLite; tính năng riêng của PostgreSQL và MySQL (trigger, CHECK) được kiểm bằng `scripts/pg_check.py` và các script `mysql/` chứ không phải bằng bộ kiểm thử này.
- SPX là bản giả lập trong chính web; chưa kiểm thử với API SPX thật.
- Chưa đo độ phủ mã (coverage).
