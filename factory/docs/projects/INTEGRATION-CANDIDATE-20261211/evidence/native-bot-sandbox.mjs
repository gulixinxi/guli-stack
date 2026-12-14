import assert from 'node:assert/strict';
import {createHash,timingSafeEqual} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {once} from 'node:events';
const nativePath=process.env.GULI_TEST_NATIVE_MCP_MODULE;
if (!nativePath) throw new Error('GULI_TEST_NATIVE_MCP_MODULE required');
const {clientTools,mcpHttpServer,closeServer}=await import(pathToFileURL(nativePath).href);
const token=process.env.GULI_TEST_NATIVE_TOKEN;
if(!token || token.length<24) throw new Error('Use a fresh synthetic token of at least 24 characters');
const hash=s=>createHash('sha256').update(s).digest();
const client={id:'sandbox-only',name:'isolated-workbench',bots:['sandbox-bot'],rooms:['SYNTH-LOCAL']};
const bot={id:'sandbox-bot',name:process.env.GULI_TEST_NATIVE_BOT_NAME || 'sandbox-bot'};
const messages=[];
const room={id:'SYNTH-LOCAL',name:'SYNTH-LOCAL',members:[bot.id]};
let sent=0;
const rt={
 state:{bots:{[bot.id]:bot},rooms:{[room.id]:room}},live:new Map(),
 botOf:key=>key===bot.id ? bot : undefined,
 roomOf:key=>key===room.id ? room : undefined,chatOf: key=>key,isMain:()=>false,
 load:async()=>{},
 chatPage:async()=>({items:[...messages]}),
 mobileEndpoint:async()=>({items:[...messages],running:false}),
 sendUser:async ({sessionId,content})=>{
   if(sessionId!==bot.id && sessionId!==room.id) throw Error('Out of scope');
   const input=content[0].text;
   const match=input.match(/【工单】([A-Za-z0-9_-]{1,80})\s*\/\s*([A-Za-z0-9_-]{1,40})/);
   if(!match || !/(TEST|DEMO|SANDBOX|SBX|SYNTH)/.test(match[1])) throw Error('Synthetic task IDs only');
   const [,task_id,attempt_id]=match;
   const digest=input.match(/(?:sha256|digest|version_digest)\s*[:=：]\s*([a-f0-9]{64})/i)?.[1];
   const release_digest=input.match(/release_digest=([a-f0-9]{64})/i)?.[1];
   const version=Number(input.match(/version=(\d+)/)?.[1] || 0);
   const scope=input.match(/scope=([A-Z_]+)/)?.[1] || 'FOLLOWUP';
   sent++;
   messages.push({kind:'bot',name:bot.name,time:Date.now()+1,text:JSON.stringify({
      task_id,attempt_id,echo:'OK',status:'PASS',result:'synthetic only',
      ...(digest ? {digest,version_digest:digest} : {}),
      ...(release_digest ? {release_digest,version,scope,checks:{synthetic_check:'pass'}} : {})
   })});
   process.stdout.write(JSON.stringify({event:'send',sent,task_id,attempt_id})+'\n');
 }
};
const server=mcpHttpServer({
 authorize:incoming=>timingSafeEqual(hash(incoming),hash(token)) ? client : undefined,
 callFor:who=>clientTools(rt,who,{pollMs:25}),version:'0.3.10-guli.18-test-runtime'
});
server.listen(0,'127.0.0.1');
await once(server,'listening');
const endpoint='http://127.0.0.1:'+server.address().port+'/mcp';
process.stdout.write(JSON.stringify({event:'ready',endpoint})+'\n');
if(process.argv.includes('--self-test')){
 try{
   const call=async(method,params,extra={})=>fetch(endpoint,{method:'POST',headers:{'content-type':'application/json',authorization:'Bearer '+token,...extra},body:JSON.stringify({jsonrpc:'2.0',id:1,method,params})});
   const tool=async(name,args)=> (await (await call('tools/call',{name,arguments:args})).json()).result;
   assert.equal((await call('initialize',{}, {authorization:'Bearer incorrect'})).status,401);
   assert.equal((await call('initialize',{}, {origin:'https://example.invalid'})).status,403);
   assert.equal((await (await call('initialize',{})).json()).result.serverInfo.name,'ds-bot');
   assert.deepEqual((await tool('list_bots',{})).structuredContent.bots.map(b=>b.id),['sandbox-bot']);
   assert.equal((await tool('send_to_bot',{bot:'unknown',text:'【工单】GULI-TEST-NATIVE / A01'})).isError,true);
   assert.equal(sent,0);
   const send=await tool('send_to_bot',{bot:bot.id,text:'【工单】GULI-TEST-NATIVE / A01'});
   assert.equal(send.structuredContent.sent,true);
   const read=await tool('read_chat',{bot:bot.id});
   assert.equal(sent,1);
   const reply=JSON.parse(read.structuredContent.messages.at(-1).text);
   assert.equal(reply.task_id,'GULI-TEST-NATIVE');assert.equal(reply.attempt_id,'A01');
   console.log('PASS native MCP HTTP and scoped tool send/read with fake Bot runtime');
 }finally{await closeServer(server);}
}else{
 process.stdin.resume();
 process.stdin.once('end',async()=>await closeServer(server));
}

