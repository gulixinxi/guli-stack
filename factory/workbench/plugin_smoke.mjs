import assert from 'node:assert/strict'
import { mkdtempSync, rmSync } from 'node:fs'
import { join } from 'node:path'
import { apply } from '../package/src/guli/host.js'

const root = mkdtempSync(join(import.meta.dirname, 'plugin-smoke-'))
try {
  const routes = []
  apply({ effect(fn) { fn() }, connection: { fetch: { register(spec) { routes.push(spec) } } } }, {
    statePath: join(root, 'state.json'), projectRoot: root,
    registryPath: join(root, 'registry.json'), auditPath: join(root, 'audit.jsonl'),
    idempotencyPath: join(root, 'idempotency.json'), writeEnabled: false,
  })
  const health = routes.find((x) => x.path === '/api/guli-control/health')
  assert.ok(health)
  const response = await health.fetch(new Request('http://127.0.0.1/api/guli-control/health'))
  assert.equal(response.status, 200)
  assert.equal((await response.json()).role, 'control')
  console.log('actual isolated plugin health route: 200')
} finally {
  rmSync(root, { recursive: true, force: true })
}
