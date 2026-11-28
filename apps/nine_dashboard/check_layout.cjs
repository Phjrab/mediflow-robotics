const fs=require('node:fs'),path=require('node:path');
(async()=>{
 const endpoint='http://127.0.0.1:18471';
 const url=(process.env.MEDIFLOW_DASHBOARD_URL || 'http://127.0.0.1:8769').replace(/\/$/, '')+'/';
 const page=await fetch(endpoint+'/json/new?'+encodeURIComponent(url),{method:'PUT'}).then(r=>r.json());
 const ws=new WebSocket(page.webSocketDebuggerUrl),pending=new Map();let n=0;
 await new Promise((ok,no)=>{ws.onopen=ok;ws.onerror=no});
 ws.onmessage=e=>{let r=JSON.parse(e.data);pending.get(r.id)?.(r.result)};
 function cmd(method,params){let id=++n;return new Promise(ok=>{pending.set(id,ok);ws.send(JSON.stringify({id,method,params}))})}
 await cmd('Emulation.setDeviceMetricsOverride',{width:1366,height:768,deviceScaleFactor:1,mobile:false});
 let has=false;
 for(let i=0;i<120;i++){
  const q=await cmd('Runtime.evaluate',{expression:"Array.from(document.querySelectorAll('.cam img')).filter(x=>x.complete&&x.naturalWidth>0).length===3",returnByValue:true});
  if(q.result.value){has=true;break}
  await new Promise(ok=>setTimeout(ok,650));
 }
 if(!has)throw Error('저장 영상 미리보기 미검증');
 const r=await cmd('Runtime.evaluate',{expression:"({height:document.documentElement.scrollHeight,width:document.documentElement.scrollWidth,buttons:document.querySelectorAll('.tile').length,mode:document.getElementById('live').checked,dialog:document.getElementById('dlg').open})",returnByValue:true});
 console.log(r.result.value);
 if(!r.result.value.dialog){
 const cap=await cmd('Page.captureScreenshot',{format:'png'});
 fs.writeFileSync(path.join(__dirname,'preview.png'),Buffer.from(cap.data,'base64'));
 }
 ws.close();await fetch(endpoint+'/json/close/'+page.id);
})().catch(e=>{console.error(e);process.exitCode=1});
