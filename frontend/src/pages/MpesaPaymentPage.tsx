import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, CheckCircle2, CircleAlert, LoaderCircle } from 'lucide-react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { api } from '../services/api'

type Order = { id: number; order_number: string; payment_status: string; payment_method: string; grand_total: string }
type PaymentStatus = { order_id: number; order_number: string; grand_total: string; payment_method: string; payment_status: string; attempts: { id: number; phone_number: string; amount: string; status: string; checkout_request_id: string | null; result_description: string; mpesa_receipt_number: string | null }[]; detail?: string }
const money = (value: string) => `KES ${Number(value).toLocaleString('en-KE', {minimumFractionDigits: 2})}`
function normalizePhone(value: string) { const phone = value.replace(/[\s()+-]/g, ''); return phone.startsWith('0') ? `254${phone.slice(1)}` : phone }
function errorText(error: unknown) {
  const response = (error as {response?: {data?: {detail?: string; phone_number?: string[]}}})?.response?.data
  return response?.detail || response?.phone_number?.[0] || 'We could not reach the payment service. Try checking the payment status.'
}

export default function MpesaPaymentPage() {
  const { orderId = '' } = useParams()
  const location = useLocation()
  const paymentState = (location.state as {phoneNumber?: string; verificationPhone?: string; orderReference?: string} | null) || {}
  const statePhone = paymentState.phoneNumber || ''
  const verificationPhone = paymentState.verificationPhone || sessionStorage.getItem(`order-phone-${orderId}`) || ''
  const orderReference = paymentState.orderReference || sessionStorage.getItem(`order-ref-${orderId}`) || ''
  const [order, setOrder] = useState<Order | null>(null)
  const [payment, setPayment] = useState<PaymentStatus | null>(null)
  const [phone, setPhone] = useState(statePhone)
  const [message, setMessage] = useState('Preparing your M-Pesa prompt…')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const started = useRef(false)
  const loadedOrder = useRef('')

  useEffect(() => {
    if (loadedOrder.current === orderId) return
    loadedOrder.current = orderId
    void (async () => {
      try {
        const statusResponse = await api.get<PaymentStatus>(`payments/orders/${orderId}/status/`, { params: { order_reference: orderReference, verification_phone: verificationPhone } })
        setOrder({ id: statusResponse.data.order_id, order_number: statusResponse.data.order_number, payment_status: statusResponse.data.payment_status, payment_method: statusResponse.data.payment_method, grand_total: statusResponse.data.grand_total }); setPayment(statusResponse.data)
        const initialPhone = statePhone
        setPhone(initialPhone)
        if (statusResponse.data.payment_method !== 'mpesa') {
          setError('This order was not placed with M-Pesa.')
        } else if (statusResponse.data.payment_status !== 'paid' && statusResponse.data.attempts.length === 0 && /^254[17]\d{8}$/.test(normalizePhone(initialPhone)) && !started.current) {
          started.current = true
          setBusy(true)
          const startedResponse = await api.post<PaymentStatus>(`payments/orders/${orderId}/stk-push/`, { phone_number: normalizePhone(initialPhone), order_reference: orderReference, verification_phone: verificationPhone })
          setPayment(startedResponse.data)
          setMessage('The M-Pesa prompt has been sent. Enter your M-Pesa PIN on your phone to approve it.')
        } else {
          setMessage(statusResponse.data.attempts[0]?.result_description || 'Review the payment status and continue below.')
        }
      } catch (e) {
        const payload = (e as {response?: {data?: {payment?: PaymentStatus; detail?: string}}})?.response?.data
        if (payload?.payment) setPayment(payload.payment)
        setError(payload?.detail || errorText(e))
      } finally { setLoading(false); setBusy(false) }
    })()
  }, [orderId, statePhone, orderReference, verificationPhone])

  async function verify() {
    setBusy(true); setError('')
    try {
      const response = await api.post<PaymentStatus>(`payments/orders/${orderId}/status/`, { order_reference: orderReference, verification_phone: verificationPhone })
      setPayment(response.data)
      setMessage(response.data.attempts[0]?.result_description || 'Payment status refreshed.')
    } catch (e) { setError(errorText(e)) } finally { setBusy(false) }
  }

  async function retry() {
    const normalized = normalizePhone(phone)
    if (!/^254[17]\d{8}$/.test(normalized)) { setError('Enter a valid Kenyan M-Pesa number, such as 0712345678 or +254712345678.'); return }
    setBusy(true); setError('')
    try {
      const response = await api.post<PaymentStatus>(`payments/orders/${orderId}/stk-push/`, { phone_number: normalized, order_reference: orderReference, verification_phone: verificationPhone })
      setPayment(response.data); setMessage('A new M-Pesa prompt has been sent. Approve it on your phone.')
    } catch (e) {
      const payload = (e as {response?: {data?: {payment?: PaymentStatus; detail?: string}}})?.response?.data
      if (payload?.payment) setPayment(payload.payment)
      setError(payload?.detail || errorText(e))
    } finally { setBusy(false) }
  }

  const latest = payment?.attempts[0]
  const paid = payment?.payment_status === 'paid'
  const retryable = latest && ['failed', 'cancelled', 'initiation_failed'].includes(latest.status)
  return <main className="mx-auto flex min-h-[65vh] max-w-[760px] flex-col px-5 py-10 sm:px-8 sm:py-16">
    <Link to="/track" className="flex items-center gap-2 text-[10px] uppercase tracking-[.15em]"><ArrowLeft size={14}/> Track your order</Link>
    <section className="mt-9 border border-[#dedbd3] bg-[#f0ede6] p-6 sm:p-10">
      <p className="text-[10px] uppercase tracking-[.22em] text-[#857f73]">Secure M-Pesa checkout</p>
      <h1 className="font-display mt-3 text-4xl">{paid ? 'Payment received' : retryable ? 'Payment not completed' : 'Approve on your phone'}</h1>
      {order && <div className="mt-6 flex justify-between border-y border-[#dedbd3] py-4 text-sm"><span>{order.order_number} · Order total</span><strong>{money(order.grand_total)}</strong></div>}
      {loading || busy && !payment ? <p className="mt-6 flex items-center gap-2 text-sm text-[#777368]"><LoaderCircle size={16} className="animate-spin"/> Sending your payment request…</p> : <>
        <div className={`mt-6 flex gap-3 text-sm leading-6 ${paid ? 'text-emerald-800' : retryable ? 'text-[#895244]' : 'text-[#625d53]'}`}>
          {paid ? <CheckCircle2 className="mt-1 shrink-0" size={18}/> : retryable ? <CircleAlert className="mt-1 shrink-0" size={18}/> : <LoaderCircle className="mt-1 shrink-0" size={18}/>}
          <p>{paid ? `Your payment is confirmed${latest?.mpesa_receipt_number ? ` with receipt ${latest.mpesa_receipt_number}` : ''}.` : error || latest?.result_description || message}</p>
        </div>
        <p className="mt-4 text-xs text-[#777368]">Payment status: <span className="uppercase">{payment?.payment_status || 'pending'}</span>{latest && <> · Attempt: <span className="uppercase">{latest.status}</span></>}</p>
        {!paid && <>
          <label className="mt-6 grid max-w-sm gap-2 text-xs">M-Pesa phone number<input type="tel" autoComplete="tel" value={phone} onChange={e => setPhone(e.target.value)} placeholder="0712 345 678" className="border border-[#dedbd3] bg-[#f7f5f0] px-3 py-3 text-sm outline-none focus:border-[#777368]"/></label>
          <div className="mt-5 flex flex-wrap gap-3">
            <button disabled={busy || !latest?.checkout_request_id} onClick={() => void verify()} className="border border-[#30312b] px-5 py-3 text-[10px] uppercase tracking-[.14em] disabled:opacity-45">{busy ? 'Checking…' : 'Check payment status'}</button>
            {(!latest || retryable) && <button disabled={busy} onClick={() => void retry()} className="bg-[#30312b] px-5 py-3 text-[10px] uppercase tracking-[.14em] text-white disabled:opacity-45">{busy ? 'Sending…' : latest ? 'Retry M-Pesa' : 'Pay now'}</button>}
          </div>
        </>}
      </>}
      {error && <p role="alert" className="mt-4 text-sm text-[#895244]">{error}</p>}
      <p className="mt-7 border-t border-[#dedbd3] pt-4 text-xs leading-5 text-[#777368]">A request being accepted does not confirm payment. This page updates when Safaricom verifies the transaction.</p>
    </section>
    <Link to="/track" state={{ orderReference, phoneNumber: verificationPhone }} className="mt-5 self-end text-xs underline underline-offset-4">View order status</Link>
  </main>
}
