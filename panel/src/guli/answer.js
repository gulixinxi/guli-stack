import { readFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { loadRegistry } from './registry.js'
import { resolveQuestionProject } from './questions.js'

const MAX_CUSTOM = 500

export class AnswerError extends Error {
  constructor(code, message, details = {}, cause) {
    super(message)
    this.name = 'AnswerError'
    this.code = code
    this.details = details
    this.cause = cause
  }
}

const textOf = (value) => (typeof value === 'string' ? value.trim() : '')
const defaultStatePath = () => join(process.env.USERPROFILE || process.env.HOME || '.', '.dsh', 'bot', 'state.json')

async function readState(statePath) {
  let text
  try {
    text = await readFile(statePath, 'utf8')
  } catch (error) {
    throw new AnswerError('STATE_MISSING', `真实状态文件读不出来：${statePath}`, { statePath }, error)
  }
  try {
    const state = JSON.parse(text)
    if (state == null || typeof state !== 'object' || Array.isArray(state)) throw new Error('not an object')
    return state
  } catch (error) {
    throw new AnswerError('STATE_INVALID', `真实状态文件不是合法 JSON：${statePath}`, { statePath }, error)
  }
}

function labelsOf(question) {
  return (Array.isArray(question?.options) ? question.options : [])
    .map((option) => textOf(option?.label))
    .filter(Boolean)
}

function validateAnswer(question, answer) {
  const labels = labelsOf(question)
  const selected = Array.isArray(answer?.selected)
    ? answer.selected.map(textOf).filter(Boolean)
    : []
  const custom = textOf(answer?.custom)
  if (custom.length > MAX_CUSTOM) throw new AnswerError('ANSWER_TOO_LONG', `补充回答超过 ${MAX_CUSTOM} 字符`, { max: MAX_CUSTOM })
  if (selected.length === 0 && custom === '') throw new AnswerError('ANSWER_REQUIRED', '必须选择至少一个选项，或填写补充回答')
  if (question?.multiSelect !== true && selected.length > 1) {
    throw new AnswerError('ANSWER_SINGLE_ONLY', '这张问题卡只能选一个选项', { selected })
  }
  for (const label of selected) {
    if (!labels.includes(label)) throw new AnswerError('ANSWER_OPTION_UNKNOWN', `选项不在问题卡里：${label}`, { label })
  }
  return { selected: question?.multiSelect === true ? [...new Set(selected)] : selected.slice(0, 1), custom }
}

export async function prepareAnswer(body, options = {}) {
  const actor = textOf(body?.actor)
  const sessionId = textOf(body?.sessionId)
  const questionId = textOf(body?.questionId)
  if (actor === '') throw new AnswerError('ACTOR_REQUIRED', '缺少 actor')
  if (sessionId === '') throw new AnswerError('QUESTION_SESSION_REQUIRED', '缺少 sessionId')
  if (questionId === '') throw new AnswerError('QUESTION_ID_REQUIRED', '缺少 questionId')
  const writeEnabled = options.writeEnabled !== false && process.env.GULI_WRITE_ENABLED !== '0'
  if (!writeEnabled) throw new AnswerError('READ_ONLY', '当前是只读模式，不能回答问题')

  const statePath = resolve(options.statePath || process.env.GULI_STATE_PATH || defaultStatePath())
  const state = await readState(statePath)
  const registry = await loadRegistry(options)
  const question = state?.questions?.[sessionId]
  if (question === undefined || textOf(question?.id) !== questionId) {
    throw new AnswerError('QUESTION_STALE', '这张问题卡已经关闭或已被回答', { sessionId, questionId })
  }
  const binding = resolveQuestionProject(state, registry, sessionId)
  if (binding === null) throw new AnswerError('QUESTION_PROJECT_MISSING', '问题所属 Bot 不在已登记项目群里', { sessionId })
  if (binding.project.status !== 'active') {
    throw new AnswerError('PROJECT_NOT_ACTIVE', `项目 ${binding.project.projectId} 当前状态是 ${binding.project.status}，不能回答`, { projectId: binding.project.projectId })
  }
  if (actor !== binding.project.owner) {
    throw new AnswerError('FORBIDDEN_ACTOR', `只有 ${binding.project.owner} 能回答这个问题；收到 actor=${actor}`, {
      actor,
      expected: binding.project.owner,
    })
  }
  return {
    actor,
    projectId: binding.project.projectId,
    roomId: binding.project.roomId,
    sessionId,
    questionId,
    question,
    answer: validateAnswer(question, body?.answer),
  }
}

export function publicAnswer(validated) {
  return {
    actor: validated.actor,
    projectId: validated.projectId,
    roomId: validated.roomId,
    sessionId: validated.sessionId,
    questionId: validated.questionId,
    answer: validated.answer,
  }
}

export function answerHttpStatus(error) {
  const code = error?.code
  if (code === 'FORBIDDEN_ACTOR' || code === 'PROJECT_NOT_ACTIVE') return 403
  if (code === 'QUESTION_STALE') return 409
  if (code === 'READ_ONLY') return 403
  if (code === 'STATE_MISSING' || code === 'STATE_INVALID') return 503
  return 400
}
