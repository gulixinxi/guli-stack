import { createRequire } from 'node:module'
import { readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)
const { build } = require('D:/guli/projects/guli-bot/.build-tools/node_modules/esbuild')

const PLUGIN = dirname(dirname(fileURLToPath(import.meta.url)))
const OUTPUT = join(PLUGIN, 'client.js')
const PLATFORM_MODULES = ['react', 'react-dom', '@deepseek-ai/dsh-client-ui-primitives']

const result = await build({
  absWorkingDir: PLUGIN,
  entryPoints: ['src/guli-client/index.js'],
  bundle: true,
  format: 'cjs',
  platform: 'browser',
  target: 'es2022',
  external: PLATFORM_MODULES,
  treeShaking: false,
  charset: 'utf8',
  write: false,
  logLevel: 'silent',
})

if (result.warnings.length > 0) {
  throw new Error(`esbuild warnings:\n${result.warnings.map((warning) => warning.text).join('\n')}`)
}

const next = [
  '// Generated from src/guli-client by `node scripts/build-guli-client.mjs`. Do not edit by hand.',
  'window.__ModuleLoader__.load({',
  "  id: 'guli-control',",
  '  factory: (require) => {',
  'const module = { exports: {} }',
  result.outputFiles[0].text.trimEnd(),
  "return Object.defineProperty({ ...module.exports }, Symbol.toStringTag, { value: 'Module' })",
  '  },',
  '})',
  '',
].join('\n')

const current = (() => {
  try {
    return readFileSync(OUTPUT, 'utf8')
  } catch {
    return null
  }
})()

if (process.argv.includes('--check')) {
  if (current !== next) {
    console.error('client.js is stale: run `node scripts/build-guli-client.mjs`')
    process.exit(1)
  }
  console.log('client.js is current')
} else {
  writeFileSync(OUTPUT, next)
  console.log(`wrote client.js (${next.length} bytes)`)
}
