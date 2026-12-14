import { createHash } from 'node:crypto'
import { readFile, stat } from 'node:fs/promises'
import { existsSync } from 'node:fs'
import { homedir } from 'node:os'
import { join, resolve, sep } from 'node:path'
import { loadRegistry } from './registry.js'
import { collectQuestions, questionOwnerLabel } from './questions.js'

const GATE_NAMES = ['Critical', 'Fetch', 'Thinking', 'Execution', 'Review', 'MetaReview', 'Verification', 'Evolution']

export class SnapshotError extends Error {
  constructor(code, message, cause) {
    super(message)
    this.name = 'SnapshotError'
    this.code = code
    this.cause = cause
  }
}

const sha256 = (text) => createHash('sha256').update(text).digest('hex')
const sha256Short = (text) => sha256(text).slice(0, 12)

function toIso(value) {
  if (value == null || value === '') return null
  if (typeof value === 'number' && Number.isFinite(value)) return new Date(value).toISOString()
  if (typeof value === 'string' && /^\d+$/.test(value)) {
    const number = Number(value)
    if (Number.isFinite(number)) return new Date(number).toISOString()
  }
  const parsed = Date.parse(String(value))
  return Number.isNaN(parsed) ? null : new Date(parsed).toISOString()
}

async function readStateText(statePath) {
  let lastError
  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      return await readFile(statePath, 'utf8')
    } catch (error) {
      lastError = error
      if (error?.code === 'ENOENT') break
      if (attempt === 0) await new Promise((resolvePromise) => setTimeout(resolvePromise, 60))
    }
  }
  if (lastError?.code === 'ENOENT') {
    throw new SnapshotError('SNAPSHOT_STATE_MISSING', `真实状态文件不存在：${statePath}`, lastError)
  }
  throw new SnapshotError('SNAPSHOT_STATE_UNREADABLE', `无法读取真实状态文件：${statePath}（${lastError?.code ?? lastError?.message ?? 'unknown'}）`, lastError)
}

function parseState(text, statePath) {
  try {
    const state = JSON.parse(text)
    if (state == null || typeof state !== 'object' || Array.isArray(state)) {
      throw new Error('top level is not an object')
    }
    return state
  } catch (error) {
    throw new SnapshotError('SNAPSHOT_STATE_INVALID', `真实状态文件不是合法 JSON：${statePath}`, error)
  }
}

const OWNER_LABEL = questionOwnerLabel()

function namesOfMembers(room, bots) {
  const ids = Array.isArray(room?.members) ? room.members : []
  const names = ids.map((id) => bots?.[id]?.name ?? null).filter((name) => typeof name === 'string' && name !== '')
  return names.length > 0 ? [OWNER_LABEL, ...names] : [OWNER_LABEL]
}

function extractEvidenceRefs(note) {
  if (typeof note !== 'string' || note === '') return []
  const matches = note.match(/evidence\/[A-Za-z0-9._\-/]+/g) ?? []
  return [...new Set(matches.map((ref) => ref.replace(/[.,;:!?，。；：！？、）)\]}]+$/g, '')))]
}

async function evidenceForRef(projectRoot, ref, capturedAt) {
  const idText = `${projectRoot}\u0000${ref}`
  const full = resolve(projectRoot, ref)
  const inRoot = full === projectRoot || full.startsWith(projectRoot + sep)
  if (!inRoot) {
    return {
      id: `ev-invalid-${sha256Short(idText)}`,
      type: 'file',
      ref,
      sha256: null,
      capturedAt: null,
      missing: true,
      reason: '证据路径越出项目根目录，已拒绝读取',
    }
  }
  if (!existsSync(full)) {
    return {
      id: `ev-missing-${sha256Short(idText)}`,
      type: 'file',
      ref,
      sha256: null,
      capturedAt: null,
      missing: true,
      reason: '证据文件不存在',
    }
  }
  try {
    const bytes = await readFile(full)
    const info = await stat(full)
    const hash = createHash('sha256').update(bytes).digest('hex')
    return {
      id: `ev-${hash.slice(0, 12)}`,
      type: 'file',
      ref,
      sha256: hash,
      capturedAt: toIso(info.mtimeMs) ?? capturedAt,
      missing: false,
    }
  } catch (error) {
    return {
      id: `ev-unreadable-${sha256Short(idText)}`,
      type: 'file',
      ref,
      sha256: null,
      capturedAt: null,
      missing: true,
      reason: `证据文件不可读：${error?.code ?? error?.message ?? 'unknown'}`,
    }
  }
}

function gate(name, state, note, extra = {}) {
  return { name, state, note, ...extra }
}

function buildGates(item, evidenceList) {
  const hasEvidence = evidenceList.some((evidence) => !evidence.missing && evidence.sha256)
  const missingEvidence = evidenceList.find((evidence) => evidence.missing)
  return [
    gate('Critical', item.title ? 'pass' : 'missing', item.title ? '目标与归属已登记；未登记合同 SHA' : '缺少任务标题，无法判定目标'),
    gate('Fetch', 'missing', '无 capabilityRef，未记录执行器实测'),
    gate('Thinking', 'missing', '无 planRef，未记录依赖与交付物'),
    gate('Execution', item.status === 'open' && item.raw?.note ? 'pass' : 'missing', item.raw?.note ? '任务已上报并留有备注；没有命令输出与文件变更清单' : '任务已上报但没有备注，执行证据不足'),
    gate('Review', 'missing', '无 reviewRef，未记录复审结论'),
    gate('MetaReview', 'missing', '无另一模型的 PASS/REJECT 记录'),
    gate('Verification', hasEvidence ? 'pass' : 'missing', hasEvidence ? '至少一份证据文件存在，已算 sha256' : (missingEvidence ? `证据不可用：${missingEvidence.ref}（${missingEvidence.reason}）` : '没有任何证据文件')),
    gate('Evolution', 'missing', '无 lessons 沉淀记录'),
  ]
}

export async function buildSnapshot(options = {}) {
  const statePath = options.statePath
    || process.env.GULI_STATE_PATH
    || join(homedir(), '.dsh', 'bot', 'state.json')
  const fallbackRoot = resolve(options.projectRoot
    || process.env.GULI_PROJECT_ROOT
    || 'D:\\guli\\projects\\guli-factory')
  const registry = await loadRegistry(options)
  const writeEnabled = options.writeEnabled !== false && process.env.GULI_WRITE_ENABLED !== '0'
  const now = new Date().toISOString()
  const text = await readStateText(statePath)
  const state = parseState(text, statePath)
  const bots = state.bots && typeof state.bots === 'object' ? state.bots : {}
  const rooms = state.rooms && typeof state.rooms === 'object' ? state.rooms : {}
  const projects = []
  const items = []
  const evidence = []
  const warnings = []

  const registeredRoomIds = new Set(registry.projects.map((project) => project.roomId))
  const unregisteredRooms = Object.entries(rooms)
    .filter(([roomId]) => !registeredRoomIds.has(roomId))
    .map(([roomId, room]) => ({
      roomId,
      name: typeof room?.name === 'string' && room.name !== '' ? room.name : roomId,
      status: 'unregistered',
      code: 'PROJECT_NOT_REGISTERED',
    }))
  for (const room of unregisteredRooms) {
    warnings.push(`群「${room.name}」未登记，按 PROJECT_NOT_REGISTERED 处理；不生成卡片、不接任务`)
  }

  for (const config of registry.projects) {
    const room = rooms[config.roomId]
    if (!room || typeof room !== 'object') {
      warnings.push(`项目 ${config.projectId} 的群 ${config.roomId} 不在 state.json 中`)
      projects.push({
        id: config.projectId,
        name: config.name,
        short: config.short,
        group: config.name,
        groupId: config.roomId,
        owner: config.owner,
        ownerLabel: OWNER_LABEL,
        status: 'missing',
        registryStatus: config.status,
        roomInState: false,
        goalStatus: null,
        writeAllowed: false,
        botAllowlist: config.botAllowlist,
        evidenceRoot: config.evidenceRoot,
        weightPolicy: config.weightPolicy,
        activatedBy: config.activatedBy,
        activatedAt: config.activatedAt,
        contractRef: config.contractRef,
        contractSha: null,
        createdAt: null,
        updatedAt: null,
        members: [OWNER_LABEL],
        tone: config.tone,
      })
      continue
    }

    const goal = room.goal && typeof room.goal === 'object' ? room.goal : null
    if (!goal) warnings.push(`群「${room.name ?? config.name}」没有 goal，按 0 张卡片处理`)
    if (config.status !== 'active') {
      warnings.push(`项目 ${config.projectId} 状态为 ${config.status}；只读历史，不生成新卡片`)
    }
    const project = {
      id: config.projectId,
      name: config.name,
      short: config.short,
      group: room.name ?? config.name,
      groupId: config.roomId,
      owner: config.owner,
      ownerLabel: OWNER_LABEL,
      status: config.status,
      registryStatus: config.status,
      roomInState: true,
      goalStatus: goal?.status ?? null,
      writeAllowed: writeEnabled && config.status === 'active',
      botAllowlist: config.botAllowlist,
      evidenceRoot: config.evidenceRoot,
      weightPolicy: config.weightPolicy,
      activatedBy: config.activatedBy,
      activatedAt: config.activatedAt,
      contractRef: config.contractRef ?? (goal?.id ? `goal:${goal.id}` : null),
      contractSha: null,
      createdAt: toIso(room.createdAt) ?? toIso(goal?.createdAt) ?? now,
      updatedAt: toIso(goal?.updatedAt) ?? null,
      members: namesOfMembers(room, bots),
      tone: config.tone,
    }
    projects.push(project)

    if (config.status !== 'active' || !goal || !Array.isArray(goal.stages)) continue

    const projectEvidenceRoot = resolve(config.evidenceRoot || fallbackRoot)
    for (const stage of goal.stages) {
      if (!stage || typeof stage !== 'object' || !Array.isArray(stage.tasks)) continue
      for (const task of stage.tasks) {
        if (!task || task.status !== 'reported') continue
        const bot = bots[task.botId]
        const note = typeof task.note === 'string' ? task.note.trim() : ''
        const refs = extractEvidenceRefs(note)
        const taskEvidence = []
        for (const ref of refs) {
          const entry = await evidenceForRef(projectEvidenceRoot, ref, project.updatedAt ?? now)
          taskEvidence.push(entry)
          if (!evidence.some((existing) => existing.id === entry.id)) evidence.push(entry)
        }
        const sourceBotId = bot?.name ?? task.botId ?? '未知 Bot'
        const item = {
          id: `pi-${project.id}-${stage.id}-${task.id}`,
          projectId: project.id,
          projectStatus: project.status,
          taskId: `${project.id}-${String(stage.id ?? 'stage').toUpperCase()}-${task.id}`,
          kind: 'approval',
          weight: config.weightPolicy,
          sourceBotId,
          sourceBotKey: task.botId ?? null,
          role: bot?.role ?? '未知岗位',
          groupId: project.groupId,
          title: typeof task.task === 'string' && task.task !== '' ? task.task : '（任务没有标题）',
          detail: note || '任务已上报，但备注与证据均为空；按真实状态记为缺证据，不补写内容。',
          options: [
            { key: 'A', label: '通过（最终审批人复核）', desc: '最终审批人确认后，任务标为 done，并写入审计与备份。' },
            { key: 'B', label: '打回补证', desc: '任务回到 pending，必须填写打回原因并写入审计。' },
          ],
          defaultOption: 'A',
          blockingSince: project.updatedAt ?? project.createdAt,
          createdAt: project.createdAt,
          updatedAt: project.updatedAt ?? project.createdAt,
          status: 'open',
          gateStatus: 'waiting_review',
          answerEndpoint: `dsh://group/${project.groupId}`,
          contractRef: project.contractRef,
          planRef: null,
          dedupeRef: `task:${project.id}:${stage.id}:${task.id}`,
          capabilityRef: null,
          dependsOn: [],
          parallelGroup: stage.id ?? null,
          reviewRef: null,
          preReviewRef: null,
          evidenceRefs: taskEvidence.map((entry) => entry.id),
          supersededBy: null,
          actions: {
            approve: {
              allowed: project.writeAllowed,
              actor: config.owner,
              actorLabel: OWNER_LABEL,
              reasonRequired: false,
            },
            reject: {
              allowed: project.writeAllowed,
              actor: config.owner,
              actorLabel: OWNER_LABEL,
              reasonRequired: true,
            },
          },
          gates: [],
          raw: {
            taskId: task.id,
            status: task.status,
            note: task.note ?? null,
            stageId: stage.id,
            stageTitle: stage.title,
            stageStatus: stage.status,
            goalId: goal.id ?? null,
          },
        }
        item.gates = buildGates(item, taskEvidence)
        items.push(item)
      }
    }
  }

  const questions = collectQuestions(state, registry)
  for (const item of questions.items) {
    item.actions.answer.allowed = writeEnabled && item.projectStatus === 'active'
  }
  if (questions.items.length > 0) items.unshift(...questions.items)
  if (questions.unmapped.length > 0) {
    warnings.push(`${questions.unmapped.length} 张问题卡没有关联到已登记项目，按未登记处理，不生成卡片`)
  }

  const counts = {
    projects: projects.length,
    pending: items.length,
    questions: items.filter((item) => item.kind === 'question').length,
    approvals: items.filter((item) => item.kind === 'approval').length,
    decisions: 0,
    evidence: evidence.length,
    gatesPass: items.reduce((sum, item) => sum + item.gates.filter((entry) => entry.state === 'pass').length, 0),
    gatesTotal: items.filter((item) => item.kind === 'approval').length * GATE_NAMES.length,
    missingGates: items.reduce((sum, item) => sum + item.gates.filter((entry) => entry.state !== 'pass').length, 0),
    missingEvidence: evidence.filter((entry) => entry.missing).length,
  }

  if (counts.pending === 0) warnings.push('真实状态里没有 active 项目下 status=reported 的任务，也没有待回答的问题，待处理区会是空态')
  warnings.push('approval/decision 在 state.json 里没有对应集合，按 0 条处理；问题只映射到已登记项目的群成员会话')

  return {
    generatedAt: now,
    projects,
    items,
    decisions: [],
    evidence,
    meta: {
      source: 'state.json',
      statePath,
      projectRoot: fallbackRoot,
      registryPath: registry.sourcePath,
      registrySha256: sha256(registry.text),
      registry: {
        schemaVersion: registry.schemaVersion,
        updatedAt: registry.updatedAt,
        projects: registry.projects.length,
        active: registry.projects.filter((project) => project.status === 'active').length,
        unregisteredRooms,
      },
      revision: Number(state.revision ?? 0),
      stateSha256: sha256(text),
      writeEnabled,
      readOnly: !writeEnabled,
      mode: writeEnabled ? 'p1.1' : 'p1.0',
      ownerLabel: OWNER_LABEL,
      gatePolicy: 'GOAL-GATE.md',
      counts,
      warnings,
      mapping: {
        project: 'roomId → projectId；先登记、后启用；未登记/未启用不生成卡片',
        card: '只把 active 项目 goal.stages[].tasks[].status=reported 映射为 approval；pending 不生成卡片',
        question: '把 state.questions 里、所属 Bot 在已登记项目群内的待答问题映射为 question；只有项目 Owner 可回答',
        evidence: '从 task.note 里抽 evidence/ 路径，按项目 evidenceRoot 读文件并算 sha256',
      },
    },
  }
}

export function jsonForScript(value) {
  return JSON.stringify(value)
    .replace(/</g, '\\u003c')
    .replace(/\u2028/g, '\\u2028')
    .replace(/\u2029/g, '\\u2029')
}
