const { chromium } = require('D:/guli/projects/ds-bot-port/fish-0.5.1/package/node_modules/playwright-core')

;(async () => {
  const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true })
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  const errors = []
  page.on('pageerror', (e) => errors.push(String(e)))
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()) })
  await page.goto('http://127.0.0.1:8540/', { waitUntil: 'load', timeout: 30000 })
  await page.waitForTimeout(2500)
  const frame = page.frames().find(f => f.url() === 'about:srcdoc')
  console.log('source labels:', await frame.locator('.card-source').allInnerTexts())
  console.log('meta source:', await frame.locator('.meta-row').filter({ hasText: '来源' }).allInnerTexts())
  const rec = frame.locator('.guli-recommend')
  console.log('recommend count:', await rec.count())
  if (await rec.count()) console.log('recommend text:', await rec.first().innerText())
  const btn = frame.getByRole('button', { name: '填入建议' })
  if (await btn.count()) {
    await btn.first().click()
    await page.waitForTimeout(300)
    console.log('note:', await frame.locator('#decisionNote').inputValue())
  }
  await page.screenshot({ path: 'D:/guli/projects/guli-bot/build/guli-desktop-panel-recommend-1920.png' })
  console.log('errors', JSON.stringify(errors))
  await browser.close()
})().catch((e) => { console.error(e); process.exit(1) })
