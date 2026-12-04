import { Bot, LoaderCircle, MessageCircle, Plus, Send, X } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { api } from '../services/api'

type Conversation = { id: string; title: string; created_at: string; updated_at: string }
type Message = { id: number; role: 'user' | 'assistant'; content: string; created_at: string }
type ConversationDetail = Conversation & { messages: Message[] }
type ApiError = { response?: { status?: number; data?: { detail?: string } } }

export default function DecorAIWidget() {
  const [open, setOpen] = useState(false)
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [activeId, setActiveId] = useState<string | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const [pendingMessageId, setPendingMessageId] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return
    let cancelled = false
    setLoading(true); setError('')
    api.get<Conversation[]>('assistant/conversations/').then(async ({ data }) => {
      if (cancelled) return
      setConversations(data)
      if (!data.length) { setMessages([]); setActiveId(null); return }
      const { data: detail } = await api.get<ConversationDetail>(`assistant/conversations/${data[0].id}/`)
      if (!cancelled) { setMessages(detail.messages); setActiveId(detail.id) }
    }).catch(() => { if (!cancelled) setError('We could not load your Decor AI history. Please try again.') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [open])

  async function selectConversation(id: string) {
    setLoading(true); setError('')
    try {
      const { data } = await api.get<ConversationDetail>(`assistant/conversations/${id}/`)
      setActiveId(data.id); setMessages(data.messages); setPendingMessageId(null)
    } catch { setError('We could not open that conversation. Please try again.') }
    finally { setLoading(false) }
  }

  async function newConversation() {
    setError(''); setLoading(true)
    try {
      const { data } = await api.post<Conversation>('assistant/conversations/')
      setConversations(current => [data, ...current]); setActiveId(data.id); setMessages([]); setPendingMessageId(null)
    } catch { setError('We could not start a conversation. Please try again.') }
    finally { setLoading(false) }
  }

  async function sendMessage(event: FormEvent) {
    event.preventDefault()
    const content = input.trim()
    if (!content || sending) return
    const clientMessageId = pendingMessageId ?? crypto.randomUUID()
    setPendingMessageId(clientMessageId)
    setSending(true); setError(''); setInput('')
    try {
      let id = activeId
      if (!id) {
        const created = await api.post<Conversation>('assistant/conversations/')
        id = created.data.id; setActiveId(id); setConversations(current => [created.data, ...current])
      }
      const { data } = await api.post<{ message: Message }>(`assistant/conversations/${id}/messages/`, { content, client_message_id: clientMessageId }, { timeout: 35000 })
      const userMessage: Message = { id: -data.message.id, role: 'user', content, created_at: new Date().toISOString() }
      setMessages(current => [...current, userMessage, data.message])
      setPendingMessageId(null)
      try {
        const { data: list } = await api.get<Conversation[]>('assistant/conversations/')
        setConversations(list)
      } catch {
        // A history refresh failure must not turn a successful send into a retry.
      }
    } catch (e) {
      setInput(content)
      const apiError = e as ApiError
      setError(apiError.response?.data?.detail ?? 'Decor AI could not reply just now. Your message is ready to retry.')
    } finally { setSending(false) }
  }

  return <>
    {open && <section aria-label="Decor AI chat" className="fixed inset-x-3 bottom-20 z-50 flex h-[min(680px,calc(100dvh-7rem))] flex-col overflow-hidden rounded-sm border border-[#dedbd3] bg-[#f7f5f0] shadow-2xl sm:inset-auto sm:bottom-24 sm:right-6 sm:w-[400px]">
      <header className="flex items-center justify-between bg-[#30312b] px-4 py-3 text-white">
        <div className="flex items-center gap-3"><span className="grid h-9 w-9 place-items-center rounded-full bg-white/10"><Bot size={19}/></span><div><p className="font-display text-lg">Decor AI</p><p className="text-[9px] uppercase tracking-[.15em] text-white/65">Your home, thoughtfully found</p></div></div>
        <button onClick={() => setOpen(false)} aria-label="Close Decor AI" className="p-2 text-white/80 hover:text-white"><X size={18}/></button>
      </header>
      <>
        <div className="flex items-center gap-2 border-b border-[#dedbd3] px-3 py-2">
          <select aria-label="Conversation history" value={activeId ?? ''} onChange={e => e.target.value && void selectConversation(e.target.value)} className="min-w-0 flex-1 bg-transparent py-2 text-xs outline-none">
            {!conversations.length && <option value="">New conversation</option>}
            {conversations.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}
          </select>
          <button onClick={() => void newConversation()} aria-label="New conversation" className="flex items-center gap-1 border border-[#dedbd3] px-2 py-2 text-[9px] uppercase tracking-[.1em] hover:bg-[#eeebe4]"><Plus size={13}/> New</button>
        </div>
        <div className="flex-1 space-y-3 overflow-y-auto px-4 py-4" aria-live="polite">
          {loading ? <div className="flex items-center justify-center gap-2 py-12 text-xs text-[#777368]"><LoaderCircle size={15} className="animate-spin"/>Loading your conversations…</div> : !messages.length ? <div className="mx-auto max-w-[270px] py-12 text-center"><Bot size={25} className="mx-auto text-[#857f73]"/><p className="font-display mt-3 text-xl">How can I help you feel at home?</p><p className="mt-2 text-xs leading-5 text-[#777368]">Ask about products, materials, prices, availability, or where to begin.</p></div> : messages.map(message => <div key={message.id} className={`max-w-[88%] whitespace-pre-wrap rounded-sm px-3 py-2.5 text-sm leading-6 ${message.role === 'user' ? 'ml-auto bg-[#30312b] text-white' : 'mr-auto border border-[#e4dfd5] bg-white/70 text-[#34342e]'}`}>{message.content}</div>)}
          {sending && <div className="mr-auto flex items-center gap-2 border border-[#e4dfd5] bg-white/70 px-3 py-2.5 text-xs text-[#777368]"><LoaderCircle size={14} className="animate-spin"/>Decor AI is thinking…</div>}
          {error && <p role="alert" className="border border-[#c89b8e] bg-[#f4e9e5] p-2.5 text-xs leading-5 text-[#723e32]">{error}</p>}
        </div>
        <form onSubmit={sendMessage} className="flex items-end gap-2 border-t border-[#dedbd3] bg-white/50 p-3">
          <textarea value={input} onChange={e => { setInput(e.target.value); setPendingMessageId(null) }} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); e.currentTarget.form?.requestSubmit() } }} maxLength={4000} rows={1} placeholder="Ask Decor AI…" aria-label="Message Decor AI" className="max-h-28 min-h-11 flex-1 resize-y border border-[#dedbd3] bg-[#f7f5f0] px-3 py-3 text-sm outline-none focus:border-[#857f73]"/>
          <button disabled={!input.trim() || sending} aria-label="Send message" className="grid h-11 w-11 place-items-center bg-[#30312b] text-white disabled:opacity-40"><Send size={16}/></button>
        </form>
      </>
    </section>}
    <button onClick={() => setOpen(value => !value)} aria-expanded={open} aria-label={open ? 'Close Decor AI chat' : 'Open Decor AI chat'} className="fixed bottom-5 right-5 z-50 flex items-center gap-2 rounded-full bg-[#30312b] px-4 py-3 text-white shadow-lg transition hover:bg-[#484940] sm:bottom-6 sm:right-6"><MessageCircle size={18}/><span className="text-[10px] uppercase tracking-[.13em]">Decor AI</span></button>
  </>
}
