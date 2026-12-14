const fs = require('node:fs')
const path = require('node:path')

const source = path.resolve(__dirname, '..', 'src', 'guli', 'ui', 'template.html')
const target = path.resolve(__dirname, '..', 'src', 'guli-client', 'guli-template.js')
const html = fs.readFileSync(source, 'utf8')
const body = `// Generated from src/guli/ui/template.html. Do not edit by hand.\nconst template = ${JSON.stringify(html)}\n\nexport default template\n`
fs.writeFileSync(target, body, 'utf8')
console.log(`synced ${target} (${body.length} bytes)`)
