#!/usr/bin/env node
import { readFile, writeFile } from 'node:fs/promises'
import { dirname, join, resolve } from 'node:path'
import { homedir } from 'node:os'
import { replaceFile } from '../src/host/files.js'

const DEFAULT_REGISTRY = join(homedir(), '.dsh', 'bot', 'guli-projects.json')

function parseArgs(argv) {
  const args = { _: [] }
  for (let index = 0; index < argv.length; index += 1) {
    const token = argv[index]
    if (!token.startsWith('--')) {
      args._.push(token)
      continue
    }
    const key = token.slice(2)
    const next = argv[index + 1]
    if (next === undefined || next.startsWith('--')) {
      args[key] = true
      continue
    }
    if (args[key] === undefined) args[key] = next
    else if (Array.isArray(args[key])) args[key].push(next)
    else args[key] = [args[key], next]
    index += 1
  }
  return args
}

const registryPath = (args) => resolve(args.registry || process.env.GULI_REGISTRY_PATH || DEFAULT_REGISTRY)

async function readRegistry(file) {
  let parsed
  try {
    parsed = JSON.parse(await readFile(file, 'utf8'))
  } catch (error) {
    if (error?.code === 'ENOENT') {
      throw new Error(`项目注册表不存在：${file}`)
    }
    throw new Error(`项目注册表读不出来：${file}（${error?.message ?? 'unknown'}）`)
  }
  if (!parsed || typeof parsed !== 'object' || !Array.isArray(parsed.projects)) {
    throw new Error(`项目注册表缺少 projects 数组：${file}`)
  }
  return parsed
}

async function writeRegistry(file, parsed) {
  parsed.updatedAt = new Date().toISOString()
  const temp = `${file}.${process.pid}.tmp`
  await writeFile(temp, `${JSON.stringify(parsed, null, 2)}\n`, 'utf8')
  await replaceFile(temp, file)
}

function findProject(parsed, projectId) {
  return parsed.projects.find((project) => project.projectId === projectId)
}

function assertUnique(parsed, candidate, nextStatus) {
  if (parsed.projects.some((project) => project.roomId === candidate.roomId && project.projectId !== candidate.projectId)) {
    throw new Error(`roomId 已登记到另一个 projectId：${candidate.roomId}`)
  }
  if (nextStatus === 'active') {
    const activeSameProject = parsed.projects.find((project) => project.projectId === candidate.projectId && project.status === 'active' && project.roomId !== candidate.roomId)
    if (activeSameProject) throw new Error(`projectId 已有 active room：${activeSameProject.roomId}`)
  }
}

function statusLabel(status) {
  return { unregistered: '未登记', pending: '待启用', active: '已启用', paused: '已暂停', archived: '已归档' }[status] || status
}

async function main() {
  const args = parseArgs(process.argv.slice(2))
  const command = args._[0] || 'list'
  const file = registryPath(args)
  const parsed = await readRegistry(file)

  if (command === 'list') {
    for (const project of parsed.projects) {
      console.log(`${statusLabel(project.status)}\t${project.projectId}\t${project.roomId}\t${project.name}\towner=${project.owner}\tbot=${project.botAllowlist?.length ?? 0}`)
    }
    return
  }

  if (command === 'register') {
    const roomId = args['room-id'] || args.roomId
    const projectId = args['project-id'] || args.projectId
    const name = args.name
    if (!roomId || !projectId || !name) throw new Error('register 需要 --room-id、--project-id、--name')
    if (parsed.projects.some((project) => project.roomId === roomId)) throw new Error(`roomId 已登记：${roomId}`)
    if (parsed.projects.some((project) => project.projectId === projectId)) throw new Error(`projectId 已登记：${projectId}`)
    const candidate = {
      roomId,
      projectId,
      name,
      short: args.short || name,
      owner: args.owner || 'Owner',
      status: 'pending',
      weightPolicy: args['weight-policy'] || 'standard',
      evidenceRoot: args['evidence-root'] || 'D:\\guli\\projects\\guli-factory',
      botAllowlist: args.bot === undefined ? [] : (Array.isArray(args.bot) ? args.bot : [args.bot]),
      activatedBy: null,
      activatedAt: null,
      tone: args.tone || 'default',
    }
    parsed.projects.push(candidate)
    await writeRegistry(file, parsed)
    console.log(`已登记为 pending：${projectId} / ${roomId}；未启用前不生成卡片。`)
    return
  }

  if (command === 'activate' || command === 'pause' || command === 'archive') {
    const projectId = args['project-id'] || args.projectId
    if (!projectId) throw new Error(`${command} 需要 --project-id`)
    const target = findProject(parsed, projectId)
    if (!target) throw new Error(`找不到 projectId：${projectId}`)
    const nextStatus = command === 'activate' ? 'active' : command === 'pause' ? 'paused' : 'archived'
    if (command === 'activate' && target.status !== 'pending' && target.status !== 'paused') {
      throw new Error(`只有 pending/paused 项目能启用；当前 ${target.status}`)
    }
    assertUnique(parsed, target, nextStatus)
    const from = target.status
    target.status = nextStatus
    if (nextStatus === 'active') {
      target.activatedBy = args.by || 'Owner'
      target.activatedAt = new Date().toISOString()
    }
    await writeRegistry(file, parsed)
    console.log(`${projectId}：${from} → ${nextStatus}${nextStatus === 'active' ? '（Owner 已启用）' : ''}`)
    return
  }

  throw new Error(`未知命令：${command}（可用：list / register / activate / pause / archive）`)
}

main().catch((error) => {
  console.error(`[guli-registry] ${error.message}`)
  process.exit(1)
})
