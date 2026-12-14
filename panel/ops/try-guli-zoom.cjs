const { chromium } = require('D:/guli/projects/ds-bot-port/fish-0.5.1/package/node_modules/playwright-core')

;(async () => {
  const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true })
  const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } })
  await page.goto('http://127.0.0.1:8540/', { waitUntil: 'load', timeout: 30000 })
  await page.waitForTimeout(2000)
  const frame = page.frames().find(f => f.url() === 'about:srcdoc')
  if (!frame) throw new Error('panel frame not found')
  for (const zoom of [1.2, 1.3, 1.4]) {
    await frame.evaluate((z) => {
      const old = document.getElementById('__guli_readability_test')
      if (old) old.remove()
      const style = document.createElement('style')
      style.id = '__guli_readability_test'
      style.textContent = `.app{zoom:${z};width:calc(100% / ${z});height:calc(100vh / ${z})}`
      document.head.appendChild(style)
    }, zoom)
    await page.waitForTimeout(300)
    await page.screenshot({ path: `D:/guli/projects/guli-bot/build/guli-zoom-${String(zoom).replace('.', '_')}.png`, fullPage: true })
    const metrics = await frame.evaluate(() => ({ sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth, sh: document.documentElement.scrollHeight, ch: document.documentElement.clientHeight }))
    console.log(zoom, metrics)
  }
  await browser.close()
})().catch((error) => { console.error(error); process.exit(1) })
