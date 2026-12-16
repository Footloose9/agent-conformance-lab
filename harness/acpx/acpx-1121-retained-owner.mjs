import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {randomUUID} from 'node:crypto';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
// Usage: node acpx-1121-retained-owner.mjs <client-checkout> <owner-checkout> <baseline|fixed> [evidence-parent]
// Both checkouts must have completed pnpm run build and pnpm run build:test.
// This runner only uses a synthetic local ACP adapter and new isolated session homes.
const [clientPath,ownerPath,expectation,evidenceParent]=process.argv.slice(2);
assert(clientPath && ownerPath && ['baseline','fixed'].includes(expectation),
 'Usage: node acpx-1121-retained-owner.mjs <client-checkout> <owner-checkout> <baseline|fixed> [evidence-parent]');
const accepted=path.resolve(clientPath),ownerCheckout=path.resolve(ownerPath),root=path.resolve(evidenceParent??os.tmpdir());
await fs.mkdir(root,{recursive:true});
const runId=randomUUID();
const imp=(c,r)=>import(pathToFileURL(path.join(c,'dist-test',r)).href);
async function child(args,env,cwd){
 const p=spawn(process.execPath,args,{env,cwd,stdio:['ignore','pipe','pipe'],windowsHide:true});
 let stdout='',stderr='';p.stdout.setEncoding('utf8');p.stderr.setEncoding('utf8');p.stdout.on('data',s=>stdout+=s);p.stderr.on('data',s=>stderr+=s);
 const [code,signal]=await once(p,'close');return {code,signal,stdout,stderr};
}
const fixture=await fs.readFile(path.join(accepted,'dist-test','test','queue-owner-controls.test.js'),'utf8');
const start=fixture.indexOf('const AGENT = `'),end=fixture.indexOf('`;',start+15);
assert(start>=0&&end>start);
let agent=fixture.slice(start+15,end).replaceAll('\\\\n','\\n').replace("id:'model', name:'Model'","id:'llm', name:'Model'").replace("params.configId==='model'","params.configId==='llm'");
assert(agent.includes("id:'llm'")&&agent.includes("params.configId==='llm'"));
const strictAnchor="if(params.configId==='llm')model=params.value;";
assert(agent.includes(strictAnchor));
agent=agent.replace(strictAnchor,"if(params.configId==='llm'){if(!['default-model','smart-model','slow-model'].includes(params.value)){send({id,error:{code:-32602,message:'Unadvertised model selector'}});return;}model=params.value;}");
const resultDir=await fs.mkdtemp(path.join(root,'retained-'));
console.log('EVIDENCE_DIR='+resultDir);
const outcomes=[];
for(const scenario of ['idle','active']){
 const mode='owner';
 const checkout=ownerCheckout;
 const {sendSession}=await imp(checkout,'src/session/execution/queue-owner-runtime.js');
 const {closeSession}=await imp(checkout,'src/session/execution/session-control.js');
 const {resolveSessionRecord,writeSessionRecord}=await imp(checkout,'src/session/persistence.js');
 const {readQueueOwnerRecord,isProcessAlive}=await imp(checkout,'src/session/queue/lease-store.js');
 const {makeSessionRecord,writeSessionRecordFile}=await imp(checkout,'test/runtime-test-helpers.js');
 const {normalizeAgentCommandInput}=await imp(checkout,'src/acp/client-process.js');
 const home=path.join(resultDir,mode+'-'+scenario),cwd=path.join(home,'workspace'),log=path.join(home,'wire.jsonl'),script=path.join(home,'agent.mjs');
 await fs.mkdir(path.join(home,'.acpx'),{recursive:true});await fs.mkdir(cwd,{recursive:true});await fs.writeFile(script,agent);
 const argv=[process.execPath,script,log,path.join(home,'release')],identity=normalizeAgentCommandInput(argv),id='retained-'+runId+'-'+scenario;
 const record=makeSessionRecord({acpxRecordId:id,acpSessionId:'saved-provider',cwd,...identity},{defaultName:false,defaultAcpx:false,resolveCwd:false});
 await fs.writeFile(path.join(home,'.acpx','config.json'),JSON.stringify({agents:{codex:{argv}}}));
 await writeSessionRecordFile(home,record);
 const originalHome=process.env.HOME,originalProfile=process.env.USERPROFILE;
 process.env.HOME=home;process.env.USERPROFILE=home;
 const messages=[],formatter={setContext(){},onAcpMessage(m){messages.push(m)},onError(){},onPermissionEscalation(){},flush(){}};
 const opts={sessionId:id,prompt:[{type:'text',text:'state'}],permissionMode:'deny-all',ttlMs:60000,timeoutMs:15000,queueOwnerArgs:[path.join(checkout,'dist-test','src','cli.js'),'__queue-owner'],outputFormatter:formatter};
 const wire=async()=> (await fs.readFile(log,'utf8')).trim().split('\n').map(JSON.parse);
 let outcome={mode,scenario},failure,held;
 try{
  await sendSession(opts);
  const ownerBefore=await readQueueOwnerRecord(id);assert(ownerBefore);
  let before=await wire();assert.equal(new Set(before.map(x=>x.pid)).size,1);
  if(scenario==='active'){
   held=sendSession({...opts,prompt:[{type:'text',text:'hold'}]}).then(()=>({ok:true}),e=>({ok:false,error:String(e)}));
   const deadline=Date.now()+10000;while(!(await wire()).some(x=>x.method==='session/prompt'&&x.params?.prompt?.[0]?.text==='hold')){if(Date.now()>deadline)throw Error('Active prompt readiness deadline exceeded');await new Promise(r=>setTimeout(r,25));}
   before=await wire();
  }
  const disk=await resolveSessionRecord(id);assert(disk.acpx?.config_options?.some(x=>x.id==='llm'));
  outcome.initial={ownerPid:ownerBefore.pid,ownerGeneration:ownerBefore.ownerGeneration,adapterPid:before[0].pid,catalog:disk.acpx.config_options};
  await fs.writeFile(path.join(home,'before-catalog-removal.json'),JSON.stringify(disk,null,2));
  delete disk.acpx.config_options;delete disk.acpx.available_models;delete disk.acpx.available_model_names;delete disk.acpx.current_model_id;delete disk.acpx.model_control;
  await writeSessionRecord(disk);
  const stripped=await resolveSessionRecord(id);assert(!stripped.acpx?.config_options);
  const runSet=(key,value)=>child([path.join(accepted,'dist-test','src','cli.js'),'--cwd',cwd,'--format','json','codex','set',key,value],{...process.env},cwd);
  const catalogless=await runSet('llm',' smart-model ');
  const after=await wire();const ownerAfter=await readQueueOwnerRecord(id);
  outcome.catalogless={cli:catalogless,wireDelta:after.slice(before.length),ownerAfter};
  console.log(JSON.stringify({mode,scenario,phase:'catalogless',code:catalogless.code,stdout:catalogless.stdout,wireDelta:outcome.catalogless.wireDelta,ownerPid:ownerAfter?.pid}));
  const positive=await runSet('llm','smart-model');
  const afterPositive=await wire();
  outcome.positive={cli:positive,wireDelta:afterPositive.slice(after.length),ownerAfter:await readQueueOwnerRecord(id)};
  console.log(JSON.stringify({mode,scenario,phase:'positive',code:positive.code,stdout:positive.stdout,wireDelta:outcome.positive.wireDelta}));
  const {setSessionConfigOption}=await imp(accepted,'src/session/execution/session-control.js');
  let exact;
  try { const response=await setSessionConfigOption({sessionId:id,configId:'llm',value:' default-model ',timeoutMs:5000,permissionMode:'deny-all'}); exact={ok:true,response:response.response}; }
  catch(e){exact={ok:false,error:String(e),name:e.name,detailCode:e.detailCode};}
  const afterExact=await wire();
  outcome.exact={...exact,wireDelta:afterExact.slice(afterPositive.length)};
  console.log(JSON.stringify({mode,scenario,phase:'exact-programmatic',result:outcome.exact}));
  const opaque=await runSet('effort',' high ');
  const afterOpaque=await wire();
  outcome.opaque={cli:opaque,wireDelta:afterOpaque.slice(afterExact.length)};
  console.log(JSON.stringify({mode,scenario,phase:'opaque',code:opaque.code,wireDelta:outcome.opaque.wireDelta}));
  if(held){await fs.writeFile(path.join(home,'release'),'release');outcome.held=await held;held=undefined;}
  await sendSession(opts);
  outcome.finalWire=await wire();
  outcome.adapterPids=[...new Set(outcome.finalWire.map(x=>x.pid))];
 }catch(e){failure=String(e.stack||e);outcome.failure=failure;console.log(JSON.stringify({mode,failure}));}
 finally{
  if(held){await fs.writeFile(path.join(home,'release'),'release');outcome.held=await held;}
  try{await closeSession(id);outcome.cleanup={owner:await readQueueOwnerRecord(id),adapterPids:outcome.adapterPids?.map(pid=>({pid,alive:isProcessAlive(pid)}))};}
  catch(e){outcome.cleanupError=String(e.stack||e)}
  if(originalHome===undefined)delete process.env.HOME;else process.env.HOME=originalHome;
  if(originalProfile===undefined)delete process.env.USERPROFILE;else process.env.USERPROFILE=originalProfile;
  await fs.writeFile(path.join(home,'evidence.json'),JSON.stringify(outcome,null,2));outcomes.push(outcome);
 }
}
await fs.writeFile(path.join(resultDir,'summary.json'),JSON.stringify(outcomes,null,2));
console.log(JSON.stringify(outcomes.map(o=>({mode:o.mode,scenario:o.scenario,catalogless:o.catalogless?.cli.code,positive:o.positive?.cli.code,adapterPids:o.adapterPids,cleanup:o.cleanup,failure:o.failure,cleanupError:o.cleanupError}))));
const values=phase=>phase.wireDelta.filter(x=>x.method==='session/set_config_option').map(x=>x.params.value);
const failures=[];
function check(label,fn){try{fn()}catch(e){failures.push({label,error:String(e)});}}
for(const o of outcomes){
 check(o.scenario+' lifecycle',()=>{assert(!o.failure&&!o.cleanupError);assert.equal(o.initial.ownerPid,o.catalogless.ownerAfter?.pid);assert.equal(o.initial.ownerGeneration,o.catalogless.ownerAfter?.ownerGeneration);assert.equal(o.adapterPids.length,1);assert(o.cleanup.adapterPids.every(p=>!p.alive));assert.equal(o.cleanup.owner,undefined);if(o.scenario==='active')assert.equal(o.held?.ok,true);});
 check(o.scenario+' catalogless',()=>{if(expectation==='baseline'){assert.equal(o.catalogless.cli.code,1);assert.deepEqual(values(o.catalogless),o.scenario==='idle'?[' smart-model ']:[]);}else{assert.equal(o.catalogless.cli.code,0);assert.deepEqual(values(o.catalogless),['smart-model']);assert.equal(JSON.parse(o.catalogless.cli.stdout).value,'smart-model');}});
 check(o.scenario+' positive',()=>{assert.equal(o.positive.cli.code,0);assert.deepEqual(values(o.positive),['smart-model']);});
 check(o.scenario+' exact setter',()=>{assert.equal(o.exact.ok,false);assert.deepEqual(values(o.exact),[]);});
 check(o.scenario+' opaque',()=>{assert.equal(o.opaque.cli.code,0);assert.deepEqual(values(o.opaque),[' high ']);});
}
const verdict={expectation,checks:outcomes.length*5,failed:failures.length,failures};
await fs.writeFile(path.join(resultDir,'verdict.json'),JSON.stringify(verdict,null,2));
console.log(JSON.stringify(verdict));
if(failures.length)process.exitCode=1;
