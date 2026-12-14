const http = require('http');
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

const UPSTREAM = process.env.GULI_UPSTREAM || 'http://127.0.0.1:8539';
const AUTHORITY = new URL(UPSTREAM).host;
const LISTEN_PORT = Number(process.env.GULI_PANEL_PORT || 8540);
const PANEL_SCALE = Math.min(1.5, Math.max(1, Number(process.env.GULI_PANEL_SCALE || 1.25)));
const CREDENTIALS = process.env.GULI_CREDENTIALS || path.join(process.env.USERPROFILE || 'C:\\Users\\Administrator', '.dsh', '.credentials.yaml');

function authCookie() {
  const text = fs.readFileSync(CREDENTIALS, 'utf8');
  const match = text.match(/client-connection\/browser-session:[\s\S]*?secret:\s*([A-Za-z0-9_-]+)/);
  if (!match) throw new Error('browser-session secret not found');
  const secret = Buffer.from(match[1], 'base64url');
  const now = Date.now();
  const payload = { version: 1, authority: AUTHORITY, issuedAt: now, expiresAt: now + 30 * 24 * 3600 * 1000 };
  const body = Buffer.from(JSON.stringify(payload), 'utf8').toString('base64url');
  const sig = crypto.createHmac('sha256', secret).update(body).digest('base64url');
  const name = 'dsh-auth-' + crypto.createHash('sha256').update(AUTHORITY).digest('base64url');
  return name + '=v1.' + body + '.' + sig;
}

const PANEL_HTML = `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Guli Bot · 待确认中心</title>
<style>
  html,body{margin:0;height:100%;background:#f4f5f7;overflow:hidden}
  iframe{display:block;width:100%;height:100%;border:0;background:#f4f5f7}
</style>
</head>
<body>
<iframe id="panel" title="Guli Bot 待确认中心"></iframe>
<script>
const iframe = document.getElementById('panel');
const SCALE = ${PANEL_SCALE};
const READABLE_CSS = '<style id="guli-readable">html,body{overflow:hidden!important;background:#f4f5f7!important}.app{width:calc(100% / ' + SCALE + ')!important;height:calc(100vh / ' + SCALE + ')!important;transform:scale(' + SCALE + ');transform-origin:top left;overflow:hidden!important}.guli-recommend{margin:0 0 8px;padding:8px 10px;border:1px solid #ffd8bf;background:#fff7f2;border-radius:8px;color:#7a3b18}.guli-recommend.ok{border-color:#b7ebd2;background:#f0fbf6;color:#145c3e}.guli-recommend b{display:block;font-size:12px;line-height:1.4}.guli-recommend p{margin:3px 0 6px;font-size:11px;line-height:1.5}.guli-recommend button{font-size:11px;padding:3px 8px;border:1px solid #f0b58e;border-radius:6px;background:#fff;color:#a84818}.guli-recommend.ok button{border-color:#8dd3b5;color:#146b48}.guli-recommend{display:flex;align-items:center;gap:6px;padding:6px 8px;margin:0 0 6px}.guli-recommend b{display:inline;white-space:nowrap;font-size:12px}.guli-recommend p{display:none}.guli-recommend .why{font-size:11px;line-height:1.35;flex:1;min-width:0}.guli-recommend button{margin-left:auto;flex:none}.option-row.recommended{background:#f0fbf6;border-color:#b7ebd2}.option-row.recommended .opt-key{background:#d7f3e6;color:#146b48}.rec-tag{margin-left:5px;font-size:9px;line-height:1.5;color:#146b48;background:#d7f3e6;border:1px solid #b7ebd2;border-radius:4px;padding:0 4px;white-space:nowrap}.guli-rework-note{margin-top:6px;padding:6px 8px;background:#fff7f2;border:1px solid #ffd8bf;border-radius:6px;color:#7a3b18;font-size:11px;line-height:1.5}<\/style>';
const CLEANUP_JS = '<script>(function(){function clean(){document.querySelectorAll(".card-source").forEach(function(el){var b=el.querySelector("b"),s=el.querySelector("span");if(!b||!s)return;var n=(b.textContent||"").trim(),r=(s.textContent||"").trim();if(r&&(n===r||n.slice(-r.length)===r||n.slice(-(r.length+1))==="·"+r))s.remove();});document.querySelectorAll(".meta-row").forEach(function(row){var k=row.querySelector(".k"),v=row.querySelector(".v");if(!k||!v||k.textContent.trim()!=="来源")return;var parts=v.textContent.split(" · ");if(parts.length===2&&parts[0].slice(-parts[1].length)===parts[1])v.textContent=parts[0];});var notice=document.querySelector(".notice-body");if(notice&&notice.textContent.indexOf("两个项目共 0 项待处理")>=0&&!notice.querySelector(".guli-rework-note")){var nb=notice.querySelector("b"),np=notice.querySelector("p");if(nb)nb.textContent="当前没有待确认卡。";if(np)np.textContent="如果刚执行过打回，任务已回到 pending，不会留在待确认列表；等对应 Bot 补证据并重新提交后，卡片才会回来。";notice.childNodes.forEach(function(n){if(n.nodeType===3&&n.nodeValue.indexOf("所有闸门阶段")>=0)n.nodeValue="";});var nn=document.createElement("div");nn.className="guli-rework-note";nn.textContent="下一步：去项目群让对应 Bot 按打回原因返工；返工完成后再回到这里审批。";notice.appendChild(nn);}annotate();}function markOptions(reject){var aRow=null,bRow=null;document.querySelectorAll(".option-row").forEach(function(row){var k=row.querySelector(".opt-key");if(!k)return;var key=(k.textContent||"").trim();if(key==="A")aRow=row;if(key==="B")bRow=row;});if(!reject)return;if(aRow){aRow.classList.remove("default");var dt=aRow.querySelector(".default-tag");if(dt)dt.remove();}if(bRow){bRow.classList.add("recommended");var lbl=bRow.querySelector(".opt-label");if(lbl&&!bRow.querySelector(".rec-tag")){var tg=document.createElement("span");tg.className="rec-tag";tg.textContent="建议";lbl.appendChild(tg);}}document.querySelectorAll(".meta-row").forEach(function(row){var k=row.querySelector(".k"),v=row.querySelector(".v");if(k&&v&&k.textContent.trim()==="默认"){k.textContent="默认项";v.textContent="A（非推荐）";}});document.querySelectorAll(".sec-head").forEach(function(h){if(h.textContent.indexOf("选项与默认")>=0&&h.firstChild&&h.firstChild.nodeType===3)h.firstChild.nodeValue="审批选项（底部按钮执行）";});}function annotate(){var existing=document.querySelector(".guli-recommend");if(existing){markOptions(existing.classList.contains("reject"));return;}var form=document.querySelector(".review-form");if(!form)return;var missingCount=document.querySelectorAll(".gate-list .gate-row.missing").length;var evCount=document.querySelectorAll(".evidence-card").length;var missing=missingCount?String(missingCount):"";var ev=evCount?String(evCount):"0";var gates=[];document.querySelectorAll(".gate-list .gate-row.missing .gate-name").forEach(function(x){if(gates.length<4)gates.push(x.textContent.trim());});var reject=(gates.length>0)||(missing&&Number(missing)>0)||ev==="0";markOptions(reject);var box=document.createElement("div");box.className="guli-recommend "+(reject?"reject":"ok");var title=reject?"建议：打回补证":"建议：通过并复核";var why=reject?("无证据，"+missing+" 个闸门缺失"):"证据链完整，可复核";var text;if(reject){var ttl=((document.querySelector(".detail-title")||{}).textContent||"");var isContract=ttl.indexOf("CONTRACT")>=0||ttl.indexOf("合同")>=0;var baselineText="打回补证：本卡 note 为空、evidenceRefs 为空，8 个闸门仅 1 个通过，缺 Fetch、Thinking、Execution、Review、MetaReview、Verification、Evolution 共 7 项证据。请补：1）BASELINE 表行数与库存汇总的源文件、统计口径、时间窗；2）采购/到货样本的抽取范围、条数、字段；3）证据文件路径及 sha256；4）执行记录、校验结果与复审结论。补齐后重新提交。";var contractText="打回补证：本卡 note 为空、evidenceRefs 为空，8 个闸门仅 1 个通过，缺 Fetch、Thinking、Execution、Review、MetaReview、Verification、Evolution 共 7 项证据。请补：1）CONTRACT-01.md 与 CONTRACT.md 的路径、字节数、行数、sha256；2）七段：目标、不做、验收、回滚、写集、D1–D4 方向与锁死代价、未核事项；3）D1–D4 仍标「待 Owner 签」，不锁口径；4）回滚给可执行命令，不写「回滚 migration」；5）七个闸门证据与复审结论。补齐后重新提交。";text=isContract?contractText:baselineText;}else{text="通过：证据链完整，最终审批人复核。";}box.innerHTML="<b>"+title+"</b><span class=why>"+why+"</span>";var btn=document.createElement("button");btn.type="button";btn.textContent="填入建议";btn.onclick=function(){var ta=document.getElementById("decisionNote");if(ta){ta.value=text;ta.dispatchEvent(new Event("input",{bubbles:true}));ta.focus();}};box.appendChild(btn);form.parentNode.insertBefore(box,form);}clean();setInterval(clean,600);})();<' + '/script>';
let busy = false;
async function refresh() {
  try {
    const res = await fetch('/api/guli-bot/ui', { cache: 'no-store' });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const html = await res.text();
    let panelHtml = html.includes('</head>') ? html.replace('</head>', READABLE_CSS + '</head>') : READABLE_CSS + html;
    panelHtml = panelHtml.includes('</body>') ? panelHtml.replace('</body>', CLEANUP_JS + '</body>') : panelHtml + CLEANUP_JS;
    iframe.srcdoc = panelHtml;
  } catch (error) {
    iframe.srcdoc = '<!doctype html><meta charset="utf-8"><body style="font:14px/1.6 sans-serif;padding:24px;color:#333"><h3>Guli 面板加载失败</h3><p>' + String(error.message || error) + '</p><p>请确认桌面 DSH 正在运行，并监听 8539。</p></body>';
  }
}
window.addEventListener('message', async (event) => {
  if (event.source !== iframe.contentWindow) return;
  const data = event.data;
  const kind = data && data.type;
  if (kind !== 'guli-bot:action' && kind !== 'guli-bot:answer' && kind !== 'guli-bot:registry') return;
  const endpoint = kind === 'guli-bot:action' ? '/api/guli-bot/actions' : kind === 'guli-bot:answer' ? '/api/guli-bot/answer' : '/api/guli-bot/registry';
  if (busy) {
    iframe.contentWindow.postMessage({ type: kind + '-result', ok: false, error: { code: 'ACTION_BUSY', message: '上一个操作还没结束' } }, '*');
    return;
  }
  busy = true;
  try {
    const res = await fetch(endpoint, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(data.payload || {}) });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw Object.assign(new Error(body.message || body.error?.message || ('HTTP ' + res.status)), { code: body.code || body.error?.code || 'ACTION_FAILED' });
    iframe.contentWindow.postMessage({ type: kind + '-result', ok: true, result: body }, '*');
    setTimeout(() => { refresh().finally(() => { busy = false; }); }, 350);
  } catch (error) {
    iframe.contentWindow.postMessage({ type: kind + '-result', ok: false, error: { code: error.code || 'ACTION_FAILED', message: error.message || String(error) } }, '*');
    busy = false;
  }
});
refresh();
</script>
</body>
</html>`;

function proxy(req, res, pathname) {
  let body = '';
  req.on('data', (chunk) => { body += chunk; });
  req.on('end', () => {
    const target = UPSTREAM + pathname;
    const headers = {
      cookie: authCookie(),
      accept: req.headers.accept || '*/*',
      'accept-encoding': 'identity',
      'user-agent': 'Guli-Panel-Proxy/1.0',
    };
    if (body) {
      headers['content-type'] = req.headers['content-type'] || 'application/json';
      headers['content-length'] = Buffer.byteLength(body);
    }
    const upstreamReq = http.request(target, { method: req.method, headers }, (upstreamRes) => {
      res.statusCode = upstreamRes.statusCode || 502;
      for (const [key, value] of Object.entries(upstreamRes.headers)) {
        if (key.toLowerCase() === 'set-cookie' || key.toLowerCase() === 'content-length' || key.toLowerCase() === 'transfer-encoding') continue;
        if (value !== undefined) res.setHeader(key, value);
      }
      res.setHeader('cache-control', 'no-store');
      upstreamRes.pipe(res);
    });
    upstreamReq.on('error', (error) => {
      res.statusCode = 502;
      res.setHeader('content-type', 'application/json; charset=utf-8');
      res.end(JSON.stringify({ code: 'UPSTREAM_ERROR', message: error.message }));
    });
    if (body) upstreamReq.write(body);
    upstreamReq.end();
  });
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://127.0.0.1');
  if (req.method === 'GET' && url.pathname === '/') {
    const html = Buffer.from(PANEL_HTML, 'utf8');
    res.writeHead(200, { 'content-type': 'text/html; charset=utf-8', 'content-length': html.length, 'cache-control': 'no-store' });
    res.end(html);
    return;
  }
  if (url.pathname.startsWith('/api/guli-bot/')) {
    proxy(req, res, url.pathname + url.search);
    return;
  }
  res.writeHead(404, { 'content-type': 'text/plain; charset=utf-8' });
  res.end('not found');
});

server.listen(LISTEN_PORT, '127.0.0.1', () => {
  console.log(`Guli panel proxy listening http://127.0.0.1:${LISTEN_PORT}/ -> ${UPSTREAM}`);
});
server.on('error', (error) => {
  console.error('Guli panel proxy failed:', error.message);
  process.exit(1);
});
