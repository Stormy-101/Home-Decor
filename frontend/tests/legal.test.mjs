import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { chromium } from 'playwright-core'
import { preview } from 'vite'

let server, browser, origin
before(async () => {
  server = await preview({ preview: { host: '127.0.0.1', port: 0 } })
  origin = server.resolvedUrls.local[0]
  browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'chrome' })
})
after(async () => {
  await browser?.close()
  server?.httpServer.close()
})

async function guest(width) {
  const page = await browser.newPage({ viewport: { width, height: 800 } })
  await page.route('**/*', route => route.request().url().startsWith(origin)
    ? route.continue() : route.abort())
  return page
}

for (const [path, title, phrase] of [
  ['privacy-policy/', 'Privacy Policy', 'Facebook Login is planned'],
  ['data-deletion/', 'User Data Deletion', 'reviews each request manually'],
]) {
  test(title + ' is public and survives refresh', async () => {
    const page = await guest(320)
    assert.equal((await page.goto(origin + path)).status(), 200)
    const heading = page.getByRole('heading', { level: 1, name: title })
    await heading.waitFor()
    assert.equal((await page.reload()).status(), 200)
    await heading.waitFor()
    assert.equal(await page.title(), title + ' | Verdant Decor')
    assert.match(await page.locator('meta[name=description]').getAttribute('content'), /Kenya|guest order/)
    const article = await page.locator('article').innerText()
    for (const value of [phrase, 'Ohes Tech Hub', 'Verdant Decor', 'Kenya', 'devbystormy@gmail.com', 'https://verdantdecor.co.ke']) {
      assert.ok(article.includes(value), value)
    }
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 320)
    for (const [name, href] of [['Privacy Policy', '/privacy-policy/'], ['Data Deletion', '/data-deletion/']]) {
      const link = page.locator('footer').getByRole('link', { name, exact: true })
      assert.equal(await link.count(), 1)
      assert.equal(await link.getAttribute('href'), href)
      if (href !== '/' + path) await link.press('Enter')
    }
    await page.locator('h1:focus').waitFor()
    assert.notEqual(page.url(), origin + path)
    await page.close()
  })
}

for (const [path, title] of [['track', 'Track your order'], ['checkout', 'Checkout'], ['admin/products', 'Product management']]) {
  test('Guest route /' + path, async () => {
    const page = await guest(1280)
    await page.goto(origin + path)
    assert.equal(await page.locator('h1').first().innerText({ timeout: 5000 }), title)
    await page.close()
  })
}

test('Mobile navigation exposes its state and reaches both sections by keyboard', async () => {
  const page = await guest(375)
  await page.goto(origin + 'privacy-policy/')
  const toggle = page.getByRole('button', { name: 'Toggle menu' })
  const menu = page.getByRole('navigation', { name: 'Mobile' })
  for (const [name, hash] of [['Our story', '#about'], ['Collections', '#collections']]) {
    await toggle.press('Enter')
    assert.equal(await toggle.getAttribute('aria-expanded'), 'true')
    assert.equal(await toggle.getAttribute('aria-controls'), await menu.getAttribute('id'))
    await menu.getByRole('link', { name }).press('Enter')
    await page.waitForURL('**/' + (hash === '#about' ? 'privacy-policy/' : '') + hash)
    assert.equal(await toggle.getAttribute('aria-expanded'), 'false')
    assert.equal(await menu.count(), 0)
    await page.waitForFunction(selector => {
      const rect = document.querySelector(selector)?.getBoundingClientRect()
      return rect && rect.top < innerHeight && rect.bottom > 0
    }, hash, { timeout: 5000 })
  }
  await page.close()
})
