import { createHash, randomUUID } from 'node:crypto'
import { appendFile, copyFile, mkdir, open, readFile, unlink, writeFile } from 'node:fs/promises'
import { readFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { hostname } from 'node:os'
import { replaceFile } from '../host/files.js'
import { loadRegistry, resolveProject } from './registry.js'

const MAX_REASON = 500
const MAX_IDEMPOTENCY = 120
const IDEMPOTENCY_KEEP = 200

export class WriteError extends Error {
  constructor(code, message, details = {}, cause) {
    super(message)
    this.name = 'WriteError'
    this.code = code
    this.details = details
    this.cause = cause
  }
}

const sha256 = (text) => createHash('sha256').update(text).digest('hex')
const stamp = () => new Date().toISOString().replace(/[:.]/g, '-')

function pidAlive(pid) {
  if (!Number.isInteger(pid) || pid <= 0) return false
  try {
    process.kill(pid, 0)
    return true
  } catch (error) {
    return error?.code === 'EPERM'
  }
}

async function readJson(file, fallback) {
  try {
    const text = await readFile(file, 'utf8')
    return JSON.parse(text)
  } catch (error) {
    if (error?.code === 'ENOENT') return fallback
    return fallback
  }
}

async function readState(statePath) {
  let text
  try {
    text = await readFile(statePath, 'utf8')
  } catch (error) {
    throw new WriteError('STATE_MISSING', `真实状态文件读不出来：${statePath}`, { statePath }, error)
  }
  let state
  try {
    state = JSON.parse(text)
  } catch (error) {
    throw new WriteError('STATE_INVALID', `真实状态文件不是合法 JSON：${statePath}`, { statePath }, error)
  }
  if (state == null || typeof state !== 'object' || Array.isArray(state)) {
    throw new WriteError('STATE_INVALID', `真实状态文件顶层不是对象：${statePath}`, { statePath })
  }
  return { state, text }
}

function findTarget(state, registry, itemId) {
  for (const project of registry.projects) {
    const room = state.rooms?.[project.roomId]
    const stages = room?.goal?.stages
    if (!Array.isArray(stages)) continue
    for (const stage of stages) {
      if (!Array.isArray(stage?.tasks)) continue
      for (const task of stage.tasks) {
        const id = `pi-${project.projectId}-${stage.id}-${task.id}`
        if (id !== itemId) continue
        return { project, room, goal: room.goal, stage, task }
      }
    }
  }
  return null
}

function ownsLock(path, token) {
  try {
    const holder = JSON.parse(readFileSync(path, 'utf8'))
    return holder?.token === token
  } catch {
    return false
  }
}

async function acquireLock(lockPath) {
  const token = randomUUID()
  const body = JSON.stringify({
    pid: process.pid,
    host: hostname(),
    token,
    since: new Date().toISOString(),
  })
  for (let attempt = 0; attempt < 3; attempt += 1) {
    try {
      const handle = await open(lockPath, 'wx')
      try {
        await handle.writeFile(body, 'utf8')
      } finally {
        await handle.close()
      }
      return {
        path: lockPath,
        token,
        release: async () => {
          try {
            if (!ownsLock(lockPath, token)) return
            await unlink(lockPath)
          } catch {
            // A failed release leaves a lock with a dead pid; the next writer may clear it.
          }
        },
      }
    } catch (error) {
      if (error?.code !== 'EEXIST') {
        throw new WriteError('STATE_LOCK_FAILED', `无法创建 state.lock：${lockPath}`, { lockPath }, error)
      }
      let holder = null
      try {
        holder = JSON.parse(await readFile(lockPath, 'utf8'))
      } catch {
        holder = null
      }
      const alive = holder !== null && pidAlive(Number(holder.pid))
      if (alive && Number(holder.pid) !== process.pid) {
        throw new WriteError('STATE_LOCKED', `state.json 正被另一个 DSH 进程占用（pid ${holder.pid}${holder.host ? ` on ${holder.host}` : ''}）`, {
          lockPath,
          holderPid: holder.pid ?? null,
          holderHost: holder.host ?? null,
        })
      }
      try {
        await unlink(lockPath)
      } catch (unlinkError) {
        if (unlinkError?.code !== 'ENOENT') {
          throw new WriteError('STATE_LOCKED', `state.lock 无法清理：${lockPath}`, { lockPath, holderPid: holder?.pid ?? null }, unlinkError)
        }
      }
    }
  }
  throw new WriteError('STATE_LOCKED', `拿不到 state.lock：${lockPath}`, { lockPath })
}

function reasonOf(body) {
  return typeof body.reason === 'string' ? body.reason.trim() : ''
}

function validateAction(action) {
  if (!['approve', 'reject', 'submit'].includes(action)) {
    throw new WriteError('ACTION_UNKNOWN', `不支持的 action：${action}`, { action })
  }
}

function actionPolicy(action, target, project, actor) {
  if (project.status !== 'active') {
    throw new WriteError('PROJECT_NOT_ACTIVE', `项目 ${project.projectId} 当前状态是 ${project.status}，不能写回`, {
      projectId: project.projectId,
      status: project.status,
    })
  }
  if (action === 'approve' || action === 'reject') {
    if (actor !== project.owner) {
      throw new WriteError('FORBIDDEN_ACTOR', `只有 ${project.owner} 能审批/打回；收到 actor=${actor}`, {
        actor,
        expected: project.owner,
      })
    }
    if (target.task.status !== 'reported') {
      throw new WriteError('ITEM_STALE', `任务当前状态是 ${target.task.status}，不是 reported`, {
        itemId: target.task.id,
        status: target.task.status,
      })
    }
    return
  }
  if (action === 'submit') {
    if (!Array.isArray(project.botAllowlist) || !project.botAllowlist.includes(actor)) {
      throw new WriteError('FORBIDDEN_ACTOR', `Bot ${actor} 不在项目 ${project.projectId} 的 botAllowlist`, {
        actor,
        projectId: project.projectId,
      })
    }
    if (target.task.botId !== actor) {
      throw new WriteError('FORBIDDEN_ACTOR', `Bot ${actor} 只能提交自己的任务；任务属于 ${target.task.botId}`, {
        actor,
        taskBotId: target.task.botId,
      })
    }
    if (!['pending', 'working'].includes(target.task.status)) {
      throw new WriteError('ITEM_STALE', `任务当前状态是 ${target.task.status}，不能提交`, {
        itemId: target.task.id,
        status: target.task.status,
      })
    }
  }
}

function nextTaskState(action) {
  if (action === 'approve') return 'done'
  if (action === 'reject' || action === 'submit') return action === 'submit' ? 'reported' : 'pending'
  throw new WriteError('ACTION_UNKNOWN', `不支持的 action：${action}`)
}

function makeAuditId(itemId, timestamp) {
  return `aud-${timestamp.replace(/[-:.]/g, '').slice(0, 14)}-${sha256(`${itemId}\u0000${timestamp}\u0000${randomUUID()}`).slice(0, 8)}`
}

function auditPathFor(statePath, options) {
  return options.auditPath || process.env.GULI_AUDIT_PATH || join(dirname(statePath), 'guli-audit.jsonl')
}

function idempotencyPathFor(statePath, options) {
  return options.idempotencyPath || process.env.GULI_IDEMPOTENCY_PATH || join(dirname(statePath), 'guli-idempotency.json')
}

function checkIdempotency(map, key, action, itemId, actor) {
  const prior = map[key]
  if (prior === undefined) return null
  if (prior.action !== action || prior.itemId !== itemId || prior.actor !== actor) {
    throw new WriteError('IDEMPOTENCY_CONFLICT', `幂等键 ${key} 已被另一个操作使用`, {
      key,
      priorAction: prior.action,
      priorItemId: prior.itemId,
      priorActor: prior.actor,
    })
  }
  return prior
}

async function saveIdempotency(path, map, key, entry) {
  const next = Object.fromEntries(Object.entries(map).slice(-IDEMPOTENCY_KEEP + 1))
  next[key] = entry
  const temp = `${path}.${process.pid}.tmp`
  await writeFile(temp, JSON.stringify(next, null, 2), 'utf8')
  await replaceFile(temp, path)
}

export async function applyAction(body, options = {}) {
  const actor = typeof body?.actor === 'string' ? body.actor.trim() : ''
  const itemId = typeof body?.itemId === 'string' ? body.itemId.trim() : ''
  const action = typeof body?.action === 'string' ? body.action.trim() : ''
  const idempotencyKey = typeof body?.idempotencyKey === 'string' ? body.idempotencyKey.trim() : ''
  const reason = reasonOf(body)
  const revision = Number(body?.revision)

  if (actor === '') throw new WriteError('ACTOR_REQUIRED', '缺少 actor')
  if (itemId === '') throw new WriteError('ITEM_ID_REQUIRED', '缺少 itemId')
  if (!Number.isInteger(revision)) throw new WriteError('REVISION_REQUIRED', '缺少整数 revision')
  if (idempotencyKey === '') throw new WriteError('IDEMPOTENCY_KEY_REQUIRED', '缺少 idempotencyKey')
  if (idempotencyKey.length > MAX_IDEMPOTENCY) throw new WriteError('IDEMPOTENCY_KEY_TOO_LONG', `idempotencyKey 超过 ${MAX_IDEMPOTENCY} 字符`)
  validateAction(action)
  if (action === 'reject' && reason === '') throw new WriteError('REASON_REQUIRED', '打回必须填写 reason')
  if (reason.length > MAX_REASON) throw new WriteError('REASON_TOO_LONG', `reason 超过 ${MAX_REASON} 字符`)

  const statePath = resolve(options.statePath
    || process.env.GULI_STATE_PATH
    || join(process.env.USERPROFILE || process.env.HOME || '.', '.dsh', 'bot', 'state.json'))
  const registry = await loadRegistry(options)
  const lockPath = join(dirname(statePath), 'state.lock')
  const lock = await acquireLock(lockPath)
  let backupPath = null
  try {
    const { state, text } = await readState(statePath)
    const idempotencyFile = idempotencyPathFor(statePath, options)
    let idempotency = await readJson(idempotencyFile, {})
    if (idempotency == null || typeof idempotency !== 'object' || Array.isArray(idempotency)) idempotency = {}
    const prior = checkIdempotency(idempotency, idempotencyKey, action, itemId, actor)
    if (prior !== null) {
      return {
        ok: true,
        duplicate: true,
        auditId: prior.auditId,
        itemId,
        action,
        from: prior.from,
        to: prior.to,
        revision: prior.revision,
        revisionAfter: prior.revisionAfter,
        stateSha256: prior.stateSha256,
        backupPath: prior.backupPath ?? null,
      }
    }

    if (Number(state.revision ?? 0) !== revision) {
      throw new WriteError('REVISION_CONFLICT', `revision 已过期：页面 ${revision}，当前 ${state.revision ?? 0}`, {
        expected: revision,
        current: Number(state.revision ?? 0),
        stateSha256: sha256(text),
      })
    }
    const target = findTarget(state, registry, itemId)
    if (target === null) throw new WriteError('ITEM_NOT_FOUND', `找不到卡片对应的真实任务：${itemId}`, { itemId })
    const resolution = resolveProject(registry, target.project.roomId)
    if (!resolution.ok) {
      throw new WriteError(resolution.code, resolution.code === 'PROJECT_NOT_REGISTERED' ? '项目未登记' : `项目状态是 ${target.project.status}`, {
        projectId: target.project.projectId,
        status: target.project.status,
      })
    }
    actionPolicy(action, target, target.project, actor)

    const from = String(target.task.status)
    const to = nextTaskState(action)
    const now = new Date().toISOString()
    const auditId = makeAuditId(itemId, now)
    const stateShaBefore = sha256(text)
    backupPath = `${statePath}.guli-backup-${stamp()}-${auditId}.json`
    await copyFile(statePath, backupPath)
    await writeFile(`${backupPath}.sha256`, stateShaBefore, 'utf8')

    target.task.status = to
    target.task.review = {
      state: action === 'approve' ? 'approved' : action === 'reject' ? 'rejected' : 'submitted',
      actor,
      at: now,
      reason: reason || null,
      auditId,
    }
    if (action === 'submit') {
      target.task.submittedAt = now
      target.task.submittedBy = actor
    }
    if (target.goal) {
      target.goal.revision = Number(target.goal.revision ?? 0) + 1
      target.goal.updatedAt = now
    }
    state.revision = Number(state.revision ?? 0) + 1
    const stateShaAfter = sha256(JSON.stringify(state))
    const temp = `${statePath}.${process.pid}.tmp`
    await writeFile(temp, JSON.stringify(state), 'utf8')
    await replaceFile(temp, statePath)

    const audit = {
      actor,
      action,
      itemId,
      from,
      to,
      revision,
      reason: reason || null,
      idempotencyKey,
      timestamp: now,
      auditId,
      projectId: target.project.projectId,
      taskId: target.task.id,
      stageId: target.stage.id,
      goalId: target.goal?.id ?? null,
      revisionBefore: revision,
      revisionAfter: Number(state.revision),
      stateShaBefore,
      stateShaAfter,
      backupPath,
    }
    try {
      await mkdir(dirname(auditPathFor(statePath, options)), { recursive: true })
      await appendFile(auditPathFor(statePath, options), `${JSON.stringify(audit)}\n`, 'utf8')
    } catch (auditError) {
      // Restore the backup if the audit cannot be made durable: a write without
      // an audit record is not a valid P1.1 operation.
      await copyFile(backupPath, statePath).catch(() => {})
      throw new WriteError('AUDIT_WRITE_FAILED', `审计写入失败，已尝试回滚：${auditPathFor(statePath, options)}`, { backupPath, auditId }, auditError)
    }

    await saveIdempotency(idempotencyFile, idempotency, idempotencyKey, {
      action,
      itemId,
      actor,
      auditId,
      from,
      to,
      revision,
      revisionAfter: Number(state.revision),
      stateSha256: stateShaAfter,
      backupPath,
    }).catch(() => {})

    return {
      ok: true,
      duplicate: false,
      auditId,
      itemId,
      action,
      from,
      to,
      revision: Number(state.revision),
      revisionBefore: revision,
      revisionAfter: Number(state.revision),
      stateSha256: stateShaAfter,
      backupPath,
      auditPath: auditPathFor(statePath, options),
    }
  } finally {
    await lock.release()
  }
}

export function httpStatusFor(error) {
  const code = error?.code
  if (code === 'FORBIDDEN_ACTOR') return 403
  if (code === 'PROJECT_NOT_REGISTERED' || code === 'PROJECT_NOT_ACTIVE') return 403
  if (code === 'ITEM_NOT_FOUND') return 404
  if (code === 'REVISION_CONFLICT' || code === 'ITEM_STALE' || code === 'IDEMPOTENCY_CONFLICT') return 409
  if (code === 'STATE_LOCKED' || code === 'STATE_LOCK_FAILED') return 423
  if (code === 'AUDIT_WRITE_FAILED' || code === 'WRITE_FAILED') return 500
  if (code === 'STATE_MISSING' || code === 'STATE_INVALID') return 503
  return 400
}
