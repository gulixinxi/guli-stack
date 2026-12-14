(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const nameSpan = [...document.querySelectorAll('span.bt-tile-name')].find(e => e.innerText.trim() === '大鱼');
  if (!nameSpan) return 'no main';
  nameSpan.closest('button').click();
  await sleep(900);
  const ed = document.querySelector('[contenteditable="true"]');
  if (!ed) return 'no editor';
  ed.focus();
  document.execCommand('selectAll', false, null);
  document.execCommand('delete', false, null);
  const text = '只改 4 个 Bot 的模型，不改名、不改 instructions、不改工作目录、不清会话。用 update_bot：\n1. 谷粒·产品 -> model minimax-api/MiniMax-M3.1-Flash，effort high\n2. 谷粒·供应链 -> model minimax-api/MiniMax-M3.1-Flash，effort high\n3. 谷粒·零售 -> model minimax-api/MiniMax-M3.1-Flash，effort high\n4. 谷粒·架构 -> model minimax-api/MiniMax-M3.1-Flash，effort high\n谷粒·验收保持 deepseek-account/deepseek-flash，因为复审必须和写手不同家族。改完只回这 4 个的模型。';
  document.execCommand('insertText', false, text);
  await sleep(150);
  const btn = [...document.querySelectorAll('button')].find(b => (b.getAttribute('aria-label')||'') === '发送消息');
  if (btn) btn.click();
  await sleep(1000);
  return 'sent';
})()
