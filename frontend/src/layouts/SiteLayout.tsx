import { ArrowRight, Instagram, Menu, Search, ShoppingBag, UserRound, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet } from 'react-router-dom'
import { api } from '../services/api'

export default function SiteLayout() {
  const [open, setOpen] = useState(false)
  const [cartCount, setCartCount] = useState(0)
  const [signedIn, setSignedIn] = useState(Boolean(localStorage.getItem('access_token')))
  useEffect(() => {
    const sync = () => {
      const authenticated = Boolean(localStorage.getItem('access_token'))
      setSignedIn(authenticated)
      if (authenticated) api.get<{items: {quantity: number}[]}>('cart/').then(({data}) => setCartCount(data.items.reduce((sum, item) => sum + item.quantity, 0))).catch(() => setCartCount(0))
      else setCartCount(0)
    }
    sync()
    window.addEventListener('cartUpdated', sync)
    window.addEventListener('authChanged', sync)
    return () => { window.removeEventListener('cartUpdated', sync); window.removeEventListener('authChanged', sync) }
  }, [])
  return <div className="min-h-screen bg-[#f7f5f0]">
    <div className="bg-[#30312b] px-4 py-2 text-center text-[9px] uppercase tracking-[.19em] text-white sm:text-[10px]">A softer space starts here · complimentary delivery over $150</div>
    <header className="relative z-20 border-b border-[#e7e4dc] bg-[#f7f5f0]"><div className="mx-auto flex h-[72px] max-w-[1400px] items-center justify-between px-5 sm:px-8">
      <button className="lg:hidden" onClick={() => setOpen(!open)} aria-label="Toggle menu">{open ? <X size={20} /> : <Menu size={20} />}</button>
      <nav className="hidden items-center gap-7 lg:flex"><NavLink className="navlink" to="/catalogue">Shop all</NavLink><a className="navlink" href="#collections">Collections</a><a className="navlink" href="#about">Our story</a></nav>
      <Link to="/" className="absolute left-1/2 -translate-x-1/2 text-center"><span className="font-display block text-[19px] leading-5 tracking-[.07em]">HEARTH <span className="text-[#b1a48e]">&</span> HAVEN</span><span className="mt-1 block text-[8px] uppercase tracking-[.3em] text-[#817c70]">thoughtful living</span></Link>
      <div className="flex items-center gap-3 sm:gap-5"><button aria-label="Search" className="hidden sm:block"><Search size={18} strokeWidth={1.4} /></button><Link to={signedIn ? '/account' : '/login'} aria-label="Account"><UserRound size={18} strokeWidth={1.4} /></Link><Link to="/cart" aria-label="Shopping bag" className="relative"><ShoppingBag size={18} strokeWidth={1.4} /><span className="absolute -right-2 -top-2 grid h-4 min-w-4 place-items-center rounded-full bg-[#30312b] px-1 text-[9px] text-white">{cartCount}</span></Link></div>
    </div>{open && <nav className="absolute left-0 right-0 top-full grid gap-4 border-b border-[#e7e4dc] bg-[#f7f5f0] px-6 py-6 lg:hidden"><Link onClick={() => setOpen(false)} to="/catalogue">Shop all</Link><a onClick={() => setOpen(false)} href="#collections">Collections</a><a onClick={() => setOpen(false)} href="#about">Our story</a></nav>}</header>
    <main><Outlet /></main>
    <footer id="about" className="mt-20 bg-[#30312b] text-[#f7f5f0]"><div className="mx-auto grid max-w-[1400px] gap-10 px-5 py-14 sm:grid-cols-2 sm:px-8 lg:grid-cols-4"><div className="sm:col-span-2"><p className="font-display text-2xl">HEARTH <span className="text-[#b8a98d]">&</span> HAVEN</p><p className="mt-3 max-w-sm text-xs leading-6 text-[#c1beb5]">Objects with a little soul. Made to bring warmth, texture and intention into the everyday.</p></div><div><p className="mb-4 text-[10px] uppercase tracking-[.2em]">Explore</p><div className="grid gap-3 text-xs text-[#c1beb5]"><Link to="/catalogue">Shop all</Link><Link to="/seller">Seller studio</Link><Link to="/admin/products">Product management</Link><Link to="/login">Your account</Link></div></div><div><p className="mb-4 text-[10px] uppercase tracking-[.2em]">Stay awhile</p><p className="text-xs leading-5 text-[#c1beb5]">Notes on slower living, thoughtful spaces and things we love.</p><div className="mt-4 flex border-b border-[#67675e] pb-2"><input aria-label="Email address" placeholder="Your email address" className="w-full bg-transparent text-xs outline-none placeholder:text-[#aba89d]"/><button aria-label="Subscribe"><ArrowRight size={15}/></button></div><Instagram className="mt-6" size={16}/></div></div><div className="border-t border-[#52534b] px-5 py-4 text-center text-[9px] tracking-[.1em] text-[#aaa79d]">© 2026 HEARTH & HAVEN · MADE FOR HOME</div></footer>
  </div>
}

