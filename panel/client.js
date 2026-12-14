// Generated from src/guli-client by `node scripts/build-guli-client.mjs`. Do not edit by hand.
window.__ModuleLoader__.load({
  id: 'guli-control',
  factory: (require) => {
const module = { exports: {} }
var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __export = (target, all) => {
  for (var name in all)
    __defProp(target, name, { get: all[name], enumerable: true });
};
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

// src/guli-client/index.js
var index_exports = {};
__export(index_exports, {
  apply: () => apply,
  inject: () => inject
});
module.exports = __toCommonJS(index_exports);

// src/guli-client/guli-template.js
var template = `<!DOCTYPE html>\r
<html lang="zh-CN">\r
<head>\r
<meta charset="UTF-8">\r
<meta name="viewport" content="width=device-width, initial-scale=1.0">\r
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; connect-src 'none'; frame-src 'none'; base-uri 'none'; form-action 'none'">\r
<title>谷粒面板</title>\r
<style>\r
  :root{\r
    --bg:#f4f5f7; --panel:#fff; --soft:#fafafb;\r
    --text:#1d2129; --muted:#86909c; --faint:#c9cdd4;\r
    --line:#e5e6eb; --line-soft:#f0f1f3;\r
    --purple:#6c5ce7; --purple-soft:#efedff;\r
    --orange:#ff8a3d; --orange-soft:#fff2e8;\r
    --coral:#f05b5b; --coral-soft:#fff0f0;\r
    --green:#1e9e6a; --green-soft:#eafaf1;\r
    --shadow:0 12px 32px rgba(29,33,41,.08);\r
  }\r
  *{box-sizing:border-box}\r
  html,body{height:100%}\r
  body{\r
    margin:0;background:var(--bg);color:var(--text);\r
    font-family:"Noto Sans SC","PingFang SC","Microsoft YaHei",sans-serif;\r
    font-size:13px;-webkit-font-smoothing:antialiased;\r
  }\r
  button,select,input{font:inherit;color:inherit}\r
  button{background:none;border:0;cursor:pointer}\r
  .app{\r
    height:100vh;display:grid;\r
    grid-template-columns:238px minmax(0,1fr) 376px;\r
    grid-template-rows:48px minmax(0,1fr);\r
    background:var(--panel);\r
  }\r
  .app.inbox-closed{grid-template-columns:238px minmax(0,1fr) 0}\r
  .app.inbox-closed .inspector{display:none}\r
\r
  /* 顶栏 */\r
  .topbar{\r
    grid-column:1/-1;display:flex;align-items:center;gap:12px;\r
    padding:0 48px 0 16px;border-bottom:1px solid var(--line);background:#fff;\r
    position:relative;z-index:30;\r
  }\r
  .brand{display:flex;align-items:center;gap:8px;flex:none}\r
  .brand-mark{\r
    width:23px;height:23px;border-radius:8px;position:relative;\r
    background:#123D32;\r
    box-shadow:inset 0 0 0 1px rgba(255,255,255,.18);\r
  }\r
  .brand-mark::after{\r
    content:"";position:absolute;right:3px;top:3px;width:5px;height:5px;border-radius:50%;background:#C9A24A;\r
  }\r
  .brand-name{font-size:13px;font-weight:700;letter-spacing:.2px}\r
  .brand-sub{font-size:9px;color:#a7abb4;border:1px solid var(--line);border-radius:999px;padding:2px 6px}\r
  .top-center{\r
    flex:1;display:flex;align-items:center;justify-content:center;gap:7px;\r
    color:#4e5969;font-size:11px;min-width:0;\r
  }\r
  .top-center .crumb{color:#9aa0aa}\r
  .top-center .dot{width:3px;height:3px;border-radius:50%;background:#c9cdd4}\r
  .project-select{\r
    height:28px;border:1px solid #e1e3e8;border-radius:7px;background:#fff;\r
    padding:0 8px;color:#4e5969;font-size:11px;outline:none;max-width:170px;\r
  }\r
  .top-actions{display:flex;align-items:center;gap:7px;flex:none}\r
  .readonly{\r
    display:flex;align-items:center;gap:5px;height:25px;padding:0 8px;\r
    border-radius:6px;background:#f4f5f7;color:#9aa0aa;font-size:9px;white-space:nowrap;\r
  }\r
  .readonly i{width:5px;height:5px;border-radius:50%;background:#c9cdd4;display:block}\r
  .readonly.write{background:#eafaf1;color:#1b7c57}\r
  .readonly.write i{background:#1e9e6a}\r
  .inbox-pill{\r
    display:flex;align-items:center;gap:7px;height:29px;padding:0 9px 0 10px;\r
    border:1px solid #dedbff;background:#f7f5ff;color:#5144c9;\r
    border-radius:999px;font-size:11px;font-weight:600;\r
  }\r
  .inbox-pill:hover{background:#efedff;border-color:#cfc9ff}\r
  .inbox-pill .count{\r
    min-width:17px;height:17px;border-radius:999px;background:var(--orange);color:#fff;\r
    display:grid;place-items:center;font-size:10px;font-weight:700;padding:0 4px;\r
  }\r
\r
  /* 左侧：只保留项目/群，不再堆统计卡 */\r
  .sidebar{\r
    border-right:1px solid var(--line);background:var(--soft);\r
    display:flex;flex-direction:column;min-height:0;\r
  }\r
  .side-scroll{overflow:auto;padding:12px 9px 16px;min-height:0}\r
  .side-scroll::-webkit-scrollbar,.chat-body::-webkit-scrollbar,.ins-scroll::-webkit-scrollbar{width:6px}\r
  .side-scroll::-webkit-scrollbar-thumb,.chat-body::-webkit-scrollbar-thumb,.ins-scroll::-webkit-scrollbar-thumb{background:#e3e5e8;border-radius:6px}\r
  .side-title{\r
    display:flex;align-items:center;gap:6px;padding:3px 8px 8px;\r
    color:#8a909a;font-size:10px;font-weight:600;\r
  }\r
  .side-title span:last-child{color:#b4b8c0;font-weight:400;margin-left:auto}\r
  .project-card{\r
    display:grid;grid-template-columns:38px minmax(0,1fr) auto;gap:9px;align-items:center;\r
    padding:9px 9px;border-radius:10px;margin-bottom:4px;border:1px solid transparent;\r
    cursor:pointer;transition:.15s ease;\r
  }\r
  .project-card:hover{background:#f0f1f4}\r
  .project-card.active{background:#e9e7ff;border-color:#d7d2ff}\r
  .avatar-stack{display:flex;align-items:center;width:38px}\r
  .avatar-stack .mini{\r
    width:22px;height:22px;border-radius:7px;margin-left:-9px;\r
    display:grid;place-items:center;color:#fff;font-size:9px;font-weight:700;\r
    border:2px solid var(--soft);box-shadow:0 1px 2px rgba(0,0,0,.08);\r
  }\r
  .avatar-stack .mini:first-child{margin-left:0}\r
  .group-meta{min-width:0}\r
  .group-name{font-size:12px;font-weight:650;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\r
  .group-sub{font-size:9px;color:#9aa0aa;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:2px}\r
  .group-line{display:flex;align-items:center;gap:4px;font-size:9px;color:#a7abb4;margin-top:3px;white-space:nowrap}\r
  .group-line .warn{color:#d97424}\r
  .badge{\r
    min-width:17px;height:17px;border-radius:999px;background:var(--orange);color:#fff;\r
    display:grid;place-items:center;font-size:9px;font-weight:700;padding:0 4px;\r
  }\r
  .badge.zero{background:#eceef1;color:#a7abb4}\r
  .side-rule{height:1px;background:var(--line-soft);margin:12px 5px 8px}\r
  .group-row{\r
    display:grid;grid-template-columns:28px minmax(0,1fr) auto;gap:8px;align-items:center;\r
    padding:7px 8px;border-radius:8px;cursor:pointer;\r
  }\r
  .group-row:hover{background:#f0f1f4}\r
  .group-row.active{background:#e9e7ff}\r
  .group-avatar{width:26px;height:26px;border-radius:8px;display:grid;place-items:center;background:#eceef1;color:#7a808b;font-size:9px;font-weight:700}\r
  .group-row .name{font-size:10px;color:#4e5969;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\r
  .group-row .sub{font-size:8.5px;color:#a7abb4;margin-top:1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\r
  .side-note{font-size:9px;color:#9aa0aa;line-height:1.65;padding:12px 8px 0}\r
  .side-note b{color:#6b7280;font-weight:600}\r
  .sidebar-foot{\r
    flex:none;border-top:1px solid var(--line);padding:8px 11px;color:#9aa0aa;\r
    font-size:8.5px;line-height:1.55;background:#fff;\r
  }\r
\r
  /* 中间：像群聊，而不是仪表盘 */\r
  .center{display:flex;flex-direction:column;min-width:0;min-height:0;background:#fff}\r
  .chat-head{\r
    flex:none;display:flex;align-items:center;gap:10px;padding:14px 20px;\r
    border-bottom:1px solid var(--line-soft);\r
  }\r
  .head-avatar{\r
    width:42px;height:42px;border-radius:13px;display:grid;place-items:center;flex:none;\r
    background:linear-gradient(145deg,#7b6cf0,#4c3cc8);color:#fff;font-size:13px;font-weight:700;\r
    box-shadow:0 4px 12px rgba(108,92,231,.2);\r
  }\r
  .head-main{min-width:0;flex:1}\r
  .head-title{font-size:15px;font-weight:700;line-height:1.3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\r
  .head-sub{font-size:10px;color:#9aa0aa;margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\r
  .head-chips{display:flex;align-items:center;gap:5px;flex:none}\r
  .head-chip{font-size:9px;padding:3px 7px;border-radius:999px;background:#f4f5f7;color:#86909c;white-space:nowrap}\r
  .head-chip.warn{background:var(--orange-soft);color:#c15f17}\r
  .head-chip.red{background:var(--coral-soft);color:#c33f3f}\r
\r
  .chat-body{\r
    flex:1;overflow:auto;padding:20px 24px 30px;min-height:0;\r
    background:linear-gradient(#fcfcfd,#fff 260px);\r
  }\r
  .chat-inner{max-width:780px;margin:0 auto;width:100%}\r
  .notice{\r
    display:flex;gap:10px;align-items:flex-start;border:1px solid #ffe0c7;background:#fff9f3;\r
    border-radius:12px;padding:12px 13px;margin-bottom:12px;\r
  }\r
  .notice-mark{\r
    width:22px;height:22px;border-radius:50%;background:var(--orange);color:#fff;\r
    display:grid;place-items:center;font-size:11px;font-weight:800;flex:none;margin-top:1px;\r
  }\r
  .notice-body{min-width:0;flex:1}\r
  .notice-body b{font-size:12px;color:#7a4d23;line-height:1.5}\r
  .notice-body p{margin:3px 0 0;font-size:10px;color:#a27b56;line-height:1.6}\r
  .self-check{\r
    display:flex;flex-wrap:wrap;gap:4px;margin-top:9px;padding-top:8px;border-top:1px solid #ffe9d6;\r
  }\r
  .self-check span{\r
    font-size:9px;color:#9b704a;background:#fff;border:1px solid #ffe3ce;border-radius:5px;padding:2px 5px;\r
  }\r
  .self-check b{color:#7a4d23}\r
  .self-check .red{color:#c33f3f;border-color:#ffdada;background:#fff7f7}\r
\r
  .view-bar{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin:3px 0 11px}\r
  .tabs{display:flex;align-items:center;gap:2px;background:#f1f2f5;border-radius:8px;padding:2px}\r
  .tab{\r
    height:25px;padding:0 8px;border-radius:6px;font-size:10px;color:#7a808b;white-space:nowrap;\r
  }\r
  .tab .n{font-size:9px;color:#a7abb4;margin-left:3px}\r
  .tab.on{background:#fff;color:#3d3a63;box-shadow:0 1px 2px rgba(29,33,41,.06)}\r
  .tab.on .n{color:#6c5ce7}\r
  .kind-tabs{display:flex;gap:4px;align-items:center}\r
  .kind-btn{\r
    height:24px;padding:0 8px;border-radius:999px;border:1px solid #eceef1;background:#fff;\r
    color:#86909c;font-size:9px;white-space:nowrap;\r
  }\r
  .kind-btn .n{color:#b4b8c0;margin-left:2px}\r
  .kind-btn.on{background:var(--purple-soft);border-color:#ded8ff;color:#5144c9}\r
  .kind-btn.on .n{color:#786de0}\r
  .search{\r
    margin-left:auto;width:158px;height:26px;border:1px solid #e7e9ed;border-radius:7px;\r
    padding:0 8px;font-size:10px;color:#4e5969;outline:none;background:#fff;\r
  }\r
  .search:focus{border-color:#cfc9ff}\r
  .adv{position:relative}\r
  .adv summary{\r
    list-style:none;height:24px;display:flex;align-items:center;padding:0 8px;border:1px solid #eceef1;\r
    border-radius:999px;color:#86909c;font-size:9px;cursor:pointer;background:#fff;white-space:nowrap;\r
  }\r
  .adv summary::-webkit-details-marker{display:none}\r
  .adv[open] summary{border-color:#ded8ff;color:#5144c9;background:#f8f6ff}\r
  .adv-body{\r
    position:absolute;right:0;top:29px;z-index:8;width:210px;background:#fff;border:1px solid var(--line);\r
    border-radius:9px;box-shadow:var(--shadow);padding:9px;\r
  }\r
  .adv-row{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:7px}\r
  .adv-row:last-child{margin-bottom:0}\r
  .adv-row label{font-size:9px;color:#86909c}\r
  .adv-row select{height:25px;border:1px solid #e7e9ed;border-radius:6px;padding:0 5px;font-size:10px;background:#fff;color:#4e5969}\r
  .list-meta{font-size:9px;color:#b4b8c0;margin:0 0 7px 2px}\r
  .project-label{display:flex;align-items:center;gap:6px;font-size:9px;color:#9aa0aa;margin:2px 0 7px}\r
  .project-label b{color:#5d6672;font-size:10px}\r
  .project-label .line{height:1px;background:var(--line-soft);flex:1}\r
\r
  .pending-card{\r
    border:1px solid var(--line);border-radius:12px;background:#fff;\r
    margin-bottom:9px;padding:11px 12px 9px;cursor:pointer;\r
    box-shadow:0 2px 8px rgba(29,33,41,.025);transition:.15s ease;\r
  }\r
  .pending-card:hover{border-color:#ddd8ff;box-shadow:0 5px 14px rgba(108,92,231,.07)}\r
  .pending-card.selected{border-color:#cfc8ff;background:#fdfcff;box-shadow:0 0 0 2px #f0edff}\r
  .card-top{display:flex;align-items:center;gap:6px;min-width:0;flex-wrap:wrap}\r
  .avatar{width:23px;height:23px;border-radius:7px;display:grid;place-items:center;color:#fff;font-size:9px;font-weight:700;flex:none}\r
  .card-source{display:flex;align-items:center;gap:4px;min-width:0}\r
  .card-source b{font-size:10px;font-weight:650;white-space:nowrap}\r
  .card-source span{font-size:8.5px;color:#9aa0aa;background:#f4f5f7;border-radius:4px;padding:1px 4px;white-space:nowrap}\r
  .kind{font-size:8px;border-radius:4px;padding:1px 5px;line-height:1.5;white-space:nowrap}\r
  .kind-question{color:#8a5a17;background:#fff4df}\r
  .kind-approval{color:#a34923;background:#fff0e6}\r
  .kind-decision{color:#1b7c57;background:#eafaf1}\r
  .weight{font-size:8px;color:#9aa0aa;border:1px solid #eceef1;border-radius:4px;padding:1px 4px;white-space:nowrap}\r
  .card-time{margin-left:auto;font-size:8.5px;color:#b4b8c0;white-space:nowrap}\r
  .pending-card h3{font-size:12px;line-height:1.45;margin:8px 0 3px;font-weight:650}\r
  .card-detail{margin:0 0 7px;font-size:10px;color:#86909c;line-height:1.62}\r
  .decision-value{font-size:11px;color:#3f7d62;background:#f4fcF8;border:1px solid #dff1e7;border-radius:6px;padding:7px 8px;line-height:1.6;margin-bottom:7px}\r
  .card-facts{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:7px}\r
  .fact{font-size:8.5px;color:#9aa0aa;background:#fafbfc;border:1px solid #f0f1f3;border-radius:4px;padding:1px 5px}\r
  .fact b{color:#6b7280;font-weight:600}\r
  .fact.red{color:#c33f3f;background:#fff7f7;border-color:#ffdede}\r
  .fact.red b{color:#c33f3f}\r
  .fact.purple{color:#6c5ce7;background:#f7f5ff;border-color:#e6e1ff}\r
  .card-foot{display:flex;align-items:center;justify-content:space-between;gap:8px;border-top:1px solid #f3f4f6;padding-top:7px}\r
  .endpoint{font-size:8.5px;color:#b4b8c0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}\r
  .copy{\r
    font-size:9px;color:#6c5ce7;white-space:nowrap;padding:2px 4px;border-radius:4px;\r
  }\r
  .copy:hover{background:#f7f5ff}\r
  .list-empty{border:1px dashed var(--line);border-radius:10px;padding:24px;text-align:center;color:#9aa0aa;font-size:10px;line-height:1.6}\r
  .list-empty b{display:block;color:#5d6672;font-size:11px;margin-bottom:3px}\r
\r
  .composer{\r
    flex:none;border-top:1px solid var(--line);background:#fafafb;\r
    padding:8px 20px;display:flex;align-items:center;gap:8px;\r
    color:#9aa0aa;font-size:9px;\r
  }\r
  .composer .lock{font-size:8px;color:#b4b8c0;border:1px solid #e5e6eb;border-radius:4px;padding:1px 5px;margin-left:auto}\r
\r
  /* 右侧：只放选中卡，不常驻全部闸门 */\r
  .inspector{\r
    border-left:1px solid var(--line);background:#fff;display:flex;flex-direction:column;min-height:0;min-width:0;\r
  }\r
  .ins-head{\r
    flex:none;display:flex;align-items:center;gap:7px;padding:11px 13px;border-bottom:1px solid var(--line-soft);\r
  }\r
  .ins-head h2{font-size:11px;font-weight:650;margin:0}\r
  .ins-head .ro{font-size:8px;color:#b4b8c0;border:1px solid var(--line);border-radius:999px;padding:1px 5px}\r
  .ins-head .close{margin-left:auto;width:24px;height:24px;border-radius:6px;color:#8a909a;display:none;place-items:center}\r
  .ins-scroll{overflow:auto;padding:12px 13px 20px;min-height:0}\r
  .detail-eyebrow{display:flex;align-items:center;gap:4px;flex-wrap:wrap}\r
  .proj-tag{font-size:8px;color:#9aa0aa;border:1px solid #eceef1;border-radius:4px;padding:1px 4px}\r
  .mini-chip{font-size:8px;border-radius:4px;padding:1px 5px;background:#f4f5f7;color:#86909c;white-space:nowrap}\r
  .mini-chip.warn{background:var(--orange-soft);color:#c15f17}\r
  .mini-chip.red{background:var(--coral-soft);color:#c33f3f}\r
  .mini-chip.ok{background:var(--green-soft);color:#1b7c57}\r
  .mini-chip.purple{background:var(--purple-soft);color:#5144c9}\r
  .detail-title{font-size:14px;line-height:1.42;margin:8px 0 4px;font-weight:700}\r
  .detail-sub{margin:0 0 8px;font-size:10px;color:#86909c;line-height:1.6}\r
  .detail-badges{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:10px}\r
  .verdict{\r
    border:1px solid #ffdede;background:#fff7f7;border-radius:9px;padding:9px 10px;margin-bottom:10px;\r
  }\r
  .verdict.ok{border-color:#d9f0e4;background:#f5fcf8}\r
  .verdict-top{display:flex;align-items:baseline;gap:7px}\r
  .verdict-top b{font-size:11px;color:#a53d3d}\r
  .verdict.ok .verdict-top b{color:#1b7c57}\r
  .verdict-top span{font-size:9px;color:#b25a5a}\r
  .verdict.ok .verdict-top span{color:#5a9a7d}\r
  .verdict p{font-size:9px;color:#b25a5a;line-height:1.6;margin:4px 0 0}\r
  .verdict.ok p{color:#5a9a7d}\r
  .meta-grid{\r
    display:grid;grid-template-columns:1fr 1fr;gap:0 8px;border-top:1px solid var(--line-soft);\r
    border-bottom:1px solid var(--line-soft);padding:7px 0;margin-bottom:10px;\r
  }\r
  .meta-row{display:flex;gap:5px;align-items:baseline;padding:3px 0;font-size:9px;line-height:1.5;min-width:0}\r
  .meta-row .k{color:#a7abb4;white-space:nowrap}\r
  .meta-row .v{color:#4e5969;overflow-wrap:anywhere}\r
  .sec-head{display:flex;align-items:center;gap:6px;margin:0 0 7px;font-size:10px;font-weight:650;color:#4e5969}\r
  .sec-head span{margin-left:auto;font-size:8.5px;color:#a7abb4;font-weight:400}\r
  .option-list{display:flex;flex-direction:column;gap:4px;margin-bottom:11px}\r
  .option-row{display:grid;grid-template-columns:18px minmax(0,1fr);gap:7px;align-items:start;background:#fafbfc;border:1px solid #f0f1f3;border-radius:7px;padding:6px 7px}\r
  .option-row.default{background:#fffaf3;border-color:#ffe1c9}\r
  .opt-key{width:17px;height:17px;border-radius:5px;background:#f0f1f3;color:#9aa0aa;display:grid;place-items:center;font-size:8px;font-weight:700}\r
  .option-row.default .opt-key{background:#ffead6;color:#b96a22}\r
  .opt-label{font-size:10px;color:#4e5969;line-height:1.4}\r
  .default-tag{font-size:7.5px;color:#c15f17;background:#fff3e9;border:1px solid #ffdcc1;border-radius:3px;padding:1px 3px;margin-left:4px;white-space:nowrap}\r
  .opt-desc{font-size:8.5px;color:#a7abb4;line-height:1.5;margin-top:2px}\r
  .fold{border-top:1px solid var(--line-soft);padding-top:8px;margin-top:9px}\r
  .fold summary{list-style:none;display:flex;align-items:center;gap:6px;cursor:pointer;font-size:10px;color:#5d6672;font-weight:650}\r
  .fold summary::-webkit-details-marker{display:none}\r
  .fold summary:before{content:"›";color:#a7abb4;font-size:12px;transition:.15s ease}\r
  .fold[open] summary:before{transform:rotate(90deg)}\r
  .fold summary span{margin-left:auto;font-size:8.5px;color:#a7abb4;font-weight:400}\r
  .gate-list{display:flex;flex-direction:column;gap:3px;margin-top:7px}\r
  .gate-row{display:grid;grid-template-columns:7px 60px minmax(0,1fr);gap:6px;align-items:start;padding:5px 6px;border-radius:5px;background:#fafbfc;border:1px solid #f0f1f3}\r
  .gate-dot{width:7px;height:7px;border-radius:50%;background:#c9cdd4;margin-top:2px}\r
  .gate-row.pass .gate-dot{background:var(--green)}\r
  .gate-row.missing{background:#fff7f7;border-color:#ffdede}\r
  .gate-row.missing .gate-dot{background:var(--coral)}\r
  .gate-name{font-size:8.5px;color:#5d6672;font-weight:600}\r
  .gate-note{font-size:8px;color:#9aa0aa;line-height:1.45;overflow-wrap:anywhere}\r
  .gate-row.missing .gate-note{color:#c25757}\r
  .gate-row.pass .gate-note{color:#3c8b6c}\r
  .ev-link{color:#6c5ce7;background:#f7f5ff;border-radius:3px;padding:1px 3px;font-size:7.5px}\r
  .evidence-card{border:1px solid #eceef1;border-radius:7px;background:#fff;padding:7px 8px;margin-bottom:4px}\r
  .ev-top{display:flex;align-items:center;gap:4px}\r
  .ev-type{font-size:7.5px;color:#7a808b;background:#f4f5f7;border-radius:3px;padding:1px 3px}\r
  .ev-id{font-size:8px;color:#565d68;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\r
  .ev-verdict{margin-left:auto;font-size:7.5px;color:#1b7c57;background:#eafaf1;border-radius:3px;padding:1px 3px}\r
  .ev-ref{font-size:8px;color:#86909c;margin-top:3px;line-height:1.45;overflow-wrap:anywhere}\r
  .ev-meta{font-size:7.5px;color:#a7abb4;margin-top:2px;line-height:1.4}\r
  .ref-row{display:grid;grid-template-columns:34px minmax(0,1fr);gap:5px;font-size:8px;line-height:1.5;padding:2px 0}\r
  .ref-row b{color:#a7abb4;font-weight:500}\r
  .ref-row span{color:#6b7280;overflow-wrap:anywhere}\r
  .raw{\r
    margin:6px 0 0;padding:8px;background:#fafbfc;border:1px solid #f0f1f3;border-radius:6px;\r
    font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:7.5px;line-height:1.45;color:#6b7280;\r
    max-height:180px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;\r
  }\r
  .ins-actions{display:flex;align-items:center;gap:7px;margin-top:12px;flex-wrap:wrap}\r
  .btn-ok{\r
    height:28px;padding:0 12px;border-radius:7px;background:#1e9e6a;color:#fff;\r
    font-size:10px;font-weight:600;box-shadow:0 3px 8px rgba(30,158,106,.18);\r
  }\r
  .btn-ok:hover{background:#17875a}\r
  .btn-danger{\r
    height:28px;padding:0 12px;border-radius:7px;background:#fff;color:#c43d3d;\r
    border:1px solid #f0c9c9;font-size:10px;font-weight:600;\r
  }\r
  .btn-danger:hover{background:#fff5f5;border-color:#e9b5b5}\r
  .action-note{font-size:8.5px;color:#8a909a;line-height:1.5;flex-basis:100%;margin-top:2px}\r
  .review-form{flex-basis:100%;display:flex;flex-direction:column;gap:4px;margin-bottom:2px}\r
  .review-input{\r
    width:100%;min-height:48px;max-height:96px;padding:7px 9px;border:1px solid #e3e5e8;border-radius:7px;\r
    background:#fbfbfc;color:#3d4148;font-size:9.5px;line-height:1.5;resize:vertical;outline:none;\r
  }\r
  .review-input:focus{border-color:#9b8df3;background:#fff;box-shadow:0 0 0 3px rgba(108,92,231,.08)}\r
  .review-input::placeholder{color:#a7abb3}\r
  .review-help{font-size:8.5px;color:#8a909a;line-height:1.5}\r
  .btn-primary{\r
    height:28px;padding:0 10px;border-radius:7px;background:var(--purple);color:#fff;\r
    font-size:10px;font-weight:600;box-shadow:0 3px 8px rgba(108,92,231,.2);\r
  }\r
  .btn-primary:hover{background:#5b4bd6}\r
  .read-note{font-size:9px;color:#a6acb6;line-height:1.6;margin-top:9px}\r
  .answer-form{flex-basis:100%;display:flex;flex-direction:column;gap:6px;margin-bottom:3px}\r
  .answer-form .btn-primary{align-self:flex-start}\r
  .answer-option{\r
    display:flex;align-items:flex-start;gap:7px;padding:7px 8px;border:1px solid #e3e5e8;\r
    border-radius:7px;background:#fbfbfc;font-size:9.5px;line-height:1.45;color:#4e5969;\r
  }\r
  .answer-option input{margin:2px 0 0;accent-color:#6c5ce7;flex:none}\r
  .answer-option span{min-width:0;overflow-wrap:anywhere}\r
  .answer-custom{\r
    width:100%;min-height:36px;padding:7px 9px;border:1px solid #e3e5e8;border-radius:7px;\r
    background:#fbfbfc;color:#3d4148;font-size:9.5px;line-height:1.5;resize:vertical;outline:none;\r
  }\r
  .answer-custom:focus{border-color:#9b8df3;background:#fff;box-shadow:0 0 0 3px rgba(108,92,231,.08)}\r
  .answer-note{font-size:8.5px;color:#8a909a;line-height:1.5}\r
  .registry-modal{\r
    position:fixed;inset:0;z-index:90;display:none;align-items:center;justify-content:center;\r
    padding:20px;background:rgba(16,24,40,.38);\r
  }\r
  .registry-modal.open{display:flex}\r
  .registry-card{\r
    width:min(760px,96vw);max-height:88vh;overflow:auto;background:#fff;border-radius:14px;\r
    box-shadow:0 24px 70px rgba(16,24,40,.24);border:1px solid #e7e1dc;\r
  }\r
  .registry-head{\r
    display:flex;align-items:flex-start;justify-content:space-between;gap:12px;\r
    padding:16px 18px 12px;border-bottom:1px solid var(--line-soft);position:sticky;top:0;background:#fff;z-index:2;\r
  }\r
  .registry-head h3{margin:0;font-size:15px;line-height:1.35;color:#1f2328}\r
  .registry-head p{margin:4px 0 0;font-size:9.5px;color:#8a909a;line-height:1.5}\r
  .registry-close{\r
    width:26px;height:26px;border:1px solid #e3e5e8;border-radius:7px;background:#fff;color:#7a808b;font-size:16px;\r
  }\r
  .registry-body{padding:12px 18px 18px}\r
  .registry-table{display:flex;flex-direction:column;gap:7px}\r
  .registry-row{\r
    display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px;align-items:center;\r
    padding:9px 10px;border:1px solid #eceef1;border-radius:9px;background:#fbfbfc;\r
  }\r
  .registry-row .rid{font-size:10px;font-weight:700;color:#2f343d;overflow-wrap:anywhere}\r
  .registry-row .rsub{font-size:8.5px;color:#8a909a;line-height:1.55;margin-top:2px;overflow-wrap:anywhere}\r
  .registry-row .rtags{display:flex;align-items:center;gap:5px;flex-wrap:wrap;margin-top:4px}\r
  .registry-status{font-size:8px;font-weight:700;padding:2px 6px;border-radius:999px;background:#eceef1;color:#7a808b}\r
  .registry-status.active{background:#eafaf1;color:#1b7c57}\r
  .registry-status.pending{background:#fff5e6;color:#a35b1e}\r
  .registry-status.paused{background:#f1ecff;color:#5b4bd6}\r
  .registry-status.archived{background:#f4f5f7;color:#9aa0aa}\r
  .registry-status.missing{background:#fbf3f2;color:#a33d33}\r
  .registry-actions{display:flex;gap:5px;flex-wrap:wrap;justify-content:flex-end}\r
  .registry-btn{height:24px;padding:0 8px;border:1px solid #dedbff;border-radius:6px;background:#fff;color:#5144c9;font-size:9px;font-weight:600}\r
  .registry-btn:hover{background:#f7f5ff}\r
  .registry-btn.muted{border-color:#e3e5e8;color:#7a808b}\r
  .registry-form{border-top:1px solid var(--line-soft);margin-top:14px;padding-top:12px}\r
  .registry-form h4{margin:0 0 8px;font-size:11px;color:#2f343d}\r
  .registry-fields{display:grid;grid-template-columns:1fr 1fr;gap:8px}\r
  .registry-field{display:flex;flex-direction:column;gap:3px;font-size:8.5px;color:#8a909a}\r
  .registry-field input,.registry-field select{\r
    height:29px;padding:0 8px;border:1px solid #e3e5e8;border-radius:6px;background:#fff;color:#3d4148;font-size:10px;outline:none;\r
  }\r
  .registry-field input:focus{border-color:#9b8df3;box-shadow:0 0 0 3px rgba(108,92,231,.08)}\r
  .registry-form-foot{display:flex;align-items:center;gap:8px;margin-top:9px;flex-wrap:wrap}\r
  .registry-hint{font-size:8.5px;color:#9aa0aa;line-height:1.5}\r
  @media (max-width:620px){.registry-fields{grid-template-columns:1fr}.registry-row{grid-template-columns:1fr}}\r
\r
  .placeholder{font-size:10px;color:#9aa0aa;line-height:1.7;border:1px dashed var(--line);border-radius:8px;padding:14px}\r
  .placeholder b{display:block;color:#5d6672;font-size:11px;margin-bottom:3px}\r
\r
  .toast{\r
    position:fixed;left:50%;bottom:26px;transform:translate(-50%,8px);\r
    background:#1d2129;color:#fff;border-radius:7px;padding:7px 11px;font-size:10px;\r
    opacity:0;pointer-events:none;transition:.18s ease;z-index:100;\r
  }\r
  .toast.show{opacity:1;transform:translate(-50%,0)}\r
\r
  /* 头像配色 */\r
  .a-product{background:linear-gradient(145deg,#4bd3cf,#1b9fa8)}\r
  .a-arch{background:linear-gradient(145deg,#ffb36c,#d96a20)}\r
  .a-review{background:linear-gradient(145deg,#f38fb1,#c95079)}\r
  .a-qa{background:linear-gradient(145deg,#b6a6ff,#6c5ce7)}\r
  .a-owner{background:linear-gradient(145deg,#78c6ff,#3b73c9)}\r
  .a-supply{background:linear-gradient(145deg,#8fd18a,#3e9c58)}\r
  .a-demo{background:linear-gradient(145deg,#4bd3cf,#168f9c)}\r
  .a-gate{background:linear-gradient(145deg,#ffb36c,#d96a20)}\r
\r
  @media (max-width:1180px){\r
    .app{grid-template-columns:218px minmax(0,1fr) 340px}\r
    .app.inbox-closed{grid-template-columns:218px minmax(0,1fr) 0}\r
    .chat-body{padding-left:18px;padding-right:18px}\r
    .search{width:126px}\r
  }\r
  @media (max-width:900px){\r
    .app, .app.inbox-closed{grid-template-columns:1fr;grid-template-rows:48px minmax(0,1fr)}\r
    .sidebar{display:none}\r
    .top-center{display:none}\r
    .brand{width:auto}\r
    .topbar{padding-left:12px;padding-right:46px;gap:7px}\r
    .brand-sub{display:none}\r
    .readonly{display:none}\r
    .project-select{max-width:112px}\r
    .inspector{\r
      position:fixed;left:0;right:0;top:48px;bottom:0;z-index:40;display:none;\r
      box-shadow:0 0 0 100vmax rgba(29,33,41,.08);\r
    }\r
    .inspector.open{display:flex}\r
    .ins-head .close{display:grid}\r
    .chat-head{padding:12px 14px;gap:8px}\r
    .head-avatar{width:36px;height:36px;border-radius:11px}\r
    .head-title{font-size:14px}\r
    .head-chips{display:none}\r
    .chat-body{padding:14px 12px 24px}\r
    .self-check{display:none}\r
    .search{width:100%;margin-left:0;order:6}\r
    .view-bar{gap:5px}\r
    .pending-card{padding:10px 10px 8px}\r
    .card-time{margin-left:0;width:100%;order:9}\r
    .composer{padding-left:12px;padding-right:12px}\r
  }\r
  @media (max-width:420px){\r
    .kind-tabs{width:100%}\r
    .kind-btn{flex:1;text-align:center}\r
    .tab{padding:0 7px}\r
    .head-sub{white-space:normal}\r
  }\r
</style>\r
</head>\r
<body>\r
<div class="app" id="app">\r
  <header class="topbar">\r
    <div class="brand">\r
      <span class="brand-mark"></span>\r
      <span class="brand-name">谷粒面板</span>\r
      <span class="brand-sub" id="brandSub">谷粒面板</span>\r
    </div>\r
    <div class="top-center">\r
      <span class="crumb">项目组</span><span class="dot"></span>\r
      <span id="crumbProject">全部项目</span><span class="dot"></span>\r
      <span>馆配工作台</span>\r
    </div>\r
    <div class="top-actions">\r
      <select class="project-select" id="projectSelect" onchange="setProject(this.value)" aria-label="切换项目"></select>\r
      <span class="readonly" id="modePill"><i></i> 只读</span>\r
      <button class="inbox-pill" type="button" onclick="openRegistry()">注册表 <span class="count" id="registryCount">2</span></button>\r
      <button class="inbox-pill" type="button" onclick="toggleInbox()">待我处理 <span class="count" id="topPending">3</span></button>\r
    </div>\r
  </header>\r
\r
  <aside class="sidebar">\r
    <div class="side-scroll">\r
      <div class="side-title">项目 <span>2</span></div>\r
      <div id="projectList"></div>\r
      <div class="side-rule"></div>\r
      <div class="side-title">群行 <span>先登记</span></div>\r
      <div id="groupRows"></div>\r
      <div class="side-note"><b>群只做传输。</b><br>卡片、状态、证据只来自台账快照；<br>未登记群不生成卡片，未启用项目只读。</div>\r
    </div>\r
    <div class="sidebar-foot" id="sideFoot">谷粒面板<br>数据已同步</div>\r
  </aside>\r
\r
  <section class="center">\r
    <div class="chat-head" id="chatHead"></div>\r
    <div class="chat-body">\r
      <div class="chat-inner">\r
        <div id="groupNotice"></div>\r
        <div class="view-bar">\r
          <div class="tabs" id="tabBar"></div>\r
          <div class="kind-tabs" id="kindBar"></div>\r
          <input class="search" id="searchInput" oninput="setFilter('q',this.value)" placeholder="搜索标题、Bot、任务号…" aria-label="搜索">\r
          <details class="adv">\r
            <summary>筛选</summary>\r
            <div class="adv-body">\r
              <div class="adv-row"><label for="weightFilter">权重</label><select id="weightFilter" onchange="setFilter('weight',this.value)"><option value="ALL">全部</option><option value="light">light</option><option value="standard">standard</option><option value="heavy">heavy</option></select></div>\r
              <div class="adv-row"><label for="gateFilter">闸门状态</label><select id="gateFilter" onchange="setFilter('gate',this.value)"><option value="ALL">全部</option><option value="running">进行中</option><option value="verified">已验证</option><option value="stopped">已停止</option></select></div>\r
            </div>\r
          </details>\r
        </div>\r
        <div id="filterNote" class="list-meta"></div>\r
        <div id="cardList"></div>\r
      </div>\r
    </div>\r
    <div class="composer" id="composer"><span>工作台预览：只读，不提交、不写回。</span><span class="lock">只读</span></div>\r
  </section>\r
\r
  <aside class="inspector" id="inspector">\r
    <div class="ins-head">\r
      <h2>卡片详情</h2><span class="ro" id="insRo">审批写回</span>\r
      <button class="close" type="button" onclick="closeInspector()" title="关闭">×</button>\r
    </div>\r
    <div class="ins-scroll" id="detail"></div>\r
  </aside>\r
</div>\r
<div class="registry-modal" id="registryModal" onclick="registryBackdrop(event)">\r
  <div class="registry-card" role="dialog" aria-modal="true" aria-labelledby="registryTitle">\r
    <div class="registry-head">\r
      <div><h3 id="registryTitle">项目注册表</h3><p>先登记、后启用；只有最终审批人能改。登记/启用会备份注册表并写 <code>guli-registry-audit.jsonl</code>。</p></div>\r
      <button class="registry-close" type="button" onclick="closeRegistry()" title="关闭">×</button>\r
    </div>\r
    <div class="registry-body">\r
      <div class="registry-table" id="registryList"></div>\r
      <form class="registry-form" onsubmit="submitRegistry(event)">\r
        <h4>登记新群</h4>\r
        <div class="registry-fields">\r
          <label class="registry-field">群 ID\r
            <input id="regRoomId" list="regRoomOptions" autocomplete="off" placeholder="session-…" required>\r
          </label>\r
          <label class="registry-field">项目 ID\r
            <input id="regProjectId" placeholder="例如 LIBRETAIL" required>\r
          </label>\r
          <label class="registry-field">项目名\r
            <input id="regName" placeholder="图书馆配 · 零售" required>\r
          </label>\r
          <label class="registry-field">简称\r
            <input id="regShort" placeholder="馆配零售">\r
          </label>\r
          <label class="registry-field">Bot 白名单（逗号分隔）\r
            <input id="regBots" placeholder="session-…, session-…">\r
          </label>\r
          <label class="registry-field">证据根\r
            <input id="regEvidenceRoot" value="D:\\guli\\projects\\guli-factory">\r
          </label>\r
        </div>\r
        <datalist id="regRoomOptions"></datalist>\r
        <div class="registry-form-foot">\r
          <button class="btn-primary" type="submit">登记为 pending</button>\r
          <span class="registry-hint" id="registryHint">登记不会生成卡片；启用后才接任务。</span>\r
        </div>\r
      </form>\r
    </div>\r
  </div>\r
</div>\r
<div class="toast" id="toast"></div>\r
\r
<script>\r
const AS_OF = '2026-11-26T14:10:00.000Z';\r
\r
const DATA = __GULI_SNAPSHOT__;\r
\r
const state = {\r
  project: 'ALL',\r
  tab: 'pending',\r
  kind: 'all',\r
  weight: 'ALL',\r
  gate: 'ALL',\r
  q: '',\r
  selectedId: (DATA.items[0] || DATA.decisions[0] || {}).id || null,\r
  inboxOpen: true,\r
  detailOpen: false,\r
  registryOpen: false\r
};\r
\r
const KIND_LABEL = { question: '问题', approval: '审批', decision: '决策' };\r
const KIND_CLASS = { question: 'kind-question', approval: 'kind-approval', decision: 'kind-decision' };\r
const GATE_LABEL = { not_started: '未开始', running: '进行中', waiting_review: '待复审', verified: '已验证', stopped: '已停止' };\r
const OWNER_LABEL = (DATA.meta && DATA.meta.ownerLabel) || '最终审批人';\r
const ROLE_SHORT = { '谷粒·产品': '产', '谷粒·架构': '架', '谷粒·复审': '审', '谷粒·验收': '验', '谷粒·策划': '策', '谷粒·执行': '行', '谷粒·供应链': '链', '谷粒·零售': '零', '谷粒·GPT审稿': '审', '大鱼': '鱼', 'Owner': '审', '最终审批人': '审' };\r
const BOT_CLASS = { '谷粒·产品': 'a-product', '谷粒·架构': 'a-arch', '谷粒·复审': 'a-review', '谷粒·验收': 'a-qa', '谷粒·策划': 'a-product', '谷粒·执行': 'a-arch', '谷粒·供应链': 'a-product', '谷粒·零售': 'a-product', '谷粒·GPT审稿': 'a-review', '大鱼': 'a-owner', 'Owner': 'a-owner', '最终审批人': 'a-owner' };\r
\r
function esc(v) {\r
  return String(v == null ? '' : v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));\r
}\r
function projectById(id) { return DATA.projects.find(p => p.id === id); }\r
function itemById(id) { return DATA.items.find(i => i.id === id); }\r
function evidenceById(id) { return DATA.evidence.find(e => e.id === id); }\r
function decisionRecord(d) {\r
  return Object.assign({ id: 'dec-' + d.decisionKey.replace(/[^a-zA-Z0-9_-]/g, '') }, d, {\r
    kind: 'decision', taskId: d.decisionKey, title: d.value,\r
    detail: '最终审批人已裁决；同 decisionKey 只允许一条 active，改口径用 supersededBy。',\r
    gateStatus: 'verified', weight: 'heavy', sourceBotId: d.decidedBy,\r
    role: d.source === 'owner' ? OWNER_LABEL : d.source,\r
    groupId: projectById(d.projectId).groupId, options: [], defaultOption: null,\r
    blockingSince: null, answerEndpoint: 'reader:decision-ledger',\r
    contractRef: projectById(d.projectId).contractRef, planRef: null, dedupeRef: null,\r
    capabilityRef: null, dependsOn: [], parallelGroup: null, reviewRef: null,\r
    preReviewRef: null, evidenceRefs: d.evidenceRefs || [], supersededBy: d.supersededBy, gates: []\r
  });\r
}\r
function allRecords() {\r
  if (state.tab === 'decisions') return DATA.decisions.map(decisionRecord);\r
  if (state.tab === 'all') return DATA.items.concat(DATA.decisions.map(decisionRecord));\r
  return DATA.items.filter(i => i.status === 'open');\r
}\r
function filteredRecords() {\r
  const q = state.q.trim().toLowerCase();\r
  return allRecords().filter(r => {\r
    if (state.project !== 'ALL' && r.projectId !== state.project) return false;\r
    if (state.kind !== 'all' && r.kind !== state.kind) return false;\r
    if (state.weight !== 'ALL' && r.weight !== state.weight) return false;\r
    if (state.gate !== 'ALL' && r.gateStatus !== state.gate) return false;\r
    if (!q) return true;\r
    const hay = [r.title, r.detail, r.sourceBotId, r.taskId, r.id, r.answerEndpoint, r.contractRef, r.planRef, r.dedupeRef, r.capabilityRef, (r.evidenceRefs || []).join(' ')].join(' ').toLowerCase();\r
    return hay.indexOf(q) >= 0;\r
  });\r
}\r
function fmtTime(iso) {\r
  if (!iso) return '—';\r
  return new Date(iso).toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'Asia/Shanghai' });\r
}\r
function fmtDate(iso) {\r
  if (!iso) return '—';\r
  return new Date(iso).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'Asia/Shanghai' });\r
}\r
function duration(since) {\r
  if (!since) return '';\r
  const mins = Math.max(0, Math.round((new Date(AS_OF) - new Date(since)) / 60000));\r
  if (mins < 60) return '阻塞 ' + mins + 'm';\r
  return '阻塞 ' + Math.floor(mins / 60) + 'h ' + (mins % 60) + 'm';\r
}\r
function sha12(s) { return s ? s.slice(0, 12) + '…' : '—'; }\r
function gateStats(item) {\r
  const g = item.gates || [];\r
  const pass = g.filter(x => x.state === 'pass').length;\r
  const missing = g.filter(x => x.state === 'missing').length;\r
  return { pass, total: g.length || 8, missing };\r
}\r
function projectEvidenceCount(id) {\r
  const refs = new Set();\r
  DATA.items.forEach(i => {\r
    if (id === 'ALL' || i.projectId === id) (i.evidenceRefs || []).forEach(x => refs.add(x));\r
  });\r
  DATA.decisions.forEach(d => {\r
    if (id === 'ALL' || d.projectId === id) (d.evidenceRefs || []).forEach(x => refs.add(x));\r
  });\r
  return refs.size;\r
}\r
function projectStats(id) {\r
  const ps = DATA.projects.filter(p => id === 'ALL' || p.id === id);\r
  const items = DATA.items.filter(i => (id === 'ALL' || i.projectId === id) && i.status === 'open');\r
  const decisions = DATA.decisions.filter(d => id === 'ALL' || d.projectId === id);\r
  let pass = 0, total = 0, missing = 0;\r
  items.forEach(i => { const s = gateStats(i); pass += s.pass; total += s.total; missing += s.missing; });\r
  return { projects: ps.length, pending: items.length, questions: items.filter(i => i.kind === 'question').length, approvals: items.filter(i => i.kind === 'approval').length, decisions: decisions.length, pass, total, missing };\r
}\r
function kindOptions() {\r
  if (state.tab === 'decisions') return ['all', 'decision'];\r
  if (state.tab === 'pending') return ['all', 'question', 'approval'];\r
  return ['all', 'question', 'approval', 'decision'];\r
}\r
function setProject(id) {\r
  state.project = id;\r
  const filtered = filteredRecords();\r
  if (!filtered.some(r => r.id === state.selectedId)) state.selectedId = filtered[0] ? filtered[0].id : null;\r
  renderAll();\r
}\r
function setFilter(key, value) {\r
  state[key] = value;\r
  if (key === 'kind') {\r
    const allowed = kindOptions();\r
    if (allowed.indexOf(value) < 0) state.kind = 'all';\r
  }\r
  const filtered = filteredRecords();\r
  if (!filtered.some(r => r.id === state.selectedId)) state.selectedId = filtered[0] ? filtered[0].id : null;\r
  renderAll();\r
}\r
function setTab(tab) {\r
  state.tab = tab;\r
  if (kindOptions().indexOf(state.kind) < 0) state.kind = 'all';\r
  const filtered = filteredRecords();\r
  if (!filtered.some(r => r.id === state.selectedId)) state.selectedId = filtered[0] ? filtered[0].id : null;\r
  renderAll();\r
}\r
function selectRecord(id) {\r
  state.selectedId = id;\r
  if (window.innerWidth <= 900) state.detailOpen = true;\r
  else state.inboxOpen = true;\r
  renderBoard();\r
  renderDetail();\r
  syncInspector();\r
}\r
function closeInspector() {\r
  state.detailOpen = false;\r
  state.inboxOpen = false;\r
  syncInspector();\r
}\r
function toggleInbox() {\r
  if (window.innerWidth <= 900) state.detailOpen = !state.detailOpen;\r
  else state.inboxOpen = !state.inboxOpen;\r
  syncInspector();\r
}\r
function syncInspector() {\r
  const app = document.getElementById('app');\r
  const ins = document.getElementById('inspector');\r
  app.classList.toggle('inbox-closed', !state.inboxOpen);\r
  ins.classList.toggle('open', window.innerWidth <= 900 && state.detailOpen);\r
}\r
function avatar(name, cls) {\r
  return '<span class="' + (cls || 'avatar') + ' ' + (BOT_CLASS[name] || 'a-product') + '">' + esc(ROLE_SHORT[name] || '?') + '</span>';\r
}\r
function avatarStack(p) {\r
  const names = p.members.slice(0, 3);\r
  return '<div class="avatar-stack">' + names.map((n, i) =>\r
    '<span class="mini ' + (BOT_CLASS[n] || (i === 0 ? 'a-demo' : 'a-product')) + '">' + esc(ROLE_SHORT[n] || p.id.slice(i, i + 1)) + '</span>'\r
  ).join('') + '</div>';\r
}\r
function toast(msg) {\r
  const el = document.getElementById('toast');\r
  el.textContent = msg;\r
  el.classList.add('show');\r
  clearTimeout(window.__toastTimer);\r
  window.__toastTimer = setTimeout(() => el.classList.remove('show'), 1800);\r
}\r
function applyMode() {\r
  const write = Boolean(DATA.meta && DATA.meta.writeEnabled);\r
  const brandSub = document.getElementById('brandSub');\r
  const modePill = document.getElementById('modePill');\r
  const sideFoot = document.getElementById('sideFoot');\r
  const composer = document.getElementById('composer');\r
  const insRo = document.getElementById('insRo');\r
  if (brandSub) brandSub.textContent = '谷粒面板';\r
  if (modePill) {\r
    modePill.classList.toggle('write', write);\r
    modePill.innerHTML = '<i></i> ' + (write ? '可写回' : '只读');\r
  }\r
  if (insRo) insRo.textContent = write ? '审批 · 回答' : '只读';\r
  if (sideFoot) {\r
    sideFoot.innerHTML = '谷粒面板<br>数据已同步';\r
  }\r
  if (composer) {\r
    composer.innerHTML = write\r
      ? '<span>工作台预览：可回答问题卡、单卡通过/打回。</span><span class="lock">审批写回</span>'\r
      : '<span>工作台预览：只读，不提交、不写回。</span><span class="lock">只读</span>';\r
  }\r
}\r
function act(action) {\r
  const r = allRecords().find(x => x.id === state.selectedId) || filteredRecords()[0];\r
  if (!r || r.kind !== 'approval') return toast('只有审批卡可以操作');\r
  const policy = (r.actions || {})[action];\r
  if (!policy || !policy.allowed) return toast('这张卡当前不可写回');\r
  const noteInput = document.getElementById('decisionNote');\r
  const reason = noteInput ? noteInput.value.trim() : '';\r
  if (action === 'reject' && !reason) {\r
    if (noteInput) noteInput.focus();\r
    return toast('打回必须填写原因');\r
  }\r
  if (window.parent === window) return toast('需要从 谷粒面板打开才能写回');\r
  toast(action === 'approve' ? '正在通过…' : '正在打回…');\r
  window.parent.postMessage({\r
    type: 'guli-bot:action',\r
    payload: {\r
      actor: policy.actor || 'Owner',\r
      action,\r
      itemId: r.id,\r
      revision: DATA.meta.revision,\r
      reason,\r
      idempotencyKey: 'guli-ui-' + Date.now() + '-' + Math.random().toString(36).slice(2, 10),\r
    },\r
  }, '*');\r
}\r
function answerQuestion() {\r
  const r = allRecords().find(x => x.id === state.selectedId) || filteredRecords()[0];\r
  if (!r || r.kind !== 'question') return toast('只有问题卡可以回答');\r
  const policy = (r.actions || {}).answer;\r
  if (!policy || !policy.allowed) return toast('这张问题卡当前不可回答');\r
  const inputs = Array.from(document.querySelectorAll('input[name="answerPick"]')).filter(input => input.checked);\r
  const selected = inputs.map(input => input.getAttribute('data-label')).filter(Boolean);\r
  const customInput = document.getElementById('answerCustom');\r
  const custom = customInput ? customInput.value.trim() : '';\r
  if (!selected.length && !custom) {\r
    if (customInput) customInput.focus();\r
    return toast('请选择一个选项，或填写补充回答');\r
  }\r
  if (policy.multiSelect !== true && selected.length > 1) return toast('这张卡只能选一个选项');\r
  if (window.parent === window) return toast('需要从 谷粒面板打开才能回答');\r
  toast('正在提交回答…');\r
  window.parent.postMessage({\r
    type: 'guli-bot:answer',\r
    payload: {\r
      actor: policy.actor || 'Owner',\r
      sessionId: r.raw?.sessionId,\r
      questionId: r.raw?.id,\r
      answer: { selected, custom },\r
    },\r
  }, '*');\r
}\r
window.addEventListener('message', (event) => {\r
  const data = event.data;\r
  if (!data || !data.type) return;\r
  if (data.type === 'guli-bot:action-result') {\r
    if (data.ok) toast('已写入，刷新中…');\r
    else toast('写回失败：' + (data.error?.message || data.error?.code || '未知错误'));\r
    return;\r
  }\r
  if (data.type === 'guli-bot:answer-result') {\r
    if (data.ok) toast('回答已提交，刷新中…');\r
    else toast('回答失败：' + (data.error?.message || data.error?.code || '未知错误'));\r
    return;\r
  }\r
  if (data.type === 'guli-bot:registry-result') {\r
    if (data.ok) toast('注册表已更新，刷新中…');\r
    else toast('注册表失败：' + (data.error?.message || data.error?.code || '未知错误'));\r
  }\r
});\r
function recordSummary(r) {\r
  const p = projectById(r.projectId);\r
  const lines = [\r
    '【' + p.id + '】' + r.title,\r
    '类型：' + KIND_LABEL[r.kind] + ' · 权重：' + r.weight + ' · 闸门：' + GATE_LABEL[r.gateStatus],\r
    '任务：' + r.taskId + ' · 来源：' + r.sourceBotId + ' · 群：' + p.groupId,\r
    r.blockingSince ? '阻塞起点：' + fmtDate(r.blockingSince) + '（' + duration(r.blockingSince) + '）' : '',\r
    r.options && r.options.length ? '选项：' + r.options.map(o => o.key + ' ' + o.label).join(' / ') + '；默认：' + r.defaultOption : '',\r
    '证据：' + (r.evidenceRefs || []).join('、'),\r
    '回跳：' + r.answerEndpoint\r
  ];\r
  return lines.filter(Boolean).join('\\n');\r
}\r
function copyRecord(id) {\r
  const r = allRecords().find(x => x.id === id) || itemById(id);\r
  if (!r) return;\r
  const text = recordSummary(r);\r
  if (navigator.clipboard && navigator.clipboard.writeText) {\r
    navigator.clipboard.writeText(text).then(() => toast('摘要已复制；未写回 DSH')).catch(() => fallbackCopy(text));\r
  } else fallbackCopy(text);\r
}\r
function fallbackCopy(text) {\r
  const ta = document.createElement('textarea');\r
  ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';\r
  document.body.appendChild(ta); ta.select();\r
  try { document.execCommand('copy'); toast('摘要已复制；未写回 DSH'); }\r
  catch (e) { toast('复制失败，请手动选择'); }\r
  document.body.removeChild(ta);\r
}\r
const REGISTRY_LABEL = { unregistered: '未登记', pending: '待启用', active: '已启用', paused: '已暂停', archived: '已归档', missing: '群缺失' };\r
function registryStatusOf(p) { return p.registryStatus || p.status || 'unregistered'; }\r
function openRegistry() {\r
  state.registryOpen = true;\r
  document.getElementById('registryModal').classList.add('open');\r
  renderRegistry();\r
}\r
function closeRegistry() {\r
  state.registryOpen = false;\r
  document.getElementById('registryModal').classList.remove('open');\r
}\r
function registryBackdrop(event) {\r
  if (event.target && event.target.id === 'registryModal') closeRegistry();\r
}\r
function renderRegistry() {\r
  const projects = DATA.projects || [];\r
  const active = projects.filter(p => registryStatusOf(p) === 'active').length;\r
  const count = document.getElementById('registryCount');\r
  if (count) count.textContent = active;\r
  const list = document.getElementById('registryList');\r
  if (!list) return;\r
  list.innerHTML = projects.length ? projects.map(p => {\r
    const status = registryStatusOf(p);\r
    const actions = [];\r
    if (status === 'pending' || status === 'paused') actions.push('<button class="registry-btn" type="button" onclick="registryAct(\\'activate\\',\\'' + esc(p.id) + '\\')">启用</button>');\r
    if (status === 'active') actions.push('<button class="registry-btn muted" type="button" onclick="registryAct(\\'pause\\',\\'' + esc(p.id) + '\\')">暂停</button>');\r
    if (status !== 'archived') actions.push('<button class="registry-btn muted" type="button" onclick="registryAct(\\'archive\\',\\'' + esc(p.id) + '\\')">归档</button>');\r
    return '<div class="registry-row"><div><div class="rid">' + esc(p.id) + ' · ' + esc(p.name) + '</div>' +\r
      '<div class="rsub">群 ' + esc(p.groupId) + ' · ' + esc(p.group || p.name) + '</div>' +\r
      '<div class="rtags"><span class="registry-status ' + esc(status) + '">' + esc(REGISTRY_LABEL[status] || status) + '</span>' +\r
      '<span class="mini-chip">' + esc(p.ownerLabel || OWNER_LABEL) + '</span>' +\r
      '<span class="mini-chip">Bot ' + ((p.botAllowlist || []).length) + '</span>' +\r
      (p.roomInState === false ? '<span class="mini-chip red">群不在 state</span>' : '') +\r
      '</div></div><div class="registry-actions">' + actions.join('') + '</div></div>';\r
  }).join('') : '<div class="placeholder"><b>注册表为空</b>先登记一个群，再启用项目。</div>';\r
  const datalist = document.getElementById('regRoomOptions');\r
  if (datalist) {\r
    const unregistered = (DATA.meta && DATA.meta.registry && DATA.meta.registry.unregisteredRooms) || [];\r
    datalist.innerHTML = unregistered.map(room => '<option value="' + esc(room.roomId) + '">' + esc(room.name) + '</option>').join('');\r
  }\r
}\r
function registryAct(action, projectId) {\r
  if (window.parent === window) return toast('需要从 谷粒面板打开才能改注册表');\r
  if (action === 'activate' && !window.confirm('启用后这个群开始接任务、生成卡片。确认启用 ' + projectId + '？')) return;\r
  if (action === 'archive' && !window.confirm('归档后项目只读，不再生成新卡片。确认归档 ' + projectId + '？')) return;\r
  toast(action === 'activate' ? '正在启用…' : action === 'pause' ? '正在暂停…' : '正在归档…');\r
  window.parent.postMessage({\r
    type: 'guli-bot:registry',\r
    payload: { actor: 'Owner', action, projectId },\r
  }, '*');\r
}\r
function submitRegistry(event) {\r
  event.preventDefault();\r
  const read = id => (document.getElementById(id)?.value || '').trim();\r
  const payload = {\r
    actor: 'Owner',\r
    action: 'register',\r
    projectId: read('regProjectId'),\r
    roomId: read('regRoomId'),\r
    name: read('regName'),\r
    short: read('regShort'),\r
    botAllowlist: read('regBots').split(',').map(x => x.trim()).filter(Boolean),\r
    evidenceRoot: read('regEvidenceRoot'),\r
  };\r
  if (!payload.projectId || !payload.roomId || !payload.name) return toast('群 ID、项目 ID、项目名都要填');\r
  if (window.parent === window) return toast('需要从 谷粒面板打开才能改注册表');\r
  if (!window.confirm('登记后项目先进入 pending，不会生成卡片。确认登记 ' + payload.projectId + ' 到群 ' + payload.roomId + '？')) return;\r
  const hint = document.getElementById('registryHint');\r
  if (hint) hint.textContent = '正在登记…';\r
  window.parent.postMessage({ type: 'guli-bot:registry', payload }, '*');\r
}\r
\r
function renderProjectSelect() {\r
  const sel = document.getElementById('projectSelect');\r
  sel.innerHTML = '<option value="ALL">全部项目</option>' + DATA.projects.map(p =>\r
    '<option value="' + esc(p.id) + '">' + esc(p.id) + ' · ' + esc(p.short) + '</option>'\r
  ).join('');\r
  sel.value = state.project;\r
  document.getElementById('crumbProject').textContent = state.project === 'ALL' ? '全部项目' : state.project + ' · ' + projectById(state.project).short;\r
}\r
function renderSidebar() {\r
  document.getElementById('projectList').innerHTML = DATA.projects.map(p => {\r
    const s = projectStats(p.id);\r
    return '<div class="project-card ' + (state.project === p.id ? 'active' : '') + '" onclick="setProject(\\'' + esc(p.id) + '\\')">' +\r
      avatarStack(p) +\r
      '<div class="group-meta"><div class="group-name">' + esc(p.name) + '</div>' +\r
      '<div class="group-sub">' + esc(p.group) + ' · ' + esc(p.id) + '</div>' +\r
      '<div class="group-line"><span class="warn">' + s.pending + ' 待处理</span><span>·</span><span>' + s.missing + ' 缺证据</span></div></div>' +\r
      '<span class="badge ' + (s.pending ? '' : 'zero') + '">' + s.pending + '</span></div>';\r
  }).join('');\r
  const groupProjects = state.project === 'ALL' ? DATA.projects : DATA.projects.filter(p => p.id === state.project);\r
  document.getElementById('groupRows').innerHTML = groupProjects.map(p => {\r
    const s = projectStats(p.id);\r
    return '<div class="group-row ' + (state.project === p.id ? 'active' : '') + '" onclick="setProject(\\'' + esc(p.id) + '\\')">' +\r
      '<span class="group-avatar">' + esc(p.id.slice(0, 2)) + '</span>' +\r
      '<div><div class="name">' + esc(p.group) + '</div><div class="sub">' + esc(p.id) + ' · ' + s.decisions + ' 条决策</div></div>' +\r
      '<span class="mini-chip">' + s.pending + ' 待</span></div>';\r
  }).join('');\r
}\r
function renderHead() {\r
  const s = projectStats(state.project);\r
  document.getElementById('topPending').textContent = s.pending;\r
  if (state.project === 'ALL') {\r
    const chips = '<span class="head-chip">' + s.projects + ' 个项目</span>' +\r
      '<span class="head-chip warn">' + s.pending + ' 待处理</span>' +\r
      '<span class="head-chip red">' + s.missing + ' 缺证据</span>';\r
    document.getElementById('chatHead').innerHTML =\r
      '<div class="head-avatar">全</div><div class="head-main"><div class="head-title">全部项目</div>' +\r
      '<div class="head-sub">馆配与零售业务 · 实时数据</div></div>' +\r
      '<div class="head-chips">' + chips + '</div>';\r
  } else {\r
    const p = projectById(state.project);\r
    const chips = '<span class="head-chip">' + p.members.length + ' 位成员</span>' +\r
      '<span class="head-chip warn">' + s.pending + ' 待处理</span>' +\r
      '<span class="head-chip red">' + s.missing + ' 缺证据</span>';\r
    document.getElementById('chatHead').innerHTML =\r
      '<div class="head-avatar">' + esc(p.id.slice(0, 1)) + '</div><div class="head-main"><div class="head-title">' + esc(p.group) + '</div>' +\r
      '<div class="head-sub">' + esc(p.name) + ' · 实时数据</div></div>' +\r
      '<div class="head-chips">' + chips + '</div>';\r
  }\r
}\r
function renderNotice() {\r
  const s = projectStats(state.project);\r
  const subject = state.project === 'ALL' ? '两个项目' : projectById(state.project).group;\r
  const missingLine = s.missing ? '有 <b>' + s.missing + '</b> 个环节缺证据，卡片已标记。点开卡片能看到缺的是哪一段。' : (s.pending ? '当前卡片都有对应证据。' : '项目已接入；Bot 提交审批或问题后，卡片会出现在这里。');\r
  const unregistered = (DATA.meta.registry && DATA.meta.registry.unregisteredRooms || []);\r
  const registryLine = unregistered.length\r
    ? '<p style="color:#a35b1e">还有 <b>' + unregistered.length + '</b> 个群没有登记；登记前不会生成卡片。</p>'\r
    : '';\r
  document.getElementById('groupNotice').innerHTML =\r
    '<div class="notice"><span class="notice-mark">!</span><div class="notice-body">' +\r
    '<b>' + esc(subject) + (s.pending ? '共 ' + s.pending + ' 项待处理。' : '暂无待处理卡片。') + '</b>' + missingLine + registryLine +\r
    '<p>红色标记只表示“缺少证据”，不等于任务失败；判断对错先看数字和右侧原始字段。</p>' +\r
    '<div class="self-check">' +\r
    '<span>项目 <b>' + s.projects + '</b></span>' +\r
    '<span>待处理 <b>' + s.pending + '</b></span>' +\r
    '<span>问题 <b>' + s.questions + '</b></span>' +\r
    '<span>审批 <b>' + s.approvals + '</b></span>' +\r
    '<span>决策 <b>' + s.decisions + '</b></span>' +\r
    '<span>证据 <b>' + projectEvidenceCount(state.project) + '</b></span>' +\r
    '<span>闸门 <b>' + s.pass + '/' + s.total + '</b></span>' +\r
    '<span class="' + (s.missing ? 'red' : '') + '">缺证据 <b>' + s.missing + '</b></span>' +\r
    '</div></div></div>';\r
}\r
function renderTabs() {\r
  const s = projectStats(state.project);\r
  const tabs = [['pending', '待我处理', s.pending], ['all', '全部卡片', DATA.items.concat(DATA.decisions).filter(r => state.project === 'ALL' || r.projectId === state.project).length], ['decisions', '决策台账', s.decisions]];\r
  document.getElementById('tabBar').innerHTML = tabs.map(t =>\r
    '<button class="tab ' + (state.tab === t[0] ? 'on' : '') + '" onclick="setTab(\\'' + t[0] + '\\')">' + t[1] + '<span class="n">' + t[2] + '</span></button>'\r
  ).join('');\r
  const allowed = kindOptions();\r
  const counts = {\r
    all: allRecords().filter(r => state.project === 'ALL' || r.projectId === state.project).length,\r
    question: DATA.items.filter(i => (state.project === 'ALL' || i.projectId === state.project) && i.kind === 'question').length,\r
    approval: DATA.items.filter(i => (state.project === 'ALL' || i.projectId === state.project) && i.kind === 'approval').length,\r
    decision: DATA.decisions.filter(d => state.project === 'ALL' || d.projectId === state.project).length\r
  };\r
  document.getElementById('kindBar').innerHTML = allowed.map(k =>\r
    '<button class="kind-btn ' + (state.kind === k ? 'on' : '') + '" onclick="setFilter(\\'kind\\',\\'' + k + '\\')">' + (k === 'all' ? '全部' : KIND_LABEL[k]) + ' <span class="n">' + counts[k] + '</span></button>'\r
  ).join('');\r
  document.getElementById('filterNote').textContent = filteredRecords().length + ' 张卡片 · 快照 ' + fmtTime(DATA.generatedAt) + ' · 当前项目：' + (state.project === 'ALL' ? '全部' : state.project);\r
}\r
function renderCards() {\r
  const records = filteredRecords();\r
  if (!records.length) {\r
    const empty = (DATA.items.length === 0 && DATA.decisions.length === 0)\r
      ? '<div class="list-empty"><b>暂无待处理卡片</b>项目已接入，先等 Bot 在群里提交审批或问题。</div>'\r
      : '<div class="list-empty"><b>没有匹配的卡片</b>换一个项目、类型，或清空搜索。</div>';\r
    document.getElementById('cardList').innerHTML = empty;\r
    return;\r
  }\r
  const grouped = {};\r
  records.forEach(r => { (grouped[r.projectId] = grouped[r.projectId] || []).push(r); });\r
  document.getElementById('cardList').innerHTML = Object.keys(grouped).map(pid => {\r
    const p = projectById(pid);\r
    return '<div class="project-label"><b>' + esc(p.id) + '</b><span>' + esc(p.group) + '</span><span class="line"></span><span>' + grouped[pid].length + ' 张</span></div>' +\r
      grouped[pid].map(r => cardHtml(r)).join('');\r
  }).join('');\r
}\r
function cardHtml(r) {\r
  const p = projectById(r.projectId);\r
  const gs = gateStats(r);\r
  const isDecision = r.kind === 'decision';\r
  const isQuestion = r.kind === 'question';\r
  const selected = state.selectedId === r.id ? ' selected' : '';\r
  const time = isDecision ? fmtDate(r.decidedAt) : fmtTime(r.blockingSince) + ' · ' + duration(r.blockingSince);\r
  return '<article class="pending-card' + selected + '" onclick="selectRecord(\\'' + esc(r.id) + '\\')">' +\r
    '<div class="card-top">' + avatar(r.sourceBotId) +\r
      '<div class="card-source"><b>' + esc(r.sourceBotId) + '</b><span>' + esc(r.role || '') + '</span></div>' +\r
      '<span class="kind ' + KIND_CLASS[r.kind] + '">' + KIND_LABEL[r.kind] + '</span>' +\r
      '<span class="weight">' + esc(r.weight) + '</span>' +\r
      '<span class="card-time">' + time + '</span></div>' +\r
    '<h3>' + esc(r.title) + '</h3>' +\r
    (isDecision ? '<div class="decision-value">' + esc(r.value) + '</div>' : '<p class="card-detail">' + esc(r.detail) + '</p>') +\r
    '<div class="card-facts">' +\r
      '<span class="fact">' + (isQuestion ? '问题 ' : '任务 ') + '<b>' + esc(r.taskId) + '</b></span>' +\r
      (isDecision ? '<span class="fact">来源 <b>' + esc(r.source) + '</b></span>' :\r
        isQuestion ? '<span class="fact">选项 <b>' + (r.options || []).length + '</b></span>' +\r
          '<span class="fact">多选 <b>' + (r.actions?.answer?.multiSelect === true ? '是' : '否') + '</b></span>' :\r
        '<span class="fact">证据 <b>' + (r.evidenceRefs || []).length + '</b></span>' +\r
        '<span class="fact ' + (gs.missing ? 'red' : '') + '">缺证据 <b>' + gs.missing + '</b></span>' +\r
        (r.defaultOption ? '<span class="fact purple">默认 <b>' + esc(r.defaultOption) + '</b></span>' : '') +\r
        (r.parallelGroup ? '<span class="fact">并行 <b>' + esc(r.parallelGroup) + '</b></span>' : '')) +\r
    '</div>' +\r
    '<div class="card-foot"><span class="endpoint">' + esc(r.answerEndpoint) + '</span>' +\r
      '<button class="copy" type="button" onclick="event.stopPropagation();copyRecord(\\'' + esc(r.id) + '\\')">复制摘要</button></div>' +\r
  '</article>';\r
}\r
function renderBoard() {\r
  renderCards();\r
  renderTabs();\r
}\r
function renderDetail() {\r
  const r = allRecords().find(x => x.id === state.selectedId) || filteredRecords()[0];\r
  if (!r) {\r
    document.getElementById('detail').innerHTML = '<div class="placeholder"><b>未选择卡片</b>从中间点一张卡，查看判断、证据和原始字段。</div>';\r
    return;\r
  }\r
  state.selectedId = r.id;\r
  const p = projectById(r.projectId);\r
  const isDecision = r.kind === 'decision';\r
  const isQuestion = r.kind === 'question';\r
  const gs = gateStats(r);\r
  const evidenceList = (r.evidenceRefs || []).map(evidenceById).filter(Boolean);\r
  const missingGates = (r.gates || []).filter(g => g.state === 'missing');\r
  const gateHint = missingGates.length ? '先看：' + missingGates.slice(0, 3).map(g => g.name).join('、') + '；点开“闸门明细”看每段缺什么。' : '八个阶段都有落盘证据。';\r
\r
  const meta = [\r
    ['项目', p.id + ' · ' + p.name],\r
    [isQuestion ? '问题' : '任务', isQuestion ? (r.raw?.id || r.taskId) : r.taskId],\r
    ['来源', r.sourceBotId + (r.role ? ' · ' + r.role : '')],\r
    [isQuestion ? '房间' : '群', p.group + ' · ' + p.members.length + ' 人'],\r
    [isDecision ? '裁决' : '时间', isDecision ? fmtDate(r.decidedAt) + ' · 已定' : fmtDate(r.blockingSince) + '（' + duration(r.blockingSince) + '）'],\r
    isQuestion ? ['回答', '仅' + (r.actions?.answer?.actorLabel || OWNER_LABEL) + '可回答'] : ['默认', r.defaultOption || '—'],\r
    ['依赖', (r.dependsOn || []).length ? r.dependsOn.join('、') : '—'],\r
    ['回跳', r.answerEndpoint]\r
  ].map(x => '<div class="meta-row"><span class="k">' + x[0] + '</span><span class="v">' + esc(x[1]) + '</span></div>').join('');\r
\r
  const canAnswer = isQuestion && Boolean(r.actions?.answer?.allowed);\r
  const canAct = !isDecision && r.kind === 'approval' && r.actions?.approve?.allowed;\r
  const answerHtml = canAnswer\r
    ? '<div class="answer-form">' +\r
      (r.options || []).map(o => {\r
        const type = r.actions?.answer?.multiSelect === true ? 'checkbox' : 'radio';\r
        return '<label class="answer-option"><input type="' + type + '" name="answerPick" data-label="' + esc(o.label) + '">' +\r
          '<span><b>' + esc(o.label) + '</b>' + (o.desc ? '<br>' + esc(o.desc) : '') + '</span></label>';\r
      }).join('') +\r
      '<textarea class="answer-custom" id="answerCustom" maxlength="500" placeholder="也可以补充一句；和选项一起回给 Bot。"></textarea>' +\r
      '<span class="answer-note">回答会以' + esc(OWNER_LABEL) + '的消息回给 Bot；回答后这张问题卡关闭，不能重复提交。</span>' +\r
      '<button class="btn-primary" type="button" onclick="event.stopPropagation();answerQuestion()">提交回答</button>' +\r
      '</div>'\r
    : '';\r
\r
  const optionsHtml = isDecision ? '' : (r.options || []).map(o =>\r
    '<div class="option-row ' + (o.key === r.defaultOption ? 'default' : '') + '"><span class="opt-key">' + esc(o.key) + '</span>' +\r
    '<div><div class="opt-label">' + esc(o.label) + (o.key === r.defaultOption ? '<span class="default-tag">默认</span>' : '') + '</div>' +\r
    '<div class="opt-desc">' + esc(o.desc) + '</div></div></div>'\r
  ).join('');\r
\r
  const gates = (r.gates || []).map(g => {\r
    let note = g.note || '';\r
    if (g.evidenceId) {\r
      const ev = evidenceById(g.evidenceId);\r
      if (ev) note = '<span class="ev-link">' + esc(ev.id) + '</span> · ' + note;\r
    }\r
    return '<div class="gate-row ' + g.state + '"><span class="gate-dot"></span><span class="gate-name">' + esc(g.name) + '</span><span class="gate-note">' + note + '</span></div>';\r
  }).join('');\r
\r
  const evHtml = evidenceList.length ? evidenceList.map(e =>\r
    '<div class="evidence-card"><div class="ev-top"><span class="ev-type">' + esc(e.type) + '</span><span class="ev-id">' + esc(e.id) + '</span>' +\r
    (e.reviewVerdict ? '<span class="ev-verdict">' + esc(e.reviewVerdict) + '</span>' : '') + '</div>' +\r
    '<div class="ev-ref">' + esc(e.ref) + '</div>' +\r
    '<div class="ev-meta">sha256 ' + sha12(e.sha256) + ' · ' + fmtDate(e.capturedAt) + (e.reviewerModel ? ' · 复审 ' + esc(e.reviewerModel) : '') + '</div></div>'\r
  ).join('') : '<div class="gate-row missing"><span class="gate-dot"></span><span class="gate-name">无证据</span><span class="gate-note">这张卡没有 evidenceRefs；阶段标红。</span></div>';\r
\r
  const refs = [\r
    ['合同', r.contractRef || '—'], ['规划', r.planRef || '—'], ['查重', r.dedupeRef || '—'],\r
    ['能力', r.capabilityRef || '—'], ['预审', r.preReviewRef || '—'], ['复审', r.reviewRef || '—']\r
  ].map(x => '<div class="ref-row"><b>' + x[0] + '</b><span>' + esc(x[1]) + '</span></div>').join('');\r
\r
  document.getElementById('detail').innerHTML =\r
    '<div class="detail-eyebrow"><span class="kind ' + KIND_CLASS[r.kind] + '">' + KIND_LABEL[r.kind] + '</span><span class="proj-tag">' + esc(p.id) + '</span>' +\r
    (isDecision ? '<span class="mini-chip ok">已裁决</span>' : isQuestion ? '<span class="mini-chip warn">待回答</span>' : (gs.missing ? '<span class="mini-chip red">缺证据 ' + gs.missing + ' 阶段</span>' : '<span class="mini-chip ok">证据齐</span>')) + '</div>' +\r
    '<h2 class="detail-title">' + esc(r.title) + '</h2>' +\r
    '<p class="detail-sub">' + esc(isDecision ? p.group + ' · ' + r.decisionKey : r.detail) + '</p>' +\r
    '<div class="detail-badges"><span class="mini-chip ' + (r.weight === 'heavy' ? 'warn' : '') + '">' + esc(r.weight) + '</span>' +\r
      '<span class="mini-chip">' + esc(GATE_LABEL[r.gateStatus] || r.gateStatus) + '</span>' +\r
      (r.status === 'open' ? '<span class="mini-chip purple">open</span>' : '') +\r
      (isQuestion ? '<span class="mini-chip">多选 ' + (r.actions?.answer?.multiSelect === true ? '是' : '否') + '</span>' : '<span class="mini-chip">证据 ' + (r.evidenceRefs || []).length + '</span>') + '</div>' +\r
    (isDecision || isQuestion ? '' : '<div class="verdict ' + (gs.missing ? '' : 'ok') + '"><div class="verdict-top"><b>' + gs.pass + '/' + gs.total + ' 通过</b><span>' + (gs.missing ? '缺 ' + gs.missing + ' 个阶段' : '证据链完整') + '</span></div><p>' + esc(gateHint) + '</p></div>') +\r
    '<div class="meta-grid">' + meta + '</div>' +\r
    (isDecision\r
      ? '<div class="sec-head">裁决内容<span>同 key 只留一条 active</span></div><div class="decision-value">' + esc(r.value) + '</div>'\r
      : isQuestion\r
        ? '<div class="sec-head">回答<span>仅' + esc(OWNER_LABEL) + '可提交</span></div><div class="option-list">' + (canAnswer ? answerHtml : optionsHtml) + '</div>'\r
        : '<div class="sec-head">选项与默认<span>审批卡</span></div><div class="option-list">' + optionsHtml + '</div>') +\r
    (isDecision || isQuestion ? '' : '<details class="fold"><summary>闸门明细<span>' + gs.pass + '/' + gs.total + ' 通过 · ' + gs.missing + ' 缺证据</span></summary><div class="gate-list">' + gates + '</div></details>') +\r
    (isQuestion ? '' : '<details class="fold" open><summary>证据<span>sha256 前 12 位</span></summary>' + evHtml + '</details>') +\r
    '<details class="fold"><summary>引用<span>contract / plan / dedupe / capability</span></summary><div class="ref-list">' + refs + '</div></details>' +\r
    '<details class="fold"><summary>原始字段<span>核对用</span></summary><pre class="raw">' + esc(JSON.stringify(r, null, 2)) + '</pre></details>' +\r
    '<div class="ins-actions">' +\r
      (canAnswer\r
        ? ''\r
        : canAct\r
          ? '<div class="review-form"><label class="review-help" for="decisionNote">审批意见</label>' +\r
            '<textarea class="review-input" id="decisionNote" maxlength="500" placeholder="通过可留空；打回必须写清缺什么、补什么。"></textarea>' +\r
            '<span class="review-help">打回原因会写入 task.review.reason 和审计；通过备注可选。</span></div>' +\r
            '<button class="btn-ok" type="button" onclick="event.stopPropagation();act(\\'approve\\')">通过</button>' +\r
            '<button class="btn-danger" type="button" onclick="event.stopPropagation();act(\\'reject\\')">打回</button>'\r
          : (isDecision ? '' : (r.kind === 'approval' ? '<span class="mini-chip">只读 · 不可写回</span>' : '<span class="mini-chip">只读 · 仅' + esc(OWNER_LABEL) + '可回答</span>'))) +\r
      '<button class="btn-primary" type="button" onclick="copyRecord(\\'' + esc(r.id) + '\\')">复制摘要</button>' +\r
      '<span class="action-note">' + (isQuestion\r
        ? (canAnswer ? '提交后只关闭这张问题卡，不写任务状态；回答走 DSH 的 answer-question 通道。' : '只读：只有' + esc(OWNER_LABEL) + '能回答；回答入口不会发给 Bot。')\r
        : (DATA.meta.writeEnabled\r
          ? '写回前会备份 state.json、校验 revision、写 9 字段审计；桌面端占用 state.lock 时会被拒绝。'\r
          : '只读展示：没有回答入口、没有通过按钮、没有写回 DSH。真实回答仍需回原群或原 Bot。')) + '</span>' +\r
    '</div>';\r
}\r
function renderAll() {\r
  applyMode();\r
  renderProjectSelect();\r
  renderSidebar();\r
  renderHead();\r
  renderNotice();\r
  renderTabs();\r
  renderBoard();\r
  renderDetail();\r
  renderRegistry();\r
  document.getElementById('weightFilter').value = state.weight;\r
  document.getElementById('gateFilter').value = state.gate;\r
  document.getElementById('searchInput').value = state.q;\r
  syncInspector();\r
}\r
window.addEventListener('resize', syncInspector);\r
renderAll();\r
<\/script>\r
</body>\r
</html>\r
`;
var guli_template_default = template;

// src/guli-client/panel.js
var import_react = require("react");
var PANEL_ID = "guli-control";
var frameStyle = {
  width: "100%",
  height: "100%",
  minHeight: 0,
  border: 0,
  display: "block",
  background: "#f6f7f8"
};
var shellStyle = {
  width: "100%",
  height: "100%",
  minHeight: 0,
  display: "flex",
  alignItems: "center",
  justifyContent: "center",
  background: "#f6f7f8",
  color: "#5d626b",
  font: "400 13px/1.7 -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Microsoft YaHei', sans-serif"
};
var cardStyle = {
  maxWidth: 520,
  padding: "22px 24px",
  border: "1px solid #e3e5e8",
  borderRadius: 12,
  background: "#fff",
  boxShadow: "0 1px 2px rgba(0,0,0,.04)"
};
function Loading() {
  return (0, import_react.createElement)(
    "div",
    { style: shellStyle },
    (0, import_react.createElement)(
      "div",
      { style: cardStyle },
      (0, import_react.createElement)("div", { style: { fontSize: 11, letterSpacing: ".12em", color: "#8a9099", textTransform: "uppercase" } }, "谷粒面板"),
      (0, import_react.createElement)("div", { style: { marginTop: 8, fontSize: 18, fontWeight: 700, color: "#1f2328" } }, "正在读取真实状态"),
      (0, import_react.createElement)("div", { style: { marginTop: 6 } }, "读取 state.json、项目注册表和卡片；不会自动提交。")
    )
  );
}
function Failed({ message }) {
  return (0, import_react.createElement)(
    "div",
    { style: shellStyle },
    (0, import_react.createElement)(
      "div",
      { style: { ...cardStyle, borderColor: "#efc9c5" } },
      (0, import_react.createElement)("div", { style: { fontSize: 11, letterSpacing: ".12em", color: "#a33d33", textTransform: "uppercase" } }, "谷粒面板"),
      (0, import_react.createElement)("div", { style: { marginTop: 8, fontSize: 18, fontWeight: 700, color: "#1f2328" } }, "真实状态读不出来"),
      (0, import_react.createElement)("div", { style: { marginTop: 8, color: "#7d3a33" } }, message),
      (0, import_react.createElement)(
        "div",
        { style: { marginTop: 12, padding: "10px 12px", borderRadius: 8, background: "#fbf3f2", color: "#8d514a", fontSize: 12 } },
        "检查 state.json 和 guli-projects.json 是否存在、是否为合法 JSON。P1.1 不会自动创建或修复注册表。"
      )
    )
  );
}
function renderTemplate(snapshot) {
  return guli_template_default.replace("__GULI_SNAPSHOT__", JSON.stringify(snapshot).replace(/</g, "\\u003c").replace(/\u2028/g, "\\u2028").replace(/\u2029/g, "\\u2029"));
}
async function readSnapshot() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 12e3);
  try {
    const response = await fetch("api/guli-control/snapshot", {
      method: "GET",
      credentials: "same-origin",
      cache: "no-store",
      headers: { accept: "application/json" },
      signal: controller.signal
    });
    const body = await response.json().catch(() => null);
    if (!response.ok) {
      const message = body?.error?.message ?? `HTTP ${response.status}`;
      throw Object.assign(new Error(message), { code: body?.error?.code ?? `HTTP_${response.status}` });
    }
    return body;
  } finally {
    clearTimeout(timer);
  }
}
async function postAction(payload) {
  return postJson("api/guli-control/actions", payload);
}
async function postRegistry(payload) {
  return postJson("api/guli-control/registry", payload);
}
async function postAnswer(payload) {
  return postJson("api/guli-control/answer", payload);
}
async function postJson(url, payload) {
  const response = await fetch(url, {
    method: "POST",
    credentials: "same-origin",
    cache: "no-store",
    headers: { "content-type": "application/json", accept: "application/json" },
    body: JSON.stringify(payload)
  });
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const error = body?.error ?? { code: `HTTP_${response.status}`, message: `HTTP ${response.status}` };
    throw Object.assign(new Error(error.message), { code: error.code, details: error.details });
  }
  return body;
}
function GuliPanel() {
  const [view, setView] = (0, import_react.useState)({ phase: "loading", message: "" });
  const frameRef = (0, import_react.useRef)(null);
  const aliveRef = (0, import_react.useRef)(true);
  const actionBusyRef = (0, import_react.useRef)(false);
  const refresh = (0, import_react.useCallback)(async (silent = false) => {
    if (!silent) setView({ phase: "loading", message: "" });
    try {
      const snapshot = await readSnapshot();
      if (!aliveRef.current) return;
      setView({ phase: "ready", html: renderTemplate(snapshot) });
    } catch (error) {
      if (!aliveRef.current || error?.name === "AbortError") return;
      setView({ phase: "failed", message: error?.message ?? "未知错误" });
    }
  }, []);
  (0, import_react.useEffect)(() => {
    aliveRef.current = true;
    refresh(false);
    const onMessage = async (event) => {
      const data = event.data;
      const kind = data?.type;
      if (kind !== "guli-control:action" && kind !== "guli-control:answer" && kind !== "guli-control:registry") return;
      const frame = frameRef.current;
      if (!frame || event.source !== frame.contentWindow) return;
      if (actionBusyRef.current) {
        frame.contentWindow?.postMessage({
          type: `${kind}-result`,
          ok: false,
          error: { code: "ACTION_BUSY", message: "上一个操作还没结束" }
        }, "*");
        return;
      }
      actionBusyRef.current = true;
      try {
        const result = kind === "guli-control:action" ? await postAction(data.payload) : kind === "guli-control:answer" ? await postAnswer(data.payload) : await postRegistry(data.payload);
        frame.contentWindow?.postMessage({ type: `${kind}-result`, ok: true, result }, "*");
        window.setTimeout(() => {
          refresh(true).finally(() => {
            actionBusyRef.current = false;
          });
        }, 350);
      } catch (error) {
        frame.contentWindow?.postMessage({
          type: `${kind}-result`,
          ok: false,
          error: { code: error?.code ?? "ACTION_FAILED", message: error?.message ?? "操作失败", details: error?.details ?? null }
        }, "*");
        actionBusyRef.current = false;
      }
    };
    window.addEventListener("message", onMessage);
    return () => {
      aliveRef.current = false;
      window.removeEventListener("message", onMessage);
    };
  }, [refresh]);
  if (view.phase === "loading") return (0, import_react.createElement)(Loading);
  if (view.phase === "failed") return (0, import_react.createElement)(Failed, { message: view.message });
  return (0, import_react.createElement)("iframe", {
    ref: frameRef,
    title: "谷粒面板",
    style: frameStyle,
    srcDoc: view.html
  });
}
function GuliPanelIcon() {
  return (0, import_react.createElement)(
    "svg",
    {
      width: 18,
      height: 18,
      viewBox: "0 0 24 24",
      fill: "none",
      stroke: "currentColor",
      strokeWidth: 1.8,
      strokeLinecap: "round",
      strokeLinejoin: "round",
      "aria-hidden": "true"
    },
    (0, import_react.createElement)("path", { d: "M4 5.5h16M4 12h10M4 18.5h7" }),
    (0, import_react.createElement)("path", { d: "M17.5 16.2l2.2 2.2 4-4.2" })
  );
}

// src/guli-client/index.js
var inject = ["slots"];
function apply(ctx) {
  ctx.effect(() => ctx.slots.inject("sidebar.panellist", () => ctx.slots.register({
    name: "sidebar.panellist",
    id: PANEL_ID,
    order: 600,
    label: () => "谷粒面板"
  }, GuliPanelIcon)), "guli-control: sidebar seat");
  ctx.effect(() => ctx.slots.inject("main", function* () {
    yield ctx.slots.register({
      name: "main",
      key: PANEL_ID
    }, GuliPanel);
  }), "guli-control: main panel");
}
return Object.defineProperty({ ...module.exports }, Symbol.toStringTag, { value: 'Module' })
  },
})
