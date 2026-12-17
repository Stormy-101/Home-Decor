import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { checkoutUrl, paymentHeading } from '../services/paystack'
import { api } from '../services/api'

type Verification = { reference: string; status: 'initializing' | 'pending' | 'success' | 'failed' | 'abandoned'; amount: string; currency: string; failure_reason: string; gateway_response: string }

export default function PaystackReturnPage() {
  const [params] = useSearchParams()
  const id = params.get('order_id') || ''
  const orderId = /^[1-9][0-9]*$/.test(id) ? id : ''
  const reference = params.get('reference') || params.get('trxref') || sessionStorage.getItem(`paystack-ref-${orderId}`) || ''
  const orderReference = sessionStorage.getItem(`order-ref-${orderId}`) || ''
  const email = sessionStorage.getItem(`order-email-${orderId}`) || ''
  const phone = sessionStorage.getItem(`order-phone-${orderId}`) || ''
  const [payment, setPayment] = useState<Verification | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function verify() {
    if (orderReference && !reference) {
      setError('Your order is saved. Retry Paystack checkout below.')
      return
    }
    if (!orderId || !reference || !orderReference || ((!email || !phone) && !localStorage.getItem('access_token'))) {
      setError('We could not match this payment with its checkout. Track the order using your reference and phone number.')
      return
    }
    setBusy(true); setError('')
    try {
      const { data } = await api.post<Verification>(`payments/paystack/orders/${orderId}/verify/`, {
        reference, order_reference: orderReference, email, phone_number: phone,
      })
      if (data.status === 'success' && sessionStorage.getItem('active-card-order') === orderId) {
        sessionStorage.removeItem('active-card-order')
        window.dispatchEvent(new Event('cartUpdated'))
      }
      setPayment(data)
    } catch (e) {
      const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setError(detail || 'We could not confirm the payment right now. Check again shortly.')
    } finally { setBusy(false) }
  }

  useEffect(() => { void verify() }, [])

  async function retry() {
    if (!orderId || !orderReference || ((!email || !phone) && !localStorage.getItem('access_token'))) { setError('Checkout details are missing. Track your order and contact the shop for help.'); return }
    setBusy(true); setError('')
    try {
      const { data } = await api.post<{ reference: string; authorization_url: string }>(`payments/paystack/orders/${orderId}/initialize/`, {
        order_reference: orderReference, email, phone_number: phone,
      })
      sessionStorage.setItem(`paystack-ref-${orderId}`, data.reference)
      window.location.assign(checkoutUrl(data.authorization_url))
    } catch (e) {
      const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setError(detail || 'We could not restart card checkout. Please try again.')
    } finally { setBusy(false) }
  }

  const paid = payment?.status === 'success'
  const terminalFailure = payment?.status === 'failed' || payment?.status === 'abandoned'
  const canRetry = terminalFailure || payment?.status === "pending" || (!reference && Boolean(orderId && orderReference))
  return <main className="mx-auto flex min-h-[65vh] max-w-[720px] flex-col px-5 py-12 sm:px-8 sm:py-16">
    <p className="text-[10px] uppercase tracking-[.22em] text-[#857f73]">Secure hosted checkout</p>
    <h1 className="font-display mt-3 text-4xl sm:text-5xl">{paymentHeading(payment?.status, Boolean(reference))}</h1>
    <section className="mt-7 border border-[#dedbd3] bg-[#f0ede6] p-6 sm:p-9">
      {busy && !payment ? <p className="text-sm text-[#777368]">Verifying directly with Paystack…</p> : <>
        {payment && <><p className="mb-4 text-sm">Order {orderReference} ? KES {Number(payment.amount).toLocaleString('en-KE', { minimumFractionDigits: 2 })}</p><div className="flex justify-between gap-4 border-b border-[#dedbd3] pb-4 text-sm"><span>Payment reference</span><strong className="break-all text-right">{payment.reference}</strong></div><p className="mt-4 text-sm">Status: <span className="font-medium capitalize">{payment.status}</span></p>{payment.gateway_response && <p className="mt-2 text-sm text-[#777368]">{payment.gateway_response}</p>}{payment.failure_reason && <p className="mt-2 text-sm text-[#895244]">{payment.failure_reason}</p>}</>}
        {error && <p role="alert" className="text-sm text-[#895244]">{error}</p>}
        {!payment && !error && <p className="text-sm text-[#777368]">We are checking the transaction status.</p>}
        <div className="mt-6 flex flex-wrap gap-3">
          {!paid && reference && <button disabled={busy} onClick={() => void verify()} className="border border-[#30312b] px-5 py-3 text-[10px] uppercase tracking-[.14em] disabled:opacity-50">{busy ? 'Checking…' : 'Check again'}</button>}
          {canRetry && <button disabled={busy} onClick={() => void retry()} className="bg-[#30312b] px-5 py-3 text-[10px] uppercase tracking-[.14em] text-white disabled:opacity-50">{payment?.status === 'pending' ? 'Resume Paystack checkout' : 'Try card checkout again'}</button>}
          <Link to="/track" state={{ orderReference, phoneNumber: phone }} className="px-3 py-3 text-xs underline">Track order</Link>
        </div>
      </>}
      <p className="mt-7 border-t border-[#dedbd3] pt-4 text-xs leading-5 text-[#777368]">The order is marked paid only after the server verifies the transaction with Paystack.</p>
    </section>
  </main>
}
