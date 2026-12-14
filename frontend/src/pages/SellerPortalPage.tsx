import { catalogImage } from '@/lib/catalogImage';
import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Box, ClipboardList, LayoutDashboard, Plus, RotateCcw, Store, Upload } from 'lucide-react';
import { apiRequest, ApiError, uploadImageFile } from '@/lib/api';
import { formatVND, formatVnDateTime, ORDER_STATUS_LABELS } from '@/lib/format';
import type { Category, ProductDetail, ReturnRequest } from '@/types/api';
import { DeliveryChart } from '@/components/DeliveryChart';
import { PortalOrders } from '@/components/PortalOrders';
import { ErrorState, LoadingState } from '@/components/StateViews';

export function SellerPortalPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<'overview' | 'products' | 'orders' | 'returns'>('overview');
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  // Create product form state
  const [showCreate, setShowCreate] = useState(false);
  const [pName, setPName] = useState('');
  const [pBrand, setPBrand] = useState('');
  const [pCatId, setPCatId] = useState<number>(1);
  const [pShort, setPShort] = useState('');
  const [pDesc, setPDesc] = useState('');
  const [pImages, setPImages] = useState<string[]>([]);
  const [vSku, setVSku] = useState('');
  const [vName, setVName] = useState('Mặc định');
  const [vPrice, setVPrice] = useState('250000');
  const [vStock, setVStock] = useState('10');

  // Stock adjustment modal inline
  const [stockEdit, setStockEdit] = useState<{ variantId: number; sku: string; delta: string; reason: string } | null>(null);
  // Return response inline
  const [retReply, setRetReply] = useState<Record<number, string>>({});

  const { data: overview, isLoading: loadingOv, isError, refetch } = useQuery({
    queryKey: ['seller', 'overview'],
    queryFn: () => apiRequest<Record<string, any>>('/api/v1/seller/overview'),
  });

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => apiRequest<Category[]>('/api/v1/categories'),
  });

  const { data: products = [] } = useQuery({
    queryKey: ['seller', 'products'],
    queryFn: () => apiRequest<ProductDetail[]>('/api/v1/seller/products'),
    enabled: tab === 'products',
  });

  const { data: returns = [] } = useQuery({
    queryKey: ['seller', 'returns'],
    queryFn: () => apiRequest<ReturnRequest[]>('/api/v1/seller/returns'),
    enabled: tab === 'returns',
  });

  const createProdMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/seller/products', {
        method: 'POST',
        body: JSON.stringify({
          category_id: pCatId,
          name: pName,
          brand: pBrand || 'Không thương hiệu',
          short_description: pShort,
          description: pDesc,
          specs: { 'Nguồn gốc': 'Gian hàng Băng Market' },
          image_urls: pImages.length > 0 ? pImages : ['/static/catalog/banners/hero-side-1.jpg'],
          variants: [
            {
              sku: vSku,
              name: vName,
              attributes: {},
              price: Number(vPrice),
              stock_available: Number(vStock),
              is_default: true,
            },
          ],
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['seller', 'products'] });
      qc.invalidateQueries({ queryKey: ['seller', 'overview'] });
      setShowCreate(false);
      setPName('');
      setVSku('');
      setPImages([]);
      setMsg('Đã tạo sản phẩm mới (trạng thái Chờ Admin duyệt).');
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Lỗi tạo sản phẩm.'),
  });

  const stockMut = useMutation({
    mutationFn: (payload: { variantId: number; delta: number; reason: string }) =>
      apiRequest(`/api/v1/seller/variants/${payload.variantId}/stock`, {
        method: 'POST',
        body: JSON.stringify({ delta: payload.delta, reason: payload.reason }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['seller', 'products'] });
      setStockEdit(null);
      setMsg('Đã cập nhật tồn kho và lưu lịch sử điều chỉnh.');
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Lỗi điều chỉnh tồn kho.'),
  });

  const orderActionMut = useMutation({
    mutationFn: ({ id, action }: { id: number; action: 'confirm' | 'pack' | 'handover' }) =>
      apiRequest(`/api/v1/seller/orders/${id}/${action}`, { method: 'POST' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['seller', 'orders'] });
      qc.invalidateQueries({ queryKey: ['seller', 'products'] });
      qc.invalidateQueries({ queryKey: ['seller', 'overview'] });
      setMsg('Đã cập nhật trạng thái xử lý đơn hàng.');
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Không thể chuyển trạng thái đơn.'),
  });

  const respondReturnMut = useMutation({
    mutationFn: ({ id, response }: { id: number; response: string }) =>
      apiRequest(`/api/v1/seller/returns/${id}/respond`, {
        method: 'POST',
        body: JSON.stringify({ response }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['seller', 'returns'] });
      setMsg('Đã gửi phản hồi yêu cầu trả hàng.');
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Lỗi gửi phản hồi.'),
  });

  const handleUploadProductImg = async (file: File | null) => {
    if (!file) return;
    try {
      const url = await uploadImageFile(file, 'products');
      setPImages((prev) => [...prev, url]);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : 'Lỗi tải ảnh.');
    }
  };

  if (isError) return <ErrorState onRetry={() => refetch()} />;
  if (loadingOv) return <div className="bm-container px-4 py-6"><LoadingState /></div>;

  return (
    <div className="bm-container px-3 sm:px-4 py-5 space-y-4">
      <div className="portal-heading">
        <div>
          <h1 className="text-xl font-bold text-bm-text flex items-center gap-2">
            <Store className="h-5 w-5 text-bm-primary" />
            {overview?.shop_name}
          </h1>
          <p className="text-xs text-bm-text-muted mt-0.5">
            Trạng thái gian hàng:{' '}
            <strong className={overview?.shop_status === 'approved' ? 'text-emerald-700' : 'text-amber-700'}>
              {overview?.shop_status === 'approved' ? 'Đã duyệt' : overview?.shop_status === 'pending' ? 'Chờ duyệt' : 'Chưa được duyệt'}
            </strong>
          </p>
        </div>
        <div className="portal-tabs">
          {[
            { id: 'overview', label: 'Tổng quan', icon: LayoutDashboard },
            { id: 'products', label: 'Sản phẩm và tồn kho', icon: Box },
            { id: 'orders', label: 'Đơn hàng', icon: ClipboardList },
            { id: 'returns', label: 'Trả hàng', icon: RotateCcw },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                aria-pressed={tab === t.id}
                onClick={() => setTab(t.id as typeof tab)}

              >
                <Icon className="h-4 w-4" />
                {t.label}
              </button>
            );
          })}
        </div>
      </div>

      {msg && <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800">{msg}</div>}
      {err && <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-bm-sale">{err}</div>}

      {tab === 'overview' && overview && (
        <div className="portal-stats">
          {[
            { label: 'Sản phẩm đã duyệt', val: `${overview.approved_products} / ${overview.total_products}` },
            { label: 'Đơn chờ xử lý', val: overview.pending_orders },
            { label: 'Doanh thu đã giao', val: formatVND(overview.delivered_revenue) },
            { label: 'Tiền đã quyết toán', val: formatVND(overview.settled_payout) },
          ].map((c) => (
            <div key={c.label} className="bm-card p-4">
              <p className="text-xs text-bm-text-muted">{c.label}</p>
              <p className="text-xl font-bold text-bm-text mt-1">{c.val}</p>
            </div>
          ))}
        </div>
      )}

      {tab === 'overview' && <DeliveryChart role="seller" />}

      {tab === 'products' && (
        <div className="space-y-4">
          <div className="flex justify-between items-center">
            <h2 className="text-base font-bold text-bm-text">Danh sách sản phẩm ({products.length})</h2>
            <button
              type="button"
              onClick={() => setShowCreate((s) => !s)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bm-btn-primary cursor-pointer"
            >
              <Plus className="h-4 w-4" /> Thêm sản phẩm
            </button>
          </div>

          {showCreate && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                createProdMut.mutate();
              }}
              className="bm-card p-5 space-y-3"
            >
              <h3 className="text-sm font-bold text-bm-text">Tạo sản phẩm mới (Gửi Admin duyệt)</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
                <input required placeholder="Tên sản phẩm" value={pName} onChange={(e) => setPName(e.target.value)} className="rounded-lg border border-bm-border px-3 py-2" />
                <input placeholder="Thương hiệu" value={pBrand} onChange={(e) => setPBrand(e.target.value)} className="rounded-lg border border-bm-border px-3 py-2" />
                <select value={pCatId} onChange={(e) => setPCatId(Number(e.target.value))} className="rounded-lg border border-bm-border px-3 py-2 bg-white">
                  {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
                <input required placeholder="SKU phân loại (VD: SP-001)" value={vSku} onChange={(e) => setVSku(e.target.value)} className="rounded-lg border border-bm-border px-3 py-2" />
                <input required placeholder="Tên phân loại" value={vName} onChange={(e) => setVName(e.target.value)} className="rounded-lg border border-bm-border px-3 py-2" />
                <input required type="number" min={1000} placeholder="Giá bán (VND)" value={vPrice} onChange={(e) => setVPrice(e.target.value)} className="rounded-lg border border-bm-border px-3 py-2" />
                <input required type="number" min={0} placeholder="Tồn kho ban đầu" value={vStock} onChange={(e) => setVStock(e.target.value)} className="rounded-lg border border-bm-border px-3 py-2" />
                <input placeholder="Mô tả ngắn" value={pShort} onChange={(e) => setPShort(e.target.value)} className="rounded-lg border border-bm-border px-3 py-2" />
              </div>
              <textarea rows={2} placeholder="Mô tả chi tiết sản phẩm" value={pDesc} onChange={(e) => setPDesc(e.target.value)} className="w-full rounded-lg border border-bm-border px-3 py-2 text-sm" />
              <div className="flex items-center gap-3 flex-wrap">
                <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-bm-border text-xs font-medium bg-bm-bg cursor-pointer">
                  <Upload className="h-3.5 w-3.5 text-bm-primary" /> Tải ảnh sản phẩm
                  <input type="file" accept="image/jpeg,image/png,image/webp" className="hidden" onChange={(e) => handleUploadProductImg(e.target.files?.[0] || null)} />
                </label>
                {pImages.map((u) => <img key={u} src={u} alt="" className="w-12 h-12 rounded-lg object-cover border" />)}
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setShowCreate(false)} className="px-4 py-2 rounded-lg text-xs border border-bm-border cursor-pointer">Hủy</button>
                <button type="submit" disabled={createProdMut.isPending} className="px-4 py-2 rounded-lg text-xs font-semibold bm-btn-primary cursor-pointer">Tạo sản phẩm</button>
              </div>
            </form>
          )}

          {stockEdit && (
            <div className="bm-card p-4 border-bm-primary space-y-2.5">
              <p className="text-xs font-bold text-bm-primary">Điều chỉnh tồn kho riêng cho SKU {stockEdit.sku}</p>
              <div className="flex flex-wrap gap-2">
                <input
                  type="number"
                  id="stock-delta" aria-label="Số lượng điều chỉnh" placeholder="Số lượng (+/-)"
                  value={stockEdit.delta}
                  onChange={(e) => setStockEdit({ ...stockEdit, delta: e.target.value })}
                  className="w-36 rounded-lg border border-bm-border px-3 py-1.5 text-xs"
                />
                <input
                  placeholder="Lý do điều chỉnh tồn (bắt buộc)"
                  value={stockEdit.reason}
                  onChange={(e) => setStockEdit({ ...stockEdit, reason: e.target.value })}
                  className="flex-1 min-w-[200px] rounded-lg border border-bm-border px-3 py-1.5 text-xs"
                />
                <button
                  type="button"
                  disabled={stockMut.isPending || !Number(stockEdit.delta) || stockEdit.reason.trim().length < 3}
                  onClick={() => stockMut.mutate({ variantId: stockEdit.variantId, delta: Number(stockEdit.delta), reason: stockEdit.reason })}
                  className="px-4 py-1.5 rounded-lg text-xs font-semibold bm-btn-primary cursor-pointer"
                >
                  Lưu tồn kho
                </button>
                <button type="button" onClick={() => setStockEdit(null)} className="px-3 py-1.5 rounded-lg text-xs border border-bm-border cursor-pointer">Hủy</button>
              </div>
            </div>
          )}

          <div className="space-y-3">
            {products.map((p) => (
              <div key={p.id} className="bm-card p-4 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <img src={catalogImage(p.thumbnail_url || '')} alt={p.name} className="w-12 h-12 rounded-lg object-cover border" />
                    <div>
                      <p className="text-sm font-bold text-bm-text">{p.name}</p>
                      <p className="text-xs text-bm-text-muted">{p.category_name} • Trạng thái: <strong>{p.status}</strong></p>
                    </div>
                  </div>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="text-left text-bm-text-muted border-b border-[#edf0f4]">
                        <th className="py-1.5">SKU</th>
                        <th>Phân loại</th>
                        <th>Giá</th>
                        <th>Khả dụng</th>
                        <th>Đang giữ</th>
                        <th className="text-right">Thao tác</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#edf0f4]">
                      {p.variants.map((v) => (
                        <tr key={v.id}>
                          <td className="py-2 font-mono">{v.sku}</td>
                          <td>{v.name}</td>
                          <td className="font-semibold">{formatVND(v.price)}</td>
                          <td className="font-semibold text-emerald-700">{v.stock_available}</td>
                          <td className="text-amber-700">{v.stock_reserved}</td>
                          <td className="text-right">
                            <button
                              type="button"
                              onClick={() => {
                                setStockEdit({ variantId: v.id, sku: v.sku, delta: '', reason: '' });
                                requestAnimationFrame(() => document.getElementById('stock-delta')?.focus());
                              }}
                              className="px-2.5 py-1 rounded border border-bm-border hover:bg-bm-bg-soft text-bm-primary font-medium cursor-pointer"
                            >
                              Điều chỉnh tồn
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'orders' && (
        <PortalOrders role="seller">
          {(o) => {
            const st = ORDER_STATUS_LABELS[o.order_status] || { label: o.order_status, cls: 'bg-slate-100' };
            return (
              <div key={o.id} className="bm-card p-4 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div>
                    <span className="font-bold text-sm text-bm-primary">{o.order_code}</span>
                    <span className="text-bm-text-muted ml-2">Khách: {o.customer_name} • {formatVnDateTime(o.created_at)}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className={`px-2.5 py-0.5 rounded-full border font-semibold ${st.cls}`}>{st.label}</span>
                    <span className="font-bold text-bm-text">{formatVND(o.total_amount)}</span>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2 pt-1">
                  <details className="w-full text-sm">
                    <summary className="cursor-pointer text-bm-primary">Sản phẩm và giao nhận</summary>
                    <ul className="divide-y divide-bm-border">
                      {o.items.map(item => (
                        <li key={item.id} className="py-2">{item.quantity} × {item.product_name_snapshot} · {item.variant_name_snapshot} · {item.sku_snapshot}</li>
                      ))}
                    </ul>
                    {['placed', 'confirmed', 'packing', 'handed_over'].includes(o.order_status) && (
                      <p>{Object.values(o.shipping_address).filter(Boolean).join(', ')}</p>
                    )}
                    {o.note && <p>Ghi chú của khách · {o.note}</p>}
                  </details>
                  {o.order_status === 'placed' && (
                    <button
                      type="button"
                      disabled={orderActionMut.isPending} onClick={() => orderActionMut.mutate({ id: o.id, action: 'confirm' })}
                      className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bm-btn-primary cursor-pointer"
                    >
                      Xác nhận đơn
                    </button>
                  )}
                  {o.order_status === 'confirmed' && (
                    <button
                      type="button"
                      disabled={orderActionMut.isPending} onClick={() => orderActionMut.mutate({ id: o.id, action: 'pack' })}
                      className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bm-btn-primary cursor-pointer"
                    >
                      Chuẩn bị / Đóng gói
                    </button>
                  )}
                  {o.order_status === 'packing' && (
                    <button
                      type="button"
                      disabled={orderActionMut.isPending} onClick={() => orderActionMut.mutate({ id: o.id, action: 'handover' })}
                      className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-700 text-white cursor-pointer"
                    >
                      Bàn giao vận chuyển
                    </button>
                  )}
                </div>
              </div>
            );
          }}
        </PortalOrders>
      )}

      {tab === 'returns' && (
        <div className="space-y-3">
          {returns.length === 0 ? (
            <div className="bm-card p-6 text-center text-sm text-bm-text-muted">Chưa có yêu cầu trả hàng nào.</div>
          ) : (
            returns.map((r) => (
              <div key={r.id} className="bm-card p-4 space-y-2 text-xs">
                <div className="flex justify-between">
                  <strong className="text-sm text-bm-text">Trả hàng #{r.id} • Đơn {r.order_code}</strong>
                  <span className="px-2 py-0.5 rounded-full bg-orange-50 text-orange-800 font-semibold">{r.status}</span>
                </div>
                <p><strong>Lý do khách:</strong> {r.reason}</p>
                <div className="flex flex-wrap gap-2">
                  {r.evidence_images.filter((url: string) => url.startsWith('/api/v1/evidence/')).map((url: string, i: number) => (
                    <a key={url} href={url} target="_blank" rel="noreferrer">
                      <img src={url} alt={`Ảnh minh chứng ${i + 1}`} className="size-20 rounded-lg object-cover" />
                    </a>
                  ))}
                </div>
                {r.seller_response && <p className="text-bm-primary"><strong>Phản hồi của bạn:</strong> {r.seller_response}</p>}
                {['requested', 'seller_responded'].includes(r.status) && (
                  <div className="flex gap-2 pt-1">
                    <input
                      placeholder="Nhập phản hồi của gian hàng..."
                      value={retReply[r.id] || ''}
                      onChange={(e) => setRetReply({ ...retReply, [r.id]: e.target.value })}
                      className="flex-1 rounded-lg border border-bm-border px-3 py-1.5"
                    />
                    <button
                      type="button"
                      onClick={() => respondReturnMut.mutate({ id: r.id, response: retReply[r.id] || '' })}
                      className="px-3.5 py-1.5 rounded-lg font-semibold bm-btn-primary cursor-pointer"
                    >
                      Gửi phản hồi
                    </button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
