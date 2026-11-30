const fs=require('node:fs'),path=require('node:path'),{spawn}=require('node:child_process'),os=require('node:os');
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const url=(process.env.MEDIFLOW_DASHBOARD_URL || 'http://127.0.0.1:8769').replace(/\/$/, '');
const target='C:/Program Files/Google/Chrome/Application/chrome.exe';
const port=18471, dir=fs.mkdtempSync(path.join(os.tmpdir(),'mediflow-dashboard-'));
const browser=spawn(target,['--headless=new','--disable-gpu','--disable-background-networking','--disable-extensions','--no-first-run','--no-proxy-server','--remote-debugging-address=127.0.0.1','--remote-debugging-port='+port,'--user-data-dir='+dir,url],{windowsHide:true,stdio:'ignore'});
let id=0,ws,waiting=new Map(),answers=[];
async function wait(fn,seconds){let end=Date.now()+seconds*1000;let last;while(Date.now()<end){try{let x=await fn();if(x)return x}catch(e){last=e}await sleep(450)}throw Error('대기 시간 초과 '+(last?.message||''))}
async function call(method,params){const key=++id;return new Promise((ok,no)=>{waiting.set(key,{ok,no});ws.send(JSON.stringify({id:key,method,params}))})}
async function js(expression){let r=await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||'browser evaluation failed');return r.result.value}
const state=async()=>await js("fetch('/state').then(r=>r.json()).then(d=>d.state)");
async function trial(c,stop){
 console.log(new Date().toISOString(),c,stop?'STOP':'dry');
 await wait(()=>js("document.getElementById('"+c+"')?.disabled===false"),1800);
 await js("document.getElementById('"+c+"').click()");
 await wait(async()=>{const t=await js("document.getElementById('checkmsg').textContent");if(t.includes('확인 ·'))return true;if(!t.includes('사전점검'))throw Error(t)},120);
 await js("document.getElementById('confirm').click();document.getElementById('go').click()");
 const active=await wait(async()=>{let s=await state();return s.case===c&&s.busy&&s},60);
 if(stop){await wait(async()=>{let s=await state();return s.job===active.job&&s.busy&&s.monitor.step>12},180);await js("document.getElementById('stop').click()")}
 const result=await wait(async()=>{let s=await state();return s.job===active.job&&!s.busy&&s.done&&s},240);
 const observation=await js("fetch('/images').then(r=>r.json()).then(x=>Object.keys(x.images||{}))");
 let row={case:c,stop,job:result.job,passed:result.passed,status:result.status,hold:result.hold,steps:result.steps,summary:result.run,reason:result.reason,preview:observation,exit:result.done.exit};
 answers.push(row);fs.writeFileSync(path.join(__dirname,'ui_results.json'),JSON.stringify(answers,null,2));console.log(JSON.stringify(row));
 if(observation.length!==3||(!stop&&(result.passed!==true||result.status!=='RUN_COMPLETE'))||(stop&&(!result.reason||result.status==='RUN_COMPLETE')))throw Error('검증 실패 '+JSON.stringify(row));
}
(async()=>{let page=await wait(async()=>{let x=await fetch('http://127.0.0.1:'+port+'/json/list').then(r=>r.json());return x.find(p=>p.type==='page'&&p.url.startsWith(url))},45);
 ws=new WebSocket(page.webSocketDebuggerUrl);await new Promise((ok,no)=>{ws.onopen=ok;ws.onerror=no});ws.onmessage=e=>{let r=JSON.parse(e.data);if(r.id&&waiting.has(r.id)){let p=waiting.get(r.id);waiting.delete(r.id);r.error?p.no(Error(r.error.message)):p.ok(r.result)}};
 await wait(()=>js("Boolean(document.getElementById('live'))"),30);
 if(await js("document.getElementById('live')?.checked")!==false)throw Error('기본 dry 모드 확인 실패');
 for(const c of (process.argv.slice(2).length?process.argv.slice(2):['A_red','A_blue','A_green','STOP','B_red','B_green','B_blue','C_red','C_green','C_blue']))await trial(c==='STOP'?'A_red':c,c==='STOP');
})().catch(e=>{console.error(e);process.exitCode=1}).finally(async()=>{if(ws){try{await call('Browser.close',{})}catch{}ws.close()}else browser.kill()});
