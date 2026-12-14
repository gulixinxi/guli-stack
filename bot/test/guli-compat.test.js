import test from 'node:test'
import assert from 'node:assert/strict'
import { expectedSuiteVersion, checkControlCompat, resolveControl, CONTROL_BASES } from '../src/client/guli-compat.js'

test('未注入版本时常量返回 dev', () => {
  assert.equal(expectedSuiteVersion(), 'dev')
})

test('身份与版本校验', () => {
  assert.deepEqual(checkControlCompat(null), { ok: false, reason: 'health' })
  assert.deepEqual(checkControlCompat({ ok: true, package: 'ds-bot', role: 'control' }), { ok: false, reason: 'identity' })
  assert.deepEqual(checkControlCompat({ ok: true, package: 'guli-control', role: 'control', version: '0.0.1' }), { ok: true })
})

test('正式前缀在前，旧前缀兜底', async () => {
  assert.deepEqual(CONTROL_BASES, ['/api/guli-control', '/api/guli-bot'])
  const calls = []
  const original = globalThis.fetch
  globalThis.fetch = async (url) => {
    calls.push(url)
    if (url.startsWith('/api/guli-control')) return { ok: false, json: async () => ({}) }
    return { ok: true, json: async () => ({ ok: true, package: 'guli-control', role: 'control', version: 'dev' }) }
  }
  try {
    const result = await resolveControl()
    assert.equal(result.ok, true)
    assert.equal(result.base, '/api/guli-bot')
    assert.equal(result.uiPath, '/api/guli-bot/ui')
    assert.deepEqual(calls, ['/api/guli-control/health', '/api/guli-bot/health'])
  } finally {
    globalThis.fetch = original
  }
})

test('两个前缀都不通时返回 missing', async () => {
  const original = globalThis.fetch
  globalThis.fetch = async () => { throw new Error('offline') }
  try {
    assert.deepEqual(await resolveControl(), { ok: false, reason: 'missing' })
  } finally {
    globalThis.fetch = original
  }
})
