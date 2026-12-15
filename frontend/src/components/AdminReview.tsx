import { useState } from 'react';
import type { ProductDetail, Shop } from '@/types/api';
import { formatVND, formatVnDateTime } from '@/lib/format';

export type AdminActions = {
  busy: boolean;
  submit: (request: { url: string; body: Record<string, unknown> }) => void;
};

function Moderation({ url, label, busy, submit }: AdminActions & { url: string; label: string }) {
  const [reason, setReason] = useState('');
  return (
    <fieldset disabled={busy} className="space-y-2">
      <label className="block">
        Lý do nếu từ chối (ít nhất 3 ký tự)
        <textarea className="block w-full mt-1 p-2 border border-bm-border rounded-lg"
          value={reason} onChange={event => setReason(event.target.value)} maxLength={500} />
      </label>
      <div className="flex flex-wrap gap-2">
        <button className="bm-btn-primary px-3 py-2 rounded-lg"
          onClick={() => submit({ url, body: { action: 'approve' } })}>{label}</button>
        <button className="border border-rose-200 text-bm-sale px-3 py-2 rounded-lg disabled:opacity-50"
          disabled={reason.trim().length < 3}
          onClick={() => submit({ url, body: { action: 'reject', reason: reason.trim() } })}>Từ chối</button>
      </div>
    </fieldset>
  );
}

function ReviewImage({ src, alt }: { src: string; alt: string }) {
  if (!/^(https?:\/\/|\/(?!\/))/i.test(src)) return <span>Đường dẫn ảnh không hợp lệ</span>;
  return (
    <a href={src} target="_blank" rel="noreferrer">
      <img className="size-24 rounded-lg object-contain bg-bm-bg-soft" loading="lazy"
        referrerPolicy="no-referrer" src={src} alt={alt} />
    </a>
  );
}

const shopStatuses: Record<string, string> = {
  approved: 'Đã duyệt', pending: 'Chờ duyệt', rejected: 'Đã từ chối',
};

export function ShopReview({ shop, ...actions }: AdminActions & { shop: Shop }) {
  return (
    <details className="border border-bm-border rounded-xl p-3 text-sm break-words">
      <summary className="cursor-pointer font-semibold">
        {shop.name} · {shop.city} · {shopStatuses[shop.status] ?? shop.status}
      </summary>
      <div className="mt-3 space-y-2">
        <p>Gian hàng #{shop.id} · {shop.slug} · Chủ shop #{shop.owner_id}</p>
        <p>Ngày tạo {formatVnDateTime(shop.created_at)}</p>
        <div className="flex gap-2 flex-wrap">
          {shop.logo_url && <ReviewImage src={shop.logo_url} alt="Logo" />}
          {shop.banner_url && <ReviewImage src={shop.banner_url} alt="Ảnh bìa" />}
        </div>
        <p className="whitespace-pre-line">{shop.description || 'Chưa có mô tả.'}</p>
        {shop.rejection_reason && <p className="text-bm-sale">Đã từ chối vì {shop.rejection_reason}</p>}
        {shop.status !== 'approved' &&
          <Moderation {...actions} url={`/api/v1/admin/shops/${shop.id}/moderate`} label="Duyệt shop" />}
      </div>
    </details>
  );
}

export function ProductReview({ product: p, ...actions }: AdminActions & { product: ProductDetail }) {
  return (
    <details className="border border-bm-border rounded-xl p-3 text-sm break-words">
      <summary className="cursor-pointer font-semibold">{p.name} · {p.shop_name} · {formatVND(p.min_price)}</summary>
      <div className="mt-3 space-y-2">
        <p>#{p.id} · {p.brand} · {p.category_name} · {p.shop_city}</p>
        <div className="flex gap-2 flex-wrap">
          {p.images.map(image => <figure key={image.id}>
            <ReviewImage src={image.url} alt={image.alt_text || p.name} />
            {image.is_primary && <figcaption>Ảnh chính</figcaption>}
          </figure>)}
          {!p.images.length && 'Chưa có ảnh sản phẩm.'}
        </div>
        <p>{p.short_description}</p>
        <p className="whitespace-pre-line">{p.description}</p>
        <dl>{Object.entries(p.specs).map(([key, value]) => (
          <div key={key} className="flex gap-2"><dt className="font-semibold">{key}</dt><dd>{value}</dd></div>
        ))}</dl>
        <h3 className="font-bold">Phân loại ({p.variants.length})</h3>
        {p.variants.map(v => (
          <div key={v.id} className="rounded-lg bg-bm-bg-soft p-2">
            <strong>{v.name}</strong> · {v.sku} {v.is_default && '· Mặc định'} {!v.is_active && '· Ngừng bán'}
            <p>{Object.entries(v.attributes).map(([k, val]) => k + ' ' + val).join(' · ')}</p>
            <p>{formatVND(v.price)} {v.original_price != null && <del>{formatVND(v.original_price)}</del>}
              {' · '}Còn {v.stock_available} · Đang giữ {v.stock_reserved}</p>
          </div>
        ))}
        <Moderation {...actions} url={`/api/v1/admin/products/${p.id}/moderate`} label="Duyệt" />
      </div>
    </details>
  );
}
