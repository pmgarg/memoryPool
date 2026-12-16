'use strict';
const $=id=>document.getElementById(id);
const paths={
 activity:'M2 12h5l3-9 4 18 3-9h5',
 layers:'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
 download:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
 book:'M12 6Q7 3 2 5v15q5-2 10 1 5-3 10-1V5q-5-2-10 1v15',
 plus:'M12 4v16M4 12h16',pause:'M8 5v14m8-14v14',play:'M6 4v16l13-8z',
 search:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0m-2 5 6 6',
 cpu:'M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3',
 ram:'M2 5h20v12H2zM6 9v4m4-4v4m4-4v4m4-4v4M5 17v3m5-3v3m4-3v3m5-3v3',
 waveform:'M3 10v4m4-9v14m5-17v20m5-16v12m4-8v4',
 filter:'M3 5h18M6 12h12M10 19h4',bars:'M3 19V9m5 10V4m5 15v-7m5 7V7',
 box:'M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5m-9 5v10',
 edit:'M4 16L17 3l4 4L8 20l-5 1zM14 6l4 4',
 trash:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
 close:'M5 5l14 14M5 19 19 5',undo:'M4 4v6h6M4 10a8 8 0 1 1 1 7',
 save:'M4 3h12l5 5v13H4zM8 3v6h8V3M8 21v-8h9v8'
};
const icon=(n,s=17)=>`<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[n]}"/></svg>`;
document.querySelectorAll('[data-icon]').forEach(x=>x.insertAdjacentHTML('afterbegin',icon(x.dataset.icon)));
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const colors=['#5b50e5','#078d89','#347ae2','#cd7416'];
const tile=i=>`<span class="tile" style="--tone:${colors[i%4]}">${icon(['waveform','filter','bars','box'][i%4],18)}</span>`;
const bytes=x=>x==null?'—':x>=1048576?(x/1048576).toFixed(2)+' MiB':x>=1024?+(x/1024).toFixed(1)+' KiB':x+' B';
const fmt=x=>x==null?'—':Math.round(x).toLocaleString('en-US');
const pct=x=>x==null?'—':x.toFixed(1)+'%';
const ratio=(x,y)=>y?100*x/y:null;
const meter=(x,peak)=>`<div class="meter"><i style="width:${Math.min(100,+x)}%"></i>${peak!=null?`<b style="left:${+peak}%"></b>`:''}</div>`;
const post=(path,obj)=>fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(obj)});
let cfg,defaults,targets=[],data=[],selected=0,paused=false,busy=false,tab='Overview',timeout,revision=0;
function notice(msg){clearTimeout(timeout);$('toast').textContent=msg;$('toast').hidden=false;timeout=setTimeout(()=>$('toast').hidden=true,5000)}
function plot(values,color,id,large=false){
 const w=large?500:130,h=large?218:46,x=large?43:1,y=large?14:3,base=large?188:43;
 const max=large?Math.max(20,Math.ceil(Math.max(...values)/20)*20):Math.max(...values,1);
 const min=large?0:Math.min(...values)*0.95;
 const xx=i=>x+(w-x-3)*i/Math.max(1,values.length-1);
 const yy=v=>base-(base-y)*(v-min)/(max-min||1);
 const line=values.map((v,i)=>(i?'L':'M')+xx(i).toFixed(1)+' '+yy(v).toFixed(1)).join(' ');
 let grid='';
 if(large){
   for(let i=0;i<=4;i++){
    let v=i*max/4;
    grid+=`<path d="M${x} ${yy(v)}H${w}" stroke="#e7ebf3" stroke-dasharray="4 3"/><text x="0" y="${yy(v)+4}">${v}%</text>`;
    const ago=Math.round((values.length-1)*(1-i/4));
    grid+=`<text x="${x+(w-x-24)*i/4}" y="210">${i===4?'Now':'−'+ago+'s'}</text>`;
   }
 }
 return `<svg class="${large?'chart':'spark'}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" fill="#78849b" font-size="11" aria-hidden="true"><defs><linearGradient id="${id}" x1="0" x2="0" y1="0" y2="1"><stop stop-color="${color}" stop-opacity=".22"/><stop offset="1" stop-color="${color}" stop-opacity=".015"/></linearGradient></defs>${grid}${line?`<path d="${line} V${base} H${x} Z" fill="url(#${id})"/><path d="${line}" stroke="${color}" stroke-width="2" vector-effect="non-scaling-stroke" stroke-linejoin="round" fill="none"/>`:''}</svg>`;
}
function renderSummary(){
 const ok=data.filter(v=>v?.pid);
 $('status').innerHTML=`<span class="dot ${paused||!ok.length?'off':''}"></span><span class="${paused?'':'live'}">${paused?'Paused':ok.length+' connected'}</span> · ${targets.length} processes · 1s refresh`;
 $('count').textContent=targets.length;
 $('pause').innerHTML=paused?icon('play')+'Resume':icon('pause')+'Pause';
 const n=ok.length?Math.min(...ok.map(v=>v.history.length)):0;
 const hist=Array.from({length:n},(_,i)=>{
   const pts=ok.map(v=>v.history.at(i-n)),sum=k=>pts.reduce((s,p)=>s+(p[k]||0),0);
   return [pts.some(p=>p.cpu!=null)?sum('cpu'):null,pts.some(p=>p.rss!=null)?sum('rss'):null,ratio(sum('used'),sum('total')),pts.some(p=>p.rate!=null)?sum('rate'):null,sum('count'),sum('total')];
 });
 const [cpu,rss,usage,rate,blocks,total]=hist.at(-1)||[];
 const cards=[
  ['cpu','Total CPU',cpu?.toFixed(1),'%','100% = one core'],
  ['ram','Resident memory',rss!=null?(rss/1048576).toFixed(1):null,'MiB','Combined RSS'],
  ['layers','Pool utilization',usage?.toFixed(1),'%',total?fmt(blocks)+' blocks in use':'No pool data'],
  ['activity','Heap allocations',rate!=null?fmt(rate):null,'/s','malloc + new']
 ];
 $('summary').innerHTML=cards.map(([ic,name,v,unit,sub],i)=>`<div class="metric" style="--tone:${colors[i]}"><div class="metricTitle">${icon(ic,18)}${name}</div><div class="big">${v??'—'}<small>${v!=null?unit:''}</small></div><div class="sub">${sub}</div>${v!=null?plot(hist.map(s=>s[i]||0),colors[i],'g'+i):''}</div>`).join('');
}
const endpoint=t=>esc(t.ip+':'+t.port);
function renderRows(){
 const q=$('filter').value.trim().toLowerCase();
 $('rows').innerHTML=targets.map((t,i)=>{
  const v=data[i]||{},p=v.history?.at(-1),u=ratio(p?.used,p?.total);
  if(![t.name,t.ip,t.port,v.pid].join(' ').toLowerCase().includes(q))return '';
  return `<tr data-row="${i}" tabindex="0" class="${selected===i?'chosen':''}"><td><div class="name">${tile(i)}${esc(t.name)}<span class="dot ${v.pid?'':'off'}"></span></div></td><td class="mono">${endpoint(t)}${t.jump?' · SSH':''}</td><td class="mono">${esc(v.pid||'—')}</td><td>${pct(v.cpu)}</td><td>${bytes(v.rss)}</td><td>${u!=null?`<div class="line">${meter(u)}${pct(u)}</div>`:'—'}</td><td>${v.rates?fmt(p?.rate):'—'}</td><td><button class="icon plain" data-edit="${i}" aria-label="Edit ${esc(t.name)}">${icon('edit',16)}</button></td></tr>`;
 }).join('')||'<tr><td colspan="8" class="empty">No matching processes</td></tr>';
}
const table=(headers,rows,cls='')=>`<div class="scroll ${cls}"><table><thead><tr>${headers.map(h=>'<th>'+h+'</th>').join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
const empty=msg=>`<div class="empty">${esc(msg)}</div>`;
function detail(){
 const v=data[selected]||{},t=targets[selected];
 $('detail').hidden=!t;
 if(!t)return;
 $('detailbar').innerHTML=`<h2>${tile(selected)}${esc(t.name)}</h2><span class="mono">${endpoint(t)}</span><span class="chip push">${v.pid?'PID '+esc(v.pid):'Offline'}</span>`;
 $('tabs').innerHTML=['Overview','Threads','Memory','Allocation trace'].map(k=>`<button class="${tab===k?'selected':''}">${k}</button>`).join('');
 let content='',c=v.classes||[];
 if(!v.pid)content=empty(v.error||'Connecting…');
 else if(tab==='Overview'){
  const rows=c.map(s=>[bytes(s.size),fmt(s.used)+' / '+fmt(s.count),`<div class="line">${meter(ratio(s.used,s.count),ratio(s.peak,s.count))}${pct(ratio(s.used,s.count))}</div>`,pct(ratio(s.peak,s.count)),fmt(s.misses)]);
  content=`<div class="split"><div><h3 class="line">Pool classes <span class="key">${bytes(v.history.at(-1).total)} capacity</span></h3>${rows.length?table(['Block','In use','Utilization','Peak','Misses'],rows):empty('Pool reporting unavailable')}</div><div><h3 class="line">CPU usage <span class="key">${pct(v.cpu)} · Last ${v.history.length} samples</span></h3>${v.threads?plot(v.history.map(x=>x.cpu||0),colors[0],'cpuplot',true):empty('CPU profiling disabled')}</div></div>`;
 }else if(tab==='Threads'){
  content=v.threads?table(['Thread','TID','CPU usage','Share of one core'],v.threads.map(s=>[esc(s.name),esc(s.tid),pct(s.cpu),meter(s.cpu)]))+(v.threads_truncated?empty('Showing first 256 threads'):''):empty('CPU profiling disabled');
 }else if(tab==='Memory'){
  content=v.rates?`<div class="split"><div><h3>Memory footprint</h3>${table(['Measurement','Size'],[['Resident set',bytes(v.rss)],['glibc heap estimate',bytes(v.heap)],['Static (.data + .bss)',bytes(v.data==null?null:v.data+v.bss)],['Pool capacity',bytes(v.history.at(-1).total)]])}<p>These measurements overlap. Static sections cover the main executable only.</p></div><div><h3>Heap activity</h3>${table(['Function','Calls / second'],Object.entries(v.rates).map(([k,r])=>[esc(k),fmt(r)]))}</div></div>`:empty('Memory profiling disabled');
 }else{
  const records=[...(v.active||[]),...(v.recent||[])];
  content=v.active?`<div class="pad"><div class="line"><b>Outstanding and recently returned blocks</b><button id="records" class="push">${icon("download")}Export all records</button></div><p>Up to 12 oldest outstanding and 6 most recent returns per class. Times are milliseconds since system boot, excluding suspend. A long lifetime alone does not establish a leak.</p></div>`+table(['ID','State','Class','Slot','Tag','Requested','Allocated (ms)','Freed (ms)','Age / duration'],records.map(r=>['#'+esc(r.id),r.freed_ms?'Returned':'<span class="live">Active</span>',bytes(c[r.class]?.size),fmt(r.slot),fmt(r.tag),bytes(r.bytes),fmt(r.born_ms),r.freed_ms?fmt(r.freed_ms):'—',fmt(Math.max(0,(r.freed_ms||v.time_ms)-r.born_ms))+' ms']),'trace'):empty('Enable allocation tracing and pool metrics');
 }
 const old=$('content').querySelector('.trace');
 $('content').innerHTML=content;
 const next=$('content').querySelector('.trace');
 if(next&&old){next.scrollTop=old.scrollTop;next.scrollLeft=old.scrollLeft}
}
function render(){renderSummary();renderRows();detail()}
async function poll(){
 if(paused||busy||$('live').hidden)return;
 busy=true;
 const rev=revision;
 try{
  const res=await post('sample',targets);
  if(!res.ok)throw Error();
  const incoming=await res.json();
  if(rev===revision&&!paused){data=incoming;render()}
 }catch(e){data=[];render();$('status').textContent='Portal unavailable · retrying'}
 finally{busy=false}
}
$('filter').oninput=renderRows;
$('pause').onclick=()=>{paused=!paused;renderSummary();poll()};
$('rows').onclick=e=>{
 const edit=e.target.closest('[data-edit]'),row=e.target.closest('[data-row]');
 if(edit)return editTarget(+edit.dataset.edit);
 if(row){selected=+row.dataset.row;renderRows();detail()}
};
$('rows').onkeydown=e=>{if(e.key==='Enter'&&e.target.matches('tr'))e.target.click()};
$('tabs').onclick=e=>{if(e.target.matches('button')){tab=e.target.textContent;detail()}};
function modal(title,body){
 $('dialogBody').innerHTML=`<div class="bar"><h2>${title}</h2><button class="icon plain push" id="close" aria-label="Close">${icon('close')}</button></div><div class="pad">${body}</div>`;
 $('close').onclick=()=>$('modal').close();
 $('modal').showModal();
}
$('add').onclick=()=>editTarget(-1);
function editTarget(i){
 const t=targets[i]||{ip:'127.0.0.1',port:9411+targets.length};
 modal(i<0?'Add process':'Edit process',`<form id="targetForm">
 <label>Process name<input id="name" required maxlength="48" value="${esc(t.name)}" placeholder="Signal processor"></label>
 <div class="pair"><label>Board IPv4<input id="ip" required value="${esc(t.ip)}"></label><label>Probe port<input id="remote" type="number" min="1" max="65535" required value="${t.port}"></label></div>
 <div class="pair"><label>SSH jump host (optional)<input id="jump" placeholder="user@gateway" value="${esc(t.jump)}"></label><label>Board SSH user<input id="user" value="${esc(t.user)}"></label></div>
 <p>Approve the route in targets.json on the portal host. SSH uses the host’s keys and known hosts.</p><pre id="route"></pre><p id="problem" class="error"></p>
 <div class="toolbar">${i<0?'':'<button type="button" class="error" id="remove">Remove process</button>'}<button class="purple">${i<0?'Add process':'Save changes'}</button></div></form>`);
 const values=()=>({name:$('name').value.trim(),ip:$('ip').value.trim(),port:+$('remote').value,jump:$('jump').value.trim(),user:$('user').value.trim()});
 const show=()=>{const {ip,port,jump,user}=values();$('route').textContent=jump?'tunnels → '+JSON.stringify({ip,port,jump,user,local:19411+Math.max(0,i<0?targets.length:i)}):'direct → "'+ip+':'+port+'"'};
 $('targetForm').oninput=show;show();
 function changed(){
  localStorage.strataTargets=JSON.stringify(targets);revision++;data=[];paused=false;
  $('modal').close();$('filter').value='';render();poll();
 }
 if(i>=0)$('remove').onclick=()=>{targets.splice(i,1);selected=0;changed()};
 $('targetForm').onsubmit=async e=>{
  e.preventDefault();const val=values();
  if(!val.name||val.jump&&!val.user){$('problem').textContent='Enter a name and a board user for SSH.';return}
  if(i<0&&targets.length>=32){$('problem').textContent='Maximum of 32 processes';return}
  try{
   const res=await post('sample',[val]);if(!res.ok)throw Error(await res.json());
   const [reading]=await res.json();
   if(reading.error?.startsWith('Approve'))throw Error(reading.error);
   if(targets.some((x,k)=>k!==i&&x.ip===val.ip&&x.port===val.port&&(x.jump||'')===val.jump))throw Error('This endpoint is already in the monitor.');
   selected=i<0?targets.length:i;targets[selected]=val;changed();
  }catch(e){$('problem').textContent=e.message}
 };
}
$('content').onclick=async e=>{
 if(!e.target.closest('#records'))return;
 const t=targets[selected],pid=data[selected].pid;
 try{
  const res=await post('records',t);
  if(!res.ok)throw Error(await res.json());
  const a=document.createElement('a');a.href=URL.createObjectURL(await res.blob());a.download='strata-trace-'+pid+'.json';a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),5000);
 }catch(e){notice(e.message)}
};
const features=[
 ['trace','Allocation tracing','Record IDs, tags, timestamps and release history.'],
 ['pool','Pool metrics','Sample class utilization, peaks and misses.'],
 ['cpu','CPU profiler','Measure process and thread CPU usage.'],
 ['memory','Memory profiler','Measure RSS, heap, static data and call rates.'],
 ['live','Live HTTP API','Serve snapshots once a second. When off, enabled profilers write JSON to stderr.']
];
function update(){
 let sum=0,count=0;
 cfg.classes.forEach(([b,n],i)=>{sum+=b*n;count+=n;$('size'+i).textContent=bytes(b*n)});
 $('budget').innerHTML=`<h3 class="line">${bytes(sum)} static payload <span class="key">${fmt(count)} blocks · ${cfg.classes.length} classes</span></h3><div style="display:flex;height:10px;overflow:hidden;border-radius:6px">${cfg.classes.map(([b,n],i)=>`<i style="width:${100*b*n/sum}%;background:${colors[i%4]}"></i>`).join('')}</div><p>Metadata and alignment overhead are additional.</p>`;
 $('network').hidden=!cfg.live; $('historyLabel').hidden=!cfg.trace;
 $('package').innerHTML='<code>libstrata.a</code> · C11 static pool<br><code>strata.hpp</code> · C++17 PMR adapter<br>'+(cfg.pool||cfg.memory||cfg.cpu?'<code>libstrata_probe.so</code> · Optional profiler<br>':'')+(cfg.live?'<code>strata.ini</code> · Network configuration<br>':'')+'<p>Includes source, Makefile, profile and C / C++ examples.</p>';
}
function editor(){
 $('editor').innerHTML=cfg.classes.map(([b,n],i)=>`<tr><td><input type="number" min="1" aria-label="Block size ${i+1}" value="${b}" data-i="${i}" data-k="0"></td><td><input type="number" min="1" aria-label="Block count ${i+1}" value="${n}" data-i="${i}" data-k="1"></td><td id="size${i}"></td><td><button class="plain icon" data-delete="${i}" aria-label="Remove class ${i+1}">${icon('trash')}</button></td></tr>`).join('');
 $('features').innerHTML=features.map(([k,h,p])=>`<label class="feature"><span>${h}<p>${p}</p></span><input type="checkbox" id="${'f'+k}" ${cfg[k]?'checked':''}></label>`).join('');
 for(const k of ['target','alignment','bind','port','history']){
  $(k).value=cfg[k];$(k).oninput=()=>{cfg[k]=['alignment','port','history'].includes(k)?+$(k).value:$(k).value;update()};
 }
 update();
}
$('editor').oninput=e=>{const {i,k}=e.target.dataset;cfg.classes[i][k]=+e.target.value;update()};
$('editor').onclick=e=>{
 const btn=e.target.closest('button');
 if(!btn)return;
 if(cfg.classes.length===1)return notice('Keep at least one class.');
 cfg.classes.splice(+btn.dataset.delete,1);editor();
};
$('features').onchange=e=>{
 const k=e.target.id.slice(1);
 cfg[k]=e.target.checked;
 if(cfg.live&&!(cfg.pool||cfg.memory||cfg.cpu)){
  if(k==='live')cfg.pool=true;else cfg.live=false;
 }
 editor();
};
$('newclass').onclick=()=>{
 if(cfg.classes.length>=24)return notice('Limit of 24 classes');
 cfg.classes.push([Math.max(...cfg.classes.map(r=>r[0]))*2,16]);editor();
 $('editor').lastElementChild.querySelector('input').select();
};
$('reset').onclick=()=>{cfg=structuredClone(defaults);editor()};
$('release').onclick=()=>{for(const [k] of features)cfg[k]=false;editor()};
function validate(){
 const list=cfg.classes.map(row=>row[0]);
 if(list.some(x=>x%cfg.alignment)||cfg.classes.flat().some(x=>!Number.isSafeInteger(x)||x<=0))throw Error('Use positive integer counts and sizes divisible by '+cfg.alignment+'.');
 if(new Set(list).size!==list.length)throw Error('Class sizes must be unique.');
 if(cfg.classes.reduce((a,[b,n])=>a+b*n,0)>536870912||cfg.classes.reduce((a,[b,n])=>a+n,0)>262144)throw Error('Limit is 512 MiB and 262,144 slots.');
 if(!Number.isInteger(cfg.port)||cfg.port<1||cfg.port>65535||cfg.bind.split('.').length!==4||cfg.bind.split('.').some(v=>String(+v)!==v||!Number.isInteger(+v)||+v<0||+v>255))throw Error('Enter a valid IPv4 address and port.');
}
function save(){
 validate();cfg.classes.sort((a,b)=>a[0]-b[0]);localStorage.strataProfile=JSON.stringify(cfg);editor();
}
$('save').onclick=()=>{try{save();notice('Profile saved in this browser. Generate SDK to download the updated files.')}catch(e){notice(e.message)}};
function page(design){
 $('advisor').classList.remove('selected');$('analysis').hidden=true;
 $('live').hidden=design;$('design').hidden=!design;
 $('monitor').classList.toggle('selected',!design);$('designer').classList.toggle('selected',design);
 if(!design)poll();
}
$('monitor').onclick=()=>page(false);$('designer').onclick=()=>page(true);
$('generate').onclick=$('export').onclick=()=>{
 try{validate()}catch(e){page(true);notice(e.message);return}
 modal('Generate SDK',`<h3>${cfg.classes.length} memory classes · ${bytes(cfg.classes.reduce((s,[b,n])=>s+b*n,0))}</h3><p>${features.filter(([k])=>cfg[k]).map(x=>x[1]).join(' · ')||'Pool only · No probe or tracing'}</p>
 <label>Linux target<select id="arch"><option value="x86_64">x86-64</option><option value="aarch64">AArch64</option></select></label><p>Builds a ZIP with the selected libraries, headers, source and examples. If the compiler is missing, the ZIP includes source only.</p><p class="error" id="buildError"></p>
 <div class="toolbar"><button id="change">Edit profile</button><button id="build" class="purple">${icon('download')}Build &amp; download</button></div>`);
 $('arch').value=cfg.target;
 $('change').onclick=()=>{$('modal').close();page(true)};
 $('build').onclick=async()=>{
  const b=$('build'),err=$('buildError');
  b.disabled=true;b.textContent='Building…';
  try{
   cfg.target=$('arch').value;save();
   const target=cfg.target,res=await post('build',cfg);
   if(!res.ok)throw Error(await res.json());
   const a=document.createElement('a');a.href=URL.createObjectURL(await res.blob());a.download='strata-'+target+(cfg.pool||cfg.cpu||cfg.memory?'-profiling':cfg.trace?'-trace':'-release')+'.zip';a.click();
   setTimeout(()=>URL.revokeObjectURL(a.href),5000);$('modal').close();
   notice(res.headers.get('X-Compiled')==='yes'?'SDK built for '+target:'Source ZIP only. Install the target compiler to build libraries.');
  }catch(e){err.textContent=e.message;b.disabled=false;b.textContent='Try again'}
 };
};
$('guide').onclick=()=>modal('Integration guide',`<h3>1. Generate and extract the SDK</h3><p>Build for your board’s ABI and glibc version. Run make in the extracted directory to rebuild.</p>
<br><h3>2. Initialize once before starting workers</h3><pre>#include "strata.hpp"
#include &lt;vector&gt;
int main() {
    if (st_init()) return 1;
    strata::resource pool;
    std::pmr::vector&lt;float&gt; iq(&amp;pool);
    iq.reserve(16);
}</pre><p>For C, include strata.h and use st_alloc(bytes, alignment) and st_free(ptr).</p>
<br><h3>3. Link the pool and optionally run the probe</h3>
<pre>B=build/${cfg.target}
g++ -std=c++17 -pthread -Iinclude -Wl,-E \\
    app.cpp $B/libstrata.a -o app
STRATA_CONFIG=strata.ini \\
LD_PRELOAD=$PWD/$B/libstrata_probe.so ./app</pre><p>The second command requires profiling. Use a different port per process. For remote access, bind to loopback and configure an SSH route in targets.json.</p>`);
(async()=>{
 const setup=await(await fetch('/api/setup')).json();
 defaults=setup.profile;cfg=structuredClone(defaults);targets=setup.targets;
 try{
  if(localStorage.strataProfile)await loadProfile(JSON.parse(localStorage.strataProfile));
  const saved=JSON.parse(localStorage.strataTargets||'null');
  if(Array.isArray(saved)&&saved.every(t=>t&&typeof t.name==='string'&&typeof t.ip==='string'&&Number.isInteger(t.port)))targets=saved;
 }catch{notice('Saved settings could not be read. Defaults loaded.')}
 configureAdvisor(setup.providers);
 editor();render();poll();setInterval(poll,1000);
})();

function downloadJSON(name,obj){
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([JSON.stringify(obj,null,2)],{type:'application/json'}));
 a.download=name+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}
async function loadProfile(obj){
 const res=await post('profile',obj);
 if(!res.ok)throw Error(await res.json());
 cfg=await res.json();
}
$('loadProfile').onclick=()=>$('profileFile').click();
$('profileFile').onchange=async e=>{
 const f=e.target.files[0];if(!f)return;
 try{
  if(f.size>32768)throw Error('Profile exceeds 32 KiB.');
  await loadProfile(JSON.parse(await f.text()));editor();notice('Profile imported. Review changes before saving.');
 }catch(e){notice(e.message)}
 finally{$('profileFile').value=''}
};
$('saveFile').onclick=()=>{try{validate();downloadJSON('strata-profile',cfg)}catch(e){notice(e.message)}};
const providerNames={rules:'Built-in checks',local:'Offline Qwen',ollama:'Ollama',claude:'Claude CLI',anthropic:'Anthropic',openai:'OpenAI',compatible:'OpenAI-compatible API'};
const startReport=()=>{$('analysisReport').innerHTML=`<article class="pad"><h2>What the advisor checks</h2><p>Analysis uses the latest available process snapshot and up to 60 samples, even when the monitor display is paused.</p>
${[['Pool headroom','Peak occupancy, misses and class capacity'],['CPU activity','Process history and busiest sampled thread'],['Heap activity','Call rates and resident memory change'],['Block lifetime','Outstanding blocks and the oldest observed allocation']].map(([k,h],i)=>`<div class="guideRow">${tile(i)}<div><b>${k}</b><p>${h}</p></div></div>`).join('')}
<p>Model mode selects a diagnostic tool, then ranks reviewed actions against its result. No code, configuration or running process is changed.</p></article>`};
function configureAdvisor(available){
 const select=$('provider');
 select.value=available.local?'local':'rules';
 select.onchange=()=>{
  const k=select.value,remote=['anthropic','openai','claude','compatible'].includes(k);
  $('consent').checked=false;$('consentLabel').hidden=!remote;
  $('secret').value='';$('model').value='';
  $('keyLabel').hidden=!['anthropic','openai','compatible'].includes(k);
  $('secret').placeholder=available.keys[k]?'Host key configured':'For this request only';
  $('urlLabel').hidden=!['ollama','compatible'].includes(k);
  $('url').value=available[k]&&typeof available[k]==='string'?available[k]:'';
  $('modelLabel').hidden=k==='local'||k==='rules';
  $('model').required=!$('modelLabel').hidden;
  $('url').required=!$('urlLabel').hidden;
  $('providerHint').textContent=({
   rules:'Local calculations only. No model service is contacted.',
   local:available.local?'Runs on this portal host through a private socket.':'Install the local model pack and restart with --local-model.',
   ollama:'Enter a locally installed model. The default Ollama URL is http://127.0.0.1:11434.',
   claude:available.claude?'Uses the host CLI session with tools disabled.':'Install and sign in to the Claude CLI on the portal host.',
   compatible:'Approve the exact base URL on the host using STRATA_COMPATIBLE_URL. The model and key are used for this request only.'
  })[k]||'The API key is cleared after submission and excluded from profiles and exports.';
  $('analysisError').textContent='';startReport();
 };
 select.onchange();
 $('advisor').onclick=()=>{
  $('live').hidden=true;$('design').hidden=true;$('analysis').hidden=false;
  for(const k of ['designer','monitor'])$(k).classList.remove('selected');
  $('advisor').classList.add('selected');
  $('subject').innerHTML=targets.map((t,i)=>`<option value="${i}">${esc(t.name)} · ${endpoint(t)}</option>`).join('')||'<option>No process configured</option>';
  $('subject').selectedIndex=selected;
  $('ask').disabled=!targets.length||$('analyze').dataset.running==='yes';
  startReport();
 };
 $('subject').onchange=()=>{selected=+$('subject').value;startReport()};
 $('analyze').onclick=e=>{if(e.target.dataset.ask)$('question').value=e.target.dataset.ask};
 $('analyze').onsubmit=async e=>{
  e.preventDefault();
  const t=targets[selected];if(!t)return;
  const opts={provider:select.value,model:$('model').value.trim(),url:$('url').value.trim(),
   key:$('secret').value,question:$('question').value.trim(),consent:$('consent').checked};
  if(!$('consentLabel').hidden&&!opts.consent){$('analysisError').textContent='Confirm sending this request first.';return}
  $('analysisError').textContent='';$('secret').value='';$('consent').checked=false;
  const form=$('analyze');form.dataset.running='yes';$('ask').textContent='Analyzing…';
  const controls=[...form.querySelectorAll('input,select,button,textarea')];
  controls.forEach(x=>x.disabled=true);
  $('analysisReport').innerHTML='<article class="pad"><h2>Analyzing measurements…</h2><p>Reading the latest sample and checking the selected process.</p></article>';
  try{
   const res=await post('analyze',{target:t,options:opts}),r=await res.json();
   if(!res.ok)throw Error(r);
   const top=r.checks[0];
   $('analysisReport').innerHTML=`<article class="pad"><div class="line"><h2>${esc(t.name)}</h2><button class="push" id="exportReview">${icon('download')}Report</button></div>
   <p>PID ${esc(r.pid)} · ${fmt(r.samples)} samples · ${esc(providerNames[r.engine])}</p>
   ${r.warning?`<p class="error">${esc(r.warning)} Showing built-in checks only.</p>`:''}
   <div class="recommend"><h3>${esc(top.title)}</h3><p>${esc(top.evidence)}</p><b>${esc(r.answer||top.action)}</b></div>
   <p>${r.engine==='rules'?'Rule-based analysis':'Model selected '+esc(r.focus)+' → '+esc(r.decision.replaceAll('_',' '))} · Verify recommendations against your workload.</p></article>
   <article class="pad"><h2>Other measurements</h2>${r.checks.slice(1).map(x=>`<div class="guideRow"><div><b>${esc(x.title)}</b><p>${esc(x.evidence)}</p><p>${esc(x.action)}</p></div></div>`).join('')||'<p>No other metrics enabled.</p>'}</article>`;
   $('exportReview').onclick=()=>downloadJSON('strata-review-'+r.pid,r);
  }catch(err){$('analysisError').textContent=err.message;startReport()}
  finally{form.dataset.running='no';controls.forEach(x=>x.disabled=false);$('ask').textContent='Analyze process'}
 };
}
