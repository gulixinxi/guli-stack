import { PANEL_ID, GuliPanel, GuliPanelIcon } from './panel.js'

export const inject = ['slots']

export function apply(ctx) {
  ctx.effect(() => ctx.slots.inject('sidebar.panellist', () => ctx.slots.register({
    name: 'sidebar.panellist',
    id: PANEL_ID,
    order: 600,
    label: () => '谷粒面板',
  }, GuliPanelIcon)), 'guli-control: sidebar seat')

  ctx.effect(() => ctx.slots.inject('main', function* () {
    yield ctx.slots.register({
      name: 'main',
      key: PANEL_ID,
    }, GuliPanel)
  }), 'guli-control: main panel')
}
