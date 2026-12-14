const { chromium } = require('D:/guli/projects/ds-bot-port/fish-0.5.1/package/node_modules/playwright-core')

;(async () => {
  const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true })
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  const errors = []
  page.on('pageerror', (error) => errors.push(String(error)))
  page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()) })
  await page.goto('http://127.0.0.1:8540/', { waitUntil: 'load', timeout: 30000 })
  await page.waitForTimeout(2500)
  console.log('title', await page.title())
  for (const frame of page.frames()) {
    const text = await frame.locator('body').innerText().catch(() => '')
    console.log('FRAME', frame.url(), text.slice(0, 180).replace(/\n/g, ' | '))
  }
  await page.screenshot({ path: 'D:/guli/projects/guli-bot/build/guli-desktop-panel-readable-1920.png', fullPage: true })
  console.log('errors', JSON.stringify(errors))
  await browser.close()
})().catch((error) => { console.error(error); process.exit(1) })

