import { randomUUID } from 'node:crypto'

const QUESTION_ID_MAX = 120

function text(value) {
  return typeof value === 'string' ? value.trim() : ''
}

export function questionOwnerLabel() {
  return '最终审批人'
}

export function resolveQuestionProject(state, registry, sessionId) {
  if (!sessionId) return null
  const candidates = []
  for (const project of registry.projects ?? []) {
    const room = state?.rooms?.[project.roomId]
    if (!room || typeof room !== 'object') continue
    const members = Array.isArray(room.members) ? room.members : []
    if (members.includes(sessionId)) candidates.push({ project, room })
  }
  if (candidates.length === 0) return null
  return candidates.find((entry) => entry.project.status === 'active') ?? candidates[0]
}

function questionOptions(raw) {
  if (!Array.isArray(raw)) return []
  return raw.map((option, index) => {
    const label = text(option?.label) || `选项 ${index + 1}`
    return {
      key: String(index + 1),
      label,
      desc: text(option?.description),
    }
  })
}

function askedAtIso(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return null
  return new Date(number).toISOString()
}

export function questionToItem(state, registry, sessionId, asked) {
  if (asked == null || typeof asked !== 'object' || Array.isArray(asked)) return null
  const questionId = text(asked.id)
  const question = text(asked.question)
  if (questionId === '' || question === '') return null
  if (questionId.length > QUESTION_ID_MAX) return null
  const binding = resolveQuestionProject(state, registry, sessionId)
  if (binding === null) return null
  const { project, room } = binding
  const askedIso = askedAtIso(asked.askedAt) ?? new Date().toISOString()
  const bot = state?.bots?.[sessionId] ?? null
  const options = questionOptions(asked.options)
  return {
    id: `pq-${project.projectId}-${questionId}`,
    projectId: project.projectId,
    projectStatus: project.status,
    taskId: `问题 ${questionId.slice(0, 8)}`,
    kind: 'question',
    weight: project.weightPolicy || 'standard',
    sourceBotId: bot?.name ?? '未知 Bot',
    sourceBotKey: sessionId,
    role: bot?.role ?? '提问',
    groupId: project.roomId,
    title: question,
    detail: text(asked.detail) || 'Bot 在等你回答；答完它继续。',
    options,
    defaultOption: options.length > 0 ? options[0].key : null,
    blockingSince: askedIso,
    createdAt: askedIso,
    updatedAt: askedIso,
    status: 'open',
    gateStatus: 'not_started',
    answerEndpoint: `dsh://group/${project.roomId}`,
    contractRef: project.contractRef ?? null,
    planRef: null,
    dedupeRef: `question:${project.projectId}:${questionId}`,
    capabilityRef: null,
    dependsOn: [],
    parallelGroup: null,
    reviewRef: null,
    preReviewRef: null,
    evidenceRefs: [],
    supersededBy: null,
    actions: {
      answer: {
        allowed: project.status === 'active',
        actor: project.owner,
        actorLabel: questionOwnerLabel(),
        multiSelect: asked.multiSelect === true,
      },
    },
    gates: [],
    raw: {
      sessionId,
      id: questionId,
      callId: text(asked.callId) || questionId,
      question,
      detail: text(asked.detail) || null,
      options: asked.options ?? [],
      multiSelect: asked.multiSelect === true,
      askedAt: asked.askedAt ?? null,
      roomId: project.roomId,
      roomName: room?.name ?? null,
    },
  }
}

export function collectQuestions(state, registry) {
  const entries = state?.questions && typeof state.questions === 'object' && !Array.isArray(state.questions)
    ? state.questions
    : {}
  const items = []
  const unmapped = []
  for (const [sessionId, asked] of Object.entries(entries)) {
    const item = questionToItem(state, registry, sessionId, asked)
    if (item === null) {
      const id = text(asked?.id) || randomUUID().slice(0, 8)
      unmapped.push({ sessionId, questionId: id, question: text(asked?.question) || '（问题没有标题）' })
      continue
    }
    items.push(item)
  }
  return { items, unmapped }
}
