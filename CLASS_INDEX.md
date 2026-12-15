# Danh mục lớp Băng Market

Tạo lại bằng lệnh python -m scripts.design_index trong thư mục backend.
Tên lớp dẫn tới khai báo trong mã nguồn. Bảng liệt kê phương thức công khai và trường có chú thích kiểu được khai báo trực tiếp.

## presentation.views

| Lớp | Thuộc tính và phương thức |
|---|---|
| [ProfilePage](frontend/src/pages/AccountPages.tsx#L42) | render() |
| [AddressEditor](frontend/src/pages/AccountPages.tsx#L146) | render() |
| [AddressesPage](frontend/src/pages/AccountPages.tsx#L203) | render() |
| [AdminPortalPage](frontend/src/pages/AdminPortalPage.tsx#L111) | render() |
| [LoginPage](frontend/src/pages/AuthPages.tsx#L64) | render() |
| [RegisterPage](frontend/src/pages/AuthPages.tsx#L221) | render() |
| [CartPage](frontend/src/pages/CartCheckoutPages.tsx#L74) | render() |
| [CheckoutPage](frontend/src/pages/CartCheckoutPages.tsx#L320) | render() |
| [OrderConfirmationPage](frontend/src/pages/CartCheckoutPages.tsx#L524) | render() |
| [Pagination](frontend/src/pages/CategoryShopPages.tsx#L11) | — |
| [CategoryPage](frontend/src/pages/CategoryShopPages.tsx#L65) | render() |
| [ShopPage](frontend/src/pages/CategoryShopPages.tsx#L148) | render() |
| [HomePage](frontend/src/pages/HomePage.tsx#L86) | render() |
| [OrdersListPage](frontend/src/pages/OrdersPages.tsx#L38) | render() |
| [OrderDetailPage](frontend/src/pages/OrdersPages.tsx#L266) | render() |
| [ProductDetailPage](frontend/src/pages/ProductDetailPage.tsx#L102) | render() |
| [SearchPage](frontend/src/pages/SearchPage.tsx#L139) | render() |
| [ShopProfile](frontend/src/pages/SellerCatalog.tsx#L14) | render() |
| [VariantFields](frontend/src/pages/SellerCatalog.tsx#L39) | render() |
| [ProductEditor](frontend/src/pages/SellerCatalog.tsx#L60) | upload(), save(), render() |
| [ProductRow](frontend/src/pages/SellerCatalog.tsx#L156) | saveVariant(), render() |
| [SellerCatalog](frontend/src/pages/SellerCatalog.tsx#L236) | render() |
| [OrderDetail](frontend/src/pages/SellerOrders.tsx#L21) | render() |
| [SellerOrders](frontend/src/pages/SellerOrders.tsx#L73) | render() |
| [SellerReturns](frontend/src/pages/SellerOrders.tsx#L130) | render() |
| [SellerPortalPage](frontend/src/pages/SellerPortalPage.tsx#L80) | render() |
| [PolicyPage](frontend/src/pages/SupportPolicyPages.tsx#L12) | render() |
| [SupportPage](frontend/src/pages/SupportPolicyPages.tsx#L118) | render() |

## presentation.controllers

| Lớp | Thuộc tính và phương thức |
|---|---|
| [AdminController](backend/app/presentation/controllers/admin.py#L26) | admin_reports(), admin_list_shops(), admin_moderate_shop(), admin_list_products(), admin_moderate_product(), admin_list_orders(), admin_simulate_shipment(), admin_list_returns(), admin_resolve_return(), admin_list_settlements(), admin_list_tickets(), admin_resolve_ticket(), admin_audit_logs() |
| [PaymentController](backend/app/presentation/controllers/admin.py#L161) | admin_reconcile_payment(), admin_collect_cod(), admin_payout() |
| [AuthController](backend/app/presentation/controllers/auth.py#L49) | register(), login(), logout(), get_session_state(), me(), update_profile(), list_addresses(), create_address(), update_address(), delete_address() |
| [CartController](backend/app/presentation/controllers/cart_orders.py#L31) | get_cart(), add_cart_item(), update_cart_item(), confirm_cart_prices(), remove_cart_item() |
| [OrderController](backend/app/presentation/controllers/cart_orders.py#L71) | preview_checkout(), checkout(), list_orders(), get_order(), cancel_order() |
| [ReturnController](backend/app/presentation/controllers/cart_orders.py#L119) | progress_return(), request_return() |
| [ReviewController](backend/app/presentation/controllers/cart_orders.py#L141) | create_review() |
| [UploadController](backend/app/presentation/controllers/cart_orders.py#L153) | upload_image(), view_evidence() |
| [SupportController](backend/app/presentation/controllers/cart_orders.py#L172) | list_my_tickets(), create_ticket() |
| [CatalogController](backend/app/presentation/controllers/catalog.py#L11) | list_categories() |
| [ShopController](backend/app/presentation/controllers/catalog.py#L18) | list_shops(), get_shop() |
| [ProductController](backend/app/presentation/controllers/catalog.py#L30) | list_products(), get_product() |
| [SearchController](backend/app/presentation/controllers/search.py#L17) | search_capabilities(), keyword_search(), transcribe_voice(), interpret_search(), execute_search() |
| [SellerController](backend/app/presentation/controllers/seller.py#L25) | reject_order(), seller_overview(), list_seller_orders(), advance_seller_order(), list_seller_returns(), respond_seller_return() |
| [SellerShopController](backend/app/presentation/controllers/seller.py#L79) | get_seller_shop(), update_seller_shop() |
| [SellerProductController](backend/app/presentation/controllers/seller.py#L95) | list_seller_products(), create_seller_product(), update_seller_product(), archive_seller_product(), add_variant(), update_variant(), adjust_stock() |
| [SystemController](backend/app/presentation/controllers/system.py#L11) | health(), ready() |

## business.ai

| Lớp | Thuộc tính và phương thức |
|---|---|
| [HybridSearchIndex](backend/app/business/ai/index_manager.py#L118) | load_from_disk(), rebuild(), ensure_loaded(), warmup(), start_background_warmup(), search_rrf() |
| [LlamaVLClient](backend/app/business/ai/llama_client.py#L193) | is_healthy(), interpret() |

## business.dto

| Lớp | Thuộc tính và phương thức |
|---|---|
| [SearchIntent](backend/app/business/dto/ai_search.py#L7) | normalized_query, category_slug, attributes, min_price, max_price, exclude_terms, clarification_needed, image_description, source, fallback_notice |
| [SearchInterpretResponse](backend/app/business/dto/ai_search.py#L20) | intent, chips, latency_ms |
| [SearchExecuteRequest](backend/app/business/dto/ai_search.py#L26) | intent, category_slug, shop_slug, min_price, max_price, in_stock_only, sort, page, page_size |
| [SearchExecuteResponse](backend/app/business/dto/ai_search.py#L38) | items, total, page, page_size, total_pages, applied_intent, chips, retrieval_mode |
| [TranscribeResponse](backend/app/business/dto/ai_search.py#L49) | transcript, language, duration_seconds, latency_ms, provider, fallback_notice |
| [AICapabilitiesResponse](backend/app/business/dto/ai_search.py#L58) | text_ai_ready, vision_ai_ready, voice_stt_ready, gemini_stt_ready, stt_provider, embedding_ready, index_document_count, llama_model, whisper_model, embedding_model, message |
| [RegisterRequest](backend/app/business/dto/auth.py#L6) | email, password, full_name, phone, role, shop_name, shop_city, validate_email() |
| [LoginRequest](backend/app/business/dto/auth.py#L24) | email, password |
| [ProfileUpdateRequest](backend/app/business/dto/auth.py#L29) | full_name, phone |
| [UserOut](backend/app/business/dto/auth.py#L34) | id, email, full_name, phone, avatar_url, role, is_active, created_at, shop_id, shop_status, shop_name |
| [AuthResponse](backend/app/business/dto/auth.py#L48) | user, csrf_token |
| [AddressCreateRequest](backend/app/business/dto/auth.py#L53) | recipient_name, phone, province, district, ward, street_address, is_default |
| [AddressUpdateRequest](backend/app/business/dto/auth.py#L63) | — |
| [AddressOut](backend/app/business/dto/auth.py#L67) | id, recipient_name, phone, province, district, ward, street_address, is_default, created_at |
| [CategoryOut](backend/app/business/dto/catalog.py#L7) | id, slug, name, description, icon_name, image_url, sort_order |
| [ShopOut](backend/app/business/dto/catalog.py#L17) | id, owner_id, slug, name, description, logo_url, banner_url, city, status, rejection_reason, created_at, product_count |
| [ProductImageOut](backend/app/business/dto/catalog.py#L32) | id, url, alt_text, sort_order, is_primary |
| [ProductVariantOut](backend/app/business/dto/catalog.py#L40) | id, sku, name, attributes, price, original_price, stock_available, stock_reserved, is_active, is_default |
| [ProductCardOut](backend/app/business/dto/catalog.py#L53) | id, slug, name, brand, short_description, status, is_featured, thumbnail_url, min_price, max_price, original_price, total_stock, rating_avg, review_count, category_id, category_slug, category_name, shop_id, shop_slug, shop_name, shop_city |
| [ReviewOut](backend/app/business/dto/catalog.py#L77) | id, order_item_id, product_id, customer_name, variant_name, rating, comment, created_at |
| [ProductDetailOut](backend/app/business/dto/catalog.py#L88) | description, specs, rejection_reason, images, variants, reviews |
| [PaginatedProductsOut](backend/app/business/dto/catalog.py#L97) | items, total, page, page_size, total_pages |
| [SellerInput](backend/app/business/dto/catalog.py#L106) | — |
| [VariantInput](backend/app/business/dto/catalog.py#L113) | sku, name, attributes, price, original_price, stock_available, is_active, is_default |
| [ProductCreateRequest](backend/app/business/dto/catalog.py#L124) | category_id, name, brand, short_description, description, specs, image_urls, variants |
| [ProductUpdateRequest](backend/app/business/dto/catalog.py#L135) | category_id, name, brand, short_description, description, specs, image_urls |
| [VariantUpdateRequest](backend/app/business/dto/catalog.py#L145) | name, attributes, price, original_price, is_active |
| [StockAdjustRequest](backend/app/business/dto/catalog.py#L153) | delta, reason |
| [ShopUpdateRequest](backend/app/business/dto/catalog.py#L158) | name, description, city |
| [CartAddRequest](backend/app/business/dto/commerce.py#L6) | variant_id, quantity |
| [CartUpdateRequest](backend/app/business/dto/commerce.py#L11) | quantity, selected, confirm_price |
| [CartItemOut](backend/app/business/dto/commerce.py#L17) | id, variant_id, product_id, product_slug, product_name, variant_name, sku, image_url, current_price, added_price, price_changed, quantity, selected, stock_available, is_available, unavailable_reason, line_total |
| [CartShopGroupOut](backend/app/business/dto/commerce.py#L37) | shop_id, shop_slug, shop_name, shop_city, items, selected_subtotal |
| [CartOut](backend/app/business/dto/commerce.py#L46) | groups, total_items, selected_count, selected_subtotal, has_price_changes, has_unavailable_selected |
| [CheckoutLine](backend/app/business/dto/commerce.py#L55) | id, variant_id, quantity, current_price |
| [CheckoutRequest](backend/app/business/dto/commerce.py#L62) | buy, expected_items, address_id, payment_method, online_outcome, idempotency_key, note, confirm_current_prices |
| [OrderItemOut](backend/app/business/dto/commerce.py#L73) | id, product_id, variant_id, product_name_snapshot, variant_name_snapshot, sku_snapshot, image_url_snapshot, unit_price_snapshot, quantity, line_total, has_review |
| [PaymentEventOut](backend/app/business/dto/commerce.py#L87) | id, method, event_type, amount, status, note, created_at |
| [ShipmentEventOut](backend/app/business/dto/commerce.py#L97) | id, status, description, created_at |
| [ReturnProgressRequest](backend/app/business/dto/commerce.py#L104) | action, note |
| [ReturnRequestOut](backend/app/business/dto/commerce.py#L109) | instructions, tracking, id, order_id, order_code, shop_name, customer_id, reason, evidence_images, status, seller_response, seller_responded_at, admin_inspection_note, item_condition, restock_done_at, refund_amount, refunded_at, created_at |
| [OrderOut](backend/app/business/dto/commerce.py#L130) | payout_eligible, payout_available_at, payout_block_reason, id, order_code, checkout_group_id, customer_id, customer_name, shop_id, shop_slug, shop_name, order_status, payment_method, payment_status, shipment_status, settlement_status, subtotal, shipping_fee, platform_fee, total_amount, seller_payout_amount, shipping_address, note, cod_collected_at, delivered_at, cancelled_at, cancel_reason, created_at, updated_at, items, payment_events, shipment_events, return_request, can_cancel, can_return, can_review |
| [CancelOrderRequest](backend/app/business/dto/commerce.py#L169) | reason |
| [CreateReturnRequest](backend/app/business/dto/commerce.py#L173) | reason, evidence_images |
| [SellerReturnResponseRequest](backend/app/business/dto/commerce.py#L178) | response |
| [AdminReturnResolveRequest](backend/app/business/dto/commerce.py#L182) | action, item_condition, inspection_note |
| [CreateReviewRequest](backend/app/business/dto/commerce.py#L188) | order_item_id, rating, comment |
| [SupportTicketCreateRequest](backend/app/business/dto/commerce.py#L194) | order_id, subject, category, message |
| [SupportTicketResolveRequest](backend/app/business/dto/commerce.py#L201) | status, admin_reply |
| [SupportTicketOut](backend/app/business/dto/commerce.py#L206) | id, user_id, user_name, order_id, subject, category, message, status, admin_reply, created_at, updated_at |
| [AdminModerationRequest](backend/app/business/dto/commerce.py#L220) | action, reason |
| [AdminReconcilePaymentRequest](backend/app/business/dto/commerce.py#L225) | outcome, note |
| [AdminShipmentSimulateRequest](backend/app/business/dto/commerce.py#L230) | outcome, note |
| [AdminPayoutRequest](backend/app/business/dto/commerce.py#L235) | note |

## business.services

| Lớp | Thuộc tính và phương thức |
|---|---|
| [AddressService](backend/app/business/services/address_service.py#L9) | list_addresses(), create_address(), update_address(), delete_address() |
| [AdminPortalService](backend/app/business/services/admin_portal_service.py#L16) | admin_list_shops(), admin_moderate_shop(), admin_list_products(), admin_moderate_product(), admin_list_orders(), admin_list_returns(), admin_list_settlements(), admin_list_tickets(), admin_audit_logs() |
| [AdminService](backend/app/business/services/admin_service.py#L21) | moderate_shop(), moderate_product(), simulate_shipment(), resolve_ticket(), get_reports() |
| [AuthService](backend/app/business/services/auth_service.py#L44) | register(), login(), logout(), update_profile(), resolve_session() |
| [CartService](backend/app/business/services/cart_service.py#L19) | direct_items(), get_cart(), add_item(), update_item(), confirm_all_prices(), remove_item() |
| [CatalogService](backend/app/business/services/catalog_service.py#L123) | list_categories(), list_public_shops(), get_public_shop(), list_public_products(), get_public_product_detail(), get_seller_shop(), update_seller_shop(), list_seller_products(), create_seller_product(), update_seller_product(), add_seller_variant(), update_seller_variant(), adjust_seller_stock(), archive_or_deactivate_product() |
| [CheckoutService](backend/app/business/services/checkout_service.py#L32) | checkout() |
| [InventoryService](backend/app/business/services/inventory_service.py#L9) | release_reserved_once() |
| [OrderService](backend/app/business/services/order_service.py#L144) | list_customer_orders(), get_customer_order(), cancel_order(), reject_order(), list_seller_orders(), seller_advance_order() |
| [PaymentService](backend/app/business/services/payment_service.py#L15) | collect_cod(), reconcile_payment() |
| [ReturnService](backend/app/business/services/return_service.py#L24) | create_return_request(), seller_respond_return(), progress_return(), resolve_return() |
| [ReviewService](backend/app/business/services/review_service.py#L10) | create_review() |
| [SearchService](backend/app/business/services/search_service.py#L23) | search_capabilities(), keyword_search(), transcribe_voice(), interpret_search(), execute_search() |
| [SellerPortalService](backend/app/business/services/seller_portal_service.py#L13) | seller_overview(), update_seller_product(), archive_seller_product(), list_seller_returns() |
| [SettlementService](backend/app/business/services/settlement_service.py#L18) | eligibility(), create_payout() |
| [EvidenceService](backend/app/business/services/support_service.py#L12) | view_evidence() |
| [SupportService](backend/app/business/services/support_service.py#L25) | list_my_tickets(), create_ticket() |
| [SystemService](backend/app/business/services/system_service.py#L6) | validate_environment(), is_ready() |
| [UploadService](backend/app/business/services/upload_service.py#L26) | save_validated_image() |

## data

| Lớp | Thuộc tính và phương thức |
|---|---|
| [Base](backend/app/data/database.py#L49) | — |

## data.entities

| Lớp | Thuộc tính và phương thức |
|---|---|
| [Category](backend/app/data/entities/catalog.py#L9) | id, slug, name, description, icon_name, image_url, sort_order, is_active, products |
| [Shop](backend/app/data/entities/catalog.py#L24) | id, owner_id, slug, name, description, logo_url, banner_url, city, status, rejection_reason, approved_by, approved_at, created_at, updated_at, owner, products |
| [Product](backend/app/data/entities/catalog.py#L48) | id, shop_id, category_id, slug, name, brand, short_description, description, specs_json, status, rejection_reason, is_featured, is_archived, created_at, updated_at, shop, category, images, variants |
| [ProductImage](backend/app/data/entities/catalog.py#L79) | id, product_id, url, alt_text, sort_order, is_primary, product |
| [ProductVariant](backend/app/data/entities/catalog.py#L92) | id, product_id, sku, name, attributes_json, price, original_price, stock_available, stock_reserved, is_active, is_default, created_at, updated_at, product |
| [InventoryAdjustment](backend/app/data/entities/catalog.py#L119) | id, variant_id, actor_id, delta_available, delta_reserved, reason, reference_type, reference_id, created_at |
| [CartItem](backend/app/data/entities/commerce.py#L9) | id, user_id, variant_id, quantity, selected, added_price, created_at, updated_at, variant |
| [CheckoutIdempotency](backend/app/data/entities/commerce.py#L30) | id, user_id, idempotency_key, order_ids_json, created_at |
| [Order](backend/app/data/entities/commerce.py#L41) | id, order_code, customer_id, shop_id, checkout_group_id, order_status, payment_method, payment_status, shipment_status, settlement_status, subtotal, shipping_fee, platform_fee, total_amount, seller_payout_amount, shipping_address_snapshot_json, note, inventory_consumed_at, inventory_released_at, cod_collected_at, delivered_at, cancelled_at, cancel_reason, cancelled_by, created_at, updated_at, customer, shop, items, payment_events, shipment_events, return_request, settlement |
| [OrderItem](backend/app/data/entities/commerce.py#L94) | id, order_id, product_id, variant_id, product_name_snapshot, variant_name_snapshot, sku_snapshot, image_url_snapshot, unit_price_snapshot, quantity, line_total, order, review |
| [PaymentEvent](backend/app/data/entities/commerce.py#L114) | id, order_id, method, event_type, amount, status, note, actor_id, created_at, order |
| [ShipmentEvent](backend/app/data/entities/commerce.py#L130) | id, order_id, status, description, actor_id, created_at, order |
| [ReturnRequest](backend/app/data/entities/commerce.py#L143) | id, order_id, customer_id, reason, evidence_images_json, status, instructions, tracking, seller_response, seller_responded_at, admin_inspection_note, item_condition, restock_done_at, refund_amount, refunded_at, resolved_by, created_at, updated_at, order |
| [Settlement](backend/app/data/entities/commerce.py#L170) | id, order_id, shop_id, gross_amount, platform_fee, net_payout_amount, status, settled_by, note, settled_at, order, shop |
| [Review](backend/app/data/entities/commerce.py#L188) | id, order_item_id, order_id, product_id, customer_id, rating, comment, created_at, order_item, customer |
| [SupportTicket](backend/app/data/entities/commerce.py#L205) | id, user_id, order_id, subject, category, message, status, admin_reply, resolved_by, created_at, updated_at, user |
| [AuditLog](backend/app/data/entities/commerce.py#L225) | id, actor_id, actor_role, action, entity_type, entity_id, detail_json, created_at |
| [User](backend/app/data/entities/user.py#L9) | id, email, password_hash, full_name, phone, avatar_url, role, is_active, created_at, updated_at, addresses, shop |
| [SessionRecord](backend/app/data/entities/user.py#L29) | id, token_hash, user_id, csrf_token, expires_at, revoked_at, created_at, user |
| [Address](backend/app/data/entities/user.py#L43) | id, user_id, recipient_name, phone, province, district, ward, street_address, is_default, created_at, updated_at, user |

## data.repositories

| Lớp | Thuộc tính và phương thức |
|---|---|
| [Repository](backend/app/data/repositories/base.py#L11) | add(), refresh() |
| [CatalogRepository](backend/app/data/repositories/catalog_repo.py#L16) | list_categories(), get_category_by_slug(), get_category_by_id(), list_shops(), get_shop_by_slug(), get_shop_by_id(), get_shop_by_owner(), get_product_by_id(), get_product_by_slug(), get_variant_by_id(), get_variant_by_sku(), list_public_products(), get_rating_stats_map(), list_shop_products(), list_all_products_admin(), add_inventory_adjustment(), list_index_products(), consume_reserved(), reserve(), release_reserved(), restock(), adjust_stock(), count_products(), count_active_products(), active_counts_by_shop() |
| [CommerceRepository](backend/app/data/repositories/commerce_repo.py#L21) | list_cart_items(), get_cart_item(), get_cart_item_by_id(), get_idempotency(), get_order_by_id(), get_orders_by_ids(), list_customer_orders(), list_shop_orders(), list_all_orders_admin(), list_product_reviews(), list_returns_admin(), list_returns_shop(), list_user_tickets(), list_all_tickets(), list_settlements(), list_audit_logs(), add_audit(), get_return(), get_ticket(), get_order_item(), count_order_items(), seller_has_evidence(), delete_cart_item() |
| [ReportRepository](backend/app/data/repositories/report_repo.py#L8) | seller_totals(), get_reports() |
| [SystemRepository](backend/app/data/repositories/system_repo.py#L9) | has_event(), has_admin(), can_read_users() |
| [UserRepository](backend/app/data/repositories/user_repo.py#L8) | get_by_id(), get_by_email(), create(), create_session(), get_session_by_token_hash(), revoke_session(), list_addresses(), get_address(), clear_default_addresses(), add_address(), delete_address() |
