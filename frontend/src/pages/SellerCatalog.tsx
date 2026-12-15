import { Component, type FormEvent } from 'react';
import { catalogImage } from '@/lib/catalogImage';
import { uploadImageFile } from '@/lib/api';
import { formatVND } from '@/lib/format';
import type { ProductDetail, ProductVariant, Shop } from '@/types/api';
import type { SellerProps } from './SellerPortalPage';

const input = 'block w-full min-w-0 rounded-lg border border-bm-border p-2 bg-white';
const grid = 'grid gap-3 sm:grid-cols-2';
const primary = 'bm-btn-primary px-4 py-2 rounded-lg text-xs font-semibold disabled:opacity-50';
const button = 'border border-bm-border rounded-lg px-3 py-2 text-xs font-semibold hover:bg-bm-bg-soft';
type Actions = Pick<SellerProps, 'change'>;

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
        <h2 className="font-bold">Hồ sơ gian hàng</h2>
        {shop.rejection_reason && <p className="text-bm-sale">Lý do từ chối: {shop.rejection_reason}</p>}
        <div className={grid}>
          <label>Tên gian hàng<input className={input} required minLength={2} maxLength={150} name="name" defaultValue={shop.name} /></label>
          <label>Tỉnh / Thành phố<input className={input} required minLength={2} maxLength={100} name="city" defaultValue={shop.city} /></label>
        </div>
        <label className="block">Giới thiệu<textarea className={input} maxLength={2000} name="description" defaultValue={shop.description ?? ''} /></label>
        <button className={primary}>{resubmit ? 'Gửi lại hồ sơ xét duyệt' : 'Lưu hồ sơ'}</button>
      </form>
    );
  }
}

class VariantFields extends Component<{ variant?: ProductVariant }> {
  render() {
    const v = this.props.variant;
    return (
      <div className={grid}>
        {!v && <label>Mã SKU<input className={input} required name="sku" minLength={2} maxLength={80} /></label>}
        <label>Tên phân loại<input className={input} required name="name" maxLength={120} defaultValue={v?.name} placeholder="Ví dụ: Xanh, cỡ M" /></label>
        <label>Giá bán (₫)<input type="number" required className={input} min={1000} max={500000000} name="price" defaultValue={v?.price} /></label>
        <label>Giá gốc (₫, nếu có)<input type="number" className={input} min={1000} max={500000000} name="original_price" defaultValue={v?.original_price ?? ''} /></label>
        {v ? <label><input type="checkbox" name="is_active" defaultChecked={v.is_active} /> Đang bán</label>
          : <label>Tồn kho ban đầu<input type="number" required className={input} min={0} max={100000} name="stock_available" defaultValue={0} /></label>}
      </div>
    );
  }
}

interface EditorProps extends Actions, Pick<SellerProps, 'categories'> {
  product?: ProductDetail;
  close: () => void;
}

class ProductEditor extends Component<EditorProps> {
  state = {
    images: this.props.product?.images.map(i => i.url) ?? [],
    uploading: false, error: '', variantIds: [1],
  };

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
    const { product, change, close } = this.props;
    const data = new FormData(e.currentTarget);
    const originals = data.getAll('original_price');
    const prices = data.getAll('price');
    const stocks = data.getAll('stock_available');
    const names = data.getAll('name');
    change.mutate({
      path: product ? 'seller/products/' + product.id : 'seller/products',
      method: product ? 'PUT' : 'POST', done: close,
      message: 'Đã gửi sản phẩm để xét duyệt.',
      body: {
        name: data.get('product_name'), brand: data.get('brand') || 'Không thương hiệu',
        category_id: Number(data.get('category_id')), short_description: data.get('short_description'),
        description: data.get('description'), image_urls: this.state.images,
        variants: product ? undefined : data.getAll('sku').map((sku, i) => ({
          sku, name: names[i], price: Number(prices[i]), original_price: Number(originals[i]) || null,
          stock_available: Number(stocks[i]), is_default: i === 0,
        })),
      },
    });
  }

  render() {
    const { product: p, close, categories } = this.props;
    const { images, uploading, error, variantIds } = this.state;
    return (
      <form className="bm-card p-4 space-y-3" onSubmit={e => this.save(e)}>
        <h3 className="font-bold">{p ? 'Chỉnh sửa sản phẩm' : 'Tạo sản phẩm mới'}</h3>
        <div className={grid}>
          <label>Tên sản phẩm<input className={input} required name="product_name" minLength={3} maxLength={255} defaultValue={p?.name} /></label>
          <label>Thương hiệu<input className={input} name="brand" maxLength={100} defaultValue={p?.brand} /></label>
          <label>Danh mục<select className={input} name="category_id" required defaultValue={p?.category_id ?? ''}>
            <option value="">Chọn danh mục</option>
            {categories.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select></label>
          <label>Mô tả ngắn<input className={input} name="short_description" maxLength={500} defaultValue={p?.short_description} /></label>
        </div>
        <label className="block">Mô tả chi tiết<textarea className={input} name="description" maxLength={10000} defaultValue={p?.description} /></label>
        <label className="block">Ảnh sản phẩm (1–10 ảnh, ảnh đầu là ảnh bìa)
          <input type="file" className={input} disabled={uploading || images.length >= 10} accept="image/jpeg,image/png,image/webp"
            onChange={e => {
              const file = e.target.files?.[0];
              if (file) void this.upload(file);
              e.target.value = '';
            }} />
        </label>
        {uploading && <p>Đang tải ảnh…</p>}
        {error && <p role="alert" className="text-bm-sale">{error}</p>}
        <div className="flex flex-wrap gap-2">{images.map((url, i) => (
          <button key={url + i} type="button" disabled={uploading} className={button}
            onClick={() => this.setState({ images: images.filter((_, j) => j !== i) })}>
            <img className="size-16 object-cover" src={catalogImage(url)} alt="" />Gỡ ảnh {i + 1}
          </button>
        ))}</div>
        {!p && <>
          {variantIds.map((id, i) => <fieldset className="rounded-xl bg-bm-bg-soft p-3" key={id}>
            <legend>Phân loại {i + 1}</legend>
            <VariantFields />
            {variantIds.length > 1 && <button className={button} type="button" onClick={() =>
              this.setState({ variantIds: variantIds.filter(x => x !== id) })}>Bỏ phân loại</button>}
          </fieldset>)}
          <button className={button} type="button" disabled={variantIds.length >= 30} onClick={() =>
            this.setState({ variantIds: [...variantIds, Math.max(...variantIds) + 1] })}>Thêm phân loại</button>
        </>}
        <p className="text-xs">Sản phẩm chỉ hiển thị sau khi được duyệt.</p>
        <div className="flex gap-2">
          <button className={primary} disabled={uploading || !images.length}>{p ? 'Lưu và gửi duyệt lại' : 'Tạo sản phẩm'}</button>
          <button className={button} type="button" onClick={close}>Hủy</button>
        </div>
      </form>
    );
  }
}

type Edit = { kind: 'product' } | { kind: 'add' } | { kind: 'variant' | 'stock'; variant: ProductVariant };

class ProductRow extends Component<Omit<EditorProps, 'close'> & { product: ProductDetail; status: string }, { edit?: Edit }> {
  state: { edit?: Edit } = {};
  close = () => this.setState({ edit: undefined });

  saveVariant(e: FormEvent<HTMLFormElement>, edit: Edit) {
    e.preventDefault();
    const { product, change } = this.props;
    const data = new FormData(e.currentTarget);
    if (edit.kind === 'stock') {
      change.mutate({
        path: 'seller/variants/' + edit.variant.id + '/stock',
        body: { delta: Number(data.get('delta')), reason: data.get('reason') },
        message: 'Đã cập nhật tồn kho và lưu lịch sử điều chỉnh.', done: this.close,
      });
    } else if (edit.kind === 'add' || edit.kind === 'variant') {
      change.mutate({
        path: edit.kind === 'add' ? 'seller/products/' + product.id + '/variants' : 'seller/variants/' + edit.variant.id,
        method: edit.kind === 'add' ? 'POST' : 'PUT',
        body: {
          name: data.get('name'), price: Number(data.get('price')), original_price: Number(data.get('original_price')) || null,
          ...(edit.kind === 'add' ? { sku: data.get('sku'), stock_available: Number(data.get('stock_available')) }
            : { is_active: data.has('is_active') }),
        },
        message: 'Đã lưu phân loại.', done: this.close,
      });
    }
  }

  render() {
    const { product: p, status, change } = this.props;
    const { edit } = this.state;
    return (
      <article className="bm-card p-4 space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          {p.thumbnail_url && <img className="size-14 rounded-lg object-cover" src={catalogImage(p.thumbnail_url)} alt="" />}
          <div className="mr-auto"><h3 className="font-bold">{p.name}</h3>{p.category_name} · {status}</div>
          {!edit && <>
            <button className={button} onClick={() => this.setState({ edit: { kind: 'product' } })}>
              {p.status === 'inactive' ? 'Mở bán lại qua xét duyệt' : 'Sửa sản phẩm'}
            </button>
            {p.status === 'approved' && <button className={button} onClick={() => {
              if (window.confirm('Ẩn sản phẩm này? Khi mở bán lại cần gửi duyệt lại.')) {
                change.mutate({ path: 'seller/products/' + p.id, method: 'DELETE', message: 'Đã ẩn sản phẩm.' });
              }
            }}>Ẩn sản phẩm</button>}
            <button className={button} disabled={p.variants.length >= 30} onClick={() => this.setState({ edit: { kind: 'add' } })}>Thêm phân loại</button>
          </>}
        </div>
        {p.rejection_reason && <p className="text-bm-sale">Lý do từ chối: {p.rejection_reason}</p>}
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead><tr>{['SKU', 'Phân loại', 'Giá bán', 'Khả dụng', 'Đang giữ', 'Thao tác'].map(t => <th key={t} className="p-2">{t}</th>)}</tr></thead>
            <tbody>{p.variants.map(v => <tr key={v.id} className="border-t border-bm-border">
              <td className="p-2">{v.sku}</td><td>{v.name} {!v.is_active && '(Đã tắt)'}</td>
              <td>{formatVND(v.price)}</td><td>{v.stock_available}</td><td>{v.stock_reserved}</td>
              <td className="flex flex-wrap gap-1 py-1">
                <button className={button} disabled={!!edit} onClick={() => this.setState({ edit: { kind: 'variant', variant: v } })}>Sửa giá / phân loại</button>
                <button className={button} disabled={!!edit} onClick={() => this.setState({ edit: { kind: 'stock', variant: v } })}>Điều chỉnh tồn</button>
              </td>
            </tr>)}</tbody>
          </table>
        </div>
        {edit && (edit.kind === 'product' ? <ProductEditor {...this.props} close={this.close} /> : (
          <form className="space-y-3 bg-bm-bg-soft p-3 rounded-lg" onSubmit={e => this.saveVariant(e, edit)}>
            <h4 className="font-bold">{'variant' in edit ? 'SKU ' + edit.variant.sku : 'Thêm phân loại'}</h4>
            {edit.kind === 'stock' ? <div className={grid}>
              <label>Số lượng tăng (+) hoặc giảm (−)<input className={input} type="number" name="delta" required min={-10000} max={10000} /></label>
              <label>Lý do điều chỉnh<input className={input} name="reason" required minLength={3} maxLength={255} /></label>
            </div> : <VariantFields variant={edit.kind === 'variant' ? edit.variant : undefined} />}
            <div className="flex gap-2">
              <button className={primary}>{edit.kind === 'stock' ? 'Lưu tồn kho' : 'Lưu phân loại'}</button>
              <button className={button} type="button" onClick={this.close}>Hủy</button>
            </div>
          </form>
        ))}
      </article>
    );
  }
}

export class SellerCatalog extends Component<SellerProps & { statuses: Record<string, string> }> {
  state = { creating: false, search: '' };
  close = () => this.setState({ creating: false });
  render() {
    const { categories, products, statuses, change } = this.props;
    const term = this.state.search.trim().toLowerCase();
    const filtered = products.filter(p => [p.name, ...p.variants.map(v => v.sku)].some(s => s.toLowerCase().includes(term)));
    return (
      <div className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <input className={input} aria-label="Tìm sản phẩm" placeholder="Tìm theo tên hoặc SKU" value={this.state.search}
            onChange={e => this.setState({ search: e.target.value })} />
          <button className={primary + ' shrink-0'} disabled={this.state.creating}
            onClick={() => this.setState({ creating: true })}>Thêm sản phẩm</button>
        </div>
        {this.state.creating && <ProductEditor categories={categories} change={change} close={this.close} />}
        <h2 className="font-bold">Danh sách sản phẩm ({filtered.length})</h2>
        {filtered.map(p => <ProductRow key={p.id} product={p} categories={categories} change={change}
          status={statuses[p.status] ?? p.status} />)}
      </div>
    );
  }
}
