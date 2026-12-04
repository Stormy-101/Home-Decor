import { ArrowRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ProductCard, SectionTitle } from '../components/Storefront'
import { ApiStatus } from '../components/ApiStatus'
import { useEffect, useState } from 'react'
import { api } from '../services/api'
import type { Product } from '../types/product'

type ApiProduct = { id: number; name: string; description: string; price: string; category: number; category_name: string; is_featured: boolean; images: {image: string}[]; variants: NonNullable<Product['variants']> }
type ApiCategory = { id: number; name: string; slug: string }
type HeroCampaign = { heading: string; description: string; image_url: string; mobile_image_url: string | null; discount_badge: string; cta_text: string; cta_url: string }
const defaultHero = {
  heading: <>Make room<br />for <em>meaning.</em></>,
  description: 'Thoughtful pieces, naturally beautiful. Find the small things that make a space feel like yours.',
  image: 'https://images.unsplash.com/photo-1600210492486-724fe5c67fb0?auto=format&fit=crop&w=2200&q=90',
}

function useHeroCampaign() {
  const [campaign, setCampaign] = useState<HeroCampaign | null>(null)
  useEffect(() => { api.get<HeroCampaign | null>('campaigns/current/').then(({data}) => setCampaign(data)).catch(() => setCampaign(null)) }, [])
  return campaign
}

function useCatalogue() {
  const [items, setItems] = useState<Product[]>([])
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    let current = true
    setStatus('loading')
    api.get<ApiProduct[]>('products/').then(({data}) => {
      if (!current) return
      setItems(data.map(item => ({ id: item.id, name: item.name, description: item.description,
        category: item.category_name, categoryId: item.category, price: Number(item.price), image: item.images[0]?.image ?? '',
        tag: item.is_featured ? 'Featured' : undefined, variants: item.variants })))
      setStatus('ready')
    }).catch(() => { if (current) setStatus('error') })
    return () => { current = false }
  }, [attempt])
  return { items, status, retry: () => setAttempt(value => value + 1) }
}

export function HomePage() {
  const { items: catalogue, status, retry } = useCatalogue()
  const campaign = useHeroCampaign()
  return <>
    <section className="relative mx-auto max-w-[1400px] px-4 pt-4 sm:px-8">
      <div className="relative min-h-[510px] overflow-hidden bg-[#d5cec1] transition-colors duration-500 sm:min-h-[620px]">
        <picture key={campaign?.image_url ?? 'default-hero'} className="hero-campaign-enter absolute inset-0">
          {campaign?.mobile_image_url && <source media="(max-width: 639px)" srcSet={campaign.mobile_image_url} />}
          <img src={campaign?.image_url ?? defaultHero.image} alt="" className="h-full w-full object-cover object-center transition-opacity duration-700" />
        </picture>
        <div className="absolute inset-0 bg-gradient-to-r from-[#23231e]/60 via-[#23231e]/25 to-transparent" />
        <div className="relative flex min-h-[510px] max-w-xl flex-col justify-center px-7 py-16 text-white sm:min-h-[620px] sm:px-14">
          <p className="mb-3 text-[10px] uppercase tracking-[.25em]">The art of feeling at home</p><div className="mb-5"><ApiStatus /></div>
          {campaign?.discount_badge && <p className="mb-4 w-fit bg-white px-3 py-1.5 text-[10px] font-medium uppercase tracking-[.16em] text-[#30312b]">{campaign.discount_badge}</p>}
          <h1 key={campaign?.heading ?? 'default'} className="hero-campaign-enter font-display text-5xl leading-[1.08] sm:text-7xl">{campaign?.heading ?? defaultHero.heading}</h1>
          <p className="mt-5 max-w-sm text-sm leading-6 text-white/85">{campaign?.description || defaultHero.description}</p>
          {campaign ? <a href={campaign.cta_url} className="mt-8 flex w-fit items-center gap-3 border border-white/70 px-5 py-3 text-[10px] uppercase tracking-[.17em] transition hover:bg-white hover:text-[#30312b]">{campaign.cta_text}<ArrowRight size={15} /></a> : <Link to="/catalogue" className="mt-8 flex w-fit items-center gap-3 border border-white/70 px-5 py-3 text-[10px] uppercase tracking-[.17em] transition hover:bg-white hover:text-[#30312b]">Discover the collection<ArrowRight size={15} /></Link>}
        </div>
        <div className="absolute bottom-5 right-6 flex items-center gap-2 text-[9px] uppercase tracking-[.16em] text-white"><span className="h-px w-8 bg-white" />01 / 03</div>
      </div>
    </section>
    <section id="collections" className="mx-auto max-w-[1400px] px-5 py-20 sm:px-8 sm:py-24">
      <SectionTitle eyebrow="A considered edit" title="Made to be lived with" link="Shop the edit" />
      {status === 'loading' ? <p role="status" className="py-12 text-center text-sm text-[#777368]">Loading the collection…</p> : status === 'error' ? <div role="alert" className="py-12 text-center"><p className="text-sm text-[#777368]">We couldn’t load the collection. Please try again.</p><button onClick={retry} className="mt-4 border border-[#30312b] px-4 py-2 text-xs uppercase tracking-wider">Try again</button></div> : catalogue.length === 0 ? <p className="py-12 text-center text-sm text-[#777368]">New pieces are on their way. Please check back soon.</p> : <div className="grid grid-cols-2 gap-x-4 gap-y-9 sm:gap-x-6 lg:grid-cols-4">{catalogue.map((product) => <ProductCard key={product.id} product={product} />)}</div>}
    </section>
  </>
}

export function CataloguePage() {
  const { items: catalogue, status, retry } = useCatalogue()
  const [categories, setCategories] = useState<ApiCategory[]>([])
  const [categoriesError, setCategoriesError] = useState(false)
  const [selectedCategory, setSelectedCategory] = useState<number | null>(null)
  useEffect(() => {
    let current = true
    api.get<ApiCategory[]>('categories/').then(({data}) => {
      if (current) { setCategories(data); setCategoriesError(false) }
    }).catch(() => { if (current) setCategoriesError(true) })
    return () => { current = false }
  }, [])
  const visibleCatalogue = selectedCategory === null ? catalogue : catalogue.filter(product => product.categoryId === selectedCategory)
  return <div className="mx-auto max-w-[1400px] px-5 sm:px-8">
    <div className="flex items-end justify-between">
      <div className="border-b border-[#dedbd3] pb-8 pt-12 sm:pb-12 sm:pt-16"><p className="text-[10px] uppercase tracking-[.22em] text-[#857f73]">Objects for the everyday</p><h1 className="font-display mt-3 text-4xl sm:text-6xl">The collection</h1><p className="mt-4 max-w-lg text-sm leading-6 text-[#777368]">A thoughtful gathering of pieces made to bring a little more beauty to the everyday.</p></div>
      <span className="pb-9 text-xs text-[#817c70]">{status === 'ready' ? `${catalogue.length} pieces` : ''}</span>
    </div>
    <div aria-label="Filter products by category" className="flex gap-5 overflow-x-auto border-b border-[#dedbd3] py-4 text-[10px] uppercase tracking-[.12em] text-[#777368]"><button aria-pressed={selectedCategory === null} onClick={() => setSelectedCategory(null)} className={selectedCategory === null ? 'text-[#30312b]' : ''}>All pieces</button>{categories.map(category => <button key={category.id} aria-pressed={selectedCategory === category.id} onClick={() => setSelectedCategory(category.id)} className={selectedCategory === category.id ? 'text-[#30312b]' : ''}>{category.name}</button>)}</div>
    {categoriesError && <p role="status" className="pt-3 text-xs text-[#777368]">Category filters are temporarily unavailable; showing all products.</p>}
    {status === 'loading' ? <p role="status" className="py-16 text-center text-sm text-[#777368]">Loading the collection…</p> : status === 'error' ? <div role="alert" className="py-16 text-center"><p className="text-sm text-[#777368]">We couldn’t load the collection. Please try again.</p><button onClick={retry} className="mt-4 border border-[#30312b] px-4 py-2 text-xs uppercase tracking-wider">Try again</button></div> : visibleCatalogue.length === 0 ? <p className="py-16 text-center text-sm text-[#777368]">{selectedCategory === null ? 'No products are available right now. Please check back soon.' : 'No products in this category yet.'}</p> : <div className="grid grid-cols-2 gap-x-4 gap-y-9 py-8 sm:grid-cols-3 sm:gap-x-6 lg:grid-cols-4">{visibleCatalogue.map((product) => <ProductCard key={product.id} product={product} />)}</div>}
  </div>
}

