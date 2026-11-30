import { useEffect, useState, type FormEvent } from 'react'
import { ImagePlus, PackagePlus, Pencil, Plus, Trash2, X } from 'lucide-react'
import { api } from '../services/api'

type Category = { id: number; name: string; slug: string }
type Image = { id: number; image: string; alt_text: string }
type Variant = { id?: number; colour: string; sku: string; stock_quantity: number; is_available: boolean }
type Product = { id: number; name: string; slug: string; description: string; price: string; category: number; category_name: string; is_featured: boolean; is_active: boolean; images: Image[]; variants: Variant[] }
type Draft = { name: string; description: string; price: string; category: string; is_featured: boolean; is_active: boolean; variants: Variant[] }
const blank: Draft = { name: '', description: '', price: '', category: '', is_featured: false, is_active: true, variants: [] }

function errorMessage(error: unknown) {
  if (typeof error === 'object' && error && 'response' in error) {
    const data = (error as { response?: { data?: unknown; status?: number } }).response
    if (data?.status === 401 || data?.status === 403) return 'Sign in with a Django administrator account to manage products.'
    if (data?.data && typeof data.data === 'object') return Object.entries(data.data).map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(', ') : String(value)}`).join(' · ')
  }
  return 'The API could not be reached. Check that the Django server is running and try again.'
}

export default function ProductDashboard() {
  const [products, setProducts] = useState<Product[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [editing, setEditing] = useState<Product | null | undefined>(undefined)
  const [draft, setDraft] = useState<Draft>(blank)
  const [files, setFiles] = useState<File[]>([])

  async function refresh() {
    setLoading(true); setError('')
    try {
      const [p, c] = await Promise.all([api.get<Product[]>('products/'), api.get<Category[]>('categories/')])
      setProducts(p.data); setCategories(c.data)
    } catch (e) { setError(errorMessage(e)) } finally { setLoading(false) }
  }
  useEffect(() => { void refresh() }, [])

  function openForm(product?: Product) {
    setEditing(product ?? null)
    setDraft(product ? { name: product.name, description: product.description, price: product.price, category: String(product.category), is_featured: product.is_featured, is_active: product.is_active, variants: product.variants.map(v => ({ ...v })) } : { ...blank, category: categories[0] ? String(categories[0].id) : '' })
    setFiles([]); setError(''); setNotice('')
  }
  function closeForm() { setEditing(undefined); setFiles([]) }
  function setField<K extends keyof Draft>(key: K, value: Draft[K]) { setDraft(current => ({ ...current, [key]: value })) }
  function setVariant(index: number, key: keyof Variant, value: string | number | boolean) {
    setField('variants', draft.variants.map((v, i) => i === index ? { ...v, [key]: value } : v))
  }
  async function submit(e: FormEvent) {
    e.preventDefault(); setSaving(true); setError('')
    const data = new FormData()
    data.append('name', draft.name.trim()); data.append('description', draft.description)
    data.append('price', draft.price); data.append('category', draft.category)
    data.append('is_featured', String(draft.is_featured)); data.append('is_active', String(draft.is_active))
    data.append('variants', JSON.stringify(draft.variants.map(v => ({ ...v, colour: v.colour.trim(), sku: v.sku.trim(), stock_quantity: Number(v.stock_quantity) }))))
    files.forEach(file => data.append('uploads', file))
    try {
      if (editing) await api.patch(`products/${editing.id}/`, data, { headers: { 'Content-Type': 'multipart/form-data' } })
      else await api.post('products/', data, { headers: { 'Content-Type': 'multipart/form-data' } })
      closeForm(); setNotice(editing ? 'Product updated.' : 'Product created.'); await refresh()
    } catch (e) { setError(errorMessage(e)) } finally { setSaving(false) }
  }
  async function remove(product: Product) {
    if (!window.confirm(`Delete “${product.name}”? This also removes its images and variants.`)) return
    setError(''); setNotice('')
    try { await api.delete(`products/${product.id}/`); setProducts(current => current.filter(p => p.id !== product.id)); setNotice('Product deleted.') }
    catch (e) { setError(errorMessage(e)) }
  }

  return <main className="mx-auto min-h-[65vh] max-w-[1400px] px-5 py-12 sm:px-8 sm:py-16">
    <div className="flex flex-wrap items-end justify-between gap-5 border-b border-[#dedbd3] pb-7"><div><p className="text-[10px] uppercase tracking-[.22em] text-[#857f73]">Hearth & Haven · Studio</p><h1 className="font-display mt-3 text-4xl sm:text-5xl">Product management</h1><p className="mt-3 text-sm text-[#777368]">Manage your catalogue, imagery and colour stock.</p></div><button onClick={() => openForm()} className="flex items-center gap-2 bg-[#30312b] px-5 py-3 text-[10px] uppercase tracking-[.17em] text-white"><PackagePlus size={16}/> Add product</button></div>
    {error && <div role="alert" className="mt-6 border border-[#c89b8e] bg-[#f4e9e5] px-4 py-3 text-sm text-[#723e32]">{error}</div>}
    {notice && <div role="status" className="mt-6 border border-[#b9c3ad] bg-[#edf0e8] px-4 py-3 text-sm text-[#45513c]">{notice}</div>}
    {loading ? <p className="py-16 text-center text-sm text-[#777368]">Loading products…</p> : products.length === 0 ? <div className="py-20 text-center"><p className="font-display text-2xl">Your catalogue is ready for its first piece.</p><p className="mt-2 text-sm text-[#777368]">Add a product to make it available to the shop.</p></div> : <div className="mt-8 overflow-x-auto border-y border-[#dedbd3]"><table className="w-full min-w-[760px] text-left"><thead><tr className="text-[9px] uppercase tracking-[.16em] text-[#857f73]"><th className="py-4 font-normal">Product</th><th className="py-4 font-normal">Category</th><th className="py-4 font-normal">Price</th><th className="py-4 font-normal">Variants / stock</th><th className="py-4 font-normal">Status</th><th className="py-4 font-normal">Actions</th></tr></thead><tbody>{products.map(product => <tr key={product.id} className="border-t border-[#e8e5de] text-sm"><td className="py-4"><div className="flex items-center gap-3">{product.images[0] ? <img src={product.images[0].image} alt={product.images[0].alt_text || product.name} className="h-14 w-12 object-cover"/> : <span className="grid h-14 w-12 place-items-center bg-[#e9e5dc] text-[#a09a8e]"><ImagePlus size={17}/></span>}<span><span className="block">{product.name}</span><span className="text-xs text-[#857f73]">{product.is_featured ? 'Featured' : 'Standard'}</span></span></div></td><td>{product.category_name}</td><td>KES {Number(product.price).toLocaleString('en-KE', { minimumFractionDigits: 2 })}</td><td>{product.variants.length ? <span>{product.variants.length} colours · {product.variants.reduce((n, v) => n + v.stock_quantity, 0)} units</span> : <span className="text-[#857f73]">No variants</span>}</td><td><span className={product.is_active ? 'text-emerald-800' : 'text-[#857f73]'}>{product.is_active ? 'Active' : 'Inactive'}</span></td><td><div className="flex gap-2"><button aria-label={`Edit ${product.name}`} onClick={() => openForm(product)} className="border border-[#dedbd3] p-2 hover:bg-white"><Pencil size={15}/></button><button aria-label={`Delete ${product.name}`} onClick={() => void remove(product)} className="border border-[#dedbd3] p-2 text-[#895244] hover:bg-white"><Trash2 size={15}/></button></div></td></tr>)}</tbody></table></div>}
    {editing !== undefined && <div className="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-[#25251f]/50 p-3 sm:p-8" role="dialog" aria-modal="true" aria-labelledby="product-form-title"><form onSubmit={submit} className="my-4 w-full max-w-3xl bg-[#f7f5f0] p-5 shadow-xl sm:my-8 sm:p-8"><div className="flex items-start justify-between"><div><p className="text-[10px] uppercase tracking-[.2em] text-[#857f73]">Catalogue details</p><h2 id="product-form-title" className="font-display mt-2 text-3xl">{editing ? 'Edit product' : 'Add a product'}</h2></div><button type="button" onClick={closeForm} aria-label="Close" className="p-2"><X size={19}/></button></div>
      {error && <div role="alert" className="mt-4 border border-[#c89b8e] bg-[#f4e9e5] px-3 py-2 text-sm text-[#723e32]">{error}</div>}
      <div className="mt-6 grid gap-4 sm:grid-cols-2"><label className="grid gap-1.5 text-xs">Product name<input required maxLength={200} value={draft.name} onChange={e => setField('name', e.target.value)} className="border border-[#dedbd3] bg-white/50 px-3 py-2.5 text-sm"/></label><label className="grid gap-1.5 text-xs">Category<select required value={draft.category} onChange={e => setField('category', e.target.value)} className="border border-[#dedbd3] bg-white/50 px-3 py-2.5 text-sm"><option value="">Choose a category</option>{categories.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label><label className="grid gap-1.5 text-xs">Price (KES)<input required type="number" min="0" step="0.01" value={draft.price} onChange={e => setField('price', e.target.value)} className="border border-[#dedbd3] bg-white/50 px-3 py-2.5 text-sm"/></label><label className="grid gap-1.5 text-xs">Product photographs<input type="file" accept="image/*" multiple onChange={e => setFiles(Array.from(e.target.files ?? []))} className="border border-[#dedbd3] bg-white/50 px-3 py-2 text-xs"/><span className="text-[11px] text-[#857f73]">{editing?.images.length ? `${editing.images.length} existing image(s); new uploads are added.` : 'Select multiple image files.'}</span></label><label className="grid gap-1.5 text-xs sm:col-span-2">Description<textarea rows={3} value={draft.description} onChange={e => setField('description', e.target.value)} className="border border-[#dedbd3] bg-white/50 px-3 py-2.5 text-sm"/></label></div>
      <div className="mt-6 border-t border-[#dedbd3] pt-5"><div className="flex items-center justify-between"><div><h3 className="font-display text-xl">Colour variants</h3><p className="mt-1 text-xs text-[#857f73]">Each colour keeps its own SKU, stock and availability.</p></div><button type="button" onClick={() => setField('variants', [...draft.variants, { colour: '', sku: '', stock_quantity: 0, is_available: true }])} className="flex items-center gap-1 text-[10px] uppercase tracking-[.1em]"><Plus size={14}/> Add colour</button></div>
        {draft.variants.length > 0 && <div className="mt-4 grid gap-3">{draft.variants.map((variant, i) => <div key={i} className="grid grid-cols-2 gap-2 border border-[#e3e0d8] p-3 sm:grid-cols-[1fr_1fr_110px_auto_auto]"><label className="grid gap-1 text-[10px]">Colour<input required value={variant.colour} onChange={e => setVariant(i, 'colour', e.target.value)} className="min-w-0 border border-[#dedbd3] bg-white/50 px-2 py-2 text-sm"/></label><label className="grid gap-1 text-[10px]">SKU<input required value={variant.sku} onChange={e => setVariant(i, 'sku', e.target.value)} className="min-w-0 border border-[#dedbd3] bg-white/50 px-2 py-2 text-sm"/></label><label className="grid gap-1 text-[10px]">Stock<input required type="number" min="0" step="1" value={variant.stock_quantity} onChange={e => setVariant(i, 'stock_quantity', Number(e.target.value))} className="border border-[#dedbd3] bg-white/50 px-2 py-2 text-sm"/></label><label className="flex items-center gap-1 self-end pb-2 text-[10px]"><input type="checkbox" checked={variant.is_available} onChange={e => setVariant(i, 'is_available', e.target.checked)}/> Available</label><button type="button" aria-label="Remove colour variant" onClick={() => setField('variants', draft.variants.filter((_, j) => j !== i))} className="self-end p-2 text-[#895244]"><X size={15}/></button></div>)}</div>}</div>
      <div className="mt-6 flex flex-wrap gap-5 border-t border-[#dedbd3] pt-5 text-xs"><label className="flex items-center gap-2"><input type="checkbox" checked={draft.is_featured} onChange={e => setField('is_featured', e.target.checked)}/> Featured product</label><label className="flex items-center gap-2"><input type="checkbox" checked={draft.is_active} onChange={e => setField('is_active', e.target.checked)}/> Active on storefront</label></div>
      <div className="mt-7 flex justify-end gap-3"><button type="button" onClick={closeForm} className="border border-[#dedbd3] px-5 py-3 text-[10px] uppercase tracking-[.15em]">Cancel</button><button disabled={saving || !categories.length} className="bg-[#30312b] px-6 py-3 text-[10px] uppercase tracking-[.15em] text-white disabled:opacity-50">{saving ? 'Saving…' : editing ? 'Save changes' : 'Create product'}</button></div>
      {!categories.length && <p className="mt-3 text-right text-xs text-[#895244]">Create an active category in Django Admin before adding products.</p>}</form></div>}
  </main>
}
