import { Component, type FormEvent } from 'react';
import { catalogImage } from '@/lib/catalogImage';
import { apiRequest, uploadImageFile } from '@/lib/api';
import { formatVND, formatVnDateTime, PRODUCT_TYPE_LABELS } from '@/lib/format';
import type {
  ProductDetail, ProductTypeFieldSchema, ProductVariant, Shop, VariantHistory, Voucher,
} from '@/types/api';
import type { SellerProps } from './SellerPortalPage';

const input = 'block w-full min-w-0 rounded-lg border border-bm-border p-2 bg-white text-sm';
const grid = 'grid gap-3 sm:grid-cols-2';
const primary = 'bm-btn-primary px-4 py-2 rounded-lg text-xs font-semibold disabled:opacity-50';
const button = 'border border-bm-border rounded-lg px-3 py-2 text-xs font-semibold hover:bg-bm-bg-soft disabled:opacity-50';
type Actions = Pick<SellerProps, 'change'>;

function resolveSpecValue(specs: Record<string, string> | undefined, field: ProductTypeFieldSchema): string {
  if (!specs) return '';
  const lower: Record<string, string> = {};
  for (const [k, v] of Object.entries(specs)) {
    lower[k.trim().toLowerCase()] = String(v ?? '');
  }
  const candidates = [field.key, field.label, ...(field.aliases ?? [])];
  for (const c of candidates) {
    const val = lower[c.trim().toLowerCase()];
    if (val) return val;
  }
  return '';
}

function parseAttrText(text: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const part of text.split(',')) {
    const idx = part.indexOf(':');
    if (idx > 0) {
      const k = part.slice(0, idx).trim();
      const v = part.slice(idx + 1).trim();
      if (k && v) out[k] = v;
    }
  }
  return out;
}

function formatAttrText(attrs: Record<string, string> | undefined): string {
  if (!attrs) return '';
  return Object.entries(attrs)
    .filter(([, v]) => String(v).trim() !== '')
    .map(([k, v]) => `${k}: ${v}`)
    .join(', ');
}

export class ShopProfile extends Component<Actions & { shop: Shop }> {
  render() {
    const { shop, change } = this.props;
    const resubmit = shop.status === 'rejected';
    return (
      <form className="bm-card p-4 space-y-3" onSubmit={e => {
        e.preventDefault();
        change.mutate({
          path: 'seller/shop', method: 'PUT', body: Object.fromEntries(new FormData(e.currentTarget)),
          message: resubmit ? 'Đã gửi lại hồ sơ để xét duyệt.' : 'Đã lưu hồ sơ gian hàng.',
        });
      }}>
        <h2 className="font-bold text-base">Hồ sơ gian hàng</h2>
        {shop.rejection_reason && (
          <p className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-bm-sale">
            Lý do từ chối: {shop.rejection_reason}
          </p>
        )}
        {shop.suspended_reason && (
          <p className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-bm-sale">
            Gian hàng đang bị tạm ngưng: {shop.suspended_reason}
          </p>
        )}
        <div className={grid}>
          <label className="text-xs font-medium">Tên gian hàng<input className={input} required minLength={2} maxLength={150} name="name" defaultValue={shop.name} /></label>
          <label className="text-xs font-medium">Tỉnh / Thành phố<input className={input} required minLength={2} maxLength={100} name="city" defaultValue={shop.city} /></label>
        </div>
        <label className="block text-xs font-medium">Giới thiệu<textarea className={input} maxLength={2000} name="description" defaultValue={shop.description ?? ''} /></label>
        <button className={primary}>{resubmit ? 'Gửi lại hồ sơ xét duyệt' : 'Lưu hồ sơ'}</button>
      </form>
    );
  }
}

class VariantFields extends Component<{ variant?: ProductVariant; mode?: 'create' | 'price' | 'characteristics' }> {
  render() {
    const { variant: v, mode = 'create' } = this.props;
    if (mode === 'price' && v) {
      return (
        <div className="space-y-3">
          <p className="text-xs text-bm-text-muted">
            Cập nhật trực tiếp giá bán và trạng thái mở bán của SKU — không làm sản phẩm quay lại chờ duyệt.
          </p>
          <div className={grid}>
            <label className="text-xs font-medium">Giá bán (₫)
              <input type="number" required className={input} min={1000} max={500000000} name="price" defaultValue={v.price} />
            </label>
            <label className="text-xs font-medium">Giá gốc (₫, để trống nếu không giảm)
              <input type="number" className={input} min={1000} max={500000000} name="original_price" defaultValue={v.original_price ?? ''} />
            </label>
          </div>
          <div className="flex flex-wrap gap-4 text-xs">
            <label className="inline-flex items-center gap-1.5">
              <input type="checkbox" name="is_active" defaultChecked={v.is_active} /> Đang bán
            </label>
            <label className="inline-flex items-center gap-1.5">
              <input type="checkbox" name="is_default" defaultChecked={v.is_default} /> SKU mặc định
            </label>
          </div>
        </div>
      );
    }

    if (mode === 'characteristics' && v) {
      return (
        <div className="space-y-3">
          <p className="rounded-lg bg-amber-50 border border-amber-200 px-3 py-2 text-xs text-amber-900">
            Lưu ý: Thay đổi tên phân loại hoặc thuộc tính SKU trên sản phẩm đã duyệt sẽ chuyển sản phẩm về trạng thái chờ duyệt lại.
          </p>
          <div className={grid}>
            <label className="text-xs font-medium">Tên phân loại
              <input className={input} required name="name" maxLength={120} defaultValue={v.name} placeholder="Ví dụ: Xanh, cỡ M" />
            </label>
            <label className="text-xs font-medium">Thuộc tính SKU (dạng Khóa: Giá trị, ngăn cách bởi dấu phẩy)
              <input className={input} name="attributes_text" maxLength={400} defaultValue={formatAttrText(v.attributes)} placeholder="VD: Màu sắc: Đen, Kích cỡ: M" />
            </label>
          </div>
        </div>
      );
    }

    return (
      <div className={grid}>
        {!v && <label className="text-xs font-medium">Mã SKU<input className={input} required name="sku" minLength={2} maxLength={80} /></label>}
        <label className="text-xs font-medium">Tên phân loại<input className={input} required name="name" maxLength={120} defaultValue={v?.name} placeholder="Ví dụ: Xanh, cỡ M" /></label>
        <label className="text-xs font-medium">Giá bán (₫)<input type="number" required className={input} min={1000} max={500000000} name="price" defaultValue={v?.price} /></label>
        <label className="text-xs font-medium">Giá gốc (₫, nếu có)<input type="number" className={input} min={1000} max={500000000} name="original_price" defaultValue={v?.original_price ?? ''} /></label>
        {!v && <label className="text-xs font-medium">Tồn kho ban đầu<input type="number" required className={input} min={0} max={100000} name="stock_available" defaultValue={0} /></label>}
        <label className="text-xs font-medium sm:col-span-2">Thuộc tính SKU (tùy chọn, VD: Màu sắc: Đen, Cỡ: L)
          <input className={input} name="attributes_text" maxLength={400} defaultValue={formatAttrText(v?.attributes)} placeholder="Màu sắc: Đen, Kích cỡ: M" />
        </label>
      </div>
    );
  }
}

interface EditorProps extends Actions, Pick<SellerProps, 'categories' | 'productTypes'> {
  product?: ProductDetail;
  close: () => void;
}

class ProductEditor extends Component<EditorProps> {
  state: {
    images: string[];
    uploading: boolean;
    error: string;
    variantIds: number[];
    categoryId: string;
    productType: string;
    specs: Record<string, string>;
  };

  constructor(props: EditorProps) {
    super(props);
    const p = props.product;
    const initialType = p?.product_type || 'general';
    const fields = props.productTypes[initialType]?.fields ?? [];
    const specs: Record<string, string> = {};
    for (const f of fields) {
      const val = resolveSpecValue(p?.specs, f);
      if (val) specs[f.key] = val;
    }
    this.state = {
      images: p?.images.map(i => i.url) ?? [],
      uploading: false,
      error: '',
      variantIds: [1],
      categoryId: p?.category_id ? String(p.category_id) : '',
      productType: initialType,
      specs,
    };
  }

  selectProductType(nextType: string) {
    const fields = this.props.productTypes[nextType]?.fields ?? [];
    const nextSpecs: Record<string, string> = {};
    for (const f of fields) {
      nextSpecs[f.key] = this.state.specs[f.key] ?? resolveSpecValue(this.props.product?.specs, f);
    }
    this.setState({ productType: nextType, specs: nextSpecs });
  }

  async upload(file: File) {
    this.setState({ uploading: true, error: '' });
    try {
      const url = await uploadImageFile(file, 'products');
      this.setState({ images: [...this.state.images, url] });
    } catch (e) {
      this.setState({ error: e instanceof Error ? e.message : 'Không tải được ảnh.' });
    } finally {
      this.setState({ uploading: false });
    }
  }

  save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const { product, change, close, productTypes } = this.props;
    const data = new FormData(e.currentTarget);
    const originals = data.getAll('original_price');
    const prices = data.getAll('price');
    const stocks = data.getAll('stock_available');
    const names = data.getAll('name');
    const attrs = data.getAll('attributes_text');

    const cleanedSpecs: Record<string, string> = {};
    const fields = productTypes[this.state.productType]?.fields ?? [];
    for (const f of fields) {
      const val = (this.state.specs[f.key] ?? '').trim();
      if (val) cleanedSpecs[f.key] = val;
    }

    change.mutate({
      path: product ? 'seller/products/' + product.id : 'seller/products',
      method: product ? 'PUT' : 'POST',
      done: close,
      message: 'Đã gửi sản phẩm để xét duyệt.',
      body: {
        name: data.get('product_name'),
        brand: data.get('brand') || 'Không thương hiệu',
        category_id: Number(data.get('category_id')),
        product_type: this.state.productType,
        short_description: data.get('short_description'),
        description: data.get('description'),
        specs: cleanedSpecs,
        image_urls: this.state.images,
        variants: product ? undefined : data.getAll('sku').map((sku, i) => ({
          sku,
          name: names[i],
          attributes: parseAttrText(String(attrs[i] ?? '')),
          price: Number(prices[i]),
          original_price: Number(originals[i]) || null,
          stock_available: Number(stocks[i]),
          is_default: i === 0,
        })),
      },
    });
  }

  render() {
    const { product: p, close, categories, productTypes } = this.props;
    const { images, uploading, error, variantIds, categoryId, productType, specs } = this.state;
    const typeEntries = Object.entries(productTypes);
    const fields = productTypes[productType]?.fields ?? [];

    return (
      <form className="bm-card p-4 space-y-3" onSubmit={e => this.save(e)}>
        <h3 className="font-bold text-base">{p ? 'Chỉnh sửa sản phẩm' : 'Tạo sản phẩm mới'}</h3>
        <div className={grid}>
          <label className="text-xs font-medium">Tên sản phẩm
            <input className={input} required name="product_name" minLength={3} maxLength={255} defaultValue={p?.name} />
          </label>
          <label className="text-xs font-medium">Thương hiệu
            <input className={input} name="brand" maxLength={100} defaultValue={p?.brand} />
          </label>
          <label className="text-xs font-medium">Danh mục
            <select
              className={input}
              name="category_id"
              required
              value={categoryId}
              onChange={e => {
                const nextCatId = e.target.value;
                this.setState({ categoryId: nextCatId });
                if (!p) {
                  const cat = categories.find(c => String(c.id) === nextCatId);
                  if (cat?.default_product_type && productTypes[cat.default_product_type]) {
                    this.selectProductType(cat.default_product_type);
                  }
                }
              }}
            >
              <option value="">Chọn danh mục</option>
              {categories.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </label>
          <label className="text-xs font-medium">Loại sản phẩm (Thông số chuyên biệt)
            <select
              className={input}
              name="product_type"
              value={productType}
              onChange={e => this.selectProductType(e.target.value)}
            >
              {typeEntries.length > 0 ? (
                typeEntries.map(([key, schema]) => (
                  <option key={key} value={key}>{schema.label}</option>
                ))
              ) : (
                Object.entries(PRODUCT_TYPE_LABELS).map(([key, label]) => (
                  <option key={key} value={key}>{label}</option>
                ))
              )}
            </select>
          </label>
          <label className="text-xs font-medium sm:col-span-2">Mô tả ngắn
            <input className={input} name="short_description" maxLength={500} defaultValue={p?.short_description} />
          </label>
        </div>

        {fields.length > 0 && (
          <div className="rounded-xl bg-bm-bg-soft p-3 space-y-2">
            <h4 className="text-xs font-bold text-bm-text">
              Thông số bắt buộc / gợi ý cho {productTypes[productType]?.label ?? PRODUCT_TYPE_LABELS[productType] ?? productType}
            </h4>
            <div className={grid}>
              {fields.map(f => (
                <label key={f.key} className="text-xs font-medium">
                  {f.label}{f.required && <span className="text-bm-sale ml-0.5">*</span>}
                  <input
                    className={input}
                    required={f.required}
                    placeholder={f.placeholder}
                    value={specs[f.key] ?? ''}
                    onChange={e => this.setState({ specs: { ...specs, [f.key]: e.target.value } })}
                  />
                </label>
              ))}
            </div>
          </div>
        )}

        <label className="block text-xs font-medium">Mô tả chi tiết
          <textarea className={input} name="description" maxLength={10000} defaultValue={p?.description} />
        </label>
        <label className="block text-xs font-medium">Ảnh sản phẩm (1–10 ảnh, ảnh đầu là ảnh bìa)
          <input type="file" className={input} disabled={uploading || images.length >= 10} accept="image/jpeg,image/png,image/webp"
            onChange={e => {
              const file = e.target.files?.[0];
              if (file) void this.upload(file);
              e.target.value = '';
            }} />
        </label>
        {uploading && <p className="text-xs text-bm-text-muted">Đang tải ảnh…</p>}
        {error && <p role="alert" className="text-xs text-bm-sale">{error}</p>}
        <div className="flex flex-wrap gap-2">{images.map((url, i) => (
          <div key={url + i} className="rounded-lg border border-bm-border bg-white p-1.5 text-xs space-y-1">
            <div className="relative">
              <img className="size-16 object-cover rounded mx-auto" src={catalogImage(url)} alt="" />
              {i === 0 && (
                <span className="block text-[10px] text-center font-semibold text-bm-primary mt-0.5">Ảnh đại diện</span>
              )}
            </div>
            <div className="flex flex-col gap-1">
              {i > 0 && (
                <button
                  type="button"
                  disabled={uploading}
                  className="rounded border border-bm-primary text-bm-primary px-1.5 py-0.5 text-[11px] font-semibold hover:bg-bm-bg-soft"
                  onClick={() => this.setState({ images: [url, ...images.filter((_, j) => j !== i)] })}
                >
                  Đặt làm ảnh chính
                </button>
              )}
              <button
                type="button"
                disabled={uploading}
                className="rounded border border-rose-200 text-bm-sale px-1.5 py-0.5 text-[11px] hover:bg-rose-50"
                onClick={() => this.setState({ images: images.filter((_, j) => j !== i) })}
              >
                Gỡ ảnh {i + 1}
              </button>
            </div>
          </div>
        ))}</div>
        {!p && <>
          {variantIds.map((id, i) => <fieldset className="rounded-xl bg-bm-bg-soft p-3 space-y-2" key={id}>
            <legend className="text-xs font-bold px-1">Phân loại {i + 1}</legend>
            <VariantFields mode="create" />
            {variantIds.length > 1 && <button className={button} type="button" onClick={() =>
              this.setState({ variantIds: variantIds.filter(x => x !== id) })}>Bỏ phân loại</button>}
          </fieldset>)}
          <button className={button} type="button" disabled={variantIds.length >= 30} onClick={() =>
            this.setState({ variantIds: [...variantIds, Math.max(...variantIds) + 1] })}>Thêm phân loại</button>
        </>}
        <p className="text-xs text-bm-text-muted">Lưu ý: Tạo mới hoặc chỉnh sửa thông tin sản phẩm sẽ chuyển sản phẩm sang trạng thái chờ duyệt.</p>
        <div className="flex gap-2">
          <button className={primary} disabled={uploading || !images.length}>{p ? 'Lưu và gửi duyệt lại' : 'Tạo sản phẩm'}</button>
          <button className={button} type="button" onClick={close}>Hủy</button>
        </div>
      </form>
    );
  }
}

type Edit =
  | { kind: 'product' }
  | { kind: 'add' }
  | { kind: 'price'; variant: ProductVariant }
  | { kind: 'characteristics'; variant: ProductVariant }
  | { kind: 'stock'; variant: ProductVariant };

class ProductRow extends Component<
  Omit<EditorProps, 'close'> & { product: ProductDetail; status: string; highlighted?: boolean },
  {
    edit?: Edit;
    history?: VariantHistory;
    historyVariantId?: number;
    historyLoading: boolean;
    historyError: string;
  }
> {
  state: {
    edit?: Edit;
    history?: VariantHistory;
    historyVariantId?: number;
    historyLoading: boolean;
    historyError: string;
  } = { historyLoading: false, historyError: '' };

  close = () => this.setState({ edit: undefined });

  async loadHistory(variantId: number) {
    if (this.state.historyVariantId === variantId && this.state.history) {
      this.setState({ history: undefined, historyVariantId: undefined, historyError: '' });
      return;
    }
    this.setState({ historyLoading: true, historyError: '', historyVariantId: variantId });
    try {
      const data = await apiRequest<VariantHistory>(`/api/v1/seller/variants/${variantId}/history`);
      this.setState({ history: data, historyLoading: false });
    } catch (e) {
      this.setState({
        historyError: e instanceof Error ? e.message : 'Không tải được lịch sử giá và tồn kho.',
        historyLoading: false,
      });
    }
  }

  saveVariant(e: FormEvent<HTMLFormElement>, edit: Edit) {
    e.preventDefault();
    const { product, change } = this.props;
    const data = new FormData(e.currentTarget);
    if (edit.kind === 'stock') {
      change.mutate({
        path: 'seller/variants/' + edit.variant.id + '/stock',
        body: { delta: Number(data.get('delta')), reason: data.get('reason') },
        message: 'Đã cập nhật tồn kho và lưu lịch sử điều chỉnh.',
        done: this.close,
      });
    } else if (edit.kind === 'price') {
      change.mutate({
        path: 'seller/variants/' + edit.variant.id,
        method: 'PUT',
        body: {
          price: Number(data.get('price')),
          original_price: Number(data.get('original_price')) || null,
          is_active: data.has('is_active'),
          is_default: data.has('is_default'),
        },
        message: 'Đã cập nhật giá bán và trạng thái SKU.',
        done: this.close,
      });
    } else if (edit.kind === 'characteristics') {
      change.mutate({
        path: 'seller/variants/' + edit.variant.id,
        method: 'PUT',
        body: {
          name: data.get('name'),
          attributes: parseAttrText(String(data.get('attributes_text') ?? '')),
        },
        message: 'Đã cập nhật đặc tính phân loại.',
        done: this.close,
      });
    } else if (edit.kind === 'add') {
      change.mutate({
        path: 'seller/products/' + product.id + '/variants',
        method: 'POST',
        body: {
          sku: data.get('sku'),
          name: data.get('name'),
          attributes: parseAttrText(String(data.get('attributes_text') ?? '')),
          price: Number(data.get('price')),
          original_price: Number(data.get('original_price')) || null,
          stock_available: Number(data.get('stock_available')),
        },
        message: 'Đã thêm phân loại mới.',
        done: this.close,
      });
    }
  }

  render() {
    const { product: p, status, change, highlighted } = this.props;
    const { edit, history, historyVariantId, historyLoading, historyError } = this.state;
    const typeLabel = PRODUCT_TYPE_LABELS[p.product_type ?? 'general'] ?? p.product_type;

    return (
      <article className={`bm-card p-4 space-y-3 ${highlighted ? 'border-bm-primary ring-2 ring-bm-primary/20' : ''}`}>
        <div className="flex flex-wrap items-center gap-3">
          {p.thumbnail_url && <img className="size-14 rounded-lg object-cover border border-bm-border" src={catalogImage(p.thumbnail_url)} alt="" />}
          <div className="mr-auto min-w-0">
            <h3 className="font-bold text-sm text-bm-text">{p.name}</h3>
            <p className="text-xs text-bm-text-muted">
              {p.category_name} · {typeLabel} · Trạng thái: <strong className="text-bm-text">{status}</strong>
            </p>
          </div>
          {!edit && (
            <div className="flex flex-wrap gap-1.5">
              <button type="button" className={button} onClick={() => this.setState({ edit: { kind: 'product' } })}>
                Sửa sản phẩm
              </button>
              {p.status === 'approved' && (
                <button type="button" className={button} onClick={() => {
                  change.mutate({ path: `seller/products/${p.id}/hide`, method: 'POST', message: 'Đã tạm ẩn sản phẩm.' });
                }}>
                  Tạm ẩn
                </button>
              )}
              {(p.status === 'hidden' || p.status === 'inactive') && (
                <button type="button" className={primary} onClick={() => {
                  change.mutate({ path: `seller/products/${p.id}/reopen`, method: 'POST', message: 'Đã mở bán lại sản phẩm.' });
                }}>
                  Mở bán lại
                </button>
              )}
              {p.status === 'rejected' && (
                <button type="button" className={primary} onClick={() => {
                  change.mutate({ path: `seller/products/${p.id}/resubmit`, method: 'POST', message: 'Đã gửi duyệt lại sản phẩm.' });
                }}>
                  Gửi duyệt lại
                </button>
              )}
              <button type="button" className={button} disabled={p.variants.length >= 30} onClick={() => this.setState({ edit: { kind: 'add' } })}>
                Thêm phân loại
              </button>
            </div>
          )}
        </div>

        {p.rejection_reason && (
          <p className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-bm-sale">
            Lý do từ chối: {p.rejection_reason}
          </p>
        )}

        {Object.keys(p.specs).length > 0 && (
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-bm-text-muted bg-bm-bg-soft px-3 py-2 rounded-lg">
            {Object.entries(p.specs).map(([k, val]) => (
              <span key={k}><strong className="text-bm-text">{k}:</strong> {val}</span>
            ))}
          </div>
        )}

        {p.images && p.images.length > 1 && !edit && (
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="text-bm-text-muted font-medium">Ảnh sản phẩm ({p.images.length}):</span>
            {p.images.map((img) => (
              <div key={img.id} className={`flex items-center gap-1.5 rounded-lg border p-1.5 ${img.is_primary ? 'border-bm-primary bg-bm-bg-soft/60' : 'border-bm-border bg-white'}`}>
                <img className="size-10 rounded object-cover" src={catalogImage(img.url)} alt={img.alt_text || p.name} />
                {img.is_primary ? (
                  <span className="text-[11px] font-semibold text-bm-primary px-1">Ảnh đại diện</span>
                ) : (
                  <button
                    type="button"
                    className="rounded border border-bm-primary text-bm-primary px-2 py-1 text-[11px] font-semibold hover:bg-bm-bg-soft"
                    onClick={() => {
                      change.mutate({
                        path: `seller/products/${p.id}/images/${img.id}/primary`,
                        method: 'POST',
                        message: 'Đã cập nhật ảnh đại diện sản phẩm.',
                      });
                    }}
                  >
                    Đặt làm ảnh đại diện
                  </button>
                )}
              </div>
            ))}
          </div>
        )}

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead>
              <tr className="text-bm-text-muted border-b border-bm-border">
                {['SKU', 'Phân loại & Thuộc tính', 'Giá bán', 'Khả dụng', 'Đang giữ', 'Thao tác'].map(t => (
                  <th key={t} className="p-2 font-semibold">{t}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {p.variants.map(v => (
                <tr key={v.id} className="border-t border-bm-border">
                  <td className="p-2 font-mono">{v.sku}</td>
                  <td className="p-2">
                    <span className="font-medium text-bm-text">{v.name}</span>
                    {v.is_default && <span className="ml-1 text-[11px] text-bm-primary font-semibold">(Mặc định)</span>}
                    {!v.is_active && <span className="ml-1 text-[11px] text-bm-sale">(Đã tắt)</span>}
                    {Object.keys(v.attributes).length > 0 && (
                      <div className="text-[11px] text-bm-text-muted">{formatAttrText(v.attributes)}</div>
                    )}
                  </td>
                  <td className="p-2 tabular-nums">
                    <strong className="text-bm-text">{formatVND(v.price)}</strong>
                    {v.original_price != null && (
                      <del className="block text-[11px] text-bm-text-muted">{formatVND(v.original_price)}</del>
                    )}
                  </td>
                  <td className="p-2 tabular-nums">{v.stock_available}</td>
                  <td className="p-2 tabular-nums">{v.stock_reserved}</td>
                  <td className="p-2">
                    <div className="flex flex-wrap gap-1">
                      <button type="button" className={button} disabled={!!edit} onClick={() => this.setState({ edit: { kind: 'price', variant: v } })}>
                        Cập nhật giá
                      </button>
                      <button type="button" className={button} disabled={!!edit} onClick={() => this.setState({ edit: { kind: 'stock', variant: v } })}>
                        Điều chỉnh tồn
                      </button>
                      <button type="button" className={button} disabled={!!edit} onClick={() => this.setState({ edit: { kind: 'characteristics', variant: v } })}>
                        Sửa đặc tính SKU
                      </button>
                      <button type="button" className={button} onClick={() => void this.loadHistory(v.id)}>
                        {historyVariantId === v.id && history ? 'Ẩn lịch sử' : 'Xem lịch sử giá/tồn'}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {historyLoading && <p className="text-xs text-bm-text-muted">Đang tải lịch sử giá và tồn kho…</p>}
        {historyError && <p role="alert" className="text-xs text-bm-sale">{historyError}</p>}
        {history && (
          <div className="rounded-xl border border-bm-border bg-bm-bg-soft p-3 space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <strong className="text-bm-text">Sổ lịch sử giá & tồn kho — SKU {history.variant.sku}</strong>
              <button type="button" className="text-bm-primary font-semibold hover:underline" onClick={() => this.setState({ history: undefined, historyVariantId: undefined })}>
                Đóng
              </button>
            </div>
            <div className="grid gap-3 md:grid-cols-2">
              <div className="bg-white rounded-lg p-2.5 border border-bm-border space-y-1.5">
                <h4 className="font-bold text-bm-text">Lịch sử thay đổi giá ({history.price_history.length})</h4>
                {history.price_history.length === 0 ? (
                  <p className="text-bm-text-muted">Chưa có biến động giá.</p>
                ) : (
                  <ul className="divide-y divide-bm-border tabular-nums">
                    {history.price_history.map(ph => {
                      const delta = ph.price_change ?? (ph.new_price - ph.old_price);
                      return (
                        <li key={ph.id} className="py-1.5">
                          <span className="text-bm-text-muted">{formatVnDateTime(ph.created_at)}: </span>
                          {formatVND(ph.old_price)} → <strong className="text-bm-text">{formatVND(ph.new_price)}</strong>
                          {delta !== 0 && (
                            <span className={`ml-1.5 font-semibold ${delta > 0 ? 'text-bm-sale' : 'text-emerald-700'}`}>
                              ({delta > 0 ? `+${formatVND(delta)}` : `-${formatVND(Math.abs(delta))}`})
                            </span>
                          )}
                          {(ph.old_original_price !== ph.new_original_price) && (
                            <span className="text-bm-text-muted"> (Giá gốc: {ph.old_original_price ? formatVND(ph.old_original_price) : '—'} → {ph.new_original_price ? formatVND(ph.new_original_price) : '—'})</span>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
              <div className="bg-white rounded-lg p-2.5 border border-bm-border space-y-1.5">
                <h4 className="font-bold text-bm-text">Sổ biến động tồn kho ({history.inventory_history.length})</h4>
                {history.inventory_history.length === 0 ? (
                  <p className="text-bm-text-muted">Chưa có biến động tồn kho.</p>
                ) : (
                  <ul className="divide-y divide-bm-border tabular-nums">
                    {history.inventory_history.map(ia => (
                      <li key={ia.id} className="py-1.5">
                        <span className="text-bm-text-muted">{formatVnDateTime(ia.created_at)}: </span>
                        <strong>
                          Khả dụng {ia.delta_available >= 0 ? `+${ia.delta_available}` : ia.delta_available}
                          {ia.delta_reserved !== 0 ? ` · Giữ chỗ ${ia.delta_reserved >= 0 ? `+${ia.delta_reserved}` : ia.delta_reserved}` : ''}
                        </strong>
                        <span className="block text-bm-text-muted">{ia.reason} ({ia.reference_type})</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </div>
        )}

        {edit && (edit.kind === 'product' ? (
          <ProductEditor {...this.props} close={this.close} />
        ) : (
          <form className="space-y-3 bg-bm-bg-soft p-3 rounded-lg" onSubmit={e => this.saveVariant(e, edit)}>
            <h4 className="font-bold text-xs">
              {'variant' in edit ? `SKU ${edit.variant.sku}` : 'Thêm phân loại mới'}
            </h4>
            {edit.kind === 'stock' ? (
              <div className={grid}>
                <label className="text-xs font-medium">Số lượng tăng (+) hoặc giảm (−)
                  <input className={input} type="number" name="delta" required min={-10000} max={10000} />
                </label>
                <label className="text-xs font-medium">Lý do điều chỉnh
                  <input className={input} name="reason" required minLength={3} maxLength={255} placeholder="VD: Nhập thêm lô hàng mới" />
                </label>
              </div>
            ) : (
              <VariantFields
                variant={'variant' in edit ? edit.variant : undefined}
                mode={edit.kind === 'add' ? 'create' : edit.kind}
              />
            )}
            <div className="flex gap-2">
              <button className={primary}>
                {edit.kind === 'stock' ? 'Lưu tồn kho' : edit.kind === 'price' ? 'Lưu giá bán' : 'Lưu phân loại'}
              </button>
              <button className={button} type="button" onClick={this.close}>Hủy</button>
            </div>
          </form>
        ))}
      </article>
    );
  }
}

export class SellerCatalog extends Component<SellerProps & { statuses: Record<string, string> }> {
  state = { creating: false };
  close = () => this.setState({ creating: false });

  render() {
    const {
      categories, productTypes, products, statuses, change,
      query, setQuery, statusFilter, setStatusFilter, focusId,
    } = this.props;
    const term = query.trim().toLowerCase();
    const filtered = products.filter(p =>
      (!statusFilter || p.status === statusFilter) &&
      (!term || [p.name, p.brand, ...p.variants.map(v => v.sku)].some(s => s.toLowerCase().includes(term)))
    );

    return (
      <div className="space-y-3">
        <div className="bm-card p-3 flex flex-wrap items-center justify-between gap-2">
          <input
            className={input + ' flex-1 min-w-[200px]'}
            aria-label="Tìm sản phẩm"
            placeholder="Tìm theo tên sản phẩm, thương hiệu hoặc SKU"
            value={query}
            onChange={e => setQuery(e.target.value)}
          />
          <select
            className={input + ' w-auto'}
            aria-label="Lọc trạng thái sản phẩm"
            value={statusFilter}
            onChange={e => setStatusFilter(e.target.value)}
          >
            <option value="">Tất cả trạng thái</option>
            {Object.entries(statuses).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          <button
            type="button"
            className={primary + ' shrink-0'}
            disabled={this.state.creating}
            onClick={() => this.setState({ creating: true })}
          >
            Thêm sản phẩm
          </button>
        </div>

        {this.state.creating && (
          <ProductEditor categories={categories} productTypes={productTypes} change={change} close={this.close} />
        )}

        <h2 className="font-bold text-sm">Danh sách sản phẩm ({filtered.length})</h2>
        {!filtered.length && <p className="text-xs text-bm-text-muted">Không có sản phẩm phù hợp.</p>}
        {filtered.map(p => (
          <ProductRow
            key={p.id}
            product={p}
            categories={categories}
            productTypes={productTypes}
            change={change}
            status={statuses[p.status] ?? p.status}
            highlighted={focusId === String(p.id)}
          />
        ))}
      </div>
    );
  }
}

function defaultEndDateTime(): string {
  const d = new Date(Date.now() + 30 * 86400_000);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export class SellerVouchers extends Component<SellerProps> {
  state = {
    creating: false,
    discountType: 'percent' as 'percent' | 'fixed',
  };

  createVoucher(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    const startsRaw = String(data.get('starts_at') ?? '').trim();
    const endsRaw = String(data.get('ends_at') ?? '').trim();
    const maxDiscRaw = String(data.get('max_discount_amount') ?? '').trim();

    this.props.change.mutate({
      path: 'seller/vouchers',
      method: 'POST',
      body: {
        code: String(data.get('code') ?? '').trim().toUpperCase(),
        title: String(data.get('title') ?? '').trim(),
        discount_type: this.state.discountType,
        discount_value: Number(data.get('discount_value')),
        min_order_amount: Number(data.get('min_order_amount') || 0),
        max_discount_amount: maxDiscRaw ? Number(maxDiscRaw) : null,
        usage_limit_total: Number(data.get('usage_limit_total') || 100),
        usage_limit_per_user: Number(data.get('usage_limit_per_user') || 1),
        starts_at: startsRaw ? new Date(startsRaw).toISOString() : null,
        ends_at: new Date(endsRaw).toISOString(),
        is_active: true,
      },
      message: 'Đã tạo mã giảm giá cho gian hàng.',
      done: () => {
        form.reset();
        this.setState({ creating: false });
      },
    });
  }

  render() {
    const { vouchers, change, query, setQuery, statusFilter, setStatusFilter, focusId } = this.props;
    const term = query.trim().toLowerCase();
    const filtered = vouchers.filter((v: Voucher) => {
      if (statusFilter === 'active' && !v.is_active) return false;
      if (statusFilter === 'inactive' && v.is_active) return false;
      if (!term) return true;
      return v.code.toLowerCase().includes(term) || v.title.toLowerCase().includes(term);
    });

    return (
      <div className="space-y-3">
        <div className="bm-card p-3 flex flex-wrap items-center justify-between gap-2">
          <input
            className={input + ' flex-1 min-w-[200px]'}
            aria-label="Tìm voucher"
            placeholder="Tìm theo mã hoặc tên chương trình"
            value={query}
            onChange={e => setQuery(e.target.value)}
          />
          <select
            className={input + ' w-auto'}
            aria-label="Trạng thái voucher"
            value={statusFilter}
            onChange={e => setStatusFilter(e.target.value)}
          >
            <option value="">Tất cả trạng thái</option>
            <option value="active">Đang kích hoạt</option>
            <option value="inactive">Đang tạm tắt</option>
          </select>
          <button
            type="button"
            className={primary + ' shrink-0'}
            onClick={() => this.setState({ creating: !this.state.creating })}
          >
            {this.state.creating ? 'Đóng biểu mẫu' : 'Tạo voucher mới'}
          </button>
        </div>

        {this.state.creating && (
          <form className="bm-card p-4 space-y-3" onSubmit={e => this.createVoucher(e)}>
            <h2 className="font-bold text-base">Tạo mã giảm giá gian hàng</h2>
            <div className={grid}>
              <label className="text-xs font-medium">Mã voucher (in hoa, 3–40 ký tự)
                <input className={input + ' uppercase'} required minLength={3} maxLength={40} name="code" placeholder="VD: BANG10" />
              </label>
              <label className="text-xs font-medium">Tên chương trình ưu đãi
                <input className={input} maxLength={160} name="title" placeholder="VD: Giảm 10% đơn từ 200K" />
              </label>
              <label className="text-xs font-medium">Loại giảm giá
                <select
                  className={input}
                  value={this.state.discountType}
                  onChange={e => this.setState({ discountType: e.target.value as 'percent' | 'fixed' })}
                >
                  <option value="percent">Giảm theo phần trăm (%)</option>
                  <option value="fixed">Giảm số tiền cố định (₫)</option>
                </select>
              </label>
              <label className="text-xs font-medium">
                {this.state.discountType === 'percent' ? 'Mức giảm (% từ 1 đến 90)' : 'Số tiền giảm (₫)'}
                <input
                  type="number"
                  required
                  className={input}
                  min={1}
                  max={this.state.discountType === 'percent' ? 90 : 500000000}
                  name="discount_value"
                />
              </label>
              <label className="text-xs font-medium">Đơn tối thiểu (₫)
                <input type="number" className={input} min={0} max={500000000} name="min_order_amount" defaultValue={0} />
              </label>
              <label className="text-xs font-medium">Giảm tối đa (₫, tùy chọn)
                <input type="number" className={input} min={1000} max={500000000} name="max_discount_amount" placeholder="Không giới hạn nếu bỏ trống" />
              </label>
              <label className="text-xs font-medium">Tổng lượt sử dụng
                <input type="number" required className={input} min={1} max={100000} name="usage_limit_total" defaultValue={100} />
              </label>
              <label className="text-xs font-medium">Giới hạn lượt / khách
                <input type="number" required className={input} min={1} max={100} name="usage_limit_per_user" defaultValue={1} />
              </label>
              <label className="text-xs font-medium">Bắt đầu từ (để trống = ngay lập tức)
                <input type="datetime-local" className={input} name="starts_at" />
              </label>
              <label className="text-xs font-medium">Kết thúc lúc
                <input type="datetime-local" required className={input} name="ends_at" defaultValue={defaultEndDateTime()} />
              </label>
            </div>
            <div className="flex gap-2">
              <button className={primary}>Lưu voucher</button>
              <button type="button" className={button} onClick={() => this.setState({ creating: false })}>Hủy</button>
            </div>
          </form>
        )}

        <div className="space-y-2">
          <h2 className="font-bold text-sm">Danh sách voucher ({filtered.length})</h2>
          {!filtered.length && <p className="text-xs text-bm-text-muted">Gian hàng chưa có mã giảm giá phù hợp.</p>}
          {filtered.map(v => (
            <article
              key={v.id}
              className={`bm-card p-4 flex flex-wrap items-center justify-between gap-3 text-xs ${focusId === String(v.id) ? 'border-bm-primary ring-2 ring-bm-primary/20' : ''}`}
            >
              <div className="space-y-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <strong className="font-mono text-sm text-bm-primary">{v.code}</strong>
                  <span className="font-semibold text-bm-text">{v.title}</span>
                  <span className={`px-2 py-0.5 rounded-full border font-semibold ${v.is_active ? 'bg-emerald-50 text-emerald-800 border-emerald-200' : 'bg-slate-100 text-slate-600 border-slate-200'}`}>
                    {v.is_active ? 'Đang kích hoạt' : 'Đang tạm tắt'}
                  </span>
                </div>
                <p className="text-bm-text-muted tabular-nums">
                  Mức giảm: <strong className="text-bm-text">{v.discount_type === 'percent' ? `${v.discount_value}%` : formatVND(v.discount_value)}</strong>
                  {v.max_discount_amount ? ` (tối đa ${formatVND(v.max_discount_amount)})` : ''}
                  {' · '}Đơn tối thiểu: {formatVND(v.min_order_amount)}
                  {' · '}Đã dùng: {v.used_count} / {v.usage_limit_total} (tối đa {v.usage_limit_per_user}/khách)
                </p>
                <p className="text-bm-text-muted">
                  Hiệu lực: {formatVnDateTime(v.starts_at)} → {formatVnDateTime(v.ends_at)}
                </p>
              </div>
              <button
                type="button"
                className={button}
                onClick={() => change.mutate({
                  path: `seller/vouchers/${v.id}`,
                  method: 'PATCH',
                  body: { is_active: !v.is_active },
                  message: v.is_active ? `Đã tạm tắt voucher ${v.code}.` : `Đã kích hoạt lại voucher ${v.code}.`,
                })}
              >
                {v.is_active ? 'Tạm tắt' : 'Kích hoạt'}
              </button>
            </article>
          ))}
        </div>
      </div>
    );
  }
}
