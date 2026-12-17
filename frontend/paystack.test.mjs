import test from 'node:test'
import assert from 'node:assert/strict'
import { paymentHeading, checkoutUrl } from './src/services/paystack.ts'

test('only verified success displays confirmation', () => {
  assert.equal(paymentHeading('success'), 'Payment received')
  for (const state of ['failed', 'pending', 'abandoned', 'initializing', undefined, 'paid'])
    assert.notEqual(paymentHeading(state), 'Payment received')
  assert.match(paymentHeading(undefined, false), /Could not start/)
})

test('redirect only to hosted checkout', () => {
  const url = 'https://checkout.paystack.com/abc'
  assert.equal(checkoutUrl(url), url)
  assert.throws(() => checkoutUrl('https://checkout.paystack.com.example.org/abc'))
  assert.throws(() => checkoutUrl('http://checkout.paystack.com/abc'))
})
