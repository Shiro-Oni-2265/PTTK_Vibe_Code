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
  slug: string;
  name: string;
  description: string | null;
  icon_name: string;
  image_url: string | null;
  sort_order: number;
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
  created_at: string;
  product_count: number;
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

export interface ProductCard {
  id: number;
  slug: string;
  name: string;
  brand: string;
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
}

export interface ReviewItem {
  id: number;
  order_item_id: number;
  product_id: number;
  customer_name: string;
  variant_name: string;
  rating: number;
  comment: string;
  created_at: string;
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
  has_review: boolean;
}

export interface PaymentEvent {
  id: number;
  method: string;
  event_type: string;
  amount: number;
  status: string;
  note: string | null;
  created_at: string;
}

export interface ShipmentEvent {
  id: number;
  status: string;
  description: string;
  created_at: string;
}

export interface ReturnRequest {
  instructions: string | null;
  tracking: string | null;
  id: number;
  order_id: number;
  order_code?: string | null;
  shop_name?: string | null;
  customer_id: number;
  reason: string;
  evidence_images: string[];
  status: string;
  seller_response: string | null;
  seller_responded_at: string | null;
  admin_inspection_note: string | null;
  item_condition: string | null;
  restock_done_at: string | null;
  refund_amount: number;
  refunded_at: string | null;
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
  shipping_fee: number;
  platform_fee: number;
  total_amount: number;
  seller_payout_amount: number;
  shipping_address: {
    recipient_name: string;
    phone: string;
    province: string;
    district: string;
    ward: string;
    street_address: string;
  };
  note: string | null;
  cod_collected_at: string | null;
  delivered_at: string | null;
  cancelled_at: string | null;
  cancel_reason: string | null;
  created_at: string;
  updated_at: string;
  items: OrderItem[];
  payment_events: PaymentEvent[];
  shipment_events: ShipmentEvent[];
  return_request: ReturnRequest | null;
  can_cancel: boolean;
  can_return: boolean;
  can_review: boolean;
}

export interface SupportTicket {
  id: number;
  user_id: number;
  user_name?: string | null;
  order_id: number | null;
  subject: string;
  category: string;
  message: string;
  status: string;
  admin_reply: string | null;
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
  latency_ms: number;
}

export interface SearchExecuteResponse extends PaginatedProducts {
  applied_intent: SearchIntent;
  chips: SearchChip[];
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
