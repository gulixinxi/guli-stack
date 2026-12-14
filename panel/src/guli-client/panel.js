import { createElement as h, useCallback, useEffect, useRef, useState } from 'react'
import template from './guli-template.js'

export const PANEL_ID = 'guli-control'

const frameStyle = {
  width: '100%',
  height: '100%',
  minHeight: 0,
  border: 0,
  display: 'block',
  background: '#f6f7f8',
}

const shellStyle = {
  width: '100%',
  height: '100%',
  minHeight: 0,
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  background: '#f6f7f8',
  color: '#5d626b',
  font: "400 13px/1.7 -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Microsoft YaHei', sans-serif",
}

const cardStyle = {
  maxWidth: 520,
  padding: '22px 24px',
  border: '1px solid #e3e5e8',
  borderRadius: 12,
  background: '#fff',
  boxShadow: '0 1px 2px rgba(0,0,0,.04)',
}

function Loading() {
  return h('div', { style: shellStyle },
    h('div', { style: cardStyle },
      h('div', { style: { fontSize: 11, letterSpacing: '.12em', color: '#8a9099', textTransform: 'uppercase' } }, '谷粒面板'),
      h('div', { style: { marginTop: 8, fontSize: 18, fontWeight: 700, color: '#1f2328' } }, '正在读取真实状态'),
      h('div', { style: { marginTop: 6 } }, '读取 state.json、项目注册表和卡片；不会自动提交。'),
    ),
  )
}

function Failed({ message }) {
  return h('div', { style: shellStyle },
    h('div', { style: { ...cardStyle, borderColor: '#efc9c5' } },
      h('div', { style: { fontSize: 11, letterSpacing: '.12em', color: '#a33d33', textTransform: 'uppercase' } }, '谷粒面板'),
      h('div', { style: { marginTop: 8, fontSize: 18, fontWeight: 700, color: '#1f2328' } }, '真实状态读不出来'),
      h('div', { style: { marginTop: 8, color: '#7d3a33' } }, message),
      h('div', { style: { marginTop: 12, padding: '10px 12px', borderRadius: 8, background: '#fbf3f2', color: '#8d514a', fontSize: 12 } },
        '检查 state.json 和 guli-projects.json 是否存在、是否为合法 JSON。P1.1 不会自动创建或修复注册表。'),
    ),
  )
}

function renderTemplate(snapshot) {
  return template.replace('__GULI_SNAPSHOT__', JSON.stringify(snapshot)
    .replace(/</g, '\\u003c')
    .replace(/\u2028/g, '\\u2028')
    .replace(/\u2029/g, '\\u2029'))
}

async function readSnapshot() {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 12000)
  try {
    const response = await fetch('api/guli-control/snapshot', {
      method: 'GET',
      credentials: 'same-origin',
      cache: 'no-store',
      headers: { accept: 'application/json' },
      signal: controller.signal,
    })
    const body = await response.json().catch(() => null)
    if (!response.ok) {
      const message = body?.error?.message ?? `HTTP ${response.status}`
      throw Object.assign(new Error(message), { code: body?.error?.code ?? `HTTP_${response.status}` })
    }
    return body
  } finally {
    clearTimeout(timer)
  }
}

async function postAction(payload) {
  return postJson('api/guli-control/actions', payload)
}

async function postRegistry(payload) {
  return postJson('api/guli-control/registry', payload)
}

async function postAnswer(payload) {
  return postJson('api/guli-control/answer', payload)
}

async function postJson(url, payload) {
  const response = await fetch(url, {
    method: 'POST',
    credentials: 'same-origin',
    cache: 'no-store',
    headers: { 'content-type': 'application/json', accept: 'application/json' },
    body: JSON.stringify(payload),
  })
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    const error = body?.error ?? { code: `HTTP_${response.status}`, message: `HTTP ${response.status}` }
    throw Object.assign(new Error(error.message), { code: error.code, details: error.details })
  }
  return body
}

export function GuliPanel() {
  const [view, setView] = useState({ phase: 'loading', message: '' })
  const frameRef = useRef(null)
  const aliveRef = useRef(true)
  const actionBusyRef = useRef(false)

  const refresh = useCallback(async (silent = false) => {
    if (!silent) setView({ phase: 'loading', message: '' })
    try {
      const snapshot = await readSnapshot()
      if (!aliveRef.current) return
      setView({ phase: 'ready', html: renderTemplate(snapshot) })
    } catch (error) {
      if (!aliveRef.current || error?.name === 'AbortError') return
      setView({ phase: 'failed', message: error?.message ?? '未知错误' })
    }
  }, [])

  useEffect(() => {
    aliveRef.current = true
    refresh(false)

    const onMessage = async (event) => {
      const data = event.data
      const kind = data?.type
      if (kind !== 'guli-control:action' && kind !== 'guli-control:answer' && kind !== 'guli-control:registry') return
      const frame = frameRef.current
      if (!frame || event.source !== frame.contentWindow) return
      if (actionBusyRef.current) {
        frame.contentWindow?.postMessage({
          type: `${kind}-result`,
          ok: false,
          error: { code: 'ACTION_BUSY', message: '上一个操作还没结束' },
        }, '*')
        return
      }
      actionBusyRef.current = true
      try {
        const result = kind === 'guli-control:action'
          ? await postAction(data.payload)
          : kind === 'guli-control:answer'
            ? await postAnswer(data.payload)
            : await postRegistry(data.payload)
        frame.contentWindow?.postMessage({ type: `${kind}-result`, ok: true, result }, '*')
        window.setTimeout(() => { refresh(true).finally(() => { actionBusyRef.current = false }) }, 350)
      } catch (error) {
        frame.contentWindow?.postMessage({
          type: `${kind}-result`,
          ok: false,
          error: { code: error?.code ?? 'ACTION_FAILED', message: error?.message ?? '操作失败', details: error?.details ?? null },
        }, '*')
        actionBusyRef.current = false
      }
    }

    window.addEventListener('message', onMessage)
    return () => {
      aliveRef.current = false
      window.removeEventListener('message', onMessage)
    }
  }, [refresh])

  if (view.phase === 'loading') return h(Loading)
  if (view.phase === 'failed') return h(Failed, { message: view.message })
  return h('iframe', {
    ref: frameRef,
    title: '谷粒面板',
    style: frameStyle,
    srcDoc: view.html,
  })
}

export function GuliPanelIcon() {
  return h('svg', {
    width: 18,
    height: 18,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 1.8,
    strokeLinecap: 'round',
    strokeLinejoin: 'round',
    'aria-hidden': 'true',
  },
    h('path', { d: 'M4 5.5h16M4 12h10M4 18.5h7' }),
    h('path', { d: 'M17.5 16.2l2.2 2.2 4-4.2' }),
  )
}
