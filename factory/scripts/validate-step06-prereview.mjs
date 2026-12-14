// Step 06：最小 schema 校验，防止 gpt-pre-review.json 结构漂移。
import fs from 'node:fs';

const PATH = 'D:/guli/projects/guli-factory/docs/projects/DSH-OPS/gpt-pre-review.json';
const record = JSON.parse(fs.readFileSync(PATH, 'utf8'));
const requiredTop = ['review_id', 'project_id', 'source_hash', 'model', 'sent_at', 'findings'];
const requiredFinding = ['finding_id', 'severity', 'sourceSection', 'evidence', 'question', 'acceptance'];
const allowedSeverity = new Set(['blocker', 'major', 'minor']);

for (const key of requiredTop) {
  if (record[key] === undefined) throw new Error(`缺少顶层字段: ${key}`);
}
if (!/^[a-f0-9]{64}$/.test(record.source_hash)) throw new Error('source_hash 不是 SHA256');
if (!Array.isArray(record.findings)) throw new Error('findings 不是数组');
if (record.findings.length > 10) throw new Error('findings 超过 10 条');
const ids = new Set();
for (const [index, finding] of record.findings.entries()) {
  for (const key of requiredFinding) {
    if (finding[key] === undefined || String(finding[key]).trim() === '') {
      throw new Error(`findings[${index}] 缺少字段: ${key}`);
    }
  }
  if (!allowedSeverity.has(finding.severity)) throw new Error(`findings[${index}] severity 非法: ${finding.severity}`);
  if (!/^[A-Z]+-[0-9]+$/.test(finding.finding_id)) throw new Error(`findings[${index}] finding_id 非法: ${finding.finding_id}`);
  if (ids.has(finding.finding_id)) throw new Error(`finding_id 重复: ${finding.finding_id}`);
  ids.add(finding.finding_id);
}
console.log(JSON.stringify({ ok: true, review_id: record.review_id, findings: record.findings.length }, null, 2));
