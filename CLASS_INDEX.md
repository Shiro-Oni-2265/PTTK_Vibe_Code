# Danh mục lớp Băng Market

Tạo lại bằng lệnh python -m scripts.design_index trong thư mục backend.
Tên lớp dẫn tới khai báo trong mã nguồn. Bảng liệt kê phương thức công khai và trường có chú thích kiểu được khai báo trực tiếp.

## presentation.views

| Lớp | Thuộc tính và phương thức |
|---|---|
| [ProfilePage](frontend/src/pages/AccountPages.tsx#L124) | render() |
| [AddressEditor](frontend/src/pages/AccountPages.tsx#L414) | render() |
| [AddressesPage](frontend/src/pages/AccountPages.tsx#L489) | render() |
| [AdminPortalPage](frontend/src/pages/AdminPortalPage.tsx#L244) | render() |
| [LoginPage](frontend/src/pages/AuthPages.tsx#L65) | render() |
| [RegisterPage](frontend/src/pages/AuthPages.tsx#L233) | render() |
| [CartPage](frontend/src/pages/CartCheckoutPages.tsx#L93) | render() |
| [CheckoutPage](frontend/src/pages/CartCheckoutPages.tsx#L516) | render() |
| [OrderConfirmationPage](frontend/src/pages/CartCheckoutPages.tsx#L1059) | render() |
| [Pagination](frontend/src/pages/CategoryShopPages.tsx#L23) | — |
| [CategoryPage](frontend/src/pages/CategoryShopPages.tsx#L159) | render() |
| [ShopPage](frontend/src/pages/CategoryShopPages.tsx#L369) | render() |
| [HomePage](frontend/src/pages/HomePage.tsx#L86) | render() |
| [OrdersListPage](frontend/src/pages/OrdersPages.tsx#L76) | render() |
| [OrderDetailPage](frontend/src/pages/OrdersPages.tsx#L522) | render() |
| [ProductDetailPage](frontend/src/pages/ProductDetailPage.tsx#L124) | render() |
| [SearchPage](frontend/src/pages/SearchPage.tsx#L260) | render() |
| [ShopProfile](frontend/src/pages/SellerCatalog.tsx#L51) | render() |
| [VariantFields](frontend/src/pages/SellerCatalog.tsx#L85) | render() |
| [ProductEditor](frontend/src/pages/SellerCatalog.tsx#L152) | constructor(), selectProductType(), upload(), save(), render() |
| [ProductRow](frontend/src/pages/SellerCatalog.tsx#L401) | loadHistory(), saveVariant(), render() |
| [SellerCatalog](frontend/src/pages/SellerCatalog.tsx#L727) | render() |
| [SellerVouchers](frontend/src/pages/SellerCatalog.tsx#L799) | createVoucher(), render() |
| [OrderDetail](frontend/src/pages/SellerOrders.tsx#L27) | render() |
| [FailedReturnInspection](frontend/src/pages/SellerOrders.tsx#L108) | constructor(), submitInspection(), render() |
| [SellerOrders](frontend/src/pages/SellerOrders.tsx#L189) | render() |
| [SellerReturns](frontend/src/pages/SellerOrders.tsx#L320) | render() |
| [SellerSettlements](frontend/src/pages/SellerOrders.tsx#L441) | render() |
| [SellerPortalPage](frontend/src/pages/SellerPortalPage.tsx#L177) | render() |
| [PolicyPage](frontend/src/pages/SupportPolicyPages.tsx#L11) | render() |
| [SupportPage](frontend/src/pages/SupportPolicyPages.tsx#L232) | render() |

## presentation.controllers

| Lớp | Thuộc tính và phương thức |
|---|---|
| [AdminController](backend/app/presentation/controllers/admin.py#L30) | admin_reports(), admin_list_shops(), admin_moderate_shop(), admin_list_products(), admin_moderate_product(), admin_list_orders(), admin_simulate_shipment(), admin_list_returns(), admin_resolve_return(), admin_list_settlements(), admin_list_tickets(), admin_resolve_ticket(), admin_audit_logs() |
| [PaymentController](backend/app/presentation/controllers/admin.py#L170) | admin_reconcile_payment(), admin_collect_cod(), admin_payout(), admin_list_refunds(), admin_retry_refund() |
| [AuthController](backend/app/presentation/controllers/auth.py#L50) | register(), login(), logout(), get_session_state(), me(), update_profile(), change_password(), list_addresses(), create_address(), update_address(), delete_address() |
| [CartController](backend/app/presentation/controllers/cart_orders.py#L38) | get_cart(), add_cart_item(), update_cart_item(), select_shop_items(), confirm_cart_prices(), remove_cart_item() |
| [OrderController](backend/app/presentation/controllers/cart_orders.py#L94) | preview_checkout(), quote_checkout(), checkout(), get_checkout_group(), list_orders(), get_order(), cancel_order(), retry_payment(), repurchase_preview() |
| [ReturnController](backend/app/presentation/controllers/cart_orders.py#L179) | progress_return(), request_return() |
| [ReviewController](backend/app/presentation/controllers/cart_orders.py#L201) | create_review(), update_review() |
| [UploadController](backend/app/presentation/controllers/cart_orders.py#L240) | upload_image(), view_evidence() |
| [SupportController](backend/app/presentation/controllers/cart_orders.py#L264) | list_my_tickets(), create_ticket(), add_ticket_message() |
| [CatalogController](backend/app/presentation/controllers/catalog.py#L50) | list_categories(), list_product_types() |
| [ShopController](backend/app/presentation/controllers/catalog.py#L62) | list_shops(), get_shop(), list_shop_vouchers() |
| [ProductController](backend/app/presentation/controllers/catalog.py#L79) | list_products(), get_product() |
| [SearchController](backend/app/presentation/controllers/search.py#L18) | search_capabilities(), keyword_search(), transcribe_voice(), interpret_search(), execute_search() |
| [SellerController](backend/app/presentation/controllers/seller.py#L37) | reject_order(), seller_overview(), seller_settlements(), list_seller_orders(), receive_failed_return(), advance_seller_order(), list_seller_returns(), respond_seller_return() |
| [SellerShopController](backend/app/presentation/controllers/seller.py#L116) | get_seller_shop(), update_seller_shop() |
| [SellerProductController](backend/app/presentation/controllers/seller.py#L132) | list_seller_products(), create_seller_product(), update_seller_product(), hide_seller_product(), reopen_seller_product(), resubmit_seller_product(), mark_primary_product_image(), archive_seller_product(), add_variant(), update_variant(), adjust_stock(), get_variant_history() |
| [SellerVoucherController](backend/app/presentation/controllers/seller.py#L243) | list_vouchers(), create_voucher(), update_voucher() |
| [SystemController](backend/app/presentation/controllers/system.py#L11) | health(), ready() |

## business.ai

| Lớp | Thuộc tính và phương thức |
|---|---|
| [HybridSearchIndex](backend/app/business/ai/index_manager.py#L118) | load_from_disk(), rebuild(), ensure_loaded(), warmup(), start_background_warmup(), search_rrf() |
| [LlamaVLClient](backend/app/business/ai/llama_client.py#L193) | is_healthy(), interpret() |

## business.domain

| Lớp | Thuộc tính và phương thức |
|---|---|
| [AuditLog](backend/app/business/domain/audit.py#L8) | id, actor_id, actor_role, action, entity_type, entity_id, detail, created_at, describes() |
| [CartItem](backend/app/business/domain/cart_order.py#L22) | id, user_id, variant_id, product_id, shop_id, sku, product_name, variant_name, quantity, selected, added_price, current_price, stock_available, is_available, unavailable_reason, line_total(), price_changed(), matches_snapshot() |
| [Cart](backend/app/business/domain/cart_order.py#L60) | user_id, items, add_or_merge(), update_quantity(), select_shop(), confirm_prices(), selected_items(), items_to_remove_after_payment() |
| [OrderItem](backend/app/business/domain/cart_order.py#L162) | id, order_id, product_id, variant_id, product_name_snapshot, variant_name_snapshot, sku_snapshot, image_url_snapshot, unit_price_snapshot, quantity, line_total, allocated_voucher_discount, net_line_total, returned_qty, remaining_returnable_qty(), unit_refund_amount_range() |
| [Order](backend/app/business/domain/cart_order.py#L199) | id, order_code, checkout_group_id, customer_id, shop_id, order_status, payment_method, payment_status, shipment_status, settlement_status, subtotal, voucher_discount, base_shipping_fee, vip_shipping_discount, shipping_fee, platform_fee, total_amount, seller_payout_amount, inventory_consumed_at, inventory_released_at, delivered_at, items, allocate_voucher_across_items(), can_customer_cancel(), can_seller_reject(), assert_can_confirm(), assert_can_pack(), assert_can_handover(), assert_return_window_open() |
| [CheckoutGroup](backend/app/business/domain/cart_order.py#L311) | id, customer_id, customer_tier_snapshot, payment_method, total_subtotal, total_voucher_discount, total_shipping_fee, total_vip_shipping_discount, total_payable, created_at, orders, total_due(), awaiting_reconciliation_amount(), failed_orders() |
| [Address](backend/app/business/domain/customer.py#L49) | id, user_id, recipient_name, phone, province, district, ward, street_address, is_default, same_province_as(), shipping_zone_label(), to_snapshot() |
| [Customer](backend/app/business/domain/customer.py#L80) | role, total_orders, last_order_at, addresses, valid_order_count, net_valid_spend_365d, tier_code(), tier_label(), base_shipping_fee(), vip_shipping_discount(), quote_shipping(), default_address(), resolve_default_address_after_delete() |
| [CustomerNew](backend/app/business/domain/customer.py#L126) | tier_code(), tier_label() |
| [CustomerRegular](backend/app/business/domain/customer.py#L137) | tier_code(), tier_label() |
| [CustomerVIP](backend/app/business/domain/customer.py#L148) | tier_code(), tier_label(), vip_shipping_discount() |
| [ReturnEvidence](backend/app/business/domain/evidence.py#L8) | owner_id, filename, uploaded_at, filename_for(), image_url(), media_type() |
| [PaymentAttempt](backend/app/business/domain/payment.py#L12) | attempt_number, outcome, amount, actor_id, note, created_at, is_successful() |
| [PaymentEvent](backend/app/business/domain/payment.py#L27) | id, order_id, method, event_type, amount, status, note, actor_id, created_at, is_successful() |
| [RefundModel](backend/app/business/domain/payment.py#L55) | id, order_id, amount, merchandise_amount, shipping_amount, trigger_type, status, attempt_count, last_error, mark_succeeded(), mark_failed(), retry() |
| [Payment](backend/app/business/domain/payment.py#L87) | id, order_id, method, status, amount, paid_at, cod_collected_at, can_retry(), apply_attempt(), collect_after_delivery(), reconcile() |
| [PayCash](backend/app/business/domain/payment.py#L119) | method, collect_after_delivery() |
| [PayCredit](backend/app/business/domain/payment.py#L146) | method, attempts, can_retry(), apply_attempt(), reconcile() |
| [ProductImage](backend/app/business/domain/products.py#L88) | id, product_id, url, alt_text, sort_order, is_primary, mark_primary() |
| [VariantPriceHistory](backend/app/business/domain/products.py#L105) | id, variant_id, old_price, new_price, old_original_price, new_original_price, actor_id, created_at, price_change() |
| [ProductVariant](backend/app/business/domain/products.py#L122) | id, product_id, sku, name, attributes, price, original_price, stock_available, stock_reserved, is_active, is_default, price_history, from_mapping(), get(), change_price(), reserve(), release_reserved() |
| [InventoryAdjustment](backend/app/business/domain/products.py#L221) | id, variant_id, delta_available, delta_reserved, reason, reference_type, reference_id, actor_id, created_at, apply_to() |
| [Product](backend/app/business/domain/products.py#L280) | product_type, id, shop_id, category_id, slug, name, brand, status, specs, variants, images, approved_at, is_archived, rejection_reason, set_primary_image(), type_label(), validate_and_normalize_specs(), validate_publication_variants(), display_specs() |
| [Book](backend/app/business/domain/products.py#L385) | product_type, validate_and_normalize_specs() |
| [Electronics](backend/app/business/domain/products.py#L403) | product_type, validate_and_normalize_specs() |
| [Clothes](backend/app/business/domain/products.py#L417) | product_type, validate_and_normalize_specs() |
| [Shoes](backend/app/business/domain/products.py#L432) | product_type, validate_and_normalize_specs() |
| [Laptop](backend/app/business/domain/products.py#L448) | product_type, validate_and_normalize_specs() |
| [Mobile](backend/app/business/domain/products.py#L463) | product_type, validate_and_normalize_specs() |
| [Headphone](backend/app/business/domain/products.py#L480) | product_type, validate_and_normalize_specs() |
| [Smartphone](backend/app/business/domain/products.py#L493) | product_type, validate_and_normalize_specs() |
| [FeaturePhone](backend/app/business/domain/products.py#L506) | product_type, validate_and_normalize_specs() |
| [Category](backend/app/business/domain/products.py#L573) | id, slug, name, parent_id, description, icon_name, image_url, default_product_type, sort_order, is_active, products, add_product() |
| [Shop](backend/app/business/domain/products.py#L615) | id, owner_id, slug, name, city, status, description, logo_url, banner_url, rejection_reason, suspended_reason, approved_by, approved_at, approve(), reject(), suspend(), restore(), publish_product() |
| [QuoteLine](backend/app/business/domain/quote.py#L6) | id, variant_id, product_id, product_name, variant_name, sku, image_url, unit_price, added_price, quantity, unavailable_reason, line_total(), price_changed(), is_available() |
| [ShopQuote](backend/app/business/domain/quote.py#L33) | shop_id, shop_slug, shop_name, shop_city, shipping_zone_label, items, base_shipping_fee, vip_shipping_discount, shipping_fee, platform_fee_percent, voucher_code, voucher_id, voucher_discount, voucher_error, subtotal(), net_goods(), platform_fee_estimate(), total_amount() |
| [CheckoutQuote](backend/app/business/domain/quote.py#L67) | source_type, customer_tier, customer_tier_label, net_valid_spend_365d, shops, total_subtotal(), total_voucher_discount(), total_shipping_fee(), total_vip_shipping_discount(), total_payable(), has_unavailable_items(), has_price_changes() |
| [ReturnItem](backend/app/business/domain/returns.py#L10) | id, order_item_id, quantity, good_quantity, damaged_quantity, item_condition, inspection_note, refund_amount, remaining_quantity(), inspect() |
| [ReturnRequest](backend/app/business/domain/returns.py#L51) | id, order_id, customer_id, reason, status, instructions, tracking, received_at, seller_response, seller_responded_at, admin_inspection_note, item_condition, restock_done_at, refund_amount, refunded_at, items, order_items_by_id, approved_offset_by_item, max_refundable_balance, respond(), authorize(), ship(), receive(), calculate_refund(), summarize_inspected_condition() |
| [Review](backend/app/business/domain/review.py#L9) | id, order_item_id, order_id, product_id, customer_id, rating, comment, created_at, updated_at, edit() |
| [SearchFilter](backend/app/business/domain/search.py#L66) | category_slug, shop_slug, product_type, min_price, max_price, in_stock_only, spec_filters, sort, with_price_defaults(), matching_criteria() |
| [VoiceTranscript](backend/app/business/domain/search.py#L98) | transcript, duration_seconds, provider, fallback_notice, language, normalized_text() |
| [SearchIntent](backend/app/business/domain/search.py#L119) | normalized_query, category_slug, attributes, min_price, max_price, exclude_terms, clarification_needed, image_description, source, fallback_notice, requires_clarification(), merge_follow_up() |
| [SearchResult](backend/app/business/domain/search.py#L198) | items, applied_intent, applied_filters, total, page, page_size, retrieval_mode, total_pages() |
| [Settlement](backend/app/business/domain/settlement.py#L12) | id, order_id, shop_id, subtotal, voucher_discount, succeeded_merchandise_refund, gross_amount, platform_fee, net_payout_amount, status, settled_by, note, settled_at, fee_percent, net_payout(), settle() |
| [ShipmentEvent](backend/app/business/domain/shipping.py#L9) | status, description, tracking_code, actor_id, created_at, id, matches_status() |
| [Shipping](backend/app/business/domain/shipping.py#L29) | id, order_id, tracking_code, carrier, status, delivery_attempts, handover_at, delivered_at, return_received_at, events, find_events_by_status(), has_milestone(), failed_delivery_count(), was_redelivered(), mark_ready(), set_packing_tracking(), handover(), mark_delivered(), mark_delivery_failed(), schedule_redelivery(), start_return_to_sender(), confirm_return_received() |
| [SupportMessage](backend/app/business/domain/support.py#L9) | id, ticket_id, sender_id, sender_role, body, created_at, is_from_admin() |
| [SupportTicket](backend/app/business/domain/support.py#L24) | id, user_id, order_id, subject, category, message, status, admin_reply, resolved_by, created_at, updated_at, messages, add_message(), resolve(), has_matching_latest_admin_message() |
| [DomainRuleError](backend/app/business/domain/users.py#L7) | — |
| [FullName](backend/app/business/domain/users.py#L18) | value |
| [User](backend/app/business/domain/users.py#L34) | id, email, full_name, phone, role, is_active, avatar_url, created_at, updated_at, can_access() |
| [Seller](backend/app/business/domain/users.py#L52) | role, shop_id, shop_name, shop_status, shop_city, approved_at, active_listing_count, pending_order_count, owns_shop() |
| [Administrator](backend/app/business/domain/users.py#L67) | role, approved_shop_count, approved_product_count, resolved_ticket_count, processed_refund_count, settlement_count |
| [VoucherPolicy](backend/app/business/domain/voucher.py#L9) | id, shop_id, code, discount_type, discount_value, min_order_amount, max_discount_amount, usage_limit_total, used_count, usage_limit_per_user, starts_at, ends_at, is_active, validate_definition(), calculate_discount() |
| [VoucherUsage](backend/app/business/domain/voucher.py#L103) | id, voucher_id, user_id, order_id, status, discount_amount, created_at, consumed_at, released_at, consume(), release(), re_reserve() |

## business.dto

| Lớp | Thuộc tính và phương thức |
|---|---|
| [SearchIntent](backend/app/business/dto/ai_search.py#L7) | normalized_query, category_slug, attributes, min_price, max_price, exclude_terms, clarification_needed, image_description, source, fallback_notice |
| [SearchInterpretResponse](backend/app/business/dto/ai_search.py#L20) | intent, chips, requires_clarification, latency_ms |
| [SearchExecuteRequest](backend/app/business/dto/ai_search.py#L27) | intent, category_slug, shop_slug, product_type, min_price, max_price, in_stock_only, spec_filters, sort, page, page_size |
| [SearchExecuteResponse](backend/app/business/dto/ai_search.py#L41) | items, total, page, page_size, total_pages, applied_intent, chips, requires_clarification, retrieval_mode |
| [TranscribeResponse](backend/app/business/dto/ai_search.py#L53) | transcript, language, duration_seconds, latency_ms, provider, fallback_notice |
| [AICapabilitiesResponse](backend/app/business/dto/ai_search.py#L62) | text_ai_ready, vision_ai_ready, voice_stt_ready, gemini_stt_ready, stt_provider, embedding_ready, index_document_count, llama_model, whisper_model, embedding_model, message |
| [RegisterRequest](backend/app/business/dto/auth.py#L7) | email, password, full_name, phone, role, shop_name, shop_city, validate_email() |
| [LoginRequest](backend/app/business/dto/auth.py#L25) | email, password |
| [ProfileUpdateRequest](backend/app/business/dto/auth.py#L30) | full_name, phone |
| [ChangePasswordRequest](backend/app/business/dto/auth.py#L35) | current_password, new_password |
| [UserOut](backend/app/business/dto/auth.py#L40) | id, email, full_name, phone, avatar_url, role, is_active, created_at, shop_id, shop_status, shop_name, active_listing_count, pending_order_count, approved_shop_count, approved_product_count, resolved_ticket_count, processed_refund_count, settlement_count, customer_tier, customer_tier_label, net_valid_spend_365d, vip_threshold |
| [AuthResponse](backend/app/business/dto/auth.py#L65) | user, csrf_token |
| [AddressCreateRequest](backend/app/business/dto/auth.py#L70) | recipient_name, phone, province, district, ward, street_address, is_default |
| [AddressUpdateRequest](backend/app/business/dto/auth.py#L80) | — |
| [AddressOut](backend/app/business/dto/auth.py#L84) | id, recipient_name, phone, province, district, ward, street_address, is_default, created_at |
| [CategoryOut](backend/app/business/dto/catalog.py#L8) | id, parent_id, slug, name, description, icon_name, image_url, default_product_type, sort_order |
| [ShopOut](backend/app/business/dto/catalog.py#L20) | id, owner_id, slug, name, description, logo_url, banner_url, city, status, rejection_reason, suspended_reason, created_at, product_count |
| [ProductImageOut](backend/app/business/dto/catalog.py#L36) | id, url, alt_text, sort_order, is_primary |
| [ProductVariantOut](backend/app/business/dto/catalog.py#L44) | id, sku, name, attributes, price, original_price, stock_available, stock_reserved, is_active, is_default |
| [ProductCardOut](backend/app/business/dto/catalog.py#L57) | id, slug, name, brand, product_type, short_description, status, is_featured, thumbnail_url, min_price, max_price, original_price, total_stock, rating_avg, review_count, category_id, category_slug, category_name, shop_id, shop_slug, shop_name, shop_city, approved_at |
| [ReviewOut](backend/app/business/dto/catalog.py#L83) | id, order_item_id, product_id, customer_id, customer_name, variant_name, rating, comment, created_at, updated_at |
| [ProductDetailOut](backend/app/business/dto/catalog.py#L96) | description, specs, rejection_reason, images, variants, reviews |
| [PaginatedProductsOut](backend/app/business/dto/catalog.py#L105) | items, total, page, page_size, total_pages |
| [SellerInput](backend/app/business/dto/catalog.py#L114) | — |
| [VariantInput](backend/app/business/dto/catalog.py#L121) | sku, name, attributes, price, original_price, stock_available, is_active, is_default |
| [ProductCreateRequest](backend/app/business/dto/catalog.py#L132) | category_id, product_type, name, brand, short_description, description, specs, image_urls, primary_image_url, variants |
| [ProductUpdateRequest](backend/app/business/dto/catalog.py#L145) | category_id, product_type, name, brand, short_description, description, specs, image_urls, primary_image_url |
| [VariantUpdateRequest](backend/app/business/dto/catalog.py#L157) | name, attributes, price, original_price, is_active, is_default |
| [StockAdjustRequest](backend/app/business/dto/catalog.py#L166) | delta, reason |
| [ShopUpdateRequest](backend/app/business/dto/catalog.py#L171) | name, description, city |
| [VariantPriceHistoryOut](backend/app/business/dto/catalog.py#L177) | id, old_price, new_price, price_change, old_original_price, new_original_price, actor_id, created_at |
| [InventoryAdjustmentOut](backend/app/business/dto/catalog.py#L188) | id, delta_available, delta_reserved, reason, reference_type, reference_id, actor_id, created_at |
| [VariantHistoryOut](backend/app/business/dto/catalog.py#L199) | variant, price_history, inventory_history |
| [VoucherCreateRequest](backend/app/business/dto/catalog.py#L205) | code, title, discount_type, discount_value, min_order_amount, max_discount_amount, usage_limit_total, usage_limit_per_user, starts_at, ends_at, is_active |
| [VoucherUpdateRequest](backend/app/business/dto/catalog.py#L219) | title, min_order_amount, max_discount_amount, usage_limit_total, usage_limit_per_user, ends_at, is_active |
| [VoucherOut](backend/app/business/dto/catalog.py#L229) | id, shop_id, code, title, discount_type, discount_value, min_order_amount, max_discount_amount, usage_limit_total, used_count, usage_limit_per_user, starts_at, ends_at, is_active, created_at |
| [CartAddRequest](backend/app/business/dto/commerce.py#L8) | variant_id, quantity |
| [CartUpdateRequest](backend/app/business/dto/commerce.py#L13) | quantity, selected, confirm_price |
| [CartShopSelectRequest](backend/app/business/dto/commerce.py#L19) | selected |
| [CartItemOut](backend/app/business/dto/commerce.py#L23) | id, variant_id, product_id, product_slug, product_name, variant_name, sku, image_url, current_price, added_price, price_changed, quantity, selected, stock_available, is_available, unavailable_reason, line_total |
| [CartShopGroupOut](backend/app/business/dto/commerce.py#L43) | shop_id, shop_slug, shop_name, shop_city, items, selected_subtotal |
| [CartOut](backend/app/business/dto/commerce.py#L52) | groups, total_items, selected_count, selected_subtotal, has_price_changes, has_unavailable_selected |
| [CheckoutLine](backend/app/business/dto/commerce.py#L61) | id, variant_id, quantity, current_price |
| [CheckoutQuoteRequest](backend/app/business/dto/commerce.py#L68) | buy, address_id, shop_vouchers |
| [QuoteLineOut](backend/app/business/dto/commerce.py#L74) | id, variant_id, product_id, product_name, variant_name, sku, image_url, unit_price, added_price, quantity, line_total, price_changed, is_available, unavailable_reason |
| [QuoteShopOut](backend/app/business/dto/commerce.py#L91) | shop_id, shop_slug, shop_name, shop_city, shipping_zone_label, items, subtotal, voucher_code, voucher_id, voucher_discount, voucher_error, base_shipping_fee, vip_shipping_discount, shipping_fee, platform_fee_estimate, total_amount |
| [CheckoutQuoteOut](backend/app/business/dto/commerce.py#L110) | quote_hash, source_type, customer_tier, customer_tier_label, net_valid_spend_365d, address, address_deleted, total_subtotal, total_voucher_discount, total_shipping_fee, total_vip_shipping_discount, total_payable, has_unavailable_items, has_price_changes, shops |
| [CheckoutRequest](backend/app/business/dto/commerce.py#L128) | buy, expected_items, quote_hash, address_id, payment_method, online_outcome, shop_online_outcomes, shop_vouchers, idempotency_key, note, confirm_current_prices |
| [PaymentRetryRequest](backend/app/business/dto/commerce.py#L142) | online_outcome |
| [OrderItemOut](backend/app/business/dto/commerce.py#L146) | id, product_id, variant_id, product_name_snapshot, variant_name_snapshot, sku_snapshot, image_url_snapshot, unit_price_snapshot, quantity, line_total, allocated_voucher_discount, net_line_total, returning_qty, approved_return_qty, returned_qty, refunded_qty, returnable_qty, has_review, review_id, review_rating, review_comment, review_updated_at, can_edit_review |
| [PaymentEventOut](backend/app/business/dto/commerce.py#L172) | id, method, event_type, amount, status, is_successful, note, created_at |
| [PaymentAttemptOut](backend/app/business/dto/commerce.py#L183) | id, attempt_number, outcome, is_successful, amount, note, created_at |
| [ShipmentEventOut](backend/app/business/dto/commerce.py#L193) | id, status, description, tracking_code, created_at |
| [ShipmentSummaryOut](backend/app/business/dto/commerce.py#L201) | id, tracking_code, carrier, status, delivery_attempts, failed_delivery_count, was_redelivered, handover_at, delivered_at, return_received_at, return_inspected_good_qty, return_inspection_note |
| [RefundOut](backend/app/business/dto/commerce.py#L216) | id, order_id, order_code, return_request_id, amount, merchandise_amount, shipping_amount, reason, trigger_type, status, last_outcome, attempt_count, last_error, can_retry, processed_at, created_at |
| [ReturnProgressRequest](backend/app/business/dto/commerce.py#L235) | action, note |
| [ReturnItemInput](backend/app/business/dto/commerce.py#L240) | order_item_id, quantity |
| [ReturnItemInspectInput](backend/app/business/dto/commerce.py#L245) | order_item_id, good_quantity, note |
| [ReturnItemOut](backend/app/business/dto/commerce.py#L251) | id, order_item_id, product_name_snapshot, variant_name_snapshot, sku_snapshot, quantity, good_quantity, damaged_quantity, remaining_quantity, item_condition, inspection_note, refund_amount |
| [ReturnRequestOut](backend/app/business/dto/commerce.py#L266) | instructions, tracking, received_at, id, order_id, order_code, shop_name, customer_id, reason, evidence_images, status, refund_id, refund_status, refund_attempt_count, refund_last_error, can_retry_refund, seller_response, seller_responded_at, admin_inspection_note, item_condition, restock_done_at, refund_amount, refunded_at, is_legacy, items, created_at |
| [OrderOut](backend/app/business/dto/commerce.py#L295) | payout_eligible, payout_available_at, payout_block_reason, id, order_code, checkout_group_id, customer_id, customer_name, shop_id, shop_slug, shop_name, order_status, payment_method, payment_status, shipment_status, settlement_status, subtotal, voucher_code_snapshot, voucher_discount, base_shipping_fee, vip_shipping_discount, shipping_fee, platform_fee, total_amount, seller_payout_amount, net_merchandise_amount, refunded_amount, refunded_merchandise_amount, refunded_shipping_amount, failed_refund_amount, remaining_merchandise_amount, customer_tier_snapshot, source_type, shipping_address, note, payment_expires_at, cod_collected_at, delivered_at, cancelled_at, cancel_reason, is_legacy, created_at, updated_at, items, payment_events, payment_attempts, shipment, shipment_events, return_request, return_requests, refunds, can_cancel, can_return, can_review, can_retry_payment, retry_block_reason |
| [CheckoutGroupOut](backend/app/business/dto/commerce.py#L354) | id, customer_tier_snapshot, payment_method, total_subtotal, total_voucher_discount, total_shipping_fee, total_vip_shipping_discount, total_payable, total_due, awaiting_reconciliation_amount, failed_order_ids, failed_order_codes, summary_status, summary_message, status_counts, can_retry_any, created_at, orders |
| [CancelOrderRequest](backend/app/business/dto/commerce.py#L375) | reason |
| [SellerOrderActionRequest](backend/app/business/dto/commerce.py#L379) | tracking_code, note |
| [SellerReceiveFailedReturnRequest](backend/app/business/dto/commerce.py#L384) | items, note |
| [CreateReturnRequest](backend/app/business/dto/commerce.py#L389) | reason, evidence_images, items |
| [SellerReturnResponseRequest](backend/app/business/dto/commerce.py#L395) | response |
| [AdminReturnResolveRequest](backend/app/business/dto/commerce.py#L399) | action, item_condition, inspection_note, items, simulate_refund_failure |
| [CreateReviewRequest](backend/app/business/dto/commerce.py#L407) | order_item_id, rating, comment |
| [UpdateReviewRequest](backend/app/business/dto/commerce.py#L413) | rating, comment |
| [SupportMessageOut](backend/app/business/dto/commerce.py#L418) | id, ticket_id, sender_id, sender_name, sender_role, is_from_admin, body, created_at |
| [SupportMessageCreateRequest](backend/app/business/dto/commerce.py#L429) | body |
| [SupportTicketCreateRequest](backend/app/business/dto/commerce.py#L433) | order_id, subject, category, message |
| [SupportTicketResolveRequest](backend/app/business/dto/commerce.py#L440) | status, admin_reply |
| [SupportTicketOut](backend/app/business/dto/commerce.py#L445) | id, user_id, user_name, order_id, order_code, subject, category, message, status, admin_reply, messages, created_at, updated_at |
| [AdminModerationRequest](backend/app/business/dto/commerce.py#L461) | action, reason |
| [AdminReconcilePaymentRequest](backend/app/business/dto/commerce.py#L466) | outcome, note |
| [AdminShipmentSimulateRequest](backend/app/business/dto/commerce.py#L471) | outcome, note |
| [AdminPayoutRequest](backend/app/business/dto/commerce.py#L476) | note |
| [RefundRetryRequest](backend/app/business/dto/commerce.py#L480) | simulate_failure, note |

## business.mappers

| Lớp | Thuộc tính và phương thức |
|---|---|
| [CustomerMapper](backend/app/business/mappers/mappers.py#L97) | address_to_domain(), user_to_domain() |
| [CartOrderMapper](backend/app/business/mappers/mappers.py#L136) | cart_to_domain(), order_item_to_domain(), order_to_domain(), checkout_group_to_domain() |
| [PaymentMapper](backend/app/business/mappers/mappers.py#L251) | attempt_to_domain(), event_to_domain(), to_domain() |
| [ShippingMapper](backend/app/business/mappers/mappers.py#L322) | to_domain() |
| [ProductMapper](backend/app/business/mappers/mappers.py#L358) | shop_to_domain(), category_to_domain(), image_to_domain(), variant_to_domain(), price_history_to_domain(), inventory_adjustment_to_domain(), to_domain() |
| [VoucherMapper](backend/app/business/mappers/mappers.py#L466) | to_domain(), usage_to_domain() |
| [ReturnMapper](backend/app/business/mappers/mappers.py#L500) | item_to_domain(), to_domain() |
| [SettlementMapper](backend/app/business/mappers/mappers.py#L545) | to_domain(), from_order_candidate() |
| [ReviewMapper](backend/app/business/mappers/mappers.py#L580) | to_domain() |
| [SupportMapper](backend/app/business/mappers/mappers.py#L596) | message_to_domain(), ticket_to_domain() |
| [AuditMapper](backend/app/business/mappers/mappers.py#L626) | to_domain() |
| [SearchIntentMapper](backend/app/business/mappers/mappers.py#L641) | to_domain(), to_dto() |

## business.services

| Lớp | Thuộc tính và phương thức |
|---|---|
| [AddressService](backend/app/business/services/address_service.py#L11) | list_addresses(), create_address(), update_address(), delete_address() |
| [AdminPortalService](backend/app/business/services/admin_portal_service.py#L20) | admin_list_shops(), admin_moderate_shop(), admin_list_products(), admin_moderate_product(), admin_list_orders(), admin_list_returns(), admin_list_refunds(), admin_list_settlements(), admin_list_tickets(), admin_audit_logs() |
| [AdminService](backend/app/business/services/admin_service.py#L27) | moderate_shop(), moderate_product(), simulate_shipment(), resolve_ticket(), get_reports() |
| [AuthService](backend/app/business/services/auth_service.py#L108) | can_access(), register(), login(), logout(), update_profile(), change_password(), get_me(), resolve_session() |
| [CartService](backend/app/business/services/cart_service.py#L21) | direct_items(), get_cart(), add_item(), update_item(), select_shop(), confirm_all_prices(), remove_item(), repurchase_preview() |
| [CatalogService](backend/app/business/services/catalog_service.py#L162) | list_categories(), list_public_shops(), get_public_shop(), list_public_shop_vouchers(), list_public_products(), get_public_product_detail(), get_seller_shop(), update_seller_shop(), list_seller_products(), create_seller_product(), update_seller_product(), resubmit_seller_product(), hide_seller_product(), mark_seller_product_primary_image(), reopen_seller_product(), add_seller_variant(), update_seller_variant(), adjust_seller_stock(), get_variant_history(), archive_or_deactivate_product(), list_seller_vouchers(), create_seller_voucher(), update_seller_voucher() |
| [CheckoutService](backend/app/business/services/checkout_service.py#L76) | quote(), checkout(), get_checkout_group(), retry_payment() |
| [InventoryService](backend/app/business/services/inventory_service.py#L14) | reserve_variant_atomically(), record_reservation_ledger(), reserve_order_items_for_retry(), consume_for_handover_once(), restock_good_items(), release_reserved_once(), release_voucher_once() |
| [OrderService](backend/app/business/services/order_service.py#L433) | list_customer_orders(), get_customer_order(), expire_single_order_in_tx(), expire_overdue_orders(), cancel_order(), reject_order(), list_seller_orders(), seller_advance_order(), seller_receive_failed_return() |
| [PaymentService](backend/app/business/services/payment_service.py#L39) | collect_cod(), reconcile_payment(), retry_refund() |
| [ReturnService](backend/app/business/services/return_service.py#L35) | create_return_request(), seller_respond_return(), progress_return(), resolve_return() |
| [ReviewService](backend/app/business/services/review_service.py#L15) | create_review(), update_review() |
| [SearchUpload](backend/app/business/services/search_service.py#L31) | file, filename, content_type() |
| [SearchService](backend/app/business/services/search_service.py#L39) | search_capabilities(), keyword_search(), transcribe_voice(), interpret_search(), execute_search() |
| [SellerPortalService](backend/app/business/services/seller_portal_service.py#L16) | seller_overview(), create_seller_product(), update_seller_product(), add_seller_variant(), adjust_seller_stock(), hide_seller_product(), reopen_seller_product(), resubmit_seller_product(), update_seller_variant(), archive_seller_product(), mark_seller_product_primary_image(), list_seller_returns() |
| [SettlementService](backend/app/business/services/settlement_service.py#L24) | summarize_financial_rows(), net_merchandise_amount(), eligibility(), create_payout(), seller_statement() |
| [EvidenceService](backend/app/business/services/support_service.py#L54) | view_evidence() |
| [SupportService](backend/app/business/services/support_service.py#L67) | list_my_tickets(), create_ticket(), add_message() |
| [SystemService](backend/app/business/services/system_service.py#L6) | validate_environment(), is_ready() |
| [ImageUpload](backend/app/business/services/upload_service.py#L17) | read() |
| [UploadService](backend/app/business/services/upload_service.py#L32) | save_validated_image() |

## data

| Lớp | Thuộc tính và phương thức |
|---|---|
| [Base](backend/app/data/database.py#L57) | — |

## data.entities

| Lớp | Thuộc tính và phương thức |
|---|---|
| [Category](backend/app/data/entities/catalog.py#L9) | id, parent_id, slug, name, description, icon_name, image_url, default_product_type, sort_order, is_active, parent, children, products |
| [Shop](backend/app/data/entities/catalog.py#L30) | id, owner_id, slug, name, description, logo_url, banner_url, city, status, rejection_reason, suspended_reason, approved_by, approved_at, created_at, updated_at, owner, products |
| [Product](backend/app/data/entities/catalog.py#L55) | id, shop_id, category_id, product_type, slug, name, brand, short_description, description, specs_json, status, rejection_reason, approved_at, is_featured, is_archived, created_at, updated_at, shop, category, images, variants |
| [ProductImage](backend/app/data/entities/catalog.py#L88) | id, product_id, url, alt_text, sort_order, is_primary, product |
| [ProductVariant](backend/app/data/entities/catalog.py#L101) | id, product_id, sku, name, attributes_json, price, original_price, stock_available, stock_reserved, is_active, is_default, created_at, updated_at, product |
| [InventoryAdjustment](backend/app/data/entities/catalog.py#L128) | id, variant_id, actor_id, delta_available, delta_reserved, reason, reference_type, reference_id, created_at |
| [VariantPriceHistory](backend/app/data/entities/catalog.py#L142) | id, variant_id, actor_id, old_price, new_price, old_original_price, new_original_price, created_at |
| [CartItem](backend/app/data/entities/commerce.py#L9) | id, user_id, variant_id, quantity, selected, added_price, created_at, updated_at, variant |
| [Voucher](backend/app/data/entities/commerce.py#L30) | id, shop_id, code, title, discount_type, discount_value, min_order_amount, max_discount_amount, usage_limit_total, used_count, usage_limit_per_user, starts_at, ends_at, is_active, created_at, updated_at, shop |
| [VoucherUsage](backend/app/data/entities/commerce.py#L61) | id, voucher_id, user_id, order_id, status, discount_amount, created_at, consumed_at, released_at |
| [CheckoutGroup](backend/app/data/entities/commerce.py#L76) | id, customer_id, customer_tier_snapshot, quote_hash, payment_method, total_subtotal, total_voucher_discount, total_shipping_fee, total_vip_shipping_discount, total_payable, is_legacy, created_at |
| [CheckoutIdempotency](backend/app/data/entities/commerce.py#L93) | id, user_id, idempotency_key, request_hash, checkout_group_id, order_ids_json, created_at |
| [Order](backend/app/data/entities/commerce.py#L106) | id, order_code, customer_id, shop_id, checkout_group_id, order_status, payment_method, payment_status, shipment_status, settlement_status, subtotal, voucher_id, voucher_code_snapshot, voucher_discount, base_shipping_fee, vip_shipping_discount, shipping_fee, platform_fee, total_amount, seller_payout_amount, customer_tier_snapshot, source_type, shipping_address_snapshot_json, note, payment_expires_at, inventory_consumed_at, inventory_released_at, cod_collected_at, delivered_at, cancelled_at, cancel_reason, cancelled_by, is_legacy, created_at, updated_at, customer, shop, items, payment_record, shipment_record, payment_events, shipment_events, return_requests, refunds, settlement, voucher_usage, return_request() |
| [OrderItem](backend/app/data/entities/commerce.py#L183) | id, order_id, product_id, variant_id, product_name_snapshot, variant_name_snapshot, sku_snapshot, image_url_snapshot, unit_price_snapshot, quantity, line_total, allocated_voucher_discount, net_line_total, order, review, return_items |
| [PaymentRecord](backend/app/data/entities/commerce.py#L206) | id, order_id, method, status, amount, paid_at, cod_collected_at, is_legacy, created_at, updated_at, order, attempts |
| [PaymentAttemptRecord](backend/app/data/entities/commerce.py#L228) | id, payment_id, order_id, attempt_number, outcome, amount, actor_id, note, is_legacy, created_at, payment |
| [Refund](backend/app/data/entities/commerce.py#L246) | id, order_id, payment_id, return_request_id, amount, merchandise_amount, shipping_amount, reason, trigger_type, status, attempt_count, last_error, processed_by, processed_at, is_legacy, created_at, updated_at, order |
| [ShipmentRecord](backend/app/data/entities/commerce.py#L272) | id, order_id, tracking_code, carrier, status, delivery_attempts, handover_at, delivered_at, return_received_at, return_inspected_good_qty, return_inspection_note, is_legacy, created_at, updated_at, order |
| [PaymentEvent](backend/app/data/entities/commerce.py#L295) | id, order_id, method, event_type, amount, status, note, actor_id, created_at, order |
| [ShipmentEvent](backend/app/data/entities/commerce.py#L311) | id, order_id, shipment_id, status, description, tracking_code, actor_id, created_at, order |
| [ReturnRequest](backend/app/data/entities/commerce.py#L326) | id, order_id, customer_id, reason, evidence_images_json, status, instructions, tracking, received_at, seller_response, seller_responded_at, admin_inspection_note, item_condition, restock_done_at, refund_amount, refunded_at, resolved_by, is_legacy, created_at, updated_at, order, items |
| [ReturnItem](backend/app/data/entities/commerce.py#L366) | id, return_request_id, order_item_id, quantity, good_quantity, damaged_quantity, item_condition, inspection_note, refund_amount, is_legacy, return_request, order_item |
| [Settlement](backend/app/data/entities/commerce.py#L389) | id, order_id, shop_id, gross_amount, platform_fee, net_payout_amount, status, settled_by, note, settled_at, order, shop |
| [Review](backend/app/data/entities/commerce.py#L407) | id, order_item_id, order_id, product_id, customer_id, rating, comment, created_at, updated_at, order_item, customer |
| [SupportTicket](backend/app/data/entities/commerce.py#L425) | id, user_id, order_id, subject, category, message, status, admin_reply, resolved_by, created_at, updated_at, user, order, messages |
| [SupportMessage](backend/app/data/entities/commerce.py#L449) | id, ticket_id, sender_id, sender_role, body, created_at, ticket, sender |
| [AuditLog](backend/app/data/entities/commerce.py#L463) | id, actor_id, actor_role, action, entity_type, entity_id, detail_json, created_at |
| [User](backend/app/data/entities/user.py#L9) | id, email, password_hash, full_name, phone, avatar_url, role, is_active, created_at, updated_at, addresses, shop |
| [SessionRecord](backend/app/data/entities/user.py#L29) | id, token_hash, user_id, csrf_token, expires_at, revoked_at, created_at, user |
| [Address](backend/app/data/entities/user.py#L43) | id, user_id, recipient_name, phone, province, district, ward, street_address, is_default, created_at, updated_at, user |

## data.repositories

| Lớp | Thuộc tính và phương thức |
|---|---|
| [Repository](backend/app/data/repositories/base.py#L11) | add(), refresh() |
| [CatalogRepository](backend/app/data/repositories/catalog_repo.py#L18) | list_categories(), get_category_by_slug(), get_category_by_id(), category_tree_ids(), list_shops(), get_shop_by_slug(), get_shop_by_id(), get_shop_by_owner(), get_product_by_id(), get_product_by_slug(), get_variant_by_id(), get_variant_by_sku(), get_fresh_variant(), matching_public_product_ids(), list_public_products(), get_rating_stats_map(), list_shop_products(), list_all_products_admin(), add_inventory_adjustment(), add_price_history(), list_variant_price_history(), list_variant_inventory_history(), list_index_products(), consume_reserved(), reserve(), release_reserved(), restock(), adjust_stock(), count_products(), count_active_products(), active_counts_by_shop() |
| [CommerceRepository](backend/app/data/repositories/commerce_repo.py#L32) | list_cart_items(), get_cart_item(), get_cart_item_by_id(), select_shop_cart_items(), delete_cart_item(), list_shop_vouchers(), get_voucher_by_id(), get_shop_voucher_by_code(), count_user_voucher_usage(), reserve_voucher_slot(), release_voucher_slot(), get_voucher_usage_for_order(), get_idempotency(), get_checkout_group(), get_order_by_id(), get_orders_by_ids(), get_orders_by_group(), list_overdue_failed_orders(), list_customer_orders(), list_shop_orders(), list_all_orders_admin(), get_review_by_id(), list_product_reviews(), get_return(), returned_quantities_by_item(), refunded_quantities_by_item(), succeeded_merchandise_refunds(), list_returns_admin(), list_returns_shop(), get_refund(), list_refunds(), get_ticket(), list_user_tickets(), list_all_tickets(), list_settlements(), list_audit_logs(), add_audit(), get_order_item(), count_order_items(), seller_has_evidence() |
| [ReportRepository](backend/app/data/repositories/report_repo.py#L11) | seller_activity_stats(), admin_activity_stats(), seller_raw_financials(), seller_totals(), get_reports() |
| [SystemRepository](backend/app/data/repositories/system_repo.py#L9) | has_event(), has_admin(), can_read_users() |
| [UploadRepository](backend/app/data/repositories/upload_repo.py#L7) | save(), evidence() |
| [UserRepository](backend/app/data/repositories/user_repo.py#L10) | get_by_id(), get_by_email(), create(), create_session(), get_session_by_token_hash(), revoke_session(), revoke_other_sessions(), list_addresses(), get_address(), clear_default_addresses(), add_address(), delete_address(), customer_spend_stats_365d() |
