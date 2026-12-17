import { useEffect, useRef, useState } from 'react'
import { X } from 'lucide-react'
import { api } from '../services/api'
import { mapProduct, type ApiProduct } from '../features/catalogue'
import { ProductCard } from './Storefront'

export default function ProductSearch({ close }: { close: () => void }) {
  const input = useRef<HTMLInputElement>(null)
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<ApiProduct[]>([])
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [attempt, setAttempt] = useState(0)
  const search = query.trim()

  useEffect(() => {
    if (!search) return
    const controller = new AbortController()
    const { signal } = controller
    const timer = setTimeout(async () => {
      try {
        const { data } = await api.get<ApiProduct[]>('products/', { params: { search }, signal })
        if (!signal.aborted) {
          setResults(data)
          setStatus('ready')
        }
      } catch {
        if (!signal.aborted) setStatus('error')
      }
    }, 300)
    return () => { clearTimeout(timer); controller.abort() }
  }, [search, attempt])

  return <section role="search" onKeyDown={e => { if (e.key === 'Escape') close() }}
    className="mx-auto max-h-[75dvh] max-w-[1200px] overflow-y-auto px-5 pb-6 sm:px-8">
    <div className="flex items-center gap-4 border-b border-[#dedbd3]">
      <input autoFocus ref={input} aria-label="Search products" placeholder="Search products"
        className="min-w-0 flex-1 bg-transparent py-3" value={query} onChange={e => {
          if (e.target.value.trim() !== search) setStatus('loading')
          setQuery(e.target.value)
        }}/>
      {query && <button className="text-xs underline" onClick={() => { setQuery(''); input.current?.focus() }}>Clear</button>}
      <button aria-label="Close search" onClick={close}><X size={18}/></button>
    </div>
    {search && <div className="mt-5 text-sm" aria-live="polite">
      {status === 'loading' ? 'Searching...' : status === 'error' ?
        <p role="alert">Unable to search. <button className="underline" onClick={() => { setStatus('loading'); setAttempt(n => n + 1) }}>Try again</button></p>
        : results.length === 0 ? 'No products found. Try another name or description.'
        : <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {results.map(item => <ProductCard key={item.id} product={mapProduct(item)}/>)}
        </div>}
    </div>}
  </section>
}
