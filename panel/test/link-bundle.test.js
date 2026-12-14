import assert from 'node:assert/strict'
import { existsSync, readFileSync } from 'node:fs'
import { test } from 'node:test'
import { bundleLink } from '../scripts/build-link.mjs'

// link/ is a sibling package of the DSH monorepo; a standalone checkout of this plugin
// does not carry it, so the comparison is skipped rather than failed there.
const linkSrc = new URL('../link/src/index.ts', import.meta.url)

test('link.js is the build of ../link/src', { skip: !existsSync(linkSrc) && 'the link/ sibling package is not part of this checkout' }, async () => {
  assert.equal(await bundleLink(), readFileSync(new URL('../link.js', import.meta.url), 'utf8'), 'link.js is stale: run `npm run build` and commit it')
})
