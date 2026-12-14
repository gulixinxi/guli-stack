#!/usr/bin/env node
// Step 07：从 PRD Markdown 生成脱敏审稿包；不调用外部模型，不发送。
// 默认拒绝写入含邮箱/手机号/身份证/密钥/连接串/货币金额的文本。
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

const ROOT = 'D:/guli/projects/guli-factory';
const args = process.argv.slice(2);
const arg = (name, fallback = null) => {
  const hit = args.find((v) => v.startsWith(`${name}=`));
  return hit ? hit.slice(name.length + 1) : fallback;
};
const prdPath = arg('--prd');
const pass = arg('--pass');
const out = arg('--out');
const reviewId = arg('--id', 'PRD-LIBRETAIL-PILOT-01');
const projectId = arg('--project', 'LIBRETAIL');

if (!prdPath || !pass || !out) {
  console.error('usage: node build-prd-packet.mjs --prd=<md> --pass=demand|boundary|acceptance --out=<md> [--id=...] [--project=...]');
  process.exit(2);
}
if (!['demand', 'boundary', 'acceptance'].includes(pass)) {
  console.error(`invalid --pass=${pass}`);
  process.exit(2);
}
if (!fs.existsSync(prdPath)) {
  console.error(`missing PRD: ${prdPath}`);
  process.exit(2);
}

const raw = fs.readFileSync(prdPath, 'utf8').replace(/\r\n/g, '\n');
const lines = raw.split('\n');

// 按二级标题切节；保留标题与正文，不把标题层级压平。
const sections = [];
let current = null;
for (const line of lines) {
  const hit = line.match(/^##\s+(\d+)\.\s+(.+?)\s*$/);
  if (hit) {
    current = { number: hit[1], title: hit[2].trim(), body: [] };
    sections.push(current);
  } else if (current) {
    current.body.push(line);
  }
}
if (sections.length < 8) {
  console.error(`expected at least 8 sections, got ${sections.length}`);
  process.exit(1);
}

const body = sections
  .map((s) => `## ${s.number}. ${s.title}\n${s.body.join('\n').replace(/\n{3,}/g, '\n\n').trim()}`)
  .join('\n\n')
  .trim();

const sensitivePatterns = [
  { name: 'email', re: /[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/i },
  { name: 'mobile', re: /(?<!\d)1[3-9]\d{9}(?!\d)/ },
  { name: 'id-card', re: /(?<!\d)\d{17}[\dXx](?!\d)/ },
  { name: 'api-key', re: /\bsk-[A-Za-z0-9_-]{10,}\b/ },
  { name: 'bearer', re: /\bBearer\s+[A-Za-z0-9._-]{8,}/i },
  { name: 'db-url', re: /\b(?:mysql|postgres(?:ql)?|mongodb(?:\+srv)?):\/\/\S+/i },
  { name: 'password', re: /\b(?:password|passwd|pwd|secret|token)\s*[:=]\s*\S+/i },
  { name: 'currency-amount', re: /[¥￥]\s?\d[\d,]*(?:\.\d+)?/ },
];

const hits = sensitivePatterns
  .map((p) => ({ name: p.name, match: body.match(p.re)?.[0] }))
  .filter((h) => h.match);
if (hits.length) {
  console.error(JSON.stringify({ status: 'SANITIZE_FAIL', hits }, null, 2));
  process.exit(1);
}

const sourceHash = crypto.createHash('sha256').update(body).digest('hex');
const packet = `# PRD 审稿包

## 0. 元信息

- review_id: ${reviewId}-${pass.toUpperCase()}
- project_id: ${projectId}
- source_hash: ${sourceHash}
- pass: ${pass}
- purpose: 只做候选发现，不写 PRD，不改文件，不签 PASS/REJECT
- 事实边界：以下为已脱敏 PRD；未确认项明确标“待确认”，不要补默认值
- 脱敏声明：客户/组织使用占位编码；不含真实联系人、手机号、地址、合同价、密钥、生产数据

${body}
`;

fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, packet, 'utf8');
process.stdout.write(`${JSON.stringify({
  status: 'PACKET_OK',
  out,
  review_id: `${reviewId}-${pass.toUpperCase()}`,
  pass,
  sections: sections.length,
  bytes: Buffer.byteLength(packet, 'utf8'),
  source_hash: sourceHash,
}, null, 2)}\n`);
