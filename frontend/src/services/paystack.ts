export function paymentHeading(status?: string, hasReference = true) {
  if (!hasReference) return 'Could not start Paystack checkout'
  switch (status) {
    case 'success': return 'Payment received'
    case 'failed': return 'Payment not completed'
    case 'abandoned': return 'Checkout not completed'
    case 'pending':
    case 'initializing': return 'Payment pending'
    default: return 'Checking your payment'
  }
}

export function checkoutUrl(value: string) {
  const url = new URL(value)
  if (url.origin !== 'https://checkout.paystack.com') throw new Error('Invalid Paystack destination')
  return url.href
}
