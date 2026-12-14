import { readFileSync } from 'node:fs'
import http from 'node:http'
import https from 'node:https'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'
import { buildSnapshot, jsonForScript, SnapshotError } from './snapshot.js'
import { RegistryError } from './registry.js'
import { applyAction, httpStatusFor, WriteError } from './writer.js'
import { AnswerError, answerHttpStatus, prepareAnswer, publicAnswer } from './answer.js'
import { applyRegistryAction, registryHttpStatus, RegistryWriteError } from './registry-writer.js'

const HERE = dirname(fileURLToPath(import.meta.url))
const TEMPLATE_PATH = join(HERE, '..', 'guli', 'ui', 'template.html')
const TEMPLATE = readFileSync(TEMPLATE_PATH, 'utf8')
const PACKAGE_ROOT = join(HERE, '..', '..')

/** 正式前缀在前，旧前缀作为一版别名。 */
const ROUTE_BASES = ['/api/guli-control', '/api/guli-bot']

const READ_HEADERS = {
  'content-type': 'application/json; charset=utf-8',
  'cache-control': 'no-store',
  'x-guli-read-only': 'true',
  'x-content-type-options': 'nosniff',
}

const WRITE_HEADERS = {
  'content-type': 'application/json; charset=utf-8',
  'cache-control': 'no-store',
  'x-guli-write': 'true',
  'x-content-type-options': 'nosniff',
}

export const name = 'guli-control'
export const inject = ['connection']

const snapshotOptions = (config) => ({
  statePath: config?.statePath,
  projectRoot: config?.projectRoot,
  registryPath: config?.registryPath,
  writeEnabled: config?.writeEnabled,
})

const writerOptions = (config) => ({
  ...snapshotOptions(config),
  auditPath: config?.auditPath,
  idempotencyPath: config?.idempotencyPath,
})

function errorBody(error) {
  if (error instanceof SnapshotError) {
    return { error: { code: error.code, message: error.message } }
  }
  if (error instanceof RegistryError) {
    return { error: { code: error.code, message: error.message } }
  }
  if (error instanceof RegistryWriteError || error instanceof AnswerError) {
    return { error: { code: error.code, message: error.message, details: error.details ?? null } }
  }
  if (error instanceof WriteError) {
    return { error: { code: error.code, message: error.message, details: error.details } }
  }
  return { error: { code: 'SNAPSHOT_INTERNAL', message: error?.message ?? String(error) } }
}

function writeStatus(error, fallback = 400) {
  if (error instanceof WriteError) return httpStatusFor(error)
  if (error instanceof RegistryWriteError) return registryHttpStatus(error)
  if (error instanceof AnswerError) return answerHttpStatus(error)
  return fallback
}

function snapshotStatus(error) {
  if (error instanceof SnapshotError && error.code === 'SNAPSHOT_STATE_MISSING') return 503
  if (error instanceof SnapshotError && error.code === 'SNAPSHOT_STATE_INVALID') return 503
  if (error instanceof RegistryError && error.code === 'REGISTRY_MISSING') return 503
  if (error instanceof RegistryError && error.code === 'REGISTRY_INVALID') return 500
  return 500
}

function responseHeaders(snapshot) {
  return {
    ...READ_HEADERS,
    'x-guli-state-revision': String(snapshot?.meta?.revision ?? ''),
    'x-guli-state-sha256': snapshot?.meta?.stateSha256 ?? '',
    'x-guli-registry-sha256': snapshot?.meta?.registrySha256 ?? '',
  }
}

async function load(config) {
  return buildSnapshot(snapshotOptions(config))
}

/** 只读健康契约：运行时用来判断控制面是否在位、版本是否匹配。 */
export function healthPayload() {
  const pkg = JSON.parse(readFileSync(join(PACKAGE_ROOT, 'package.json'), 'utf8'))
  return {
    ok: true,
    package: pkg.name,
    role: pkg?.guli?.role ?? 'control',
    version: pkg.version,
    suiteVersion: pkg?.guli?.suiteVersion ?? pkg.version,
    capabilities: ['snapshot', 'actions', 'registry', 'answer', 'ui'],
    uiPath: '/api/guli-control/ui',
  }
}

function postJsonUpstream(url, body, cookie) {
  return new Promise((resolve, reject) => {
    const target = new URL(url)
    const client = target.protocol === 'https:' ? https : http
    const payload = Buffer.from(JSON.stringify(body), 'utf8')
    const request = client.request({
      protocol: target.protocol,
      hostname: target.hostname,
      port: target.port || undefined,
      path: `${target.pathname}${target.search}`,
      method: 'POST',
      headers: {
        'content-type': 'application/json',
        'content-length': payload.length,
        cookie: cookie ?? '',
      },
    }, (response) => {
      const chunks = []
      response.on('data', (chunk) => chunks.push(chunk))
      response.on('end', () => {
        resolve({
          status: response.statusCode ?? 0,
          text: Buffer.concat(chunks).toString('utf8'),
        })
      })
    })
    request.on('error', reject)
    request.setTimeout(15000, () => request.destroy(new Error('upstream timeout')))
    request.end(payload)
  })
}

export function apply(ctx, config = {}) {
  const register = (suffix, label, spec) => {
    for (const base of ROUTE_BASES) {
      ctx.effect(() => ctx.connection.fetch.register({
        ...spec,
        path: `${base}${suffix}`,
      }), `guli-control: ${label} route (${base})`)
    }
  }

  register('/health', 'health', {
    methods: ['GET'],
    requestBody: 'buffered',
    fetch: async () => new Response(JSON.stringify(healthPayload()), {
      status: 200,
      headers: {
        'content-type': 'application/json; charset=utf-8',
        'cache-control': 'no-store',
        'x-guli-control': 'true',
        'x-content-type-options': 'nosniff',
      },
    }),
  })

  register('/snapshot', 'snapshot', {
    methods: ['GET'],
    requestBody: 'buffered',
    fetch: async () => {
      try {
        const snapshot = await load(config)
        return new Response(JSON.stringify(snapshot), {
          status: 200,
          headers: responseHeaders(snapshot),
        })
      } catch (error) {
        const body = errorBody(error)
        return new Response(JSON.stringify(body), {
          status: snapshotStatus(error),
          headers: { ...READ_HEADERS, 'cache-control': 'no-store' },
        })
      }
    },
  })

  register('/ui', 'ui', {
    methods: ['GET'],
    requestBody: 'buffered',
    fetch: async () => {
      try {
        const snapshot = await load(config)
        const html = TEMPLATE.replace('__GULI_SNAPSHOT__', jsonForScript(snapshot))
        return new Response(html, {
          status: 200,
          headers: {
            ...responseHeaders(snapshot),
            'content-type': 'text/html; charset=utf-8',
            'content-security-policy': "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; connect-src 'none'; frame-src 'none'; form-action 'none';",
          },
        })
      } catch (error) {
        const body = errorBody(error)
        return new Response(JSON.stringify(body), {
          status: snapshotStatus(error),
          headers: READ_HEADERS,
        })
      }
    },
  })

  register('/actions', 'action', {
    methods: ['POST'],
    requestBody: 'buffered',
    fetch: async (request) => {
      try {
        const body = await request.json()
        const result = await applyAction(body, writerOptions(config))
        return new Response(JSON.stringify(result), {
          status: 200,
          headers: {
            ...WRITE_HEADERS,
            'x-guli-audit-id': result.auditId ?? '',
            'x-guli-state-revision': String(result.revisionAfter ?? result.revision ?? ''),
            'x-guli-state-sha256': result.stateSha256 ?? '',
          },
        })
      } catch (error) {
        const status = error instanceof WriteError ? httpStatusFor(error) : 400
        return new Response(JSON.stringify(errorBody(error)), {
          status,
          headers: WRITE_HEADERS,
        })
      }
    },
  })

  register('/registry', 'registry', {
    methods: ['POST'],
    requestBody: 'buffered',
    fetch: async (request) => {
      try {
        const body = await request.json()
        const result = await applyRegistryAction(body, writerOptions(config))
        return new Response(JSON.stringify(result), {
          status: 200,
          headers: {
            ...WRITE_HEADERS,
            'x-guli-registry-audit-id': result.auditId ?? '',
            'x-guli-registry-sha256': result.registrySha256 ?? '',
          },
        })
      } catch (error) {
        return new Response(JSON.stringify(errorBody(error)), {
          status: writeStatus(error),
          headers: WRITE_HEADERS,
        })
      }
    },
  })

  register('/answer', 'answer', {
    methods: ['POST'],
    requestBody: 'buffered',
    fetch: async (request) => {
      try {
        const body = await request.json()
        const validated = await prepareAnswer(body, writerOptions(config))
        const requestUrl = new URL(request.url)
        const authority = request.headers.get('host') || requestUrl.host
        const protocol = request.headers.get('x-forwarded-proto') || requestUrl.protocol.replace(':', '')
        const origin = `${protocol}://${authority}`
        let upstream
        try {
          upstream = await postJsonUpstream(`${origin}/api/bot`, {
            endpoint: 'answer-question',
            payload: {
              sessionId: validated.sessionId,
              questionId: validated.questionId,
              answer: validated.answer,
            },
          }, request.headers.get('cookie') ?? '')
        } catch (error) {
          throw new AnswerError('ANSWER_UPSTREAM_FAILED', `DSH 回答通道连不上：${error?.message ?? error}`, {
            cause: error?.code ?? null,
          })
        }
        const result = JSON.parse(upstream.text || 'null')
        if (upstream.status < 200 || upstream.status >= 300 || result?.ok !== true) {
          throw new AnswerError('ANSWER_UPSTREAM_FAILED', 'DSH 回答通道拒绝了这次提交', {
            status: upstream.status,
            upstream: result?.error ?? null,
          })
        }
        return new Response(JSON.stringify({
          ok: true,
          answer: publicAnswer(validated),
          upstream: result?.data ?? null,
        }), {
          status: 200,
          headers: {
            ...WRITE_HEADERS,
            'x-guli-answer': 'true',
            'x-guli-question-id': validated.questionId,
          },
        })
      } catch (error) {
        return new Response(JSON.stringify(errorBody(error)), {
          status: writeStatus(error),
          headers: WRITE_HEADERS,
        })
      }
    },
  })
}
