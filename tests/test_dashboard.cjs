const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('web/index.html','utf8');
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1].replace(/\ninit\(\);/,'');
const baseline=JSON.parse(fs.readFileSync('data/rgr3_snapshot.json','utf8'));
const elements={};
for(const id of ['report','search','limit','meta','status','table','popular','monthly','cards','quality','download'])
 elements[id]={value:'',innerHTML:'',textContent:'',disabled:false};
elements.report.value='popular';elements.limit.value='10';
let fail=false,holdOverdue=false,release;
async function fetch(path){
 if(fail)return {ok:false,status:503};
 if(holdOverdue&&path.endsWith('/overdue'))await new Promise(r=>release=r);
 let body;
 if(path==='/api/overview')body=baseline.overview;
 else if(path==='/api/reports')body=Object.entries(baseline.reports).map(([key,r])=>({key,...r}));
 else if(path==='/api/quality')body={violations:Object.fromEntries(Object.entries(baseline.quality).map(([k,v])=>[k,v.length]))};
 else body={...baseline.reports[path.split('/').pop()],as_of:baseline.as_of};
 return {ok:true,status:200,json:async()=>body};
}
const context=vm.createContext({document:{getElementById:id=>elements[id]},fetch,console});
vm.runInContext(script,context);
let checks=0;function pass(name){console.log('PASS '+(++checks)+': '+name)}
(async()=>{
 await vm.runInContext('init()',context);
 assert.match(elements.status.textContent,/Знайдено: 32\. Показано: 10\./);pass('initial state loaded from API');
 assert.match(elements.cards.innerHTML,/>320</);pass('API overview');
 elements.report.value='overdue';await vm.runInContext('loadReport()',context);
 assert.match(elements.status.textContent,/Знайдено: 70\./);pass('switch to overdue');
 elements.search.value='NO_SUCH_READER';elements.search.oninput();assert.match(elements.table.innerHTML,/записів немає/);pass('empty search');
 elements.report.value='popular';elements.search.value='';await vm.runInContext('loadReport()',context);elements.limit.value='5';elements.limit.onchange();assert.match(elements.status.textContent,/Показано: 5\./);pass('visible row limit');
 elements.search.value='Monte Cristo';elements.search.oninput();let csv=vm.runInContext('csvText()',context);assert.match(csv,/Monte Cristo/);assert.equal(csv.split('\r\n').length,2);pass('CSV exports filtered row');
 elements.search.value='';elements.report.value='unused';await vm.runInContext('loadReport()',context);assert.match(elements.table.innerHTML,/записів немає/);pass('empty SQL result');
 assert.equal(vm.runInContext('escapeHTML("<img onerror=alert(1)>")',context),'&lt;img onerror=alert(1)&gt;');pass('HTML escaping');
 fail=true;elements.report.value='popular';await vm.runInContext('loadReport()',context);assert.match(elements.status.textContent,/HTTP 503/);assert.equal(elements.download.disabled,true);pass('API error disables export');
 fail=false;holdOverdue=true;elements.report.value='overdue';const delayed=vm.runInContext('loadReport()',context);elements.report.value='popular';await vm.runInContext('loadReport()',context);release();await delayed;assert.match(elements.status.textContent,/Знайдено: 32\./);pass('stale async response ignored');
 console.log('PASSED: 10 frontend checks (mock DOM and mocked API; not a browser rendering test).');
})().catch(error=>{console.error(error);process.exitCode=1});
