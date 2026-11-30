import { ArrowRight, ArrowUpRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ProductCard, SectionTitle } from '../components/Storefront'
import { products } from '../features/products'
import { ApiStatus } from '../components/ApiStatus'
import { useEffect, useState } from 'react'
import { api } from '../services/api'
import type { Product } from '../types/product'

type ApiProduct = { id: number; name: string; description: string; price: string; category_name: string; is_featured: boolean; images: {image: string}[]; variants: NonNullable<Product['variants']> }
function useCatalogue() {
  const [items, setItems] = useState(products)
  useEffect(() => { api.get<ApiProduct[]>('products/').then(({data}) => {
    if (!data.length) return
    setItems(data.map((item, index) => ({ id: item.id, name: item.name, description: item.description,
      category: item.category_name, price: Number(item.price), image: item.images[0]?.image || products[index % products.length].image,
      tag: item.is_featured ? 'Featured' : undefined, variants: item.variants })))
  }).catch(() => undefined) }, [])
  return items
}

export function HomePage() {
  const catalogue = useCatalogue()
  return <>
    <section className="relative mx-auto max-w-[1400px] px-4 pt-4 sm:px-8">
      <div className="relative min-h-[510px] overflow-hidden bg-[#d5cec1] sm:min-h-[620px]">
        <img src="https://images.unsplash.com/photo-1600210492486-724fe5c67fb0?auto=format&fit=crop&w=2200&q=90" alt="Sunlit, neutral living room with layered natural textures" className="absolute inset-0 h-full w-full object-cover object-center" />
        <div className="absolute inset-0 bg-gradient-to-r from-[#23231e]/60 via-[#23231e]/25 to-transparent" />
        <div className="relative flex min-h-[510px] max-w-xl flex-col justify-center px-7 py-16 text-white sm:min-h-[620px] sm:px-14">
          <p className="mb-3 text-[10px] uppercase tracking-[.25em]">The art of feeling at home</p><div className="mb-5"><ApiStatus /></div>
          <h1 className="font-display text-5xl leading-[1.08] sm:text-7xl">Make room<br />for <em>meaning.</em></h1>
          <p className="mt-5 max-w-sm text-sm leading-6 text-white/85">Thoughtful pieces, naturally beautiful. Find the small things that make a space feel like yours.</p>
          <Link to="/catalogue" className="mt-8 flex w-fit items-center gap-3 border border-white/70 px-5 py-3 text-[10px] uppercase tracking-[.17em] transition hover:bg-white hover:text-[#30312b]">Discover the collection<ArrowRight size={15} /></Link>
        </div>
        <div className="absolute bottom-5 right-6 flex items-center gap-2 text-[9px] uppercase tracking-[.16em] text-white"><span className="h-px w-8 bg-white" />01 / 03</div>
      </div>
    </section>
    <section id="collections" className="mx-auto max-w-[1400px] px-5 py-20 sm:px-8 sm:py-24">
      <SectionTitle eyebrow="A considered edit" title="Made to be lived with" link="Shop the edit" />
      <div className="grid grid-cols-2 gap-x-4 gap-y-9 sm:gap-x-6 lg:grid-cols-4">{catalogue.map((product) => <ProductCard key={product.id} product={product} />)}</div>
    </section>
    <section className="mx-auto grid max-w-[1400px] gap-4 px-5 sm:grid-cols-2 sm:px-8">
      <Link to="/catalogue" className="group relative h-[330px] overflow-hidden bg-[#ddd7ca] sm:h-[440px]"><img className="h-full w-full object-cover transition duration-700 group-hover:scale-105" src="https://images.unsplash.com/photo-1618221195710-dd6b41faaea6?auto=format&fit=crop&w=1200&q=85" alt="Softly layered neutral bedroom" /><div className="absolute inset-0 bg-black/15" /><div className="absolute bottom-6 left-6 text-white"><p className="text-[9px] uppercase tracking-[.2em]">Texture for the everyday</p><p className="font-display mt-2 text-3xl">The softer side</p><span className="mt-3 flex items-center gap-2 text-[10px] uppercase tracking-[.15em]">Explore textiles<ArrowUpRight size={14} /></span></div></Link>
      <Link to="/catalogue" className="group relative h-[330px] overflow-hidden bg-[#ddd7ca] sm:h-[440px]"><img className="h-full w-full object-cover transition duration-700 group-hover:scale-105" src="https://images.unsplash.com/photo-1616486338812-3dadae4b4ace?auto=format&fit=crop&w=1200&q=85" alt="Quietly curated living space with art and ceramics" /><div className="absolute inset-0 bg-black/20" /><div className="absolute bottom-6 left-6 text-white"><p className="text-[9px] uppercase tracking-[.2em]">Objects with a story</p><p className="font-display mt-2 text-3xl">Collected, not cluttered</p><span className="mt-3 flex items-center gap-2 text-[10px] uppercase tracking-[.15em]">Meet the makers<ArrowUpRight size={14} /></span></div></Link>
    </section>
    <section className="mx-auto max-w-[1400px] px-5 py-20 text-center sm:px-8 sm:py-28"><p className="text-[10px] uppercase tracking-[.22em] text-[#857f73]">Our point of view</p><p className="font-display mx-auto mt-5 max-w-3xl text-3xl leading-snug sm:text-5xl">A home is never finished. It simply becomes <em>a little more you.</em></p><Link to="/catalogue" className="mt-7 inline-flex items-center gap-2 border-b border-[#30312b] pb-1 text-[10px] uppercase tracking-[.17em]">Find your something<ArrowRight size={14} /></Link></section>
  </>
}

export function CataloguePage() {
  const catalogue = useCatalogue()
  return <div className="mx-auto max-w-[1400px] px-5 sm:px-8">
    <div className="flex items-end justify-between">
      <div className="border-b border-[#dedbd3] pb-8 pt-12 sm:pb-12 sm:pt-16"><p className="text-[10px] uppercase tracking-[.22em] text-[#857f73]">Objects for the everyday</p><h1 className="font-display mt-3 text-4xl sm:text-6xl">The collection</h1><p className="mt-4 max-w-lg text-sm leading-6 text-[#777368]">A thoughtful gathering of pieces made to bring a little more beauty to the everyday.</p></div>
      <span className="pb-9 text-xs text-[#817c70]">{catalogue.length} pieces</span>
    </div>
    <div className="flex gap-5 overflow-x-auto border-b border-[#dedbd3] py-4 text-[10px] uppercase tracking-[.12em] text-[#777368]"><button className="text-[#30312b]">All pieces</button><button>Ceramics</button><button>Textiles</button><button>Wall art</button><button>Objects</button></div>
    <div className="grid grid-cols-2 gap-x-4 gap-y-9 py-8 sm:grid-cols-3 sm:gap-x-6 lg:grid-cols-4">{catalogue.map((product) => <ProductCard key={product.id} product={product} />)}</div>
  </div>
}

