import { useState } from 'react';
import type { ProductDetail, Shop } from '@/types/api';
import { formatVND, formatVnDateTime, PRODUCT_TYPE_LABELS } from '@/lib/format';

export type AdminActions = {
  busy: boolean;
  submit: (request: { url: string; body?: Record<string, unknown>; onDone?: () => void }) => void;
  onViewAudit?: (entityType: string, entityId: string | number) => void;
};

function Moderation({ url, label, busy, submit }: AdminActions & { url: string; label: string }) {
  const [reason, setReason] = useState('');
  return (
    <fieldset disabled={busy} className="space-y-2 border-t border-bm-border pt-3">
      <label className="block text-xs font-medium text-bm-text">
        Lý do nếu từ chối (ít nhất 3 ký tự)
        <textarea
          className="block w-full mt-1 p-2 border border-bm-border rounded-lg text-sm bg-white"
          value={reason}
          onChange={event => setReason(event.target.value)}
          maxLength={500}
        />
      </label>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          className="bm-btn-primary px-3 py-2 rounded-lg text-xs font-semibold"
          onClick={() => submit({ url, body: { action: 'approve' } })}
        >
          {label}
        </button>
        <button
          type="button"
          className="border border-rose-200 text-bm-sale px-3 py-2 rounded-lg text-xs font-semibold disabled:opacity-50"
          disabled={reason.trim().length < 3}
          onClick={() => submit({ url, body: { action: 'reject', reason: reason.trim() } })}
        >
          Từ chối
        </button>
      </div>
    </fieldset>
  );
}

function ReviewImage({ src, alt }: { src: string; alt: string }) {
  if (!/^(https?:\/\/|\/(?!\/))/i.test(src)) return <span className="text-xs text-bm-text-muted">Đường dẫn ảnh không hợp lệ</span>;
  return (
    <a href={src} target="_blank" rel="noreferrer">
      <img
        className="size-24 rounded-lg object-contain bg-bm-bg-soft border border-bm-border"
        loading="lazy"
        referrerPolicy="no-referrer"
        src={src}
        alt={alt}
      />
    </a>
  );
}

const shopStatuses: Record<string, { label: string; cls: string }> = {
  approved: { label: 'Đã duyệt', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  pending: { label: 'Chờ duyệt', cls: 'bg-amber-50 text-amber-800 border-amber-200' },
  rejected: { label: 'Đã từ chối', cls: 'bg-rose-50 text-bm-sale border-rose-200' },
  suspended: { label: 'Tạm ngưng', cls: 'bg-rose-100 text-rose-900 border-rose-300' },
};

const productStatuses: Record<string, { label: string; cls: string }> = {
  approved: { label: 'Đã duyệt', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  pending: { label: 'Chờ duyệt', cls: 'bg-amber-50 text-amber-800 border-amber-200' },
  rejected: { label: 'Đã từ chối', cls: 'bg-rose-50 text-bm-sale border-rose-200' },
  hidden: { label: 'Đang tạm ẩn', cls: 'bg-slate-100 text-slate-700 border-slate-200' },
  inactive: { label: 'Ngừng bán', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
};

export function ShopReview({ shop, highlighted, ...actions }: AdminActions & { shop: Shop; highlighted?: boolean }) {
  const [suspendReason, setSuspendReason] = useState('');
  const st = shopStatuses[shop.status] ?? { label: shop.status, cls: 'bg-slate-100 text-slate-700 border-slate-200' };
  const url = `/api/v1/admin/shops/${shop.id}/moderate`;
  return (
    <details
      open={highlighted || shop.status === 'pending'}
      className={`border rounded-xl p-3 text-sm break-words ${highlighted ? 'border-bm-primary ring-2 ring-bm-primary/20 bg-bm-bg-soft/30' : 'border-bm-border'}`}
    >
      <summary className="cursor-pointer font-semibold flex flex-wrap items-center gap-2">
        <span>{shop.name}</span>
        <span className="text-xs font-normal text-bm-text-muted">· {shop.city}</span>
        <span className={`ml-auto px-2 py-0.5 rounded-full border text-xs font-semibold ${st.cls}`}>{st.label}</span>
      </summary>
      <div className="mt-3 space-y-2.5 text-xs">
        <p className="text-bm-text-muted">Gian hàng #{shop.id} · {shop.slug} · Chủ shop #{shop.owner_id} · Tạo lúc {formatVnDateTime(shop.created_at)}</p>
        {actions.onViewAudit && (
          <div>
            <button
              type="button"
              onClick={() => actions.onViewAudit?.('shop', shop.id)}
              className="px-2.5 py-1 rounded-lg border border-bm-border bg-white text-xs font-semibold text-bm-primary hover:bg-bm-bg-soft"
            >
              Xem nhật ký gian hàng #{shop.id}
            </button>
          </div>
        )}
        <div className="flex gap-2 flex-wrap">
          {shop.logo_url && <ReviewImage src={shop.logo_url} alt="Logo" />}
          {shop.banner_url && <ReviewImage src={shop.banner_url} alt="Ảnh bìa" />}
        </div>
        <p className="whitespace-pre-line text-bm-text">{shop.description || 'Chưa có mô tả.'}</p>
        {shop.rejection_reason && (
          <p className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-bm-sale">
            Đã từ chối: {shop.rejection_reason}
          </p>
        )}
        {shop.suspended_reason && (
          <p className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-bm-sale">
            Lý do tạm ngưng: {shop.suspended_reason}
          </p>
        )}
        {shop.status === 'pending' && <Moderation {...actions} url={url} label="Duyệt shop" />}
        {shop.status === 'approved' && (
          <fieldset disabled={actions.busy} className="space-y-2 border-t border-bm-border pt-3">
            <label className="block font-medium text-bm-text">
              Tạm ngưng gian hàng (nhập lý do ít nhất 3 ký tự)
              <input
                type="text"
                className="block w-full mt-1 p-2 border border-bm-border rounded-lg bg-white"
                placeholder="VD: Vi phạm chính sách bán hàng hoặc khiếu nại tồn đọng"
                maxLength={500}
                value={suspendReason}
                onChange={e => setSuspendReason(e.target.value)}
              />
            </label>
            <button
              type="button"
              disabled={suspendReason.trim().length < 3}
              onClick={() => actions.submit({
                url,
                body: { action: 'suspend', reason: suspendReason.trim() },
                onDone: () => setSuspendReason(''),
              })}
              className="border border-rose-200 text-bm-sale px-3 py-2 rounded-lg font-semibold disabled:opacity-50"
            >
              Tạm ngưng
            </button>
          </fieldset>
        )}
        {shop.status === 'suspended' && (
          <fieldset disabled={actions.busy} className="border-t border-bm-border pt-3">
            <button
              type="button"
              onClick={() => actions.submit({ url, body: { action: 'restore' } })}
              className="bm-btn-primary px-3 py-2 rounded-lg font-semibold"
            >
              Khôi phục gian hàng
            </button>
          </fieldset>
        )}
      </div>
    </details>
  );
}

export function ProductReview({ product: p, highlighted, ...actions }: AdminActions & { product: ProductDetail; highlighted?: boolean }) {
  const st = productStatuses[p.status] ?? { label: p.status, cls: 'bg-slate-100 text-slate-700 border-slate-200' };
  const typeLabel = PRODUCT_TYPE_LABELS[p.product_type ?? 'general'] ?? p.product_type ?? 'Phổ thông';
  return (
    <details
      open={highlighted || p.status === 'pending'}
      className={`border rounded-xl p-3 text-sm break-words ${highlighted ? 'border-bm-primary ring-2 ring-bm-primary/20 bg-bm-bg-soft/30' : 'border-bm-border'}`}
    >
      <summary className="cursor-pointer font-semibold flex flex-wrap items-center gap-2">
        <span>{p.name}</span>
        <span className="text-xs font-normal text-bm-text-muted">· {p.shop_name} · <span className="tabular-nums">{formatVND(p.min_price)}</span></span>
        <span className={`ml-auto px-2 py-0.5 rounded-full border text-xs font-semibold ${st.cls}`}>{st.label}</span>
      </summary>
      <div className="mt-3 space-y-2.5 text-xs">
        <p className="text-bm-text-muted">#{p.id} · {p.brand} · {p.category_name} · {typeLabel} · {p.shop_city}</p>
        {actions.onViewAudit && (
          <div>
            <button
              type="button"
              onClick={() => actions.onViewAudit?.('product', p.id)}
              className="px-2.5 py-1 rounded-lg border border-bm-border bg-white text-xs font-semibold text-bm-primary hover:bg-bm-bg-soft"
            >
              Xem nhật ký sản phẩm #{p.id}
            </button>
          </div>
        )}
        {p.rejection_reason && (
          <p className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-bm-sale">
            Lý do từ chối: {p.rejection_reason}
          </p>
        )}
        <div className="flex gap-2 flex-wrap">
          {p.images.map(image => (
            <figure key={image.id}>
              <ReviewImage src={image.url} alt={image.alt_text || p.name} />
              {image.is_primary && <figcaption className="text-[11px] text-bm-text-muted mt-1">Ảnh chính</figcaption>}
            </figure>
          ))}
          {!p.images.length && <span className="text-bm-text-muted">Chưa có ảnh sản phẩm.</span>}
        </div>
        {p.short_description && <p className="font-medium text-bm-text">{p.short_description}</p>}
        <p className="whitespace-pre-line text-bm-text-muted">{p.description}</p>
        {Object.keys(p.specs).length > 0 && (
          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 bg-bm-bg-soft p-2.5 rounded-lg">
            {Object.entries(p.specs).map(([key, value]) => (
              <div key={key} className="flex gap-2"><dt className="font-semibold text-bm-text">{key}:</dt><dd className="text-bm-text-muted">{value}</dd></div>
            ))}
          </dl>
        )}
        <h3 className="font-bold text-bm-text">Phân loại ({p.variants.length})</h3>
        <div className="space-y-1.5">
          {p.variants.map(v => (
            <div key={v.id} className="rounded-lg bg-bm-bg-soft p-2">
              <div className="flex flex-wrap justify-between gap-2">
                <span><strong>{v.name}</strong> · {v.sku} {v.is_default && '· Mặc định'} {!v.is_active && '· Ngừng bán'}</span>
                <span className="tabular-nums font-semibold">
                  {formatVND(v.price)} {v.original_price != null && <del className="text-bm-text-muted font-normal ml-1">{formatVND(v.original_price)}</del>}
                </span>
              </div>
              {Object.keys(v.attributes).length > 0 && (
                <p className="text-bm-text-muted mt-0.5">{Object.entries(v.attributes).map(([k, val]) => `${k}: ${val}`).join(' · ')}</p>
              )}
              <p className="text-bm-text-muted tabular-nums mt-0.5">Còn {v.stock_available} · Đang giữ {v.stock_reserved}</p>
            </div>
          ))}
        </div>
        {p.status === 'pending' ? (
          <Moderation {...actions} url={`/api/v1/admin/products/${p.id}/moderate`} label="Duyệt" />
        ) : (
          <p className="text-bm-text-muted italic pt-1">Chỉ có thể duyệt hoặc từ chối sản phẩm đang ở trạng thái chờ duyệt.</p>
        )}
      </div>
    </details>
  );
}
