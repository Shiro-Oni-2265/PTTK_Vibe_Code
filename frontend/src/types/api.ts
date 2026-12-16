export interface ApiErrorPayload {
  code: string;
  message: string;
  field_errors?: Record<string, string>;
  extra?: Record<string, unknown>;
}

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone: string | null;
  avatar_url: string | null;
  role: 'customer' | 'seller' | 'admin';
  is_active: boolean;
  created_at: string;
  shop_id?: number | null;
  shop_status?: string | null;
  shop_name?: string | null;
  active_listing_count?: number | null;
  pending_order_count?: number | null;
  approved_shop_count?: number | null;
  approved_product_count?: number | null;
  resolved_ticket_count?: number | null;
  processed_refund_count?: number | null;
  settlement_count?: number | null;
  customer_tier?: 'new' | 'regular' | 'vip' | string;
  customer_tier_label?: string;
  net_valid_spend_365d?: number;
  vip_threshold?: number;
}

export interface AuthResponse {
  user: User;
  csrf_token: string;
}

export interface Address {
  id: number;
  recipient_name: string;
  phone: string;
  province: string;
  district: string;
  ward: string;
  street_address: string;
  is_default: boolean;
  created_at: string;
}

export interface Category {
  id: number;
  parent_id?: number | null;
  slug: string;
  name: string;
  description: string | null;
  icon_name: string;
  image_url: string | null;
  default_product_type?: string;
  sort_order: number;
}

export interface ProductTypeFieldSchema {
  key: string;
  label: string;
  required: boolean;
  placeholder: string;
  aliases: string[];
}

export interface ProductTypeSchema {
  label: string;
  fields: ProductTypeFieldSchema[];
}

export interface Shop {
  id: number;
  owner_id: number;
  slug: string;
  name: string;
  description: string | null;
  logo_url: string | null;
  banner_url: string | null;
  city: string;
  status: string;
  rejection_reason?: string | null;
  suspended_reason?: string | null;
  created_at: string;
  product_count: number;
}

export interface Voucher {
  id: number;
  shop_id: number;
  code: string;
  title: string;
  discount_type: 'percent' | 'fixed' | string;
  discount_value: number;
  min_order_amount: number;
  max_discount_amount: number | null;
  usage_limit_total: number;
  used_count: number;
  usage_limit_per_user: number;
  starts_at: string;
  ends_at: string;
  is_active: boolean;
  created_at: string;
}

export interface ProductImage {
  id: number;
  url: string;
  alt_text: string;
  sort_order: number;
  is_primary: boolean;
}

export interface ProductVariant {
  id: number;
  sku: string;
  name: string;
  attributes: Record<string, string>;
  price: number;
  original_price: number | null;
  stock_available: number;
  stock_reserved: number;
  is_active: boolean;
  is_default: boolean;
}

export interface VariantHistory {
  variant: ProductVariant;
  price_history: Array<{
    id: number;
    old_price: number;
    new_price: number;
    price_change?: number;
    old_original_price: number | null;
    new_original_price: number | null;
    actor_id: number | null;
    created_at: string;
  }>;
  inventory_history: Array<{
    id: number;
    delta_available: number;
    delta_reserved: number;
    reason: string;
    reference_type: string;
    reference_id: number | null;
    actor_id: number | null;
    created_at: string;
  }>;
}

export interface ProductCard {
  id: number;
  slug: string;
  name: string;
  brand: string;
  product_type?: string;
  short_description: string;
  status: string;
  is_featured: boolean;
  thumbnail_url: string | null;
  min_price: number;
  max_price: number;
  original_price: number | null;
  total_stock: number;
  rating_avg: number;
  review_count: number;
  category_id: number;
  category_slug: string;
  category_name: string;
  shop_id: number;
  shop_slug: string;
  shop_name: string;
  shop_city: string;
  approved_at?: string | null;
}

export interface ReviewItem {
  id: number;
  order_item_id: number;
  product_id: number;
  customer_id?: number;
  customer_name: string;
  variant_name: string;
  rating: number;
  comment: string;
  created_at: string;
  updated_at?: string | null;
}

export interface ProductDetail extends ProductCard {
  description: string;
  specs: Record<string, string>;
  rejection_reason?: string | null;
  images: ProductImage[];
  variants: ProductVariant[];
  reviews: ReviewItem[];
}

export interface PaginatedProducts {
  items: ProductCard[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface CartItem {
  id: number;
  variant_id: number;
  product_id: number;
  product_slug: string;
  product_name: string;
  variant_name: string;
  sku: string;
  image_url: string | null;
  current_price: number;
  added_price: number;
  price_changed: boolean;
  quantity: number;
  selected: boolean;
  stock_available: number;
  is_available: boolean;
  unavailable_reason: string | null;
  line_total: number;
}

export interface CartShopGroup {
  shop_id: number;
  shop_slug: string;
  shop_name: string;
  shop_city: string;
  items: CartItem[];
  selected_subtotal: number;
}

export interface Cart {
  groups: CartShopGroup[];
  total_items: number;
  selected_count: number;
  selected_subtotal: number;
  has_price_changes: boolean;
  has_unavailable_selected: boolean;
}

export interface QuoteLine {
  id: number;
  variant_id: number;
  product_id: number;
  product_name: string;
  variant_name: string;
  sku: string;
  image_url: string | null;
  unit_price: number;
  added_price: number;
  quantity: number;
  line_total: number;
  price_changed: boolean;
  is_available: boolean;
  unavailable_reason: string | null;
}

export interface QuoteShop {
  shop_id: number;
  shop_slug: string;
  shop_name: string;
  shop_city: string;
  shipping_zone_label: string;
  items: QuoteLine[];
  subtotal: number;
  voucher_code: string | null;
  voucher_id: number | null;
  voucher_discount: number;
  voucher_error: string | null;
  base_shipping_fee: number;
  vip_shipping_discount: number;
  shipping_fee: number;
  platform_fee_estimate: number;
  total_amount: number;
}

export interface CheckoutQuote {
  quote_hash: string;
  source_type: string;
  customer_tier: string;
  customer_tier_label: string;
  net_valid_spend_365d: number;
  address: Address | null;
  address_deleted: boolean;
  total_subtotal: number;
  total_voucher_discount: number;
  total_shipping_fee: number;
  total_vip_shipping_discount: number;
  total_payable: number;
  has_unavailable_items: boolean;
  has_price_changes: boolean;
  shops: QuoteShop[];
}

export interface OrderItem {
  id: number;
  product_id: number;
  variant_id: number;
  product_name_snapshot: string;
  variant_name_snapshot: string;
  sku_snapshot: string;
  image_url_snapshot: string | null;
  unit_price_snapshot: number;
  quantity: number;
  line_total: number;
  allocated_voucher_discount?: number;
  net_line_total?: number;
  returning_qty?: number;
  approved_return_qty?: number;
  returned_qty?: number;
  refunded_qty?: number;
  returnable_qty?: number;
  has_review: boolean;
  review_id?: number | null;
  review_rating?: number | null;
  review_comment?: string | null;
  review_updated_at?: string | null;
  can_edit_review?: boolean;
}

export interface PaymentEvent {
  id: number;
  method: string;
  event_type: string;
  amount: number;
  status: string;
  is_successful?: boolean;
  note: string | null;
  created_at: string;
}

export interface PaymentAttempt {
  id: number;
  attempt_number: number;
  outcome: string;
  is_successful?: boolean;
  amount: number;
  note: string | null;
  created_at: string;
}

export interface ShipmentSummary {
  id: number;
  tracking_code: string | null;
  carrier: string;
  status: string;
  delivery_attempts: number;
  failed_delivery_count?: number;
  was_redelivered?: boolean;
  handover_at: string | null;
  delivered_at: string | null;
  return_received_at: string | null;
  return_inspected_good_qty: number | null;
  return_inspection_note: string | null;
}

export interface ShipmentEvent {
  id: number;
  status: string;
  description: string;
  tracking_code?: string | null;
  created_at: string;
}

export interface RefundRecord {
  id: number;
  order_id: number;
  order_code?: string | null;
  return_request_id: number | null;
  amount: number;
  merchandise_amount: number;
  shipping_amount: number;
  reason: string;
  trigger_type: string;
  status: string;
  last_outcome?: string;
  attempt_count: number;
  last_error: string | null;
  can_retry?: boolean;
  processed_at: string | null;
  created_at: string;
}

export interface ReturnItem {
  id: number;
  order_item_id: number;
  product_name_snapshot: string;
  variant_name_snapshot: string;
  sku_snapshot: string;
  quantity: number;
  good_quantity: number;
  damaged_quantity: number;
  remaining_quantity?: number;
  item_condition: string | null;
  inspection_note: string | null;
  refund_amount: number;
}

export interface ReturnRequest {
  instructions: string | null;
  tracking: string | null;
  received_at?: string | null;
  id: number;
  order_id: number;
  order_code?: string | null;
  shop_name?: string | null;
  customer_id: number;
  reason: string;
  evidence_images: string[];
  status: string;
  refund_id?: number | null;
  refund_status?: string | null;
  refund_attempt_count?: number;
  refund_last_error?: string | null;
  can_retry_refund?: boolean;
  seller_response: string | null;
  seller_responded_at: string | null;
  admin_inspection_note: string | null;
  item_condition: string | null;
  restock_done_at: string | null;
  refund_amount: number;
  refunded_at: string | null;
  is_legacy?: boolean;
  items?: ReturnItem[];
  created_at: string;
}

export interface Order {
  payout_eligible: boolean;
  payout_available_at: string | null;
  payout_block_reason: string | null;
  id: number;
  order_code: string;
  checkout_group_id: string;
  customer_id: number;
  customer_name: string;
  shop_id: number;
  shop_slug: string;
  shop_name: string;
  order_status: string;
  payment_method: string;
  payment_status: string;
  shipment_status: string;
  settlement_status: string;
  subtotal: number;
  voucher_code_snapshot?: string | null;
  voucher_discount?: number;
  base_shipping_fee?: number;
  vip_shipping_discount?: number;
  shipping_fee: number;
  platform_fee: number;
  total_amount: number;
  seller_payout_amount: number;
  net_merchandise_amount?: number;
  refunded_amount?: number;
  refunded_merchandise_amount?: number;
  refunded_shipping_amount?: number;
  failed_refund_amount?: number;
  remaining_merchandise_amount?: number;
  customer_tier_snapshot?: string;
  source_type?: string;
  shipping_address: {
    recipient_name: string;
    phone: string;
    province: string;
    district: string;
    ward: string;
    street_address: string;
  };
  note: string | null;
  payment_expires_at?: string | null;
  cod_collected_at: string | null;
  delivered_at: string | null;
  cancelled_at: string | null;
  cancel_reason: string | null;
  is_legacy?: boolean;
  created_at: string;
  updated_at: string;
  items: OrderItem[];
  payment_events: PaymentEvent[];
  payment_attempts?: PaymentAttempt[];
  shipment?: ShipmentSummary | null;
  shipment_events: ShipmentEvent[];
  return_request: ReturnRequest | null;
  return_requests?: ReturnRequest[];
  refunds?: RefundRecord[];
  can_cancel: boolean;
  can_return: boolean;
  can_review: boolean;
  can_retry_payment?: boolean;
  retry_block_reason?: string | null;
}

export interface CheckoutGroup {
  id: string;
  customer_tier_snapshot: string;
  payment_method: string;
  total_subtotal: number;
  total_voucher_discount: number;
  total_shipping_fee: number;
  total_vip_shipping_discount: number;
  total_payable: number;
  total_due?: number;
  awaiting_reconciliation_amount?: number;
  failed_order_ids?: number[];
  failed_order_codes?: string[];
  summary_status?: string;
  summary_message?: string;
  status_counts?: Record<string, number>;
  can_retry_any?: boolean;
  created_at: string;
  orders: Order[];
}

export interface SupportMessage {
  id: number;
  ticket_id: number;
  sender_id: number;
  sender_name?: string | null;
  sender_role: string;
  is_from_admin?: boolean;
  body: string;
  created_at: string;
}

export interface SupportTicket {
  id: number;
  user_id: number;
  user_name?: string | null;
  order_id: number | null;
  order_code?: string | null;
  subject: string;
  category: string;
  message: string;
  status: string;
  admin_reply: string | null;
  messages?: SupportMessage[];
  created_at: string;
  updated_at: string;
}

export interface SearchIntent {
  normalized_query: string;
  category_slug: string | null;
  attributes: Record<string, string>;
  min_price: number | null;
  max_price: number | null;
  exclude_terms: string[];
  clarification_needed: string | null;
  image_description: string | null;
  source: string;
  fallback_notice: string | null;
}

export interface SearchChip {
  key: string;
  label: string;
  value: string | number;
}

export interface SearchInterpretResponse {
  intent: SearchIntent;
  chips: SearchChip[];
  requires_clarification?: boolean;
  latency_ms: number;
}

export interface SearchExecuteResponse extends PaginatedProducts {
  applied_intent: SearchIntent;
  chips: SearchChip[];
  requires_clarification?: boolean;
  retrieval_mode: string;
}

export interface TranscribeResponse {
  transcript: string;
  language: string;
  duration_seconds: number;
  latency_ms: number;
  provider: string;
  fallback_notice: string | null;
}

export interface AICapabilities {
  text_ai_ready: boolean;
  vision_ai_ready: boolean;
  voice_stt_ready: boolean;
  gemini_stt_ready?: boolean;
  stt_provider?: string;
  embedding_ready: boolean;
  index_document_count: number;
  llama_model: string;
  whisper_model: string;
  embedding_model: string;
  message: string;
}
