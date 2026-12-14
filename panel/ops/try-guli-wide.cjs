const { chromium } = require('D:/guli/projects/ds-bot-port/fish-0.5.1/package/node_modules/playwright-core')

;(async () => {
  const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true })
  for (const zoom of [1.3, 1.35, 1.4]) {
    const page = await browser.newPage({ viewport: { width: 1920, height: 1000 } })
    await page.goto('http://127.0.0.1:8540/', { waitUntil: 'load', timeout: 30000 })
    await page.waitForTimeout(1500)
    const frame = page.frames().find(f => f.url() === 'about:srcdoc')
    await frame.evaluate((z) => {
      const style = document.createElement('style')
      style.textContent = `html,body{overflow:hidden!important;background:#f4f5f7!important}.app{width:calc(100% / ${z})!important;height:calc(100vh / ${z})!important;transform:scale(${z});transform-origin:top left;overflow:hidden!important}`
      document.head.appendChild(style)
    }, zoom)
    await page.waitForTimeout(300)
    await page.screenshot({ path: `D:/guli/projects/guli-bot/build/guli-transform-wide-${String(zoom).replace('.', '_')}.png` })
    const info = await frame.evaluate(() => {
      const r = document.querySelector('.ins-actions')?.getBoundingClientRect()
      return { bottom: r ? Math.round(r.bottom) : null, viewport: innerHeight, footer: document.querySelector('.composer')?.getBoundingClientRect().bottom }
    })
    console.log(zoom, info)
    await page.close()
  }
  await browser.close()
})().catch((error) => { console.error(error); process.exit(1) })
