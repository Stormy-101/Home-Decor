import { ArrowRight, ShoppingBag } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { Product } from '../types/product'

export function ProductCard({ product }: { product: Product }) {
  return <article className="group">
    <Link to={`/products/${product.id}`} className="relative block aspect-[4/4.8] overflow-hidden rounded-sm bg-[#e9e5dc]">
      {product.image ? <img src={product.image} alt={product.name} className="h-full w-full object-cover transition duration-700 group-hover:scale-[1.04]" /> : <div className="grid h-full place-items-center px-4 text-center text-xs text-[#817c70]">Image coming soon</div>}
      {product.tag && <span className="absolute left-3 top-3 bg-[#f7f5f0] px-3 py-1 text-[10px] uppercase tracking-[.15em]">{product.tag}</span>}
    </Link>
    <div className="flex items-start justify-between pt-3">
      <div><p className="text-[10px] uppercase tracking-[.17em] text-[#817c70]">{product.category}</p><Link to={`/products/${product.id}`} className="mt-1 block text-sm hover:underline">{product.name}</Link><p className="mt-1 text-sm">KES {product.price.toLocaleString('en-KE', { minimumFractionDigits: 2 })}</p>{product.description && <p className="mt-2 line-clamp-2 text-xs leading-5 text-[#777368]">{product.description}</p>}{product.variants?.length ? <p className="mt-1 text-[10px] text-[#817c70]">{product.variants.length} colour options</p> : null}</div>
      <Link aria-label={`Choose options for ${product.name}`} title="Choose a colour and add to bag" to={`/products/${product.id}`} className="mt-1 rounded-full border border-[#dedbd3] p-2 hover:bg-[#34342e] hover:text-white"><ShoppingBag size={15} strokeWidth={1.5} /></Link>
    </div>
  </article>
}

export function SectionTitle({ eyebrow, title, link }: { eyebrow: string; title: string; link?: string }) {
  return <div className="mb-8 flex items-end justify-between"><div><p className="mb-2 text-[10px] uppercase tracking-[.2em] text-[#857f73]">{eyebrow}</p><h2 className="font-display text-3xl sm:text-4xl">{title}</h2></div>{link && <Link to="/catalogue" className="hidden items-center gap-2 text-xs uppercase tracking-[.13em] sm:flex">{link}<ArrowRight size={14} /></Link>}</div>
}

export function PageIntro({ eyebrow, title, copy }: { eyebrow: string; title: string; copy: string }) {
  return <div className="border-b border-[#dedbd3] pb-8 pt-12 sm:pb-12 sm:pt-16"><p className="text-[10px] uppercase tracking-[.22em] text-[#857f73]">{eyebrow}</p><h1 className="font-display mt-3 text-4xl sm:text-6xl">{title}</h1><p className="mt-4 max-w-lg text-sm leading-6 text-[#777368]">{copy}</p></div>
}

