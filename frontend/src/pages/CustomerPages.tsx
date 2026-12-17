import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { ArrowLeft, Minus, Plus, Trash2 } from 'lucide-react'
import { checkoutUrl } from '../services/paystack'
import { api } from '../services/api'

type Profile = { id: number; full_name: string; email: string; phone_number: string }
type Address = { id: number; label: string; county: string; town: string; estate: string; building: string; street: string; delivery_instructions: string }
type Zone = { id: number; county: string; town: string; fee: string }
type CartItem = { id: number; product_id: number; product_name: string; variant: number; variant_colour: string; sku: string; quantity: number; unit_price: string; line_subtotal: string; available_stock: number; image: string | null }
type Cart = { id: number; items: CartItem[]; subtotal: string; updated_at: string }
type Order = { id: number; order_number: string; fulfilment_status: string; payment_status: string; payment_method: string; items: { product_name: string; colour: string; quantity: number; subtotal: string }[]; subtotal: string; delivery_fee: string; discount: string; grand_total: string; address_snapshot: Address; created_at: string }
const inputClass = 'border border-[#dedbd3] bg-white/50 px-3 py-2.5 text-sm outline-none focus:border-[#777368]'
const currency = (value: string | number) => `KES ${Number(value).toLocaleString('en-KE', { minimumFractionDigits: 2 })}`
function apiError(error: unknown) {
  if (typeof error === 'object' && error && 'response' in error) {
    const data = (error as { response?: { data?: unknown; status?: number } }).response
    if (data?.status === 401) return 'This feature needs an optional customer account.'
    if (data?.data && typeof data.data === 'object') return Object.entries(data.data).map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(', ') : String(value)}`).join(' · ')
  }
  return 'We could not reach the shop API. Please try again.'
}
function cartChanged() { window.dispatchEvent(new Event('cartUpdated')) }
const emptyAddress = { label: 'Home', county: '', town: '', estate: '', building: '', street: '', delivery_instructions: '' }

export function CustomerAccountPage() {
  const navigate = useNavigate()
  const [profile, setProfile] = useState<Profile | null>(null)
  const [addresses, setAddresses] = useState<Address[]>([])
  const [orders, setOrders] = useState<Order[]>([])
  const [address, setAddress] = useState(emptyAddress)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [editingAddress, setEditingAddress] = useState<number | null | undefined>(undefined)

  async function load() {
    setLoading(true); setError('')
    try {
      const [p, a, o] = await Promise.all([api.get<Profile>('accounts/me/'), api.get<Address[]>('addresses/'), api.get<Order[]>('orders/')])
      setProfile(p.data); setAddresses(a.data); setOrders(o.data)
    } catch (e) { setError(apiError(e)) } finally { setLoading(false) }
  }
  useEffect(() => { void load() }, [])

  async function saveProfile(e: FormEvent) {
    e.preventDefault(); if (!profile) return
    setSaving(true); setError('')
    try { const response = await api.patch<Profile>('accounts/me/', { full_name: profile.full_name, phone_number: profile.phone_number }); setProfile(response.data) }
    catch (e) { setError(apiError(e)) } finally { setSaving(false) }
  }
  function editAddress(item: Address) { setEditingAddress(item.id); setAddress({ ...item }) }
  function newAddress() { setEditingAddress(null); setAddress(emptyAddress) }
  async function saveAddress(e: FormEvent) {
    e.preventDefault(); setSaving(true); setError('')
    try {
      if (editingAddress) await api.patch(`addresses/${editingAddress}/`, address)
      else await api.post('addresses/', address)
      setAddress(emptyAddress); setEditingAddress(null); await load()
    } catch (e) { setError(apiError(e)) } finally { setSaving(false) }
  }
  async function removeAddress(id: number) {
    if (!window.confirm('Remove this delivery address?')) return
    try { await api.delete(`addresses/${id}/`); setAddresses(list => list.filter(item => item.id !== id)) }
    catch (e) { setError(apiError(e)) }
  }

  return <main className="mx-auto min-h-[65vh] max-w-[1100px] px-5 py-12 sm:px-8 sm:py-16"><div className="flex items-end justify-between"><div><p className="text-[10px] uppercase tracking-[.22em] text-[#857f73]">Your little corner</p><h1 className="font-display mt-3 text-4xl sm:text-5xl">My account</h1></div><button onClick={() => { localStorage.removeItem('access_token'); localStorage.removeItem('refresh_token'); window.dispatchEvent(new Event('authChanged')); navigate('/login') }} className="text-[10px] uppercase tracking-[.14em] underline">Sign out</button></div>
    {error && <p role="alert" className="mt-5 border border-[#c89b8e] bg-[#f4e9e5] p-3 text-sm text-[#723e32]">{error}</p>}
    {loading ? <p className="py-12 text-sm text-[#777368]">Loading your account…</p> : profile && <div className="mt-9 grid gap-12 lg:grid-cols-[.8fr_1.2fr]"><div className="grid content-start gap-10"><section><h2 className="font-display text-2xl">Your details</h2><form onSubmit={saveProfile} className="mt-4 grid gap-3"><label className="grid gap-1 text-xs">Full name<input required value={profile.full_name} onChange={e => setProfile({ ...profile, full_name: e.target.value })} className={inputClass}/></label><label className="grid gap-1 text-xs">Email address<input readOnly value={profile.email} className={`${inputClass} opacity-70`}/></label><label className="grid gap-1 text-xs">Phone number<input required value={profile.phone_number} onChange={e => setProfile({ ...profile, phone_number: e.target.value })} className={inputClass}/></label><button disabled={saving} className="mt-1 bg-[#30312b] px-5 py-3 text-[10px] uppercase tracking-[.15em] text-white">{saving ? 'Saving…' : 'Save details'}</button></form></section>
      <section><div className="flex items-center justify-between"><h2 className="font-display text-2xl">Delivery addresses</h2><button onClick={newAddress} className="text-[10px] uppercase tracking-[.12em] underline">Add address</button></div><div className="mt-4 grid gap-3">{addresses.map(item => <article key={item.id} className="border border-[#dedbd3] p-4"><div className="flex justify-between"><p className="text-sm">{item.label} · {item.town}, {item.county}</p><div className="flex gap-3 text-xs"><button onClick={() => editAddress(item)}>Edit</button><button aria-label="Remove address" onClick={() => void removeAddress(item.id)}><Trash2 size={14}/></button></div></div><p className="mt-2 text-xs leading-5 text-[#777368]">{[item.estate, item.building, item.street].filter(Boolean).join(', ')}</p></article>)}{!addresses.length && <p className="text-sm text-[#777368]">No saved addresses yet.</p>}</div>
        {editingAddress !== undefined && <form onSubmit={saveAddress} className="mt-4 grid gap-3 border-t border-[#dedbd3] pt-4 sm:grid-cols-2"><label className="grid gap-1 text-xs">Label<input value={address.label} onChange={e => setAddress({ ...address, label: e.target.value })} className={inputClass}/></label><label className="grid gap-1 text-xs">County<input required value={address.county} onChange={e => setAddress({ ...address, county: e.target.value })} className={inputClass}/></label><label className="grid gap-1 text-xs">Town<input required value={address.town} onChange={e => setAddress({ ...address, town: e.target.value })} className={inputClass}/></label><label className="grid gap-1 text-xs">Estate<input value={address.estate} onChange={e => setAddress({ ...address, estate: e.target.value })} className={inputClass}/></label><label className="grid gap-1 text-xs">Building<input value={address.building} onChange={e => setAddress({ ...address, building: e.target.value })} className={inputClass}/></label><label className="grid gap-1 text-xs">Street<input value={address.street} onChange={e => setAddress({ ...address, street: e.target.value })} className={inputClass}/></label><label className="grid gap-1 text-xs sm:col-span-2">Delivery instructions<textarea value={address.delivery_instructions} onChange={e => setAddress({ ...address, delivery_instructions: e.target.value })} className={inputClass}/></label><div className="flex gap-3 sm:col-span-2"><button className="bg-[#30312b] px-5 py-3 text-[10px] uppercase tracking-[.15em] text-white">{saving ? 'Saving…' : editingAddress ? 'Update address' : 'Save address'}</button><button type="button" onClick={() => setEditingAddress(undefined)} className="border border-[#dedbd3] px-5 py-3 text-[10px] uppercase tracking-[.15em]">Cancel</button></div></form>}
      </section></div>
      <section><div className="flex items-center justify-between"><h2 className="font-display text-2xl">Order history</h2><Link to="/catalogue" className="text-[10px] uppercase tracking-[.12em] underline">Shop collection</Link></div><div className="mt-4 grid gap-4">{orders.map(order => <article key={order.id} className="border border-[#dedbd3] p-5"><div className="flex flex-wrap items-start justify-between gap-2"><div><p className="text-xs uppercase tracking-[.1em]">{order.order_number}</p><p className="mt-1 text-xs text-[#777368]">{new Date(order.created_at).toLocaleDateString()}</p></div><span className="bg-[#ece9e1] px-3 py-1 text-[10px] uppercase tracking-[.1em]">{order.fulfilment_status}</span></div><div className="mt-4 grid gap-2 text-sm">{order.items.map((item, index) => <div key={index} className="flex justify-between gap-3"><span>{item.quantity} × {item.product_name} <span className="text-[#777368]">· {item.colour}</span></span><span>{currency(item.subtotal)}</span></div>)}</div><div className="mt-4 border-t border-[#dedbd3] pt-3 text-xs text-[#777368]">Delivery · {order.address_snapshot.town}, {order.address_snapshot.county}<p className="mt-2 text-right text-sm text-[#272720]">Total · {currency(order.grand_total)}</p></div></article>)}{!orders.length && <p className="border-y border-[#dedbd3] py-10 text-sm text-[#777368]">Your first order will find a place here.</p>}</div></section></div>}
  </main>
}

export function CartPage() {
  const [cart, setCart] = useState<Cart | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  async function load() { setLoading(true); setError(''); try { const response = await api.get<Cart>('cart/'); setCart(response.data) } catch (e) { setError(apiError(e)) } finally { setLoading(false) } }
  useEffect(() => { void load() }, [])
  async function quantity(item: CartItem, next: number) {
    try { if (next < 1) await api.delete(`cart/items/${item.id}/`); else await api.patch(`cart/items/${item.id}/`, { quantity: next }); await load(); cartChanged() }
    catch (e) { setError(apiError(e)) }
  }
  return <main className="mx-auto min-h-[55vh] max-w-[1050px] px-5 py-12 sm:px-8 sm:py-16"><p className="text-[10px] uppercase tracking-[.2em] text-[#857f73]">A little something for home</p><h1 className="font-display mt-3 text-5xl">Your bag</h1>{sessionStorage.getItem('active-card-order') && <Link className="mt-4 inline-block underline" to={'/payments/paystack/return?order_id=' + sessionStorage.getItem('active-card-order')}>Check or resume Paystack payment</Link>}{error && <p role="alert" className="mt-5 border border-[#c89b8e] bg-[#f4e9e5] p-3 text-sm text-[#723e32]">{error}</p>}{loading ? <p className="py-12 text-sm text-[#777368]">Gathering your pieces…</p> : cart?.items.length ? <div className="mt-8 grid gap-10 lg:grid-cols-[1fr_320px]"><div className="divide-y divide-[#dedbd3] border-y border-[#dedbd3]">{cart.items.map(item => <article key={item.id} className="flex gap-4 py-5">{item.image ? <img src={item.image} alt={item.product_name} className="h-28 w-24 bg-[#e9e5dc] object-cover"/> : <div className="h-28 w-24 bg-[#e9e5dc]"/>}<div className="flex flex-1 flex-wrap justify-between gap-3"><div><Link to={`/products/${item.product_id}`} className="text-sm hover:underline">{item.product_name}</Link><p className="mt-1 text-xs text-[#777368]">Colour · {item.variant_colour}</p><p className="mt-1 text-xs text-[#777368]">{currency(item.unit_price)} each</p></div><div className="flex items-start gap-3"><div className="flex items-center border border-[#dedbd3]"><button aria-label="Decrease quantity" onClick={() => void quantity(item, item.quantity - 1)} className="p-2"><Minus size={13}/></button><span className="min-w-7 text-center text-xs">{item.quantity}</span><button aria-label="Increase quantity" disabled={item.quantity >= item.available_stock} onClick={() => void quantity(item, item.quantity + 1)} className="p-2 disabled:opacity-30"><Plus size={13}/></button></div><button aria-label="Remove item" onClick={() => void quantity(item, 0)} className="p-2 text-[#895244]"><Trash2 size={15}/></button></div></div></article>)}</div><aside className="h-fit bg-[#f0ede6] p-6"><h2 className="font-display text-2xl">Order summary</h2><div className="mt-5 flex justify-between border-t border-[#dedbd3] pt-4 text-sm"><span>Subtotal</span><span>{currency(cart.subtotal)}</span></div><p className="mt-2 text-xs leading-5 text-[#777368]">Delivery is calculated at checkout using your delivery location.</p><Link to="/checkout" className="mt-6 block bg-[#30312b] px-5 py-4 text-center text-[10px] uppercase tracking-[.18em] text-white">Continue to checkout</Link><Link to="/catalogue" className="mt-4 block text-center text-xs underline underline-offset-4">Continue shopping</Link></aside></div> : <div className="mt-12 border-y border-[#dedbd3] py-12 text-center"><p className="font-display text-2xl">Your bag is taking a breather.</p><p className="mt-2 text-sm text-[#777368]">There’s nothing here just yet. The good things are waiting.</p><Link to="/catalogue" className="mt-6 inline-block bg-[#30312b] px-6 py-4 text-[10px] uppercase tracking-[.17em] text-white">Explore the collection</Link></div>}</main>
}

export function CheckoutPage() {
  const navigate = useNavigate()
  const [cart, setCart] = useState<Cart | null>(null)
  const [profile, setProfile] = useState<Profile | null>(null)
  const [addresses, setAddresses] = useState<Address[]>([])
  const [zones, setZones] = useState<Zone[]>([])
  const [selected, setSelected] = useState('')
  const [address, setAddress] = useState(emptyAddress)
  const [newAddress, setNewAddress] = useState(true)
  const [saveAddress, setSaveAddress] = useState(true)
  const [paymentMethod, setPaymentMethod] = useState('cash_on_delivery')
  const [mpesaPhone, setMpesaPhone] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [placing, setPlacing] = useState(false)
  const [contact, setContact] = useState({ name: '', email: '', phone_number: '' })
  const authenticated = Boolean(localStorage.getItem('access_token'))
  useEffect(() => { (async () => { try {
    const [c, z] = await Promise.all([api.get<Cart>('cart/'), api.get<Zone[]>('delivery-zones/')]); setCart(c.data); setZones(z.data)
    if (authenticated) {
      const [a, p] = await Promise.all([api.get<Address[]>('addresses/'), api.get<Profile>('accounts/me/')])
      setAddresses(a.data); setProfile(p.data); setContact({ name: p.data.full_name, email: p.data.email, phone_number: p.data.phone_number }); setMpesaPhone(p.data.phone_number); setSelected(a.data[0] ? String(a.data[0].id) : ''); setNewAddress(!a.data.length)
    }
  } catch (e) { setError(apiError(e)) } finally { setLoading(false) } })() }, [])
  const activeAddress = useMemo(() => newAddress || !authenticated ? address : addresses.find(item => String(item.id) === selected), [address, addresses, authenticated, newAddress, selected])
  const deliveryFee = useMemo(() => { if (!activeAddress) return null; const exact = zones.find(z => z.county.toLowerCase() === activeAddress.county.toLowerCase() && z.town.toLowerCase() === activeAddress.town.toLowerCase()); const county = zones.find(z => z.county.toLowerCase() === activeAddress.county.toLowerCase() && !z.town); return exact?.fee ?? county?.fee ?? null }, [activeAddress, zones])
  async function submit(e: FormEvent) {
    e.preventDefault(); if (!activeAddress) return
    const compactPhone = (profile ? mpesaPhone : contact.phone_number).replace(/[\s()+-]/g, '')
    const normalizedPhone = compactPhone.startsWith('0') ? `254${compactPhone.slice(1)}` : compactPhone
    if (paymentMethod === 'mpesa' && !/^254[17]\d{8}$/.test(normalizedPhone)) { setError('Enter a valid Kenyan M-Pesa number, such as 0712345678 or 254712345678.'); return }
    setPlacing(true); setError('')
    try {
      const payload: Record<string, unknown> = profile && !newAddress ? { address_id: Number(selected), payment_method: paymentMethod } : { ...contact, ...address, payment_method: paymentMethod }
      if (profile && newAddress && saveAddress) { const saved = await api.post<Address>('addresses/', address); payload.address_id = saved.data.id; delete payload.name; delete payload.email; delete payload.phone_number; delete payload.county; delete payload.town; delete payload.estate; delete payload.building; delete payload.street; delete payload.delivery_instructions; delete payload.label }
      const response = await api.post<Order>('orders/checkout/', payload)
      cartChanged()
      sessionStorage.setItem(`order-ref-${response.data.id}`, response.data.order_number)
      sessionStorage.setItem(`order-phone-${response.data.id}`, contact.phone_number || profile?.phone_number || '')
      const customerEmail = contact.email || profile?.email || ''
      sessionStorage.setItem(`order-email-${response.data.id}`, customerEmail)
      if (paymentMethod === 'card') {
        try {
          sessionStorage.setItem('active-card-order', String(response.data.id))
          const checkout = await api.post<{ reference: string; authorization_url: string }>(
            `payments/paystack/orders/${response.data.id}/initialize/`,
            { order_reference: response.data.order_number, email: customerEmail, phone_number: contact.phone_number || profile?.phone_number || '' },
          )
          sessionStorage.setItem(`paystack-ref-${response.data.id}`, checkout.data.reference)
          window.location.assign(checkoutUrl(checkout.data.authorization_url))
        } catch {
          navigate(`/payments/paystack/return?order_id=${response.data.id}`)
        }
        return
      }
      if (paymentMethod === 'mpesa') navigate(`/payments/${response.data.id}`, { state: { phoneNumber: normalizedPhone, verificationPhone: contact.phone_number || profile?.phone_number, orderReference: response.data.order_number } })
      else navigate('/track', { state: { orderReference: response.data.order_number, phoneNumber: contact.phone_number || profile?.phone_number } })
    } catch (e) { setError(apiError(e)) } finally { setPlacing(false) }
  }
  return <main className="mx-auto min-h-[65vh] max-w-[1100px] px-5 py-10 sm:px-8 sm:py-14"><Link to="/cart" className="flex items-center gap-2 text-[10px] uppercase tracking-[.15em]"><ArrowLeft size={14}/> Back to your bag</Link><p className="mt-8 text-[10px] uppercase tracking-[.22em] text-[#857f73]">Almost home</p><h1 className="font-display mt-2 text-4xl sm:text-5xl">Checkout</h1>{error && <p role="alert" className="mt-5 border border-[#c89b8e] bg-[#f4e9e5] p-3 text-sm text-[#723e32]">{error}</p>}{loading ? <p className="py-12 text-sm text-[#777368]">Preparing your checkout…</p> : !cart?.items.length ? <div className="mt-8 bg-[#f0ede6] p-8 text-sm">Your bag is empty. <Link to="/catalogue" className="underline">Explore the collection</Link></div> : <form onSubmit={submit} className="mt-8 grid gap-10 lg:grid-cols-[1fr_360px]"><div className="grid content-start gap-8">{!profile && <section><h2 className="font-display text-2xl">Your contact details</h2><p className="mt-1 text-xs text-[#777368]">No account needed. We use these details to deliver and verify your order.</p><div className="mt-4 grid gap-3 sm:grid-cols-2"><label className="grid gap-1 text-xs">Full name<input required value={contact.name} onChange={e => setContact({ ...contact, name: e.target.value })} className={inputClass}/></label><label className="grid gap-1 text-xs">Email<input required type="email" value={contact.email} onChange={e => setContact({ ...contact, email: e.target.value })} className={inputClass}/></label><label className="grid gap-1 text-xs">Phone number<input required type="tel" value={contact.phone_number} onChange={e => setContact({ ...contact, phone_number: e.target.value })} className={inputClass}/></label></div></section>}<section><div className="flex items-end justify-between"><div><h2 className="font-display text-2xl">Delivery address</h2><p className="mt-1 text-xs text-[#777368]">Choose where your pieces should arrive.</p></div>{addresses.length > 0 && <button type="button" onClick={() => setNewAddress(v => !v)} className="text-[10px] uppercase tracking-[.12em] underline">{newAddress ? 'Use saved address' : 'Add new'}</button>}</div>
      {profile && <p className="mt-4 border border-[#dedbd3] bg-white/40 p-3 text-xs text-[#777368]">Ordering for {profile.full_name} · {profile.email} · {profile.phone_number} <Link className="underline" to="/account">Edit details</Link></p>}
      {newAddress ? <div className="mt-4 grid gap-3 sm:grid-cols-2">{([['label','Label'],['county','County'],['town','Town'],['estate','Estate'],['building','Building'],['street','Street']] as const).map(([key,label]) => <label key={key} className="grid gap-1 text-xs">{label}<input required={key === 'county' || key === 'town'} value={address[key]} onChange={e => setAddress({ ...address, [key]: e.target.value })} className={inputClass}/></label>)}<label className="grid gap-1 text-xs sm:col-span-2">Delivery instructions<textarea value={address.delivery_instructions} onChange={e => setAddress({ ...address, delivery_instructions: e.target.value })} className={inputClass}/></label>{profile && <label className="flex items-center gap-2 text-xs sm:col-span-2"><input type="checkbox" checked={saveAddress} onChange={e => setSaveAddress(e.target.checked)}/> Save this address to my account</label>}</div> : <div className="mt-4 grid gap-3">{addresses.map(item => <label key={item.id} className={`flex cursor-pointer gap-3 border p-4 ${selected === String(item.id) ? 'border-[#30312b] bg-[#f0ede6]' : 'border-[#dedbd3]'}`}><input type="radio" checked={selected === String(item.id)} onChange={() => setSelected(String(item.id))}/><span className="text-sm"><span className="block">{item.label} · {item.town}, {item.county}</span><span className="mt-1 block text-xs text-[#777368]">{[item.estate, item.building, item.street].filter(Boolean).join(', ')}</span></span></label>)}</div>}
      </section><section><h2 className="font-display text-2xl">Payment method</h2><p className="mt-1 text-xs text-[#777368]">Pay securely by M-Pesa or hosted Visa and Mastercard checkout.</p><div className="mt-4 grid gap-3 sm:grid-cols-3">{[['cash_on_delivery','Cash on delivery'],['mpesa','M-Pesa'],['card','Paystack card']].map(([value,label]) => <label key={value} className={`flex cursor-pointer items-center gap-2 border p-4 text-sm ${paymentMethod === value ? 'border-[#30312b] bg-[#f0ede6]' : 'border-[#dedbd3]'}`}><input type="radio" name="payment" value={value} checked={paymentMethod === value} onChange={() => setPaymentMethod(value)}/>{label}</label>)}</div>{paymentMethod === 'mpesa' && <label className="mt-4 grid max-w-sm gap-2 text-xs">M-Pesa phone number<input required type="tel" autoComplete="tel" value={mpesaPhone} onChange={e => setMpesaPhone(e.target.value)} placeholder="0712 345 678" className="border border-[#dedbd3] bg-white/50 px-3 py-2.5 text-sm outline-none focus:border-[#777368]"/><span className="text-[11px] text-[#777368]">Use a Kenyan number such as 0712345678 or +254712345678.</span></label>}</section></div>
      <aside className="h-fit bg-[#f0ede6] p-6"><h2 className="font-display text-2xl">Your order</h2><div className="mt-5 grid gap-4 border-b border-[#dedbd3] pb-5">{cart.items.map(item => <div key={item.id} className="flex justify-between gap-3 text-sm"><span>{item.quantity} × {item.product_name}<span className="block text-xs text-[#777368]">{item.variant_colour}</span></span><span>{currency(item.line_subtotal)}</span></div>)}</div><div className="mt-4 flex justify-between text-sm"><span>Subtotal</span><span>{currency(cart.subtotal)}</span></div><div className="mt-3 flex justify-between text-sm"><span>Delivery</span><span>{deliveryFee === null ? <span className="text-xs text-[#895244]">Location needed</span> : currency(deliveryFee)}</span></div><div className="mt-4 flex justify-between border-t border-[#dedbd3] pt-4 text-base"><span>Total payable</span><span className="font-medium">{currency(Number(cart.subtotal) + Number(deliveryFee ?? 0))}</span></div><p className="mt-3 text-[11px] leading-5 text-[#777368]">Delivery fee is set by the configured delivery zone for your town or county.</p><button disabled={placing || deliveryFee === null || !activeAddress} className="mt-6 w-full bg-[#30312b] px-5 py-4 text-[10px] uppercase tracking-[.17em] text-white disabled:opacity-45">{placing ? paymentMethod === 'card' ? 'Opening Paystack...' : 'Placing order…' : paymentMethod === 'mpesa' ? 'Place order & pay now' : paymentMethod === 'card' ? 'Continue to secure card checkout' : 'Place order'}</button></aside></form>}</main>
}

export function TrackOrderPage() {
  const location = useLocation()
  const routeState = (location.state ?? {}) as { orderReference?: string; phoneNumber?: string }
  const [reference, setReference] = useState(routeState.orderReference ?? '')
  const [phone, setPhone] = useState(routeState.phoneNumber ?? '')
  const [order, setOrder] = useState<Order | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function track(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(''); setOrder(null)
    try { const result = await api.post<Order>('orders/track/', { order_reference: reference, phone_number: phone }); setOrder(result.data) }
    catch (e) { setError(apiError(e)) } finally { setBusy(false) }
  }
  return <main className="mx-auto min-h-[65vh] max-w-[760px] px-5 py-12 sm:px-8 sm:py-16"><p className="text-[10px] uppercase tracking-[.22em] text-[#857f73]">Order updates</p><h1 className="font-display mt-3 text-4xl sm:text-5xl">Track your order</h1><p className="mt-3 text-sm text-[#777368]">Enter the order reference and the phone number used at checkout.</p><form onSubmit={track} className="mt-7 grid gap-4 border-y border-[#dedbd3] py-6"><label className="grid gap-1 text-xs">Order reference<input required value={reference} onChange={e => setReference(e.target.value)} placeholder="HH-XXXXXXXXXXXX" className={inputClass}/></label><label className="grid gap-1 text-xs">Checkout phone number<input required type="tel" value={phone} onChange={e => setPhone(e.target.value)} className={inputClass}/></label><button disabled={busy} className="bg-[#30312b] px-5 py-3 text-[10px] uppercase tracking-[.15em] text-white">{busy ? 'Checking…' : 'Find order'}</button></form>{error && <p role="alert" className="mt-5 border border-[#c89b8e] bg-[#f4e9e5] p-3 text-sm text-[#723e32]">{error}</p>}{order && <article className="mt-7 border border-[#dedbd3] bg-white/40 p-5"><div className="flex justify-between gap-3"><div><p className="text-xs uppercase tracking-[.1em]">{order.order_number}</p><p className="mt-1 text-xs text-[#777368]">{new Date(order.created_at).toLocaleString()}</p></div><span className="h-fit bg-[#ece9e1] px-3 py-1 text-[10px] uppercase">{order.fulfilment_status}</span></div><p className="mt-4 text-sm">Payment: <span className="capitalize">{order.payment_status}</span></p><div className="mt-4 grid gap-2 border-t border-[#dedbd3] pt-4 text-sm">{order.items.map((item, i) => <p key={i}>{item.quantity} × {item.product_name} · {item.colour} <span className="float-right">{currency(item.subtotal)}</span></p>)}</div><p className="mt-4 border-t border-[#dedbd3] pt-4 text-right text-sm">Total · {currency(order.grand_total)}</p></article>}</main>
}
