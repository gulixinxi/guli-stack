/**
 * 控制面（谷粒面板）与运行时的兼容判断。
 *
 * 正式前缀在前，旧前缀作为一版别名兜底：
 *   1. /api/guli-control/*  ← 0.3.10-guli.18 起的正式路径
 *   2. /api/guli-bot/*      ← 旧版控制面包的路径，迁移窗口内保留
 */
export const CONTROL_BASES = ['/api/guli-control', '/api/guli-bot']

/** 构建时由 scripts/build-client.mjs 用 esbuild define 注入；未注入时返回 dev。 */
export function expectedSuiteVersion() {
  return typeof __GULI_VERSION__ === 'undefined' ? 'dev' : __GULI_VERSION__
}

/** 只判断健康契约本身，不发请求。 */
export function checkControlCompat(health) {
  if (!health || health.ok !== true) return { ok: false, reason: 'health' }
  if (health.package !== 'guli-control' || health.role !== 'control') return { ok: false, reason: 'identity' }
  const expected = expectedSuiteVersion()
  if (expected !== 'dev' && health.version !== expected && health.suiteVersion !== expected) {
    return { ok: false, reason: 'version' }
  }
  return { ok: true }
}

/**
 * 依次探测正式前缀与旧前缀，返回可用的 ui 地址与命中前缀。
 * @returns {Promise<{ ok: boolean, base?: string, uiPath?: string, reason?: string }>}
 */
export async function resolveControl() {
  for (const base of CONTROL_BASES) {
    let response
    try {
      response = await fetch(`${base}/health`, { cache: 'no-store' })
    } catch {
      continue
    }
    if (!response.ok) continue
    let health
    try {
      health = await response.json()
    } catch {
      continue
    }
    const verdict = checkControlCompat(health)
    if (!verdict.ok) return { ok: false, reason: verdict.reason }
    return { ok: true, base, uiPath: `${base}/ui` }
  }
  return { ok: false, reason: 'missing' }
}
