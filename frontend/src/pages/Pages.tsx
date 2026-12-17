import { useEffect, useState, type FormEvent } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { mapProduct, type ApiProduct } from '../features/catalogue'
import { ProductCard } from '../components/Storefront'
import type { Product } from '../types/product'
import { api } from '../services/api'
import SellerOrders from './SellerOrders'

export function ProductPage() {
  const { id } = useParams()
  return <ProductDetail key={id} id={id!} />
}

function ProductDetail({ id }: { id: string }) {
  const [product, setProduct] = useState<Product>()
  const [related, setRelated] = useState<Product[]>([])
  const [variantId, setVariantId] = useState<number | ''>('')
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    api.get<ApiProduct>(`products/${id}/`, { signal }).then(({ data }) => {
      setProduct(mapProduct(data))
      setVariantId(data.variants.find(v => v.is_available && v.stock_quantity > 0)?.id ?? '')
    }).catch(() => { if (!signal.aborted) setError('Unable to load this product.') })
    api.get<ApiProduct[]>('products/', { params: { related: id }, signal })
      .then(({ data }) => setRelated(data.map(mapProduct).filter(item => item.image && item.id !== Number(id))))
      .catch(() => setRelated([]))
    return () => controller.abort()
  }, [id])
  if (!product) return <p role="status" className="py-20 text-center">{error || 'Loading product...'}</p>
  const variant = product.variants?.find(item => item.id === variantId)
  async function addToBag() {
    if (!variant) return
    setError(''); setNotice('')
    try { await api.post('cart/items/', { variant_id: variant.id, quantity: 1 }); setNotice('Added to your bag.'); window.dispatchEvent(new Event('cartUpdated')) }
    catch (e) { const status = (e as {response?: {status?: number}})?.response?.status; setError(status === 401 ? 'Your guest shopping session expired. Refresh and try again.' : 'This variation could not be added. Please check stock and try again.') }
  }
  return <div className="mx-auto max-w-[1200px] px-5 py-8 sm:px-8 sm:py-12"><Link to="/catalogue" className="mb-7 flex items-center gap-2 text-[10px] uppercase tracking-[.15em]"><ArrowLeft size={14}/> Back to the collection</Link><div className="grid gap-8 md:grid-cols-2 md:gap-16">{product.image ? <img src={product.image} alt={product.name} className="aspect-[4/4.5] w-full bg-[#e9e5dc] object-cover"/> : <div/>}<div className="flex flex-col justify-center"><p className="text-[10px] uppercase tracking-[.2em] text-[#817c70]">{product.category}</p><h1 className="font-display mt-3 text-4xl sm:text-5xl">{product.name}</h1><p className="mt-4 text-lg">KES {product.price.toLocaleString('en-KE', {minimumFractionDigits: 2})}</p><p className="mt-6 max-w-md text-sm leading-7 text-[#777368]">{product.description}</p>{product.variants?.length ? <label className="mt-7 grid max-w-sm gap-2 text-xs">Colour<select value={variantId} onChange={e => setVariantId(Number(e.target.value))} className="border border-[#dedbd3] bg-transparent px-3 py-3 text-sm"><option value="">Choose a colour</option>{product.variants.map(v => <option key={v.id} value={v.id} disabled={!v.is_available || v.stock_quantity < 1}>{v.colour}{v.stock_quantity < 1 ? ' · Out of stock' : !v.is_available ? ' · Unavailable' : ''}</option>)}</select></label> : <p className="mt-6 text-xs text-[#895244]">No purchasable variations are currently available.</p>}{error && <p role="alert" className="mt-4 text-sm text-[#895244]">{error}</p>}{notice && <p role="status" className="mt-4 text-sm text-emerald-800">{notice} <Link to="/cart" className="underline">View bag</Link></p>}<p className="mt-6 border-t border-[#dedbd3] py-4 text-[10px] uppercase tracking-[.14em]">Thoughtfully made · Ships with care</p><button disabled={!variant} onClick={() => void addToBag()} className="mt-3 bg-[#30312b] px-6 py-4 text-[10px] uppercase tracking-[.2em] text-white hover:bg-[#494a42] disabled:opacity-45">Add to bag</button></div></div>{related.length > 0 && <section className="py-20"><p className="font-display mb-7 text-3xl">You may also love</p><div className="grid grid-cols-2 gap-4 lg:grid-cols-4">{related.map(p => <ProductCard key={p.id} product={p}/>)}</div></section>}</div>
}

function AuthPage({ register = false }: { register?: boolean }) {
  const navigate = useNavigate()
  const [name, setName] = useState(''); const [phone, setPhone] = useState(''); const [email, setEmail] = useState(''); const [password, setPassword] = useState(''); const [error, setError] = useState(''); const [busy, setBusy] = useState(false)
  async function submit(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError('')
    try {
      const response = register
        ? await api.post<{access: string; refresh: string}>('accounts/register/', { name, phone_number: phone, email, password })
        : await api.post<{access: string; refresh: string}>('token/', { username: email, password })
      localStorage.setItem('access_token', response.data.access); localStorage.setItem('refresh_token', response.data.refresh); window.dispatchEvent(new Event('authChanged')); navigate('/account')
    } catch (e) {
      const data = (e as {response?: {data?: unknown}})?.response?.data
      setError(data && typeof data === 'object' ? Object.entries(data).map(([key,value]) => `${key}: ${Array.isArray(value) ? value.join(', ') : String(value)}`).join(' · ') : 'We could not sign you in. Check your details and try again.')
    } finally { setBusy(false) }
  }
  const field = 'border border-[#dedbd3] bg-transparent px-4 py-3 text-sm outline-none focus:border-[#777368]'
  return <div className="mx-auto flex min-h-[65vh] max-w-[480px] flex-col justify-center px-5 py-16"><p className="text-center text-[10px] uppercase tracking-[.2em] text-[#857f73]">Your little corner</p><h1 className="font-display mt-3 text-center text-4xl">{register ? 'Make yourself at home' : 'Welcome back'}</h1><p className="mt-3 text-center text-sm text-[#777368]">{register ? 'Create an account to keep your favourites close.' : 'Sign in to find your saved pieces and orders.'}</p>{error && <p role="alert" className="mt-5 border border-[#c89b8e] bg-[#f4e9e5] p-3 text-sm text-[#723e32]">{error}</p>}<form className="mt-7 grid gap-4" onSubmit={submit}>{register && <><input required maxLength={160} value={name} onChange={e => setName(e.target.value)} placeholder="Your name" className={field}/><input required type="tel" value={phone} onChange={e => setPhone(e.target.value)} placeholder="Phone number" className={field}/></>}<input required type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="Email address" className={field}/><input required minLength={8} type="password" autoComplete={register ? 'new-password' : 'current-password'} value={password} onChange={e => setPassword(e.target.value)} placeholder="Password" className={field}/><button disabled={busy} className="mt-2 bg-[#30312b] py-4 text-[10px] uppercase tracking-[.2em] text-white disabled:opacity-50">{busy ? 'One moment…' : register ? 'Create account' : 'Sign in'}</button></form><p className="mt-6 text-center text-xs text-[#777368]">{register ? 'Already have an account?' : 'New here?'} <Link className="text-[#30312b] underline underline-offset-4" to={register ? '/login' : '/register'}>{register ? 'Sign in' : 'Create an account'}</Link></p></div>
}
export function LoginPage() { return <AuthPage/> }
export function RegisterPage() { return <AuthPage register/> }
export function SellerPage() { return <SellerOrders/> }
