import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { apply, healthPayload, name } from '../src/guli/host.js'

const pkg = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8'))

test('模块名与包身份一致', () => {
  assert.equal(name, 'guli-control')
  const health = healthPayload()
  assert.equal(health.ok, true)
  assert.equal(health.package, 'guli-control')
  assert.equal(health.role, 'control')
  assert.equal(health.version, pkg.version)
  assert.equal(health.suiteVersion, pkg.guli?.suiteVersion ?? pkg.version)
  assert.equal(health.uiPath, '/api/guli-control/ui')
})

test('正式前缀与别名前缀各注册一遍', () => {
  const specs = []
  const ctx = {
    effect(fn) { fn() },
    connection: { fetch: { register(spec) { specs.push(spec) } } },
  }
  apply(ctx, {})
  const paths = specs.map((spec) => spec.path).sort()
  const expected = []
  for (const base of ['/api/guli-control', '/api/guli-bot']) {
    for (const suffix of ['/health', '/snapshot', '/ui', '/actions', '/registry', '/answer']) {
      expected.push(`${base}${suffix}`)
    }
  }
  assert.deepEqual(paths, expected.sort())
  assert.equal(specs.filter((spec) => spec.methods.includes('POST')).length, 6)
})
