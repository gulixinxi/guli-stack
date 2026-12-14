import { createElement as h, useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { resolveControl } from './guli-compat.js'

const OPEN_EVENT = 'guli-console:open'

const FAILURE_COPY = {
  missing: '未检测到谷粒面板：控制面包 guli-control 未安装。装好后重试。',
  identity: '面板身份不匹配：返回的不是 guli-control 控制面。',
  version: '面板版本不匹配：控制面与运行时不在同一构建线，请一起升级。',
  health: '面板健康检查未通过，请稍后重试。',
}

// The console is a page, not a Bot. It opens from the Guli Bot footer and lives
// inside the shell's centre frame, leaving the team sidebar and title band alone.
export function GuliConsoleOverlay() {
  const [open, setOpen] = useState(false)
  const [rect, setRect] = useState(null)
  const [loaded, setLoaded] = useState(false)
  const [slow, setSlow] = useState(false)
  const [control, setControl] = useState({ phase: 'idle', ui: '', reason: '' })

  useEffect(() => {
    const onOpen = () => setOpen(true)
    window.addEventListener(OPEN_EVENT, onOpen)
    return () => window.removeEventListener(OPEN_EVENT, onOpen)
  }, [])

  useEffect(() => {
    if (!open) return undefined
    let alive = true
    setLoaded(false)
    setSlow(false)
    setControl({ phase: 'probing', ui: '', reason: '' })
    const timer = window.setTimeout(() => setSlow(true), 6000)
    resolveControl().then(result => {
      if (!alive) return
      setControl(result.ok
        ? { phase: 'ready', ui: result.uiPath, reason: '' }
        : { phase: 'failed', ui: '', reason: result.reason || 'missing' })
    })
    return () => {
      alive = false
      window.clearTimeout(timer)
    }
  }, [open])

  useEffect(() => {
    if (!open) return undefined
    const onKey = (event) => {
      if (event.key !== 'Escape' || event.isComposing) return
      event.preventDefault()
      setOpen(false)
    }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
  }, [open])

  useEffect(() => {
    if (!open) return undefined
    const onPointerDown = (event) => {
      const target = event.target
      const pane = document.querySelector('.bt-guli-pane')
      if (!pane || pane.contains(target)) return
      if (target?.closest?.('button.bt-guli-entry')) return
      setOpen(false)
    }
    document.addEventListener('pointerdown', onPointerDown, true)
    return () => document.removeEventListener('pointerdown', onPointerDown, true)
  }, [open])

  useEffect(() => {
    if (!open) return undefined
    let observed = null
    let observer = null
    let raf = 0
    const measure = () => {
      const center = document.querySelector('[class*="_centerCol"]')
      if (center) {
        const box = center.getBoundingClientRect()
        if (box.width > 0 && box.height > 0) {
          const next = {
            left: Math.round(box.left),
            top: Math.round(box.top),
            width: Math.round(box.width),
            height: Math.round(box.height),
          }
          setRect(previous => previous
            && previous.left === next.left
            && previous.top === next.top
            && previous.width === next.width
            && previous.height === next.height
            ? previous
            : next)
        }
        if (observed !== center) {
          observer?.disconnect()
          observed = center
          observer = new ResizeObserver(measure)
          observer.observe(center)
        }
        return
      }
      const side = document.querySelector('.bt-leftcol')
      const left = side ? Math.max(0, Math.round(side.getBoundingClientRect().right)) : 0
      setRect({ left, top: 0, width: window.innerWidth - left, height: window.innerHeight })
    }
    raf = requestAnimationFrame(measure)
    window.addEventListener('resize', measure)
    return () => {
      cancelAnimationFrame(raf)
      observer?.disconnect()
      window.removeEventListener('resize', measure)
    }
  }, [open])

  if (!open || typeof document === 'undefined') return null

  const ready = control.phase === 'ready'
  const failed = control.phase === 'failed'

  const pane = h('section', {
    className: 'bt-guli-pane',
    role: 'region',
    'aria-label': '谷粒面板',
    style: rect ? {
      position: 'fixed',
      left: `${rect.left}px`,
      top: `${rect.top}px`,
      width: `${rect.width}px`,
      height: `${rect.height}px`,
      zIndex: 2147483000,
      display: 'flex',
      overflow: 'hidden',
      background: '#f4f5f7',
      borderLeft: '1px solid #e7e9ee',
    } : {
      position: 'fixed',
      left: 0,
      top: 0,
      width: '100vw',
      height: '100vh',
      zIndex: 2147483000,
      display: 'flex',
      overflow: 'hidden',
      background: '#f4f5f7',
    },
  },
    ready ? h('iframe', {
      title: '谷粒面板',
      src: control.ui,
      onLoad: () => setLoaded(true),
      style: { display: 'block', width: '100%', height: '100%', border: 0, background: '#f4f5f7' },
    }) : null,
    failed ? h('div', {
      className: 'bt-guli-failed',
      style: {
        position: 'absolute',
        inset: 0,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: '#f4f5f7',
        color: '#4e5969',
        fontFamily: '"PingFang SC", "Microsoft YaHei", sans-serif',
      },
    },
      h('div', {
        style: {
          width: 320,
          padding: '26px 28px',
          border: '1px solid #e5e6eb',
          borderRadius: 14,
          background: '#fff',
          boxShadow: '0 12px 32px rgba(29, 33, 41, 0.08)',
          textAlign: 'center',
        },
      },
        h('div', { style: { fontSize: 11, letterSpacing: '0.12em', color: '#86909c' } }, '谷粒面板'),
        h('div', { style: { marginTop: 8, fontSize: 18, fontWeight: 700, color: '#1d2129' } }, '面板打不开'),
        h('div', { style: { marginTop: 8, fontSize: 12, lineHeight: 1.7, color: '#86909c' } }, FAILURE_COPY[control.reason] || FAILURE_COPY.missing),
        h('div', { style: { marginTop: 12, fontSize: 11, lineHeight: 1.6, color: '#a9aeb8' } }, '装好或升级后，关掉面板重新打开即可。'),
      )) : null,
    !ready && !failed ? h('div', {
      className: 'bt-guli-loading',
      style: {
        position: 'absolute',
        inset: 0,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: '#f4f5f7',
        color: '#4e5969',
        fontFamily: '"PingFang SC", "Microsoft YaHei", sans-serif',
        pointerEvents: 'none',
      },
    },
      h('div', {
        style: {
          width: 280,
          padding: '26px 28px',
          border: '1px solid #e5e6eb',
          borderRadius: 14,
          background: '#fff',
          boxShadow: '0 12px 32px rgba(29, 33, 41, 0.08)',
          textAlign: 'center',
        },
      },
        h('div', { style: { fontSize: 11, letterSpacing: '0.12em', color: '#86909c' } }, '谷粒面板'),
        h('div', { style: { marginTop: 8, fontSize: 18, fontWeight: 700, color: '#1d2129' } }, '正在打开谷粒面板'),
        h('div', { style: { marginTop: 8, fontSize: 12, lineHeight: 1.7, color: '#86909c' } }, slow ? '面板加载较慢，请稍候…' : '正在校验控制面并同步项目、任务和证据…'),
      )) : null,
    ready && !loaded ? h('div', {
      className: 'bt-guli-loading',
      style: {
        position: 'absolute',
        inset: 0,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: '#f4f5f7',
        color: '#4e5969',
        fontFamily: '"PingFang SC", "Microsoft YaHei", sans-serif',
        pointerEvents: 'none',
      },
    },
      h('div', {
        style: {
          width: 280,
          padding: '26px 28px',
          border: '1px solid #e5e6eb',
          borderRadius: 14,
          background: '#fff',
          boxShadow: '0 12px 32px rgba(29, 33, 41, 0.08)',
          textAlign: 'center',
        },
      },
        h('div', { style: { fontSize: 11, letterSpacing: '0.12em', color: '#86909c' } }, '谷粒面板'),
        h('div', { style: { marginTop: 8, fontSize: 18, fontWeight: 700, color: '#1d2129' } }, '正在打开谷粒面板'),
        h('div', { style: { marginTop: 8, fontSize: 12, lineHeight: 1.7, color: '#86909c' } }, slow ? '面板加载较慢，请稍候…' : '正在同步项目、任务和证据…'),
      )) : null,
    h('button', {
      type: 'button',
      'aria-label': '关闭',
      title: '关闭',
      onClick: () => setOpen(false),
      style: {
        position: 'absolute',
        top: 8,
        right: 8,
        width: 30,
        height: 30,
        padding: 0,
        border: '1px solid #e5e6eb',
        borderRadius: 8,
        background: '#ffffff',
        color: '#4e5969',
        fontSize: 19,
        lineHeight: '28px',
        boxShadow: '0 2px 8px rgba(15, 23, 42, 0.08)',
        cursor: 'pointer',
      },
    }, '×'))
  return createPortal(pane, document.body)
}
