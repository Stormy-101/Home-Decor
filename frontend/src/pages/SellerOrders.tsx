import { useEffect, useState } from 'react'
import { Search } from 'lucide-react'
import { api } from '../services/api'

type Order = { id: number; order_number: string; customer_name: string; customer_email: string; customer_phone: string; address_snapshot: { county: string; town: string; estate: string; building: string; street: string; delivery_instructions: string }; payment_method: string; payment_status: string; fulfilment_status: string; items: { product_name: string; colour: string; sku: string; quantity: number; unit_price: string; subtotal: string }[]; subtotal: string; delivery_fee: string; discount: string; grand_total: string; created_at: string }
const statuses = ['pending', 'confirmed', 'processing', 'shipped', 'delivered', 'cancelled']
const money = (value: string) => `KES ${Number(value).toLocaleString('en-KE', { minimumFractionDigits: 2 })}`

export default function SellerOrders() {
  const [orders, setOrders] = useState<Order[]>([])
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState<number | null>(null)
  async function load() {
    setLoading(true); setError('')
    try { const response = await api.get<Order[]>('admin/orders/', { params: { search: search || undefined, fulfilment_status: status || undefined } }); setOrders(response.data) }
    catch (e) { const status = (e as { response?: { status?: number } })?.response?.status; setError(status === 401 || status === 403 ? 'Sign in with an authorized staff account to manage orders.' : 'Could not load orders. Check that the API is running.') }
    finally { setLoading(false) }
  }
  useEffect(() => { const timer = window.setTimeout(() => void load(), 250); return () => window.clearTimeout(timer) }, [search, status])
  async function update(order: Order, fulfilment_status: string) {
    setBusy(order.id); setError('')
    try { const response = await api.patch<Order>(`admin/orders/${order.id}/fulfilment/`, { fulfilment_status }); setOrders(list => list.map(item => item.id === order.id ? response.data : item)) }
    catch (e) { const data = (e as { response?: { data?: Record<string, unknown> } })?.response?.data; setError(data ? Object.values(data).flat().join(' ') : 'Unable to update order status.') }
    finally { setBusy(null) }
  }
  return <main className="mx-auto min-h-[65vh] max-w-[1400px] px-5 py-12 sm:px-8 sm:py-16"><p className="text-[10px] uppercase tracking-[.22em] text-[#857f73]">Hearth & Haven · Studio</p><h1 className="font-display mt-3 text-4xl sm:text-5xl">Order management</h1><p className="mt-3 text-sm text-[#777368]">Review new orders, delivery details and fulfilment.</p>
    <div className="mt-8 flex flex-wrap gap-3"><label className="flex min-w-[240px] flex-1 items-center gap-2 border border-[#dedbd3] bg-white/50 px-3"><Search size={16} className="text-[#857f73]"/><input aria-label="Search orders" value={search} onChange={e => setSearch(e.target.value)} placeholder="Search order, customer or email" className="w-full bg-transparent py-3 text-sm outline-none"/></label><select aria-label="Filter by fulfilment status" value={status} onChange={e => setStatus(e.target.value)} className="border border-[#dedbd3] bg-[#f7f5f0] px-4 text-sm"><option value="">All fulfilment statuses</option>{statuses.map(item => <option key={item} value={item}>{item}</option>)}</select></div>
    {error && <p role="alert" className="mt-5 border border-[#c89b8e] bg-[#f4e9e5] p-3 text-sm text-[#723e32]">{error}</p>}
    {loading ? <p className="py-14 text-center text-sm text-[#777368]">Loading orders…</p> : orders.length ? <div className="mt-6 grid gap-4">{orders.map(order => <article key={order.id} className="border border-[#dedbd3] bg-white/30 p-5 sm:p-7"><div className="flex flex-wrap items-start justify-between gap-4"><div><p className="text-xs uppercase tracking-[.12em]">{order.order_number}</p><h2 className="font-display mt-1 text-2xl">{order.customer_name}</h2><p className="mt-1 text-xs text-[#777368]">{order.customer_email} · {order.customer_phone || 'No phone on file'}</p><p className="mt-1 text-xs text-[#777368]">Placed {new Date(order.created_at).toLocaleString()}</p></div><div className="grid gap-2 text-right"><p className="font-display text-xl">{money(order.grand_total)}</p><span className="text-[10px] uppercase tracking-[.12em] text-[#777368]">Payment · {order.payment_status} ({order.payment_method.replace(/_/g, ' ')})</span><select aria-label={`Update fulfilment for ${order.order_number}`} disabled={busy === order.id || order.fulfilment_status === 'cancelled'} value={order.fulfilment_status} onChange={e => void update(order, e.target.value)} className="border border-[#dedbd3] bg-[#f7f5f0] px-3 py-2 text-xs"><option value={order.fulfilment_status}>{order.fulfilment_status}</option>{statuses.filter(item => item !== order.fulfilment_status).map(item => <option key={item} value={item}>{item}</option>)}</select></div></div>
      <div className="mt-5 grid gap-5 border-t border-[#dedbd3] pt-5 md:grid-cols-[1fr_1fr]"><section><h3 className="text-[10px] uppercase tracking-[.16em] text-[#857f73]">Items</h3><div className="mt-3 grid gap-2">{order.items.map((item, index) => <div key={index} className="flex justify-between gap-3 text-sm"><span>{item.quantity} × {item.product_name}<span className="block text-xs text-[#777368]">{item.colour} · SKU {item.sku}</span></span><span>{money(item.subtotal)}</span></div>)}</div><div className="mt-4 grid gap-1 border-t border-[#e6e2da] pt-3 text-xs text-[#777368]"><p className="flex justify-between"><span>Subtotal</span><span>{money(order.subtotal)}</span></p><p className="flex justify-between"><span>Delivery</span><span>{money(order.delivery_fee)}</span></p><p className="flex justify-between"><span>Discount</span><span>{money(order.discount)}</span></p></div></section><section><h3 className="text-[10px] uppercase tracking-[.16em] text-[#857f73]">Delivery address</h3><p className="mt-3 text-sm">{order.address_snapshot.town}, {order.address_snapshot.county}</p><p className="mt-1 text-xs leading-5 text-[#777368]">{[order.address_snapshot.estate, order.address_snapshot.building, order.address_snapshot.street].filter(Boolean).join(', ')}</p>{order.address_snapshot.delivery_instructions && <p className="mt-2 text-xs leading-5">Instructions: {order.address_snapshot.delivery_instructions}</p>}</section></div></article>)}</div> : <div className="mt-8 border-y border-[#dedbd3] py-14 text-center"><p className="font-display text-2xl">No orders match this view.</p><p className="mt-2 text-sm text-[#777368]">New customer orders will appear here.</p></div>}
  </main>
}
