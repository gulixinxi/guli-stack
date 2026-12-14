// Guli Control host entry.
//
// The package keeps the upstream 0.3.10 source and the Guli host changes on disk for
// the next stage, but this entry activates only the Guli host: project registry gate,
// read-only snapshot, and owner-only single-card write-back with backup, revision check,
// idempotency, and audit. It never imports index.js, so loading the plugin cannot migrate
// state or claim the upstream bot runtime.
//
// The host module itself loads inside `apply`: a host dependency that fails to resolve
// must fail activation, not the import, or DSH drops the plugin's browser half and leaves
// the user without its panel (#1237, #1314).
export const name = 'guli-control'
export const inject = ['connection']

export async function apply(ctx, config = {}) {
  const host = await import('./src/guli/host.js')
  return host.apply(ctx, config)
}
