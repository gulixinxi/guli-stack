import { createHash, randomUUID } from 'node:crypto'
import { appendFile, copyFile, mkdir, open, readFile, unlink, writeFile } from 'node:fs/promises'
import { readFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { hostname } from 'node:os'
import { replaceFile } from '../host/files.js'
import { loadRegistry, registryPath } from './registry.js'

const MAX_TEXT = 120
const DEFAULT_STATE_PATH = () => join(process.env.USERPROFILE || process.env.HOME || '.', '.dsh', 'bot', 'state.json')
const OWNER = 'Owner'
const ACTIONS = ['register', 'activate', 'pause', 'archive']

export class RegistryWriteError extends Error {
  constructor(code, message, details = {}, cause) {
    super(message)
    this.name = 'RegistryWriteError'
    this.code = code
    this.details = details
    this.cause = cause
  }
}

const sha256 = (text) => createHash('sha256').update(text).digest('hex')
const stamp = () => new Date().toISOString().replace(/[:.]/g, '-')
const textOf = (value) => (typeof value === 'string' ? value.trim() : '')

function pidAlive(pid) {
  if (!Number.isInteger(pid) || pid <= 0) return false
  try {
    process.kill(pid, 0)
    return true
  } catch (error) {
    return error?.code === 'EPERM'
  }
}

function ownsLock(path, token) {
  try {
    return JSON.parse(readFileSync(path, 'utf8'))?.token === token
  } catch {
    return false
  }
}

async function acquireLock(lockPath) {
  const token = randomUUID()
  const body = JSON.stringify({ pid: process.pid, host: hostname(), token, since: new Date().toISOString() })
  for (let attempt = 0; attempt < 3; attempt += 1) {
    try {
      const handle = await open(lockPath, 'wx')
      try {
        await handle.writeFile(body, 'utf8')
      } finally {
        await handle.close()
      }
      return {
        release: async () => {
          try {
            if (!ownsLock(lockPath, token)) return
            await unlink(lockPath)
          } catch {
            // A stale lock is cleared by the next writer.
          }
        },
      }
    } catch (error) {
      if (error?.code !== 'EEXIST') throw new RegistryWriteError('REGISTRY_LOCK_FAILED', `无法创建注册表锁：${lockPath}`, { lockPath }, error)
      let holder = null
      try {
        holder = JSON.parse(await readFile(lockPath, 'utf8'))
      } catch {
        holder = null
      }
      if (holder !== null && pidAlive(Number(holder.pid)) && Number(holder.pid) !== process.pid) {
        throw new RegistryWriteError('REGISTRY_LOCKED', `注册表正被另一个进程占用（pid ${holder.pid}）`, { lockPath, holderPid: holder.pid })
      }
      try {
        await unlink(lockPath)
      } catch (unlinkError) {
        if (unlinkError?.code !== 'ENOENT') throw new RegistryWriteError('REGISTRY_LOCKED', `注册表锁无法清理：${lockPath}`, { lockPath }, unlinkError)
      }
    }
  }
  throw new RegistryWriteError('REGISTRY_LOCKED', `拿不到注册表锁：${lockPath}`, { lockPath })
}

async function readState(statePath) {
  let text
  try {
    text = await readFile(statePath, 'utf8')
  } catch (error) {
    throw new RegistryWriteError('STATE_MISSING', `真实状态文件读不出来：${statePath}`, { statePath }, error)
  }
  try {
    const state = JSON.parse(text)
    if (state == null || typeof state !== 'object' || Array.isArray(state)) throw new Error('not an object')
    return state
  } catch (error) {
    throw new RegistryWriteError('STATE_INVALID', `真实状态文件不是合法 JSON：${statePath}`, { statePath }, error)
  }
}

function assertText(value, field) {
  const text = textOf(value)
  if (text === '') throw new RegistryWriteError('REGISTRY_FIELD_REQUIRED', `缺少 ${field}`, { field })
  if (text.length > MAX_TEXT) throw new RegistryWriteError('REGISTRY_FIELD_TOO_LONG', `${field} 超过 ${MAX_TEXT} 字符`, { field })
  return text
}

function projectIdValid(value) {
  return /^[A-Za-z0-9][A-Za-z0-9_-]{1,39}$/.test(value)
}

function botList(value) {
  if (value === undefined || value === null || value === '') return []
  const list = Array.isArray(value) ? value : String(value).split(',')
  return [...new Set(list.map(textOf).filter(Boolean))]
}

function registryAuditPath(registryFile, options) {
  return options.registryAuditPath || process.env.GULI_REGISTRY_AUDIT_PATH || join(dirname(registryFile), 'guli-registry-audit.jsonl')
}

function makeAuditId(projectId, timestamp) {
  return `reg-${timestamp.replace(/[-:.]/g, '').slice(0, 14)}-${sha256(`${projectId}\u0000${timestamp}\u0000${randomUUID()}`).slice(0, 8)}`
}

function statusOf(project) {
  return project?.status ?? 'unregistered'
}

export async function applyRegistryAction(body, options = {}) {
  const action = textOf(body?.action)
  const actor = textOf(body?.actor)
  const projectId = textOf(body?.projectId)
  if (actor === '') throw new RegistryWriteError('ACTOR_REQUIRED', '缺少 actor')
  if (actor !== OWNER) throw new RegistryWriteError('FORBIDDEN_ACTOR', `只有 ${OWNER} 能改项目注册表；收到 actor=${actor}`, { actor, expected: OWNER })
  if (!ACTIONS.includes(action)) throw new RegistryWriteError('REGISTRY_ACTION_UNKNOWN', `不支持的注册表动作：${action}`, { action })
  if (projectId === '') throw new RegistryWriteError('REGISTRY_FIELD_REQUIRED', '缺少 projectId', { field: 'projectId' })

  const statePath = resolve(options.statePath || process.env.GULI_STATE_PATH || DEFAULT_STATE_PATH())
  const registryFile = registryPath(options)
  const state = await readState(statePath)
  await loadRegistry(options)

  const lockPath = `${registryFile}.lock`
  const lock = await acquireLock(lockPath)
  let backupPath = null
  try {
    let rawText
    try {
      rawText = await readFile(registryFile, 'utf8')
    } catch (error) {
      throw new RegistryWriteError('REGISTRY_MISSING', `项目注册表不存在：${registryFile}`, { registryFile }, error)
    }
    let parsed
    try {
      parsed = JSON.parse(rawText)
    } catch (error) {
      throw new RegistryWriteError('REGISTRY_INVALID', `项目注册表不是合法 JSON：${registryFile}`, { registryFile }, error)
    }
    const registry = await loadRegistry(options)
    const rooms = state?.rooms && typeof state.rooms === 'object' ? state.rooms : {}
    let fromStatus = null
    let target = null

    if (action === 'register') {
      if (parsed.projects.some((project) => project.projectId === projectId)) {
        throw new RegistryWriteError('REGISTRY_DUPLICATE', `projectId 已登记：${projectId}`, { projectId })
      }
      if (!projectIdValid(projectId)) {
        throw new RegistryWriteError('REGISTRY_FIELD_INVALID', `projectId 只能用字母、数字、下划线或短横线，2–40 字符`, { projectId })
      }
      const roomId = assertText(body?.roomId, 'roomId')
      const name = assertText(body?.name, 'name')
      if (!rooms[roomId] || typeof rooms[roomId] !== 'object') {
        throw new RegistryWriteError('PROJECT_ROOM_MISSING', `群不在真实 state.json 中：${roomId}`, { roomId })
      }
      if (parsed.projects.some((project) => project.roomId === roomId)) {
        throw new RegistryWriteError('REGISTRY_DUPLICATE', `roomId 已登记：${roomId}`, { roomId })
      }
      const allowed = botList(body?.botAllowlist ?? body?.botIds)
      for (const botId of allowed) {
        if (!state?.bots?.[botId]) throw new RegistryWriteError('REGISTRY_BOT_MISSING', `botAllowlist 里的 Bot 不存在：${botId}`, { botId })
      }
      target = {
        roomId,
        projectId,
        name,
        short: textOf(body?.short) || name,
        owner: OWNER,
        status: 'pending',
        weightPolicy: textOf(body?.weightPolicy) || 'standard',
        evidenceRoot: textOf(body?.evidenceRoot) || 'D:\\guli\\projects\\guli-factory',
        botAllowlist: allowed,
        activatedBy: null,
        activatedAt: null,
        contractRef: null,
        tone: textOf(body?.tone) || 'default',
        note: textOf(body?.note) || null,
      }
      fromStatus = 'unregistered'
      parsed.projects.push(target)
    } else {
      target = parsed.projects.find((project) => project.projectId === projectId)
      if (!target) throw new RegistryWriteError('REGISTRY_PROJECT_MISSING', `找不到 projectId：${projectId}`, { projectId })
      if (target.owner !== actor) {
        throw new RegistryWriteError('FORBIDDEN_ACTOR', `只有项目 Owner ${target.owner} 能改这个项目`, { actor, expected: target.owner })
      }
      fromStatus = statusOf(target)
      if (action === 'activate') {
        if (!['pending', 'paused'].includes(target.status)) {
          throw new RegistryWriteError('REGISTRY_STATE_INVALID', `只有 pending/paused 项目能启用；当前 ${target.status}`, { projectId, status: target.status })
        }
        if (!rooms[target.roomId] || typeof rooms[target.roomId] !== 'object') {
          throw new RegistryWriteError('PROJECT_ROOM_MISSING', `群不在真实 state.json 中：${target.roomId}`, { roomId: target.roomId })
        }
        const activeSame = parsed.projects.find((project) => project.projectId === projectId && project.status === 'active' && project.roomId !== target.roomId)
        if (activeSame) throw new RegistryWriteError('REGISTRY_DUPLICATE', `projectId 已有 active room：${activeSame.roomId}`, { roomId: activeSame.roomId })
        target.status = 'active'
        target.activatedBy = actor
        target.activatedAt = new Date().toISOString()
      } else if (action === 'pause') {
        if (target.status !== 'active') throw new RegistryWriteError('REGISTRY_STATE_INVALID', `只有 active 项目能暂停；当前 ${target.status}`, { projectId, status: target.status })
        target.status = 'paused'
      } else if (action === 'archive') {
        if (target.status === 'archived') throw new RegistryWriteError('REGISTRY_STATE_INVALID', '项目已经归档', { projectId })
        target.status = 'archived'
      }
    }

    const registryShaBefore = sha256(rawText)
    const now = new Date().toISOString()
    const auditId = makeAuditId(projectId, now)
    parsed.updatedAt = now
    backupPath = `${registryFile}.guli-backup-${stamp()}-${auditId}.json`
    await copyFile(registryFile, backupPath)
    await writeFile(`${backupPath}.sha256`, registryShaBefore, 'utf8')
    const nextText = `${JSON.stringify(parsed, null, 2)}\n`
    const temp = `${registryFile}.${process.pid}.tmp`
    await writeFile(temp, nextText, 'utf8')
    await replaceFile(temp, registryFile)
    const registryShaAfter = sha256(nextText)
    const toStatus = target.status

    const audit = {
      actor,
      action,
      projectId,
      roomId: target.roomId,
      fromStatus,
      toStatus,
      timestamp: now,
      auditId,
      registryShaBefore,
      registryShaAfter,
      backupPath,
    }
    try {
      await mkdir(dirname(registryAuditPath(registryFile, options)), { recursive: true })
      await appendFile(registryAuditPath(registryFile, options), `${JSON.stringify(audit)}\n`, 'utf8')
    } catch (auditError) {
      await copyFile(backupPath, registryFile).catch(() => {})
      throw new RegistryWriteError('AUDIT_WRITE_FAILED', '注册表审计写入失败，已尝试回滚', { backupPath, auditId }, auditError)
    }

    return {
      ok: true,
      action,
      projectId,
      roomId: target.roomId,
      fromStatus,
      toStatus,
      auditId,
      backupPath,
      registryPath: registryFile,
      registrySha256: registryShaAfter,
      registry: registry.projects.length,
    }
  } finally {
    await lock.release()
  }
}

export function registryHttpStatus(error) {
  const code = error?.code
  if (code === 'FORBIDDEN_ACTOR') return 403
  if (code === 'REGISTRY_PROJECT_MISSING') return 404
  if (code === 'REGISTRY_LOCKED' || code === 'REGISTRY_LOCK_FAILED') return 423
  if (code === 'REGISTRY_DUPLICATE' || code === 'REGISTRY_STATE_INVALID') return 409
  if (code === 'AUDIT_WRITE_FAILED') return 500
  if (code === 'REGISTRY_MISSING' || code === 'REGISTRY_INVALID' || code === 'STATE_MISSING' || code === 'STATE_INVALID') return 503
  return 400
}
