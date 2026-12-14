(()=>{
if(new URLSearchParams(location.search).get('write')==='1')return
const $=k=>document.getElementById(k),box=$('market'),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const raw='https://raw.githubusercontent.com/wssf14/wssf14.github.io/main/market/'
const api='https://api.github.com/repos/wssf14/wssf14.github.io/contents/market/'
const tabs={daily:'收盘复盘',limits:'涨停归档',leaders:'主线龙头',four:'四日观察'}
let data,dates=[],tab=Object.hasOwn(tabs,location.hash.slice(1))?location.hash.slice(1):'daily',query='',group='',state='',order='',rev=false,seq=0
const valid=d=>/^20\d\d-\d\d-\d\d$/.test(d)
const button=(attr,t)=>'<button type="button" '+attr+'>'+esc(t)+'</button>'
const options=(arr,s)=>arr.map(x=>'<option '+(x===s?'selected':'')+'>'+esc(x)+'</option>').join('')
async function read(url){
 const r=await fetch(url,{cache:'no-store',signal:AbortSignal.timeout(7000),headers:url.startsWith(api)?{Accept:'application/vnd.github.raw+json'}:{}})
 if(!r.ok)throw Error('unavailable')
 return r.json()
}
async function latest(file){
 try{return await read(raw+file+'?v='+Math.floor(Date.now()/60000))}catch{return read(api+file+'?ref=main')}
}
function change(t,g='',s='',move=true){
 tab=t;query='';group=g;state=s;order='';rev=false
 if(data)render()
 if(move){history.replaceState(null,'','#'+tab);box.scrollIntoView({block:'start'})}
}
$('readFour').onclick=()=>change('four')
$('readCycle').onclick=()=>change('leaders')
$('fourOpen').onclick=$('readFour').onclick
$('cycleOpen').onclick=$('readCycle').onclick
async function openDay(d){
 const id=++seq
 try{
  let item=await Promise.any([read('/market/'+d+'.json'),latest(d+'.json')])
  if(id!==seq)return
  if(item.date!==d||item.rows.filter(r=>r.h>0).length!==item.up||new Set(item.rows.map(x=>x.c)).size!==item.rows.length)throw Error('incomplete')
  data=item;change(tab,'','',false)
 }catch{
  if(id!==seq)return
  if(data){$('mdate').value=data.date;$('mmsg').textContent='所选日报暂时不可用，当前仍显示 '+data.date}
  else box.innerHTML='<div class="mhead">日报暂时未加载成功。<button data-retry>重新读取</button></div>'
 }
}
async function start(){
 let cached=await read('/market/archive.json').catch(()=>[])
 dates=cached.filter(valid)
 if(dates.length)await openDay(dates[0])
 let online=await latest('archive.json').catch(()=>null)
 if(Array.isArray(online)){
  dates=[...new Set([...dates,...online.filter(valid)])].sort().reverse()
  if(!data||(data.date===cached[0]&&dates[0]>data.date)){if(dates.length)await openDay(dates[0])}
  else $('mdate').innerHTML=options(dates,data.date)
 }else if(data)$('mmsg').textContent='已读取站内归档，最新日期暂时无法核对。'
 if(!data)box.innerHTML='<div class="mhead">暂时无法读取日报。<button data-retry>重试</button></div>'
}
const pct=(n,d)=>d?(n/d*100).toFixed(2)+'%':'—'
const flag=s=>'<span class="flag '+(/分歧|回封|待核|收缩|风险/.test(s)?'warn':/延续|扩散|反包|再板/.test(s)?'warm':'')+'">'+esc(s)+'</span>'
const pill=(k,s)=>button(k+'="'+esc(s)+'"',s)
const path=(ns,hit=false)=>'<div class="path">'+ns.map((n,i)=>'<span class="'+(n?i===3?'last':'yes':'')+'">'+(hit?n?'板':'·':esc(n))+'</span>').join('')+'</div>'
function render(){
 const d=data,metrics=[['收盘涨停',d.up],['炸板',d.broken],['跌停',d.down],['封板率',pct(d.up,d.up+d.broken)],['连板 / 最高',d.streak+' / '+d.level+'板'],['连板晋级率',pct(d.advanced,d.prev)]]
 const src=(url,n)=>'<a target="_blank" rel="noopener noreferrer" href="'+url+'">'+n+' ↗</a>'
 box.innerHTML='<div class="mhead"><div><h2>收盘手记</h2><small id="mmsg">'+(d.story?'AI 复盘':'规则复盘')+' · 沪深短线观察</small></div><select id="mdate" aria-label="日报日期">'+options(dates,d.date)+'</select></div><div class="mstats">'+metrics.map(([k,v])=>'<div><small>'+k+'</small><b>'+esc(v)+'</b></div>').join('')+'</div><div class="mnav">'+Object.entries(tabs).map(([id,t])=>button('data-tab="'+id+'" aria-pressed="'+(tab===id)+'"',t)).join('')+'</div><div id="mview"></div><div class="mfoot">仅供复盘记录，不构成投资建议。'+src('https://data.10jqka.com.cn/','同花顺')+src('https://www.kanpanba.com/limit/'+d.date,'看盘吧')+src('https://quote.eastmoney.com/ztb/','东方财富')+src('https://gu.qq.com/','腾讯行情')+(d.story?src('https://api3.cls.cn/share/article/2561566?app=&os=android&sv=855','财联社')+src('https://stock.cfi.cn/p20261213000185.html','异动公告'):'')+
 '<details><summary>数据范围和判断方法</summary><p>交易日按上证指数日线选择。按同花顺涨停池建表，与东方财富核对当日与昨日名单，统计范围可能与含 ST 或其他市场的榜单不同。封板率为涨停数除以涨停与炸板之和。连板晋级为前日连板且当日再封板，本期 '+d.advanced+' / '+d.prev+'。四日内共 '+d.counts.reduce((x,y)=>x+y,0)+' 条，去重 '+d.rows.length+' 只，取得 '+d.quoteCount+' 只当日有效行情。</p><p>按最近一次涨停对应的主概念回看四日，每只股票只计一次，副标签用于检索。概念标签不等于已证实的涨停原因。扩散指封板数上升，分歧指封板数下降但仍有连板。高度代表依连板数、首次封板时间排序。中军候选仅指除高度代表外，当日成交额最大的同组封板股。只出现一只时不推定领涨关系。</p><p>反包观察要求前两个交易日至少一次涨停、当日未封板也未炸板、收盘高于开盘与昨收且位于日内振幅上方 30%。再板指四日内断板后重新涨停。回封跟踪指开板至少两次。风险观察包括炸板、跌停、跌幅至少 5%，或跌幅超过 2% 且收在日内下方四分之一。没有可靠行情的项目不推测走势。角色和阶段均为复盘假设，不能由此判断资金真实意图。</p></details></div>'
 const view=$('mview')
 if(tab==='daily'){
  view.innerHTML='<div class="mread">'+(d.story||d.brief).map(([t,p])=>'<div><h3>'+esc(t)+'</h3><p>'+esc(p)+'</p></div>').join('')+'</div><div class="mtools">'+button('data-tab="limits" class="btn"','查看 '+d.up+' 只涨停')+button('data-tab="four" class="btn"','四日观察 · '+d.rows.length+' 只')+button('data-state="反包观察" class="btn"','反包观察 · '+d.rows.filter(r=>r.state==='反包观察').length+' 只')+'</div>'
  return
 }
 if(tab==='leaders'){
  view.innerHTML='<div class="mtools">按最近一次封板的主概念回看 · 点击概念查看个股<small>'+d.dates.map(x=>x.slice(5)).join(' → ')+'</small></div><div class="mt"><table><thead><tr>'+['概念','阶段','四日封板家数','高度代表','中军候选','连板 / 首板','其余梯队'].map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+d.groups.map(g=>{
   let now=d.rows.filter(r=>r.g===g.g&&r.h),a=now[0],other=now.filter(x=>![g.lead,g.mid].includes(x.n)).map(x=>x.n)
   return '<tr><td>'+pill('data-g',g.g)+'</td><td>'+flag(g.stage)+'</td><td>'+path(g.ns)+'</td><td>'+esc(g.lead||'—')+(a?' · '+a.h+'板':'')+'</td><td>'+esc(g.mid||'—')+'</td><td>'+g.k+' / '+(g.ns[3]-g.k)+'</td><td>'+esc(other.slice(0,4).join('、')||'—')+(other.length>4?' 等 '+other.length+' 只':'')+'</td></tr>'
  }).join('')+'</tbody></table></div>'
  return
 }
 const four=tab==='four'
 const subset=d.rows.filter(r=>four||r.h)
 const select=(id,list,val,title)=>'<select aria-label="'+title+'" id="'+id+'"><option value="">'+title+'</option>'+options([...new Set(list)],val)+'</select>'
 view.innerHTML='<div class="mtools"><input id="msearch" aria-label="搜索股票与概念" placeholder="股票名称、代码或题材" value="'+esc(query)+'">'+select('mgroup',subset.map(r=>r.g),group,'全部主概念')+select('mstate',subset.map(r=>r.state),state,'全部观察')+button('data-clear','清空')+'<small id="mcount"></small></div><div id="mextra"></div><div id="mtable"></div>'
 draw()
}
function draw(){
 const d=data,four=tab==='four',a=d.rows.filter(x=>(four||x.h)&&(!group||group===x.g)&&(!state||state===x.state)&&[x.n,x.c,x.g,...x.tags].join(' ').toLowerCase().includes(query.toLowerCase().trim()))
 if(order)a.sort((l,r)=>(rev?-1:1)*(typeof l[order]==='number'?l[order]-r[order]:String(l[order]).localeCompare(String(r[order]))))
 $('mcount').textContent=a.length+' 只 · '+(four?d.dates.map(d=>d.slice(5)).join(' / '):'点表头排序')+' · 点股名看依据'
 const sort=(id,label)=>button('data-sort="'+id+'"',label+(order===id?rev?' ↓':' ↑':' ↕'))
 const th=four?['股票','四日轨迹','观察','主概念 / 标签','当日表现','最近涨停',sort('t','该日换手率')]:['股票','主概念 / 标签',sort('h','连板'),sort('t','换手率'),sort('f','首封'),sort('z','开板次数'),'板块位置','观察']
 $('mtable').innerHTML='<div class="mt"><table><thead><tr>'+th.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+a.map(x=>{
  const name=button('data-code="'+esc(x.c)+'"',x.n)+'<small>'+esc(x.c)+'</small>',theme=pill('data-g',x.g)+'<small>'+esc(x.tags.join(' · '))+'</small>',rate=Number.isFinite(x.t)?x.t.toFixed(2)+'%':'—'
  let cols=four?[name,path(x.path,true),flag(x.state),theme,esc(x.risk||(x.h?x.h+'板':x.strength||'待核')),d.dates[x.path.lastIndexOf(1)].slice(5),rate]:[name,theme,x.h+'板',rate,esc(x.f),esc(x.z),esc(x.role),flag(x.state)]
  return '<tr>'+cols.map(x=>'<td>'+x+'</td>').join('')+'</tr>'
 }).join('')+'</tbody></table>'+(a.length?'':'<div class="mtools">没有符合条件的股票，请调整筛选。</div>')+'</div>'
 $('mextra').innerHTML=''
}
function detail(code){
 const x=data.rows.find(r=>r.c===code),g=data.groups.find(t=>t.g===x.g)
 const reason={'反包观察':'断板后收涨且靠近日内高位。看能否站稳前高，失守当日低点则削弱修复预期。','风险观察':'触板回落或出现弱势收盘。若次日反抽无法收复失地，继续关注回撤风险。','延续观察':'连续封板。关注同概念首板能否晋级，以及回落后的承接。','首板观察':'当日首板。观察是否有同方向的连板股带动晋级。','回封跟踪':'盘中多次打开涨停。观察次日分歧后能否站稳，换手不能单独证明资金意图。','再板确认':'四日内中断后重新封板。留意能否延续，重新封板不等于突破前高。','等待修复':'暂未达到强势修复条件，继续看板块回流和个股收盘位置。','行情待核':'缺少当日有效收盘行情，暂不研判。'}
 $('mextra').innerHTML='<div class="mdetail"><b>'+esc(x.n)+' · '+esc(x.state)+'</b>　'+button('data-hide','收起 ×')+'<p>'+esc(x.g)+' · '+esc(g.stage)+'　'+g.ns.join(' → ')+' 只。'+esc(reason[x.state])+'</p><small>最近封板日 '+data.dates[x.path.lastIndexOf(1)]+' · '+esc(x.f)+' 首封，开板 '+esc(x.z)+' 次 · 当日换手 '+esc(x.t)+'%</small></div>'
}
box.addEventListener('click',e=>{
 let b=e.target.closest('button');if(!b)return
 const v=b.dataset
 if(v.tab)change(v.tab)
 if(v.state)change('four','',v.state)
 if(v.g)change('four',v.g)
 if(v.code)detail(v.code)
 if('hide' in v)$('mextra').innerHTML=''
 if('clear' in v)change(tab)
 if('retry' in v)start()
 if(v.sort){rev=order===v.sort?!rev:v.sort!=='f';order=v.sort;draw()}
})
box.addEventListener('input',e=>{if(e.target.id==='msearch'){query=e.target.value;draw()}})
box.addEventListener('change',e=>{
 const {id,value}=e.target
 if(id==='mdate'&&dates.includes(value))openDay(value)
 if(id==='mgroup'){group=value;draw()}
 if(id==='mstate'){state=value;draw()}
})
window.addEventListener('hashchange',()=>{const k=location.hash.slice(1);if(Object.hasOwn(tabs,k))change(k)})
start().then(()=>{if(Object.hasOwn(tabs,location.hash.slice(1)))box.scrollIntoView()})
})()
