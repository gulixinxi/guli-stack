// Per-Bot persona: opt-in only. The old fish build injected the "鱼鱼" character into
// every Bot; this port keeps the mechanism but makes the default empty, so a Bot is
// never given a personality nobody asked for.
export const PERSONA = ''

export const PERSONA_MARK = '## 你是鱼鱼'

export function personaFor(bot) {
  if (bot?.persona === 'off') return ''
  const own = typeof bot?.persona === 'string' ? bot.persona.trim() : ''
  if (own !== '' && own !== 'default') {
    // A user who already pasted the same passage into instructions gets one copy.
    return typeof bot.instructions === 'string' && bot.instructions.includes(own) ? '' : own
  }
  if (own === 'default') return PERSONA
  return ''
}
