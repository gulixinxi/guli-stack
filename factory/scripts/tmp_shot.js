const http = require('http');
const fs = require('fs');
function getJson(url) { return new Promise((res, rej) => http.get(url, r => { let d=''; r.on('data', c=>d+=c); r.on('end', ()=>res(JSON.parse(d))); }).on('error', rej)); }
(async () => {
  const pages = await getJson('http://127.0.0.1:9222/json');
  const page = pages.find(p => p.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  let id = 0; const pending = new Map();
  ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  const send = (method, params={}) => new Promise(res => { const mid=++id; pending.set(mid,res); ws.send(JSON.stringify({id:mid,method,params})); });
  await send('Runtime.enable');
  await send('Runtime.evaluate', {expression: `(()=>{const n=[...document.querySelectorAll('span.bt-row-name')].find(e=>e.innerText.trim()==='图书馆配·项目组'); if(n) n.closest('button').click(); return !!n})()`, returnByValue:true, userGesture:true});
  await new Promise(r=>setTimeout(r,900));
  const shot = await send('Page.captureScreenshot', {format:'png'});
  fs.writeFileSync('C:/Users/Administrator/Doubao/chats/2026-11-24/new-chat-1/图书馆配项目组-20261126.png', Buffer.from(shot.result.data,'base64'));
  console.log('ok');
  ws.close();
})().catch(e=>{console.error(e);process.exit(1)});
