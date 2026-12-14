import { readFile } from 'node:fs/promises'
import { homedir } from 'node:os'
import { join } from 'node:path'

export const PROJECT_STATES = ['unregistered', 'pending', 'active', 'paused', 'archived']

export const DEFAULT_REGISTRY_PATH = join(homedir(), '.dsh', 'bot', 'guli-projects.json')

export class RegistryError extends Error {
  constructor(code, message, cause) {
    super(message)
    this.name = 'RegistryError'
    this.code = code
    this.cause = cause
  }
}

export function registryPath(options = {}) {
  return options.registryPath
    || process.env.GULI_REGISTRY_PATH
    || DEFAULT_REGISTRY_PATH
}

function assertString(value, field, projectLabel) {
  if (typeof value !== 'string' || value.trim() === '') {
    throw new RegistryError('REGISTRY_INVALID', `${projectLabel} 缺少 ${field}`)
  }
  return value.trim()
}

function validateProject(raw, index) {
  if (raw == null || typeof raw !== 'object' || Array.isArray(raw)) {
    throw new RegistryError('REGISTRY_INVALID', `projects[${index}] 不是对象`)
  }
  const label = `projects[${index}]`
  const roomId = assertString(raw.roomId, 'roomId', label)
  const projectId = assertString(raw.projectId, 'projectId', label)
  const name = assertString(raw.name, 'name', label)
  const owner = assertString(raw.owner, 'owner', label)
  const status = raw.status === undefined ? 'unregistered' : String(raw.status)
  if (!PROJECT_STATES.includes(status)) {
    throw new RegistryError('REGISTRY_INVALID', `${label} 的 status=${status} 不在允许值内`)
  }
  const botAllowlist = Array.isArray(raw.botAllowlist) ? raw.botAllowlist.map(String) : []
  const evidenceRoot = typeof raw.evidenceRoot === 'string' && raw.evidenceRoot.trim() !== ''
    ? raw.evidenceRoot.trim()
    : 'D:\\guli\\projects\\guli-factory'
  return {
    roomId,
    projectId,
    name,
    short: typeof raw.short === 'string' && raw.short.trim() !== '' ? raw.short.trim() : name,
    owner,
    status,
    weightPolicy: typeof raw.weightPolicy === 'string' && raw.weightPolicy.trim() !== '' ? raw.weightPolicy.trim() : 'standard',
    evidenceRoot,
    botAllowlist,
    activatedBy: typeof raw.activatedBy === 'string' ? raw.activatedBy : null,
    activatedAt: typeof raw.activatedAt === 'string' ? raw.activatedAt : null,
    contractRef: typeof raw.contractRef === 'string' ? raw.contractRef : null,
    tone: typeof raw.tone === 'string' ? raw.tone : 'default',
    note: typeof raw.note === 'string' ? raw.note : null,
  }
}

export function validateRegistry(parsed, registryFile) {
  if (parsed == null || typeof parsed !== 'object' || Array.isArray(parsed)) {
    throw new RegistryError('REGISTRY_INVALID', `项目注册表不是对象：${registryFile}`)
  }
  if (parsed.schemaVersion !== 1) {
    throw new RegistryError('REGISTRY_INVALID', `项目注册表 schemaVersion 必须是 1：${registryFile}`)
  }
  if (!Array.isArray(parsed.projects)) {
    throw new RegistryError('REGISTRY_INVALID', `项目注册表缺少 projects 数组：${registryFile}`)
  }
  const projects = parsed.projects.map(validateProject)
  const rooms = new Map()
  const stable = new Map()
  for (const project of projects) {
    if (rooms.has(project.roomId)) {
      throw new RegistryError('REGISTRY_DUPLICATE', `同一个 roomId 登记了两次：${project.roomId}`)
    }
    rooms.set(project.roomId, project)
    if (project.status === 'active') {
      if (stable.has(project.projectId)) {
        throw new RegistryError('REGISTRY_DUPLICATE', `同一个 projectId 挂了两个 active room：${project.projectId}`)
      }
      stable.set(project.projectId, project)
    }
  }
  return {
    schemaVersion: 1,
    updatedAt: typeof parsed.updatedAt === 'string' ? parsed.updatedAt : null,
    projects,
    sourcePath: registryFile,
  }
}

export async function loadRegistry(options = {}) {
  const file = registryPath(options)
  let text
  try {
    text = await readFile(file, 'utf8')
  } catch (error) {
    if (error?.code === 'ENOENT') {
      throw new RegistryError('REGISTRY_MISSING', `项目注册表不存在：${file}`, error)
    }
    throw new RegistryError('REGISTRY_UNREADABLE', `无法读取项目注册表：${file}（${error?.code ?? error?.message ?? 'unknown'}）`, error)
  }
  let parsed
  try {
    parsed = JSON.parse(text)
  } catch (error) {
    throw new RegistryError('REGISTRY_INVALID', `项目注册表不是合法 JSON：${file}`, error)
  }
  const registry = validateRegistry(parsed, file)
  registry.text = text
  registry.sha256 = null
  return registry
}

export function resolveProject(registry, roomId) {
  const project = registry?.projects?.find((entry) => entry.roomId === roomId)
  if (project === undefined) return { ok: false, code: 'PROJECT_NOT_REGISTERED', roomId }
  if (project.status !== 'active') return { ok: false, code: 'PROJECT_NOT_ACTIVE', roomId, project }
  return { ok: true, project }
}

export function projectConfigs(registry) {
  return (registry?.projects ?? []).map((project) => ({
    ...project,
    id: project.projectId,
  }))
}
