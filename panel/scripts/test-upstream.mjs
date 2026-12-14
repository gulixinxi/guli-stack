// 逐个文件跑上游套件：每个文件一个 node 子进程，最多并行 N 个。
// 为什么不用 `node --test "test/*.test.js"` 一把梭：276 个文件在同一轮里长期占用内存/句柄，
// 跑到后半程会出现整片 v8 OOM（`Allocation failed - process out of memory`，子进程 exit 134），
// 而同文件单独跑一律通过。逐文件重开进程把峰值内存压在单文件量级。
// 用法：node scripts/test-upstream.mjs [--parallel 2] [--filter text] [--json out.json]
import { spawn } from 'node:child_process'
import { readdirSync, existsSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = dirname(dirname(fileURLToPath(import.meta.url)))
const argv = process.argv.slice(2)
const option = (name, fallback) => {
  const i = argv.indexOf(`--${name}`)
  return i >= 0 && argv[i + 1] ? argv[i + 1] : fallback
}
const parallel = Math.max(1, Number(option('parallel', '2')))
const filter = option('filter', '')
const jsonPath = option('json', '')
const perFileMs = Number(option('timeout', '700000'))
// 单个用例的上限：im、group-work 这类大文件在本机要 5 分钟以上，300s 会误杀。
const caseMs = Number(option('case-timeout', '600000'))

const files = readdirSync(join(root, 'test'))
  .filter((name) => name.endsWith('.test.js'))
  .filter((name) => !filter || name.includes(filter))
  .sort()

const runOne = (file) =>
  new Promise((resolve) => {
    const started = Date.now()
    const child = spawn(
      process.execPath,
      ['--import', './test/harness-resolve.mjs', '--test', `--test-timeout=${caseMs}`, '--test-force-exit', `test/${file}`],
      { cwd: root, stdio: ['ignore', 'pipe', 'pipe'] },
    )
    let text = ''
    let killed = false
    child.stdout.on('data', (chunk) => { text += chunk })
    child.stderr.on('data', (chunk) => { text += chunk })
    const timer = setTimeout(() => { killed = true; child.kill('SIGKILL') }, perFileMs)
    const finish = (code) => {
      clearTimeout(timer)
      const notOk = text.split(/\r?\n/).filter((line) => line.startsWith('not ok '))
      const number = (label) => {
        const hit = text.match(new RegExp(`^# ${label} (\\d+)`, 'm'))
        return hit ? Number(hit[1]) : 0
      }
      const failures = notOk.map((line) => line.replace(/^not ok \d+ - /, ''))
      resolve({
        file,
        code,
        killed,
        ms: Date.now() - started,
        tests: number('tests'),
        pass: number('pass'),
        fail: number('fail'),
        skipped: number('skipped'),
        failures,
        oom: /out of memory|Allocation failed/i.test(text),
      })
    }
    child.on('close', (code) => setTimeout(() => finish(code), 100))
    child.on('error', () => finish(-1))
  })

// 一次红可能是机器毛刺（本机同时还在跑 App）。单独再跑一次，两次都红才算真失败，
// 并在行尾标 RETRY→PASS / RETRY→FAIL，报告里能分清“偶发”和“回归”。
const runWithRetry = async (file) => {
  const first = await runOne(file)
  if (first.code === 0 || first.fail === 0 || first.killed) return first
  await new Promise((resolve) => setTimeout(resolve, 3000))
  const second = await runOne(file)
  second.retried = true
  second.firstTry = { code: first.code, fail: first.fail, failures: first.failures }
  return second
}

const results = []
let printed = 0
const total = files.length
const record = (result) => {
  results.push(result)
  printed++
  const ok = result.code === 0 && result.fail === 0
  const note = [result.killed ? 'KILLED' : result.oom ? 'OOM' : '', result.retried ? (ok ? 'RETRY→PASS' : 'RETRY→FAIL') : '']
    .filter(Boolean).join(' ')
  console.log(`[${printed}/${total}] ${ok ? 'PASS' : 'FAIL'} ${result.file} pass=${result.pass} fail=${result.fail} ${(result.ms / 1000).toFixed(1)}s${note ? ` ${note}` : ''}`)
}

// 这些文件自己拉子进程、或者靠真实时钟判“安静流/超时”，跟别的重文件抢机器就会偶发飘红。
// 放在最后逐个体面地跑，其余文件仍并行。
const SOLO = [/^im/, /^group-work/, /^memory\.test\.js$/, /^connectors-gateway/, /^delivery-dedup/]
const isSolo = (file) => SOLO.some((pattern) => pattern.test(file))
const pooled = files.filter((file) => !isSolo(file))
const solo = files.filter(isSolo)
const queue = [...pooled]
let next = 0
const worker = async () => {
  while (next < queue.length) {
    const file = queue[next++]
    record(await runWithRetry(file))
  }
}

await Promise.all(Array.from({ length: parallel }, worker))
for (const file of solo) record(await runWithRetry(file))

const failed = results.filter((result) => result.code !== 0 || result.fail > 0)
const sums = results.reduce((acc, item) => ({
  tests: acc.tests + item.tests,
  pass: acc.pass + item.pass,
  fail: acc.fail + item.fail,
  skipped: acc.skipped + item.skipped,
}), { tests: 0, pass: 0, fail: 0, skipped: 0 })

console.log(`\n# files ${results.length}  # tests ${sums.tests}  # pass ${sums.pass}  # fail ${sums.fail}  # skipped ${sums.skipped}`)
console.log(`# failed files ${failed.length}`)
for (const item of failed) {
  console.log(`\n${item.file} (code=${item.code}${item.killed ? ', killed' : ''}${item.oom ? ', oom' : ''})`)
  for (const line of item.failures.slice(0, 8)) console.log(`  - ${line}`)
  if (item.failures.length > 8) console.log(`  ... ${item.failures.length - 8} more`)
}
if (jsonPath) writeFileSync(jsonPath, JSON.stringify({ sums, results }, null, 1))
process.exitCode = failed.length ? 1 : 0
if (!existsSync(join(root, 'test'))) process.exitCode = 1
