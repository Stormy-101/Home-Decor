import { useEffect, useState } from 'react'
import { api } from '../services/api'

type ApiStatusState = 'checking' | 'connected' | 'unavailable'

export function ApiStatus() {
  const [status, setStatus] = useState<ApiStatusState>('checking')

  useEffect(() => {
    api.get('health/')
      .then(() => setStatus('connected'))
      .catch(() => setStatus('unavailable'))
  }, [])

  const label = status === 'connected' ? 'Studio connected' : status === 'checking' ? 'Connecting to studio' : 'Studio offline'
  const color = status === 'connected' ? 'bg-emerald-700' : status === 'checking' ? 'bg-amber-600' : 'bg-[#9a5b4a]'

  return <span className="inline-flex items-center gap-2 text-[9px] uppercase tracking-[.15em] text-white/90"><span className={`h-1.5 w-1.5 rounded-full ${color}`} />{label}</span>
}
