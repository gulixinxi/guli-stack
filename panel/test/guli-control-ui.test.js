// 控制面显示层契约：面板标题、页内品牌与请求前缀都不能回退到旧称。
import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const read = (path) => readFileSync(join(ROOT, path), 'utf8')

test('面板模板标题与页内品牌都是谷粒面板', () => {
  const html = read('src/guli/ui/template.html')
  assert.match(html, /<title>谷粒面板<\/title>/)
  assert.match(html, /<span class="brand-name">谷粒面板<\/span>/)
  assert.match(html, /id="sideFoot">谷粒面板<br>数据已同步/)
  assert.ok(!/Guli Control/.test(html), '模板里不应再有 Guli Control')
  assert.ok(!/DS Bot/.test(html), '模板里不应有 DS Bot 上游文案')
})

test('面板客户端只用新前缀，席位与事件同源', () => {
  const client = read('src/guli-client/panel.js')
  assert.match(client, /export const PANEL_ID = 'guli-control'/)
  for (const path of ['snapshot', 'actions', 'registry', 'answer']) {
    assert.match(client, new RegExp(`api/guli-control/${path}`), `缺少 api/guli-control/${path}`)
  }
  assert.ok(!/api\/guli-bot\//.test(client), '客户端不应再请求旧前缀')
  assert.match(client, /guli-control:action/)
})

test('构建产物已带上新文案', () => {
  const built = read('client.js')
  assert.match(built, /谷粒面板/)
  assert.ok(!/Guli Control/.test(built), '构建产物里不应再有 Guli Control')
  const template = read('src/guli-client/guli-template.js')
  assert.match(template, /谷粒面板/)
  assert.ok(!/Guli Control/.test(template))
})

test('侧边栏席位标签是谷粒面板', () => {
  const index = read('src/guli-client/index.js')
  assert.match(index, /label: \(\) => '谷粒面板'/)
})
