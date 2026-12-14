import { catalogImage } from '@/lib/catalogImage';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Star } from 'lucide-react';
import type { ProductCard as Product } from '@/types/api';
import { discountPercent, formatVND } from '@/lib/format';

export function ProductCard({ product }: { product: Product }) {
  const [imgError, setImgError] = useState(false);
  const discount = discountPercent(product.min_price, product.original_price);
  const variant = product.matched_variant_id ? `?variant=${product.matched_variant_id}` : '';
  return (
    <Link to={`/san-pham/${product.slug}${variant}`} className="listing">
      <div className="listing-photo">
        {product.thumbnail_url && !imgError ? (
          <img src={catalogImage(product.thumbnail_url)} alt="" loading="lazy" onError={() => setImgError(true)} />
        ) : <span>Chưa có ảnh</span>}
        {product.total_stock <= 0 ? <b>Hết hàng</b> : discount ? <b>−{discount}%</b> : null}
      </div>
      <div className="listing-meta">
        <span className="truncate" title={product.shop_city}>{product.shop_name}</span>
        {product.review_count > 0 && (
          <span className="score" title={`${product.review_count} đánh giá`}>
            <Star size={13} fill="currentColor" />{product.rating_avg.toFixed(1)}
          </span>
        )}
      </div>
      <h3 className="line-clamp-2">{product.name}</h3>
      <div className="listing-price">
        <strong>{formatVND(product.min_price)}</strong>
        {!!discount && <del>{formatVND(product.original_price)}</del>}
      </div>
    </Link>
  );
}
