(()=>{
if(new URLSearchParams(location.search).get('write')==='1')return
const $=k=>document.getElementById(k),box=$('market'),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const raw='https://raw.githubusercontent.com/wssf14/wssf14.github.io/main/market/'
const api='https://api.github.com/repos/wssf14/wssf14.github.io/contents/market/'
const legacy={daily:'收盘复盘',plan:'资金与计划',limits:'涨停归档',losses:'跌停归档',leaders:'主线龙头',four:'四日观察'}
const tabs={...legacy,rebound:'反包观察',rotation:'板块周期',five:'五日观察',auction:'竞价预期'}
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
$('readFour').onclick=()=>change('five')
$('readCycle').onclick=()=>change('leaders')
$('fourOpen').onclick=$('readFour').onclick
$('cycleOpen').onclick=$('readCycle').onclick
let vintage=null,simulation=null
async function openDay(d){
 const id=++seq
 try{
  const fpFile='plans/'+d+'.json'
  const future=d<'2026-12-18'?Promise.resolve(null):Promise.any([read('/market/'+fpFile),latest(fpFile)].map(async r=>{
   const item=await r
   if(item?.date!==d||item.version!==1||!item.marks||!item.candidates||item.turnover&&item.turnover.date!==d)throw Error('no aligned plan')
   return item
  })).catch(()=>null)
  const pathLoss='loss/'+d+'.json'
  const loadLoss=Promise.any([read('/market/'+pathLoss),latest(pathLoss)].map(async request=>{
   const report=await request
   if(report?.date!==d||!report.groups||report.analysis!==2||!Array.isArray(report.rows))throw Error('pending')
   return report
  })).catch(()=>null)
  let item=await Promise.any([read('/market/'+d+'.json'),latest(d+'.json')])
  if(id!==seq)return
  if(item.date!==d||item.rows.filter(r=>r.h>0).length!==item.up||new Set(item.rows.map(x=>x.c)).size!==item.rows.length)throw Error('incomplete')
  let replay=null
  if(item.dates.length===5&&!item.rules){
   const file='replays/'+d+'.json'
   replay=await Promise.any([read('/market/'+file),latest(file)]).catch(()=>null)
   if(id!==seq)return
   if(!replay?.replay||replay.date!==d||replay.rows?.length!==item.rows.length||replay.up!==item.up)replay=null
  }
  const guard=p=>Promise.race([p,new Promise(r=>setTimeout(()=>r(null),4000))])
  const [supplement,fp]=await Promise.all([guard(loadLoss),guard(future)])
  if(id!==seq)return
  loss=supplement&&supplement.rows.length===item.down?supplement:null
  plan=fp;rankMode='main';markMode='全部'
  vintage=item;simulation=replay
  data=replay||item;change(tab,'','',false)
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
const path=(ns,hit=false)=>'<div class="path">'+ns.map((n,i)=>'<span class="'+(n?i===ns.length-1?'last':'yes':'')+'">'+(hit?n?'板':'·':esc(n))+'</span>').join('')+'</div>'
function originalRender(){
 if(data.dates.length===5){if(tab==='four')tab='five';return five(data)}
 if(tab==='five')tab='four';if(tab==='auction'||tab==='rotation'||tab==='rebound')tab='daily'
 const tabs=legacy
 const d=data,metrics=[['收盘涨停',d.up],['炸板',d.broken],['跌停',d.down],['封板率',pct(d.up,d.up+d.broken)],['池内连板 / 最高',d.streak+' / '+d.level+'板'],['连板晋级率',pct(d.advanced,d.prev)]]
 const src=(url,n)=>'<a target="_blank" rel="noopener noreferrer" href="'+url+'">'+n+' ↗</a>'
 box.innerHTML='<div class="mhead"><div><h2>收盘手记 <a class="libraryJump" href="/concepts/">概念板块库 ↗</a></h2><small id="mmsg">'+(d.story?'AI 复盘':'规则复盘')+' · 沪深短线观察</small></div><select id="mdate" aria-label="日报日期">'+options(dates,d.date)+'</select></div><div class="mstats">'+metrics.map(([k,v])=>'<div><small>'+k+'</small><b>'+esc(v)+'</b></div>').join('')+'</div><div class="mnav">'+Object.entries(tabs).map(([id,t])=>button('data-tab="'+id+'" aria-pressed="'+(tab===id)+'"',t)).join('')+'</div><div id="mview"></div><div class="mfoot">仅供复盘记录，不构成投资建议。'+src('https://data.10jqka.com.cn/','同花顺')+src('https://www.kanpanba.com/limit/'+d.date,'看盘吧')+src('https://quote.eastmoney.com/ztb/','东方财富')+src('https://gu.qq.com/','腾讯行情')+(d.story?src('https://api3.cls.cn/share/article/2561566?app=&os=android&sv=855','财联社')+src('https://stock.cfi.cn/p20261213000185.html','异动公告'):'')+
 '<details><summary>数据范围和判断方法</summary><p>交易日按上证指数日线选择。按同花顺涨停池建表，与东方财富核对当日与昨日名单，统计范围可能与含 ST 或其他市场的榜单不同。封板率为涨停数除以涨停与炸板之和。连板晋级为前日连板且当日再封板，本期 '+d.advanced+' / '+d.prev+'。四日内共 '+d.counts.reduce((x,y)=>x+y,0)+' 条，去重 '+d.rows.length+' 只，取得 '+d.quoteCount+' 只当日有效行情。</p><p>按最近一次涨停对应的主概念回看四日，每只股票只计一次，副标签用于检索。概念标签不等于已证实的涨停原因。扩散指封板数上升，分歧指封板数下降但仍有连板。高度代表依连板数、首次封板时间排序。中军候选仅指除高度代表外，当日成交额最大的同组封板股。只出现一只时不推定领涨关系。</p><p>反包观察要求前两个交易日至少一次涨停、当日未封板也未炸板、收盘高于开盘与昨收且位于日内振幅上方 30%。再板指四日内断板后重新涨停。回封跟踪指开板至少两次。风险观察包括炸板、跌停、跌幅至少 5%，或跌幅超过 2% 且收在日内下方四分之一。没有可靠行情的项目不推测走势。角色和阶段均为复盘假设，不能由此判断资金真实意图。</p></details></div>'
 const view=$('mview')
 if(tab==='losses'||tab==='plan')return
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
 if(data.dates.length===5)return draw5()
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
 if(data.dates.length===5)return detail5(code)
 const x=data.rows.find(r=>r.c===code),g=data.groups.find(t=>t.g===x.g)
 const reason={'反包观察':'断板后收涨且靠近日内高位。看能否站稳前高，失守当日低点则削弱修复预期。','风险观察':'触板回落或出现弱势收盘。若次日反抽无法收复失地，继续关注回撤风险。','延续观察':'连续封板。关注同概念首板能否晋级，以及回落后的承接。','首板观察':'当日首板。观察是否有同方向的连板股带动晋级。','回封跟踪':'盘中多次打开涨停。观察次日分歧后能否站稳，换手不能单独证明资金意图。','再板确认':'四日内中断后重新封板。留意能否延续，重新封板不等于突破前高。','等待修复':'暂未达到强势修复条件，继续看板块回流和个股收盘位置。','行情待核':'缺少当日有效收盘行情，暂不研判。'}
 $('mextra').innerHTML='<div class="mdetail"><b>'+esc(x.n)+' · '+esc(x.state)+'</b>　'+button('data-hide','收起 ×')+'<p>'+esc(x.g)+' · '+esc(g.stage)+'　'+g.ns.join(' → ')+' 只。'+esc(reason[x.state])+'</p><small>最近封板日 '+data.dates[x.path.lastIndexOf(1)]+' · '+esc(x.f)+' 首封，开板 '+esc(x.z)+' 次 · 当日换手 '+esc(x.t)+'%</small></div>'
}
function reboundChart(x,s){
 const a=s.bars,p=[Math.round(x.open*100),...a.map(z=>z[0])],w=a.map(z=>z[2]),v=a.map(z=>z[1])
 const prior=Math.round(s.previous*100),lo=Math.min(...p,...w,prior),hi=Math.max(...p,...w,prior),peak=Math.max(1,...v)
 const X=i=>8+8*i,Y=n=>Math.round(16+88*(hi-n)/Math.max(hi-lo,1))
 const curve=(vs,i,col)=>'<polyline fill="none" stroke="'+col+'" stroke-width="2" points="'+vs.map((n,k)=>X(k+i)+','+Y(n)).join(' ')+'"/>'
 const svg='<svg viewBox="0 0 442 179" role="img" aria-label="五分钟价量，深绿为价格，橙色为成交均价，虚线为昨收">'+
 [16,60,104,154].map(y=>'<path d="M8 '+y+'H392" stroke="#e0e9e4"/>').join('')+
 '<path d="M200 8V154 M8 '+Y(prior)+'H392" stroke="#92a39b" stroke-dasharray="3 3"/>'+
 curve(w,1,'#cb862c')+curve(p,0,'#105c4a')+
 v.map((m,k)=>{const h=Math.round(m/peak*38);return '<rect x="'+(X(k+1)-3)+'" y="'+(154-h)+'" width="6" height="'+h+'" fill="'+(p[k+1]>p[k]?'#d57962':p[k+1]<p[k]?'#479784':'#a8b7af')+'"/>'}).join('')+
 '<g font-size="12" fill="#536a61"><text x="398" y="20">'+(hi/100).toFixed(2)+'</text><text x="398" y="107">'+(lo/100).toFixed(2)+'</text><text x="8" y="172">09:30</text><text x="200" y="172" text-anchor="middle">11:30 / 13:00</text><text x="392" y="172" text-anchor="end">15:00</text></g></svg>'
 return '<div class="rbchart"><small>价格　<span>成交均价</span>　┄ 昨收　·　下方为成交量</small>'+svg+'</div>'
}
function reboundNote(x,g,s,d,full){
 const f=(v,u='')=>Number.isFinite(v)?v.toFixed(2)+u:'—'
 const p=t=>'<p>'+esc(t)+'</p>'
 const marks=[g.access?.anchor||g.lead,g.access&&!g.access.wide?'':g.mid].filter(n=>n&&n!==x.n).join('、')
 const hurdle=s.previous===s.threshold?'先收复昨收 '+f(s.previous):'先收复昨收 '+f(s.previous)+'，再看能否站回今日开盘 '+f(x.open)
 const trigger=s.tier==='暂缓'?'先等放量止跌并收回均价，单次高开不足以改变判断。':'若竞价强于同板块，开盘后回踩能守住分时均价，再看放量收复关键位。'
 return reboundChart(x,s)+
  p(s.role+' · '+s.kind+'。'+s.lowTime+' 的五分钟收盘价最低，为 '+f(s.lowSample)+' 元，至收盘回升 '+f(s.bounce,'%')+'。最后半小时涨跌 '+f(s.tail,'%')+'，有 '+s.above+'/6 个收盘点不低于均价。')+
  (full?p('开盘半小时量为昨日同期 '+f(s.firstQ,' 倍')+'，最后半小时 '+f(s.tailQ,' 倍')+'。尾盘上涨段 '+f(s.up)+' 万手，下跌段 '+f(s.down)+' 万手。'+(s.minutes?'低点后 '+s.minutes+' 分钟，上涨段 '+f(s.afterUp)+' 万手、下跌段 '+f(s.afterDown)+' 万手，平均每段量为全天中位数 '+f(s.pace,' 倍')+'。':'最低采样点在收盘，未见后续回升。')):'')+
  p('承接线索　'+(s.support.join('，')||'缺少持续回升的证据')+'。')+
  '<p class="qwarn">'+esc('不利因素　'+(s.caution.join('，')||'仍需板块同步验证')+'。')+'</p>'+
  (full?p('收盘在近 20 日区间的 '+f(x.pos,'%')+'，较区间低点上涨 '+f(x.rise20,'%')+'。今日 '+x.trend+'，五日涨跌 '+f(x.gain,'%')+'。')+p(d.phase+' · '+g.g+'处于'+g.scene+'，封板 '+g.ns.join('→')+'。'+(g.net==null?'概念资金缺失。':g.proxy+'净额 '+g.net+' 亿。')+(s.relative==null?'同题材可比样本不足。':'较五日池其他同题材股票涨跌幅中位数相差 '+f(s.relative)+' 个百分点。')+(marks?'同步观察 '+marks+' 的承接。':'观察能否出现带动板块的核心股。')):'')+
  p('次日验证　'+trigger+hurdle+'，较收盘还差 '+f(s.gap,'%')+'。'+(x.high>s.threshold?'进一步看今日高点 '+f(x.high)+'。':'')+'跌破今日低点 '+f(x.low)+' 且无法收回，原预期失效。')
}
function five(d){
 const num=(n,k=2)=>Number.isFinite(n)?n.toFixed(k):'—'
 const tag=s=>'<span class="qtag">'+esc(s)+'</span>'
 const theme=x=>d.groups.find(g=>g.g===x.g)
 const list=riskOrder(d.ranked.map(c=>d.rows.find(x=>x.c===c)),x=>x.tier)
 const heading=(a,b)=>'<div class="qhead"><b>'+esc(a)+'</b><small>'+esc(b)+'</small></div>'
 const show=(x)=>button('data-code="'+x.c+'"',x.n)
 const seq=ns=>ns.map(x=>x??'—').join(' → ')
 const flagRisk=x=>d.rules&&x.bursts===2&&!x.excess?'两次放量，若次日再放量但冲高回落，降低预期':x.bursts>=3?'已第三次放量，移出接力观察':x.bursts===2?'已两次放量，先防第三次放量滞涨或开板走弱':x.vol>=4?'单日巨量，先验证抛压能否被承接':x.turn>=25?'高换手，防冲高兑现':'低开走弱或板块领涨股同步转弱，取消强势预期'
 const auction=x=>{
  const weak=x.watch.includes('弱转强待验')
  const base='参考价 '+num(x.px)+' 元'
  return (weak?'分歧回封。竞价由平低开预期转为高开，且同题材有溢价，才算超预期。':'看能否高开并强于同梯队。若竞价一字无换手，只观察。')+base+'，高开 1% 约 '+num(x.px*1.01)+' 元。若开盘快速失守昨收，信号失效。'
 }
 const metrics=x=>'收盘 '+num(x.px)+' 元 · 总市值 '+num(x.cap)+' 亿 · 换手 '+num(x.turn)+'% · 五日 '+num(x.gain)+'% · MA5 / MA10 为 '+num(x.ma5)+' / '+num(x.ma10)
 const notes=x=>'<div class="qfacts">'+esc(metrics(x))+'</div><p>量为前一日 <b>'+num(x.vol)+' 倍</b>、前五日均量 '+num(x.v5)+' 倍。'+esc(x.trend)+'，较近 20 日低点上涨 '+num(x.rise20,1)+'%。'+esc(x.prevFlat?'前一板是一字，昨日基数偏低。':'')+esc(x.z>0?'开板 '+x.z+' 次，'+x.end+' 回封。':x.end?'最后封板 '+x.end+'。':'')+'</p>'
 const focus=x=>{
  const g=theme(x),peer=list.find(o=>o.g===x.g&&o.h===x.h&&o.c!==x.c)
  const cmp=[g.access?.anchor||g.lead,g.access&&!g.access.wide?'':g.mid].filter(n=>n&&n!==x.n).join('、')
  const compare=peer?'对比同梯队的'+peer.n+'，若对方高开而本股低开，接力优先级下降。':cmp?'看'+cmp+'能否同步走强，只有单股冲高时降低预期。':'板块缺少同行验证，先观察是否有新首板。'
  const clue=x.prevFlat&&x.h>1?'前一板成交基数低，单看日量倍数会高估增量。':d.rules&&x.bursts===2&&!x.excess?'连续换手，核对放量后能否守住均价。':x.bursts>=2?'本轮已有两次放量，优先观察兑现压力，不能因再放量而上调预期。':x.z>=2?'多次开板后封住，短线抛压尚待消化，次日先按有分歧看待。':x.vol>=3?'单日成交放大到三倍以上，需要新的承接。':x.h===2?'二板后能否继续走强，先看板块是否有首板跟上。':'先验证首板次日有没有板块接力。'
  const ma=x.ma5>=x.ma10&&x.px>=x.ma5?'均线顺排':x.px>=Math.max(x.ma5,x.ma10)?'已站回两线，但五日线仍低于十日线':'均线尚未共同支撑'
  return ma+'，距十日线 '+num((x.px/x.ma10-1)*100,1)+'%。'+clue+compare
 }
 const ticket=x=>'<div class="qticket"><div>'+show(x)+' '+tag(x.g)+' '+tag(x.seat||x.role)+' '+(x.confirmed?tag('弱转强待验'):'')+'</div>'+notes(x)+(x.rationale?'<p>'+esc(x.rationale.join(' · '))+'</p>':'')+'<p>'+esc(focus(x))+'</p><p><b>竞价验证</b>　'+esc(auction(x))+'</p><p class="qwarn">'+esc(flagRisk(x))+'。</p></div>'
 const directions=d.directions.map(n=>d.groups.find(g=>g.g===n))
 const moods=d.mood
 const current=moods.at(-1),prior=moods.at(-2)
 const watchGroup=(title,arr,empty)=>heading(title,arr.length+' 只符合条件')+(arr.length?'<div class="qgrid">'+arr.slice(0,2).map(ticket).join('')+'</div>':'<p class="qnone">'+esc(empty)+'</p>')
 const headingText=d.phase+' · '+(d.mode==='防守'?'先看亏钱效应能否收敛':'先验证板块接力')
 const general='<div class="qband"><div><h3>'+esc(headingText)+'</h3><p>'+esc(d.outlook)+'</p><p>昨日涨停股中，今日上涨 '+d.profit+' / '+d.premiumN+'，平均涨幅 '+num(d.premium)+'%。前一日连板晋级 '+d.advanced+' / '+d.prev+'。</p></div><div class="qspark"><div><b>交易日</b>'+moods.map(m=>'<span>'+m.date.slice(5)+'</span>').join('')+'</div>'+[['advance','上涨'],['up','涨停'],['down','跌停']].map(([key,title])=>'<div><b>'+title+'</b>'+moods.map(m=>'<span>'+esc(m[key]??'—')+'</span>').join('')+'</div>').join('')+'</div></div>'
 const rotation=d.groups.filter(g=>g.drain).map(g=>g.g+'中位股 '+g.lost+'/'+g.middle+' 断板或下跌').join('，')
 const active=d.rows.filter(x=>x.h>=3&&x.scope)
 const high=active.filter(x=>x.watch.length&&(!x.tier||x.tier==='先看承接'))
 const skipText=active.map(x=>x.n+'（'+x.h+'板，'+(x.skip||'观察')+'）').join('、')
 const link=(url,n)=>'<a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">'+esc(n)+' ↗</a>'
 let foot='<div class="mfoot"><details><summary>分析口径、数据来源与局限</summary><p>五日池为最近五个交易日至少一次收盘涨停的股票，共 '+d.rows.length+' 只。以最近涨停时的同花顺涨停原因和看盘吧题材为线索，按关键词归入机器人、电力、电网设备、算力、华为、半导体等主概念。按最近主概念回看五天，同一股票只计一次，其他题材可搜索。历史题材可能随最新事件重新归类。龙头候选按高度和首封时间排序，中军候选取同组其他涨停股中成交额最大者，其余为跟风梯队。角色均为待验证假设。</p><p>收盘价和总市值按腾讯行情，当日换手采用腾讯口径，最近涨停日另列同花顺换手。均线为前复权收盘价简单平均。五日涨幅自五个交易日前收盘算起，放量按成交量至少为前一日 1.3 倍，同时不低于前五日均量。日线一字、午后首封或最后回封、数据缺项、跌破双均线、连板中第三次放量均排除。连板放量计数按本轮连续封板期间日量相对前一日逐日计算。</p><p>沪深普通主板股收盘价不超过30元，或超过30元且低于40元、总市值低于100亿元，纳入个股筛选。同档同分时先比较封板时间，再参考小市值和低价。原最高板至少四板后断板时，比较同主概念其他首板。板块封板未减少、有多只放量、资金或昨日封板股表现支持时，低位换手首板可适度上调。并列最高板仍有晋级时不触发。近20日低点涨幅不超过42%、五日涨幅不超过32%、高于十日线不超过25%时标为低位起步。高位跟踪指三板及以上。先按周期分层，再比较板块、放量回封、均线和换手。涨停、跌停、炸板按东方财富池，市场上涨家数参考 Agu 非ST统计，缺失不补零。上涨不超过1000家标记冰点观察，跌停达到15只或增加5只且涨停未增时优先防守。昨日同概念至少4只封板，2板至次高板至少2只且过半或一半掉队，仅提示分歧。板块比较参考封板宽度、变化、放量、连板、昨日封板股表现及同花顺概念资金。汽车等宽泛方向的相关概念资金降权，缺失时不计分。近五日早期封板稀少而今日至少两只标为新题材试探，限于当前窗口。分支按涨停原因关键词识别。首板按板块内首封时间排序，同分钟并列。处于首板前1/3、首封不晚于10:00且末封不晚于10:30，列为主动前排候选。龙头和中军按高度与成交额单列，时间先后不能证明主动性。市场回暖或发酵、上涨与涨停家数增加、昨日涨停股平均收益为正、连板晋级率不低于20%（无连板样本时略过）时，再结合板块扩散、资金或溢价、分支及个股换手上调后排。均为可调整的研究条件，未做胜率回测，不能推断资金意图。</p></details>收盘后形成观察条件，不包含次日实际竞价。仅供复盘，不构成投资建议。<br>'+link('https://data.10jqka.com.cn/','同花顺')+link('https://www.kanpanba.com/limit/'+d.date,'看盘吧')+link('https://quote.eastmoney.com/ztb/','东方财富')+link('https://gu.qq.com/','腾讯行情')+link('https://metafunt.com/moneyflow','Metafunt 概念资金')+link('https://agu-app.com/daily/'+d.date,'Agu')+'</div>'
 if(d.rules){
  foot=foot.replace(/放量按成交量.*?逐日计算。/,'放量计次按日量达到前一日的 1.3 倍。筛选要求达到前五日均量，排除缩量、一字、午后回封、跌破双均线、第三次放量等情况。两类例外最多列为等确认。① 低位首板 13:00 至 13:05 首封，13:10 前封住，量比昨日至少 1.3 倍，换手低于 25%。② 早盘二板 10:00 前首封，10:30 前封住，量高于昨日但不足 1.3 倍。时间含边界。')
   .replace('跌停达到15只或增加5只且涨停未增时优先防守。','跌停达 15 只时结合跌停变化、昨日封板股平均收益及上涨家数判断。跌停减少且昨日封板股平均收益为正可判为弱市局部修复。')
   .replace('分支按涨停原因关键词识别。','分支按涨停原因关键词识别。板块封板数收缩或持平时，综合比较涨停占比、连板数、放量、昨日封板股溢价及资金方向。二板两次放量单列记录，高位、换手偏高或巨量时加强兑现风险提示。')
 }
 const allstats=[['涨停池',d.up],['炸板',d.broken],['跌停',d.down],['封板率',pct(d.up,d.up+d.broken)],['连板 / 最高',d.streak+' / '+d.level+'板'],['连板晋级率',pct(d.advanced,d.prev)]]
 const tabs5={daily:'收盘复盘',plan:'资金与计划',rotation:'板块周期',auction:'竞价预期',rebound:'反包观察',limits:'涨停归档',losses:'跌停归档',leaders:'主线龙头',five:'五日观察'}
 box.innerHTML='<div class="mhead"><div><h2>收盘手记 <a class="libraryJump" href="/concepts/">概念板块库 ↗</a></h2><small id="mmsg">规则复盘 · 量价与板块周期</small></div><select id="mdate" aria-label="日报日期">'+options(dates,d.date)+'</select></div><div class="mstats">'+allstats.map(([k,v])=>'<div><small>'+k+'</small><b>'+v+'</b></div>').join('')+'</div><div class="mnav">'+Object.entries(tabs5).map(([id,t])=>button('data-tab="'+id+'" aria-pressed="'+(tab===id)+'"',t)).join('')+'</div><div id="mview"></div>'+foot
 const v=$('mview')
 if(simulation){
  v.insertAdjacentHTML('beforebegin','<div class="versionSwitch"><span><b>'+ (d.replay?'新版回放':'当日原版')+'</b>　'+(d.replay?'按当日数据重算，仅供对照':'保留当时的判断和排序')+'</span>'+button('data-version',d.replay?'看当日原版':'看新版回放')+'</div>')
 }
 if(tab==='losses'||tab==='plan')return
 const ctx=d.rotation, groupOf=n=>d.groups.find(g=>g.g===n)
 const money=(n,u='亿')=>Number.isFinite(n)?(n>0?'+':'')+n+u:'—'
 const flowText=g=>g.net==null?'资金数据缺失':g.proxy+'净额 '+money(g.net)+(g.delta!=null?'，较昨日 '+money(g.delta):'')
 const carry=g=>g.sample?'昨日封板股 '+g.positive+'/'+g.sample+' 上涨，均值 '+money(g.avg,'%'):'昨日无可比样本'
 const at=k=>ctx?.[k]?.at(-1)
 const bench='上证 '+money(at('sh'),'%')+'　深成指 '+money(at('sz'),'%')+'　沪深300 '+money(at('wide'),'%')
 const pulse=(g)=>g.g+' '+g.ns[3]+'→'+g.ns[4]
 const first=(ctx?.firstLook||[]).map(c=>list.find(x=>x.c===c)).filter(Boolean)
 const gate=g=>g.checks?.join('。')||g.view
 const scan=g=>g.k===0?'看首板能否晋级':g.ns[4]===g.k?'等首板补位':g.k===1?'看唯一连板和中军能否同步走强':'看高标溢价能否带动后排'
 const table=(columns,rows)=>'<div class="mt"><table><thead><tr>'+columns.map(t=>'<th>'+esc(t)+'</th>').join('')+'</tr></thead><tbody>'+rows.join('')+'</tbody></table></div>'
 const line=(...a)=>'<tr>'+a.map(x=>'<td>'+x+'</td>').join('')+'</tr>'
 const card=(title,body)=>'<section class="qticket"><h3>'+esc(title)+'</h3>'+body+'</section>'
 const para=s=>'<p>'+esc(s)+'</p>'
 const grid=cards=>'<div class="qgrid">'+cards.join('')+'</div>'
 const old=ctx?.cooled.map(groupOf)||[],fresh=ctx?.emerging.map(groupOf)||[],back=ctx?.recovering.map(groupOf)||[]
 const brief=gs=>gs.map(pulse).join('、')||'暂未出现'
 const drain=rotation?rotation+'。若原龙头止跌、中军放量企稳并有新首板补位，原题材仍可修复。若只有龙头反抽，先下调持续性预期。':'暂未见热点中位股集中掉队。'
 const receiving=directions.filter(g=>g.flowSupport>0&&g.strong>=2&&g.ns[4]>g.ns[3]).map(g=>g.g)
 const shift=ctx?'降温方向　'+(old.length?brief(old):'待确认')+'。'+(back.length?'回流候选有 '+brief(back)+'。':'')+(fresh.length?'五日内新冒头的方向有 '+brief(fresh)+'，先看谁能形成梯队。':'')+(old.length&&receiving.length?receiving.join('、')+'封板增加且相关概念净流入，优先验证能否承接。':''):''
 const guard=ctx?'上证红利 '+money(at('div'),'%')+'，沪深300 '+money(at('wide'),'%')+'，相差 '+money(ctx.spread,' 个百分点')+'。'+(ctx.deflow?ctx.deflow+'净额 '+money(ctx.flow[ctx.deflow][0])+'。':'')+ctx.defensive:''
 const missing=ctx&&!Object.keys(ctx.flow).length?'<p class="qnone qwarn">本日概念资金未取得同日数据，暂按量价和梯队比较。</p>':''
 const branches=g=>(g.branches||[]).map(s=>s.name+' '+s.prev+'→'+s.names.length+(s.proxy&&ctx.flow[s.proxy]?'（'+s.proxy+' '+money(ctx.flow[s.proxy][0])+'）':''))
 const links=g=>Object.entries(g.links||{}).map(([name,items])=>name+'（'+items.slice(0,3).join('、')+'）')
 const expand=g=>[...branches(g),...links(g).map(x=>'标签交集 · '+x)].join('，')
 const plan=d.playbook
 const label=t=>'<span class="cycleTag '+(t==='暂缓'?'hold':t==='等确认'?'wait':'')+'">'+esc(t)+'</span>'
 const priorityList=plan?list.filter(x=>x.tier==='先看承接'):list
 const anchor=g=>g.access?.anchor||g.lead||'—'
 const reference=g=>[anchor(g)!=='—'?'高度或首封 '+anchor(g)+(g.access?.closeOnly?'（收盘口径）':''):'',g.mid&&g.ns[4]>=3?'中军候选 '+g.mid:''].filter(Boolean).join('，')
 const dashboard=plan?'<section class="cycleBox"><div class="cycleTop"><b>'+esc(d.phase+' · '+plan.plan)+'</b>'+tag(plan.flow)+'</div>'+para(plan.why)+para(plan.path)+
  '<div class="cycleCounts">'+['先看承接','等确认','暂缓'].map((t,i)=>'<span>'+label(t)+' <b>'+plan.counts[i]+'</b> 只</span>').join('')+'</div></section>':''
 const strategy=plan?heading('按板块选角色','板块热度与个股顺序分开比较')+
  table(['题材','当前侧重','高度或首封参照','中军候选','先看承接','后排条件'],directions.map(g=>line(pill('data-g',g.g),tag(g.access.stance),esc(anchor(g)+(g.access.closeOnly?'（收盘口径）':'')),esc(g.access.wide&&g.mid||'—'),esc(priorityList.filter(x=>x.g===g.g).map(x=>x.n).join('、')||'空缺'),esc(g.access.guide)))):''
 const tiers=plan?heading('竞价分层 · 量价筛选通过 '+list.length+' 只','点股名核对角色、量价和降级原因')+table(['股票','顺序','角色','题材','判断依据','首封 / 末封','量 / 昨','收盘 / 元','总市值 / 亿','观察'],list.map(x=>line(show(x),label(x.tier),esc(x.seat),esc(x.g),'<div class="cycleWhy">'+esc(x.decision+riskText(x))+'</div>',esc(x.f+' / '+x.end),num(x.vol)+'×',num(x.px),num(x.cap),esc(x.state)))):''
 const boardTable=h=>{
  const rows=d.rows.filter(x=>x.h===h).sort((x,y)=>(x.tier?list.indexOf(x):999)-(y.tier?list.indexOf(y):999))
  const title=(h===2?'二进三':'一进二')+' · 全部 '+rows.length+' 只'
  const head=heading(title,rows.filter(x=>x.tier).length+' 只通过筛选 · 点股名看依据')
  const content=rows.length?table(['个股','分层','板块 · 角色','首封 / 末封','量 / 昨','换手率','判断依据'],rows.map(x=>line(show(x),x.tier?label(x.tier):tag(x.state),esc(x.g+' · '+(x.seat||x.role)),esc(x.f+' / '+(x.end||'—')),num(x.vol)+'×',num(x.turn)+'%','<div class="cycleWhy">'+esc(x.decision||x.skip||x.state)+'</div>'))):'<p class="qnone">当日没有该梯队的股票。</p>'
  return h===2?'<section id="allSecond">'+head+content+'</section>':'<details id="allFirst" class="earlyList"><summary>'+esc(title)+' · 展开看分层与原因</summary>'+head+content+'</details>'
 }
 const boards=boardTable(2)+boardTable(1)
 const action=heading('下一交易日 · 竞价顺序',d.phase+' · 09:25 看开盘价，09:30 后看承接')+
  '<p class="qnone">'+esc(ctx?.cautious?'先看昨日跌停股的低开幅度是否收窄。若亏钱效应继续扩大，降低连板预期，优先观察核心能否稳住。':d.outlook)+'</p>'+
  (first.length?'<div class="rfirst">'+first.map((x,i)=>{
   const g=theme(x)
   return '<div><small>0'+(i+1)+'　'+esc(g.g)+' · '+esc(g.scene)+'</small><div>'+show(x)+' '+tag(x.seat||x.state)+'</div>'+para(x.decision||((x.confirmed?'分歧回封后先核对高开与竞价量。':'对照同梯队的开盘溢价。')+scan(g)+'。'))+'<small>'+esc(x.seatWhy||'')+'</small>'+para(reference(g))+'<small>'+esc(flowText(g))+'</small></div>'
  }).join('')+'</div>':'<p class="qnone">暂无优先个股，先看各板块核心的承接。</p>')+
  '<p class="qnone">'+esc('按当前周期核对前排，最多展示前三只。若板块中军和前排同步走弱，下调该方向。后排需等前排晋级且板块继续扩散。')+'</p>'
 const rb=d.rebound, stocks=new Map(d.rows.map(x=>[x.c,x]))
 const rbRows=riskOrder((rb?.order||[]).map(c=>stocks.get(c)),x=>rb.data[x.c].tier).map(x=>({x,s:rb.data[x.c]}))
 const handoff=d.handoffs?.length?heading('一进二 · 龙头断板后的补涨','昨日同题材最高板至少四连板')+
  d.handoffs.map(e=>{
   const g=groupOf(e.g),names=e.first.map(c=>stocks.get(c)).filter(Boolean)
   const note=names.some(x=>x.handoff?.bonus>0)?'板块和量价都有配合，优先比较低位换手首板。':'先看原龙头能否止跌、板块有无新增涨停。若只有单股冲高，降低接力预期。'
   return '<div class="rlead"><b>'+esc(e.g+' · '+e.leader+' '+e.height+' 连板后断板')+'</b>'+
   para('板块封板 '+g.ns[3]+' → '+g.ns[4]+'。'+e.why.join('，')+'。'+note)+
   (names.map(x=>'<p>'+show(x)+' '+tag(x.handoff?(x.tier||'一进二')+' · '+x.handoff.reason:'未入围')+' '+esc(x.handoff?num(x.px)+' 元 · '+num(x.cap)+' 亿 · 量为昨日 '+num(x.vol)+' 倍 · 换手 '+num(x.turn)+'% · '+x.end+' 末封':x.skip||'量价条件不足')+'</p>').join('')||para('今日没有同题材新首板。'))+'</div>'
  }).join(''):d.handoffs?heading('一进二 · 龙头断板后的补涨','暂无符合条件的断板信号'):''
 const disputed=(d.limitReview||[]).map(c=>stocks.get(c)).filter(Boolean)
 const heightReview=disputed.length?heading('收盘高度核对','池内统计保留数据源原值')+disputed.map(x=>{
   const g=theme(x)
   const note=x.scope&&x.closingRun&&x.trend?'五日涨幅 '+num(x.gain)+'%，量为昨日 '+num(x.vol)+' 倍，换手 '+num(x.turn)+'%。'+g.g+g.scene+'。'+(x.vol>=3||x.turn>=25?'放量分歧较大，次日先看能否守住 '+num(x.px)+' 元及中军是否同步企稳。若放量回落且后排掉队，降低延续预期。':'次日结合板块前排溢价和中军承接验证持续性。'):''
   return '<div class="rlead">'+show(x)+' '+tag(x.g)+' '+esc(num(x.px)+' 元 · 总市值 '+num(x.cap)+' 亿')+para((x.risk?'原始池标记为'+x.risk+'。':'')+x.limitNote+note)+'</div>'
 }).join(''):''
 const rbActive=rbRows.filter(o=>o.s.tier!=='暂缓'),primary=rbRows.filter(o=>o.s.tier==='优先核对')
 const rbSummary=rb?(primary.length?'优先核对 '+primary.length+' 只。':'暂无优先核对标的。')+'等修复 '+(rbActive.length-primary.length)+' 只，暂缓 '+(rbRows.length-rbActive.length)+' 只。'+(rb.missing.length?'另有 '+rb.missing.length+' 只缺少完整数据。':''):'当日尚无分时记录。'
 const a1=rbActive.find(o=>o.s.ago===1),a2=rbActive.find(o=>o.s.ago>1)
 const representatives=[a1,a2].filter(Boolean).sort((a,b)=>rbActive.indexOf(a)-rbActive.indexOf(b))
 const intro=rb?heading('强势回落 · 反包观察','与连板分开判断')+'<p class="qnone">'+esc(rbSummary)+'</p>'+
  representatives.map(({x,s})=>'<p class="qnone">'+show(x)+' '+tag(s.tier)+' '+esc(s.role+' · '+x.g+'，'+theme(x).scene+'。'+(s.support[0]||'承接待核')+'，'+(s.caution[0]||'需板块配合')+'。收复参考 '+num(s.threshold)+' 元。')+'</p>').join('')+
  '<div class="mtools">'+button('data-tab="rebound"','展开分时与反包条件 →')+'</div>':''
 if(tab==='rebound'){
  if(!rb){v.innerHTML=heading('强势回落 · 反包观察','当日未留存分时数据');return}
  const filters=['全部','昨天涨停','早前涨停','优先核对','等修复','暂缓']
  const sample=representatives.map(({x,s})=>{
   const g=theme(x)
   return '<article class="qticket"><div>'+show(x)+' '+tag(s.tier)+' '+tag(x.g+' · '+g.scene)+'</div>'+
    '<div class="qfacts">'+esc('收盘 '+num(x.px)+' 元　'+money(x.chg,'%')+'　换手 '+num(x.turn)+'%　量 / 昨 '+num(x.vol)+'×　20 日区间位置 '+num(x.pos,1)+'%')+'</div>'+
    reboundNote(x,g,s,d,false)+'</article>'
  })
  v.innerHTML=heading('强势回落 · 次日反包',d.phase+' · 已核验 '+rbRows.length+' 只分时')+
    '<div class="rlead"><b>'+esc(rbSummary)+'</b>'+para(d.outlook+'反包观察先看回落后的承接，再看次日能否收复昨收与今日开盘价中较高的一档。')+'</div>'+
    '<div id="qbox" hidden></div>'+
    (sample.length?heading('分时对照','昨日涨停、早前涨停各取一只 · 点股名看完整依据')+grid(sample):'')+
    heading('收绿股逐只复核','按承接和板块环境排序 · 点股名看分时')+
    '<div class="mtools"><select id="rbfilter" aria-label="反包筛选">'+options(filters,'全部')+'</select><input id="rbsearch" aria-label="搜索反包股票" placeholder="股票、代码或题材"><small id="rbcount"></small></div><div id="rbtable"></div>'+
    (rb.missing.length?'<p class="qnone">'+esc('未评级　'+rb.missing.map(c=>stocks.get(c)?.n||c).join('、'))+'</p>':'')+
    '<p class="qnone">最近五个交易日曾涨停、今日收绿的沪深普通主板股。30 元以内纳入，超过 30 元且低于 40 元须总市值低于 100 亿元。昨天涨停和更早涨停分开比较。近 20 日位置以区间低点为 0%、高点为 100%。</p>'+
    '<p class="qnone">腾讯分时或东方财富五分钟行情，按 48 个时段核验。图中开盘后按五分钟收盘价采样，可能漏掉瞬时低点。量柱红涨绿跌，首段含集合竞价。上涨段和下跌段的成交量不能代表主力净买卖。缺少同期数据时显示 —。</p>'+
    '<p class="qnone">尾盘守均价、低点后放量回升和板块走强会提高排名。收盘跌停、放量走弱、跌破双均线或收复距离超过 7% 等情况暂缓。防守期或高潮期优先核对原核心的分时承接，明显落后于同题材的普通成员暂缓。分档用于次日核对，未经胜率回测。</p>'
  const renderTable=()=>{
   const k=$('rbfilter').value,q=$('rbsearch').value.trim().toLowerCase()
   const selected=rbRows.filter(({x,s})=>(k==='全部'||k===s.tier||(k==='昨天涨停'&&s.ago===1)||(k==='早前涨停'&&s.ago>1))&&[x.c,x.n,x.g,...x.tags].join(' ').toLowerCase().includes(q))
   $('rbcount').textContent=selected.length+' 只'
   $('rbtable').innerHTML=selected.length?table(['股票','判断','收盘','涨跌','题材 · 周期','上次涨停','收复参考','分时均价','尾盘量 / 昨同期','尾盘涨跌','低点后回升','换手','全天量 / 昨','区间位置','总市值 / 亿','主要风险'],selected.map(({x,s})=>line(show(x),tag(s.tier),num(x.px),money(x.chg,'%'),esc(x.g+' · '+theme(x).scene),esc(d.dates[4-s.ago].slice(5)),num(s.threshold),num(s.vwap),s.tailQ==null?'—':num(s.tailQ)+'×',money(s.tail,'%'),money(s.bounce,'%'),num(x.turn)+'%',num(x.vol)+'×',num(x.pos,1)+'%',num(x.cap),esc((s.caution[0]||'待验证')+riskText(x))))):'<p class="qnone">没有符合条件的样本。</p>'
  }
  $('rbsearch').oninput=renderTable;$('rbfilter').onchange=renderTable;renderTable()
  return
 }
 if(tab==='rotation'){
  if(!ctx){v.innerHTML=general+heading('当日尚无板块周期记录','可切换日期查看')+button('data-tab="leaders"','查看主线龙头');return}
  const trend=table(['交易日','情绪','封板前三 · 家数','上涨','涨停 / 跌停','上证','深成指','沪深300','上证红利'],ctx.timeline.map((t,i)=>{
   const m=moods[i]
   return line(m.date.slice(5),flag(t.phase),esc(t.top.map(([n,k])=>n+' '+k).join('　')),m.advance??'—',m.up+' / '+(m.down??'—'),...['sh','sz','wide','div'].map(k=>money(ctx[k]?.[i],'%')))
  }))
  const sorted=[...d.groups].sort((a,b)=>b.heat-a.heat||b.ns[4]-a.ns[4])
  const comparison=table(['概念','阶段','五日封板','资金参照','净额','较昨日','昨板今涨','平均涨幅','连板 / 放量非一字','中位掉队'],sorted.map(g=>line(pill('data-g',g.g),flag(g.scene),path(g.ns),esc(g.proxy),money(g.net),money(g.delta),g.sample?g.positive+' / '+g.sample:'—',money(g.avg,'%'),g.k+' / '+g.strong,g.middle?g.lost+' / '+g.middle:'—')))
  const defense=(ctx.shelter||[]).map(s=>para(s.name+' · '+s.size+' 只，中位涨幅 '+money(s.median,'%')+'，'+s.status+'。')).join('')
  const cooled=old.map(g=>para(pulse(g)+'，'+flowText(g)+'。'+carry(g)+'。')).join('')
  const tree=directions.filter(g=>expand(g)).map(g=>para(g.g+' · '+expand(g))).join('')
  const compare=[...back,...fresh].map(g=>para(g.g+' · '+g.scene+'，'+pulse(g).split(' ').at(-1)+'。'+flowText(g)+'。'+scan(g)+'。')).join('')
  const focusList=sorted.map(g=>'<details class="rmore"><summary>'+esc(g.g)+'　'+flag(g.scene)+'　'+esc(pulse(g).split(' ').at(-1))+'</summary>'+
    para('五日封板　'+seq(g.ns)+'。龙头或首封代表 '+(g.lead||'—')+'，中军候选 '+(g.mid||'—')+'。'+carry(g)+'。')+
    para(g.proxy+' · 五日净额（亿）　'+seq(g.series.map(x=>money(x,''))))+
    (g.branches||[]).map(s=>para(s.name+'　'+s.prev+'→'+s.names.length+'　'+s.names.join('、'))).join('')+
    (links(g).length?para('与其他题材重合　'+links(g).join('、')):'')+
    para(gate(g)+'。')+pill('data-g',g.g)+'</details>').join('')
  v.innerHTML=heading('板块周期轮动',bench)+missing+
   '<div class="rlead"><b>'+esc(d.phase+' · '+(directions[0]?directions[0].g+directions[0].scene:'等待主线确认'))+'</b>'+para(shift)+para(d.outlook+'昨日连板晋级 '+d.advanced+'/'+d.prev+'，昨日封板股平均涨幅 '+money(d.premium,'%')+'。')+'</div>'+
   dashboard+strategy+heading('近五日 · 市场情绪与热点','按交易日回看，表格可左右滑动')+trend+
   heading('资金与题材的四条线索','按收盘信号推断，资金去向仍需次日验证')+
   grid([card('主线与分支',tree||para('暂未识别到有共性的分支。')),card('降温与修复条件',cooled+para(drain)),card('回流与新方向',compare||para('未出现明显的回流或新方向。')),card('防守与避险',para(guard)+defense+'<small>仅比较五日涨停池内样本，无法代表全板块。</small>'+para('若进攻方向重新放量、红利相对强度回落，防守切换的解释就会减弱。'))])+
   heading('概念对照','点击概念进入五日观察')+comparison+
   '<p class="qnone">封板按主概念去重。分支和同花顺资金参照的成分可能交叉，净额不能相加。缺失显示 —。同期涨跌、标签交集和净额变化无法追踪同一笔资金。</p>'+
   heading('逐个板块回看','展开查看分支、五日资金和验证条件')+'<div class="rfolds">'+focusList+'</div><div class="mtools">'+button('data-tab="auction"','查看竞价预期 →')+'</div>'
  return
 }
 if(tab==='daily'||tab==='auction'){
  const dir=directions.map((g,i)=>{
   const names=priorityList.filter(x=>x.g===g.g).slice(0,3).map(x=>x.n)
   return '<div class="qticket"><h3><small>0'+(i+1)+'</small>　'+pill('data-g',g.g)+'　'+flag(g.scene||g.view)+'</h3><div class="rpath">'+path(g.ns)+'<small>五日封板</small></div>'+
    (g.share!=null&&g.prevShare!=null?para('涨停占比 '+g.prevShare+'% → '+g.share+'%，连板 '+g.kBefore+' → '+g.k+' 只。'):'')+
    (ctx?para(flowText(g)+'。'+carry(g)+'。'):'')+para('连板 '+g.k+' 只，放量非一字 '+g.strong+' 只。'+reference(g)+'。'+gate(g)+'。')+
    (branches(g).length?para('分支　'+branches(g).join('、')):'')+(g.access?'<p>'+tag(g.access.stance)+esc(g.access.guide)+'</p>':'')+'<small>先看承接　'+esc(names.join('、')||'暂无')+'</small></div>'
  })
  const opening=tab==='daily'?heading('热门方向 · 优先复盘','结合封板、资金净额与昨日封板股表现')+(dir.length?grid(dir):'<p class="qnone">没有至少两只封板的题材。</p>')+general:''
  const qlist=tab==='auction'?heading('全部入围 · 综合比较','点击股名展开量价与否决条件')+table(['个股','观察','题材','收盘 / 元','总市值 / 亿','轮动依据','量 / 昨','末封','连板放量','验证重点'],list.map(x=>line(show(x),esc(x.state),esc(x.g),num(x.px),num(x.cap),esc((x.rationale||[]).join(' · ')),num(x.vol)+'×',esc(x.end),x.bursts+' 次',esc(x.confirmed?'分歧回封后能否高开':'同梯队谁先获得溢价')))):''
  const pivot=heading('轮动对竞价的影响',ctx?bench:d.phase)+'<p class="qnone">'+esc(shift+drain)+'</p>'+(ctx?'<p class="qnone">'+esc(guard)+'</p>':'')+'<div class="mtools">'+button('data-tab="rotation"','查看板块周期 →')+'</div>'
  v.innerHTML=missing+dashboard+opening+'<div id="qbox" hidden></div>'+(tab==='daily'?pivot+action+boards:action+boards+tiers+pivot)+handoff+heightReview+intro+(plan?'':qlist)+
   watchGroup('低位二进三 · 优先详解',priorityList.filter(x=>x.watch.includes('低位二进三')),'暂无进入优先层的低位二板，竞价分层表保留其余样本。')+
   watchGroup('一进二 · 优先层前两只',priorityList.filter(x=>x.h===1),'当前没有通过周期和量价判断的优先首板。')+
   watchGroup('高位龙头 · 三板及以上',high,skipText?skipText+'。只用于观察市场高度。':'没有符合条件的高位股。')+
   '<div class="mtools">'+button('class="btn" data-tab="auction"','竞价预期 · '+list.length+' 只')+button('class="btn" data-tab="five"','查看五日池 · '+d.rows.length+' 只')+'</div>'
  return
 }

 if(tab==='leaders'){
  v.innerHTML='<div id="qbox" hidden></div>'+dashboard+strategy+heightReview+handoff+'<div class="mtools">按最近一次涨停的主概念归类 · 点击概念查看个股<small>'+seq(d.dates.map(x=>x.slice(5)))+'</small></div><div class="mt"><table><thead><tr>'+['概念','阶段','五日封板数','放量非一字','龙头 / 首封代表','中军候选','其他封板股','昨日中位掉队'].map(t=>'<th>'+t+'</th>').join('')+'</tr></thead><tbody>'+d.groups.map(g=>{
   let other=d.rows.filter(r=>r.h&&r.g===g.g&&r.n!==g.lead&&r.n!==g.mid)
   return '<tr><td>'+pill('data-g',g.g)+'</td><td>'+flag(g.stage)+'</td><td>'+path(g.ns)+'</td><td>'+g.strong+'</td><td>'+esc(g.lead||'—')+'</td><td>'+esc(g.mid||'—')+'</td><td>'+esc(other.slice(0,3).map(r=>r.n).join('、')||'—')+(other.length>3?' 等'+other.length+'只':'')+'</td><td>'+(g.middle?g.lost+' / '+g.middle:'—')+'</td></tr>'
  }).join('')+'</tbody></table></div>'
  return
 }
 const universe=tab==='five'?d.rows:d.rows.filter(x=>x.h)
 const select=(id,items,val,title)=>'<select aria-label="'+title+'" id="'+id+'"><option value="">'+title+'</option>'+options([...new Set(items)],val)+'</select>'
 v.innerHTML='<div class="mtools"><input id="msearch" placeholder="股票名称、代码或题材" aria-label="搜索股票与题材" value="'+esc(query)+'">'+select('mgroup',universe.map(x=>x.g),group,'全部主概念')+select('mstate',['竞价入围','全部首板','全部二板','午后开盘观察','温和放量','封板提前','连续放量','先看承接','等确认','暂缓','小市值扩展','断板补涨','弱转强待验','低位二进三','兑现风险',...universe.map(x=>x.state)],state,'全部观察')+button('data-clear','清空')+'<small id="mcount"></small></div><div id="mextra"></div><div id="mtable"></div>'
 draw5()
}
function draw5(){
 const d=data,full=tab==='five',row=d.rows.filter(x=>(full||x.h)&&(!state||(state==='全部首板'&&x.h===1)||(state==='全部二板'&&x.h===2)||x.tier===state||x.state===state||(state==='小市值扩展'&&x.scopePlus)||x.watch.includes(state)||(state==='竞价入围'&&x.watch.length))&&(!group||x.g===group)&&[x.n,x.c,x.g,x.why,...x.tags].join(' ').toLowerCase().includes(query.toLowerCase().trim()))
 if(order)row.sort((x,y)=>x[order]==null?1:y[order]==null?-1:(rev?-1:1)*(typeof x[order]==='number'?x[order]-y[order]:String(x[order]).localeCompare(String(y[order]))))
 $('mcount').textContent=row.length+' 只 · '+d.dates.map(x=>x.slice(5)).join(' / ')+' · 点股名看依据'
 const sort=(id,t)=>button('data-sort="'+id+'"',t+(order===id?rev?' ↓':' ↑':' ↕'))
 const th=['股票',sort('px','收盘价'),sort('cap','总市值 / 亿'),'主概念','观察',sort('turn','换手率'),sort('vol','量 / 昨'),sort('v5','量 / 前5均量'),sort('gain','五日涨幅'),'MA5 / MA10','五日封板',sort('h','连板'),sort('f','首封'),sort('end','末封'),'开板','板块位置']
 if(!full)th.splice(10,1)
 const f=(v,u='')=>Number.isFinite(v)?v.toFixed(2)+u:'—'
 $('mtable').innerHTML='<div class="mt"><table><thead><tr>'+th.map(t=>'<th>'+t+'</th>').join('')+'</tr></thead><tbody>'+row.map(x=>{
  let cols=[button('data-code="'+x.c+'"',x.n)+'<small>'+x.c+'</small>'+marksHtml(x.c),f(x.px),f(x.cap),pill('data-g',x.g),flag(d.rebound?.data?.[x.c]?'反包 · '+d.rebound.data[x.c].tier:x.state)+(x.tier?'<small>'+esc(x.tier)+'</small>':''),f(x.turn,'%'),f(x.vol,'×'),f(x.v5,'×'),f(x.gain,'%'),f(x.ma5)+' / '+f(x.ma10),path(x.path,true),x.h||'—',x.h?esc(x.f):'—',x.h?esc(x.end||'—'):'—',x.h&&x.z>=0?x.z:'—',esc(x.seat||x.role)]
  if(!full)cols.splice(10,1)
  return '<tr>'+cols.map(v=>'<td>'+v+'</td>').join('')+'</tr>'
 }).join('')+'</tbody></table>'+(row.length?'':'<div class="mtools">没有符合条件的股票</div>')+'</div>'
}
function detail5(c){
 const d=data,x=d.rows.find(o=>o.c===c)
 if(!x)return
 const f=v=>Number.isFinite(v)?v.toFixed(2):'—'
 const g=d.groups.find(o=>o.g===x.g)
 const bar=(name,vs)=>'<div><b>'+name+'</b>'+vs.map(v=>'<span>'+esc(v)+'</span>').join('')+'</div>'
 const study=d.rebound?.data?.[c]
 const reasons=x.limitNote?x.state:study?'反包 · '+study.tier:x.skip||x.watch.join(' · ')||x.risk||x.state
 const note=study?reboundNote(x,g,study,d,true):x.tier==='暂缓'?'<p>量价条件通过，当前周期暂缓。'+(x.bursts>=2?'已两次放量，留意兑现。':'')+'</p>':x.watch.length?'<p>'+esc(x.confirmed?'分歧回封后，次日高开且板块同步有溢价，才构成弱转强候选。':'观察次日竞价相对同梯队强度，不追缩量一字。')+' 昨收 '+f(x.px)+'，高开 1% 约 '+f(x.px*1.01)+'。若开盘失守昨收或同题材走弱，取消预期。'+(x.bursts>=2?'已两次放量，警惕第三次放量滞涨。':'')+'</p>':''
 const supplement=(marked(c).length?'<div>'+marksHtml(c)+'</div><p>'+esc(Object.values(plan.marks[c]).join('。'))+'</p>':'')+(riskText(x)?'<p><b>跌停反馈</b>'+esc(riskText(x))+'</p>':'')+(simulation&&x.h&&x.scope?'<p><b>分层对照</b>　'+esc([vintage,simulation].map((a,i)=>{const y=a.rows.find(o=>o.c===c);return (i?'新版 ':'原版 ')+(y?.tier||y?.skip||y?.state||'—')}).join('　→　'))+'</p>':'')+(x.seatWhy?'<p><b>'+esc(x.tier||'板块角色')+'</b>　'+esc(x.seatWhy)+'。'+esc(x.decision||'')+'</p>':'')+(x.rationale?'<p>'+esc(x.rationale.join(' · '))+'</p>':'')+(x.scopePlus?'<p><b>小市值扩展</b>　股价超过 30 元且低于 40 元，总市值低于 100 亿元。</p>':'')+(x.limitNote?'<p>'+esc((x.risk?'原始池标记为'+x.risk+'。':'')+x.limitNote)+'</p>':'')+(x.handoff?'<p>断板补涨　'+esc(x.handoff.leader+' '+x.handoff.height+'板后断板，'+x.handoff.reason+'。'+(x.handoff.bonus?'板块承接支持适度上调。':'未因断板额外加分。'))+'</p>':'')
 const html='<div class="qhead"><b>'+esc(x.n)+' · '+esc(reasons)+'</b><a class="libraryJump" href="/concepts/?q='+encodeURIComponent(c)+'">查概念档案 ↗</a>'+button('data-hide','收起 ×')+'</div><p>'+esc(x.g)+' · '+esc(x.seat||x.role)+' · '+esc(g.scene||g.stage)+'　归类依据为 '+esc(x.why)+'。相关标签 '+esc(x.tags.join('、')||'—')+'</p><p>收盘 '+f(x.px)+' 元 · 总市值 '+f(x.cap)+' 亿 · 换手 '+f(x.turn)+'% · MA5 / MA10 为 '+f(x.ma5)+' / '+f(x.ma10)+'。量为昨日 '+f(x.vol)+' 倍，前五日均量的 '+f(x.v5)+' 倍。'+(x.scope&&x.trend?esc(x.trend)+' · '+esc(x.position)+'。':'')+'</p>'+
 '<p>20日区间 '+f(x.lo20)+' 至 '+f(x.hi20)+'，收盘处于区间的 '+f(x.pos)+'%。最近一次入涨停池 '+d.dates[x.path.lastIndexOf(1)]+'，首封 '+esc(x.f)+'，末封 '+esc(x.end||'未核')+'，开板 '+(x.z>=0?x.z+' 次':'未知')+'。'+(x.limitNote?'':'本轮连板放量 '+(x.bursts??'—')+' 次。')+'</p>'+supplement+
 (x.closes?'<div class="qspark">'+bar('日期',d.dates.map(t=>t.slice(5)))+bar('收盘',x.closes.map(f))+bar('万手',x.vols.map(f))+'</div>':'')+note
 const panel=$('mextra')||$('qbox')
 panel.innerHTML=html;panel.hidden=false;panel.scrollIntoView({block:'start'})
}

box.addEventListener('click',e=>{
 let b=e.target.closest('button');if(!b)return
 const v=b.dataset
 if(v.fprank){rankMode=v.fprank;fillRanks();return}
 if(v.fpmark){markMode=v.fpmark;fillMarks();return}
 if('lossreload' in v)return openDay(data.date)
 if('ldorder' in v){adjust=!adjust;render();return}
 if(v.lossgroup)return change('losses',v.lossgroup)
 if(v.lossstock)return lossDetail(v.lossstock)
 if('ldclose' in v){$('lddetail').hidden=true;return}
 if('version' in v&&simulation){data=data===vintage?simulation:vintage;change(tab,'','',false);return}
 if(v.tab)change(v.tab)
 if(v.state)change('four','',v.state)
 if(v.g)change('four',v.g)
 if(v.code)detail(v.code)
 if('hide' in v){const el=$('mextra')||$('qbox');el.innerHTML='';if(el.id==='qbox')el.hidden=true}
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

// Independent overlay. Dated journals, thresholds and original ranks stay intact.
let loss=null,adjust=true
const lv=(n,u='',digits=2)=>Number.isFinite(n)?Number(n.toFixed(digits))+u:'—'
const lhead=(h,s)=>'<div class="qhead"><b>'+esc(h)+'</b><small>'+esc(s)+'</small></div>'
const ltable=(heads,rows)=>'<div class="mt"><table><thead><tr>'+heads.map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+rows.join('')+'</tbody></table></div>'
const lrow=a=>'<tr>'+a.map(v=>'<td>'+v+'</td>').join('')+'</tr>'
const linkLoss=name=>button('data-lossgroup="'+esc(name)+'"',name)
const ldCode=x=>button('data-lossstock="'+x.c+'"',x.n)
const flowGroup=name=>loss?.groups.find(g=>g.g===name)
const lossNames=g=>loss.rows.filter(x=>x.g===g.g)
const badge=g=>'<span class="ld-state ld-s'+g.risk+'">'+esc(g.state)+'</span>'
const lratio=(n,t)=>t?n+' / '+t+' · '+Math.round(n/t*100)+'%':'—'
function lchart(a,color,label){
 if(!a?.length)return ''
 const low=Math.min(...a),high=Math.max(...a)
 const xy=a.map((v,i)=>[4+i*292/(a.length-1),65-57*(v-low)/(high-low||1)])
 return '<figure><figcaption>'+esc(label)+'</figcaption><svg viewBox="0 0 300 74" role="img" aria-label="'+esc(label)+'"><path d="M4 66H296 M4 37H296 M4 8H296" stroke="#dbe8e3"/><polyline points="'+xy.map(p=>p.join(',')).join(' ')+'" fill="none" stroke="'+color+'" stroke-width="2.2"/>'+ (a.length<=5?xy.map(([x,y])=>'<circle cx="'+x+'" cy="'+y+'" r="3" fill="'+color+'"/>').join(''):'')+'</svg><small>'+lv(a[0])+' → '+lv(a.at(-1))+'　最低 '+lv(low)+'　最高 '+lv(high)+'</small></figure>'
}
function lossDetail(code){
 const x=loss.rows.find(r=>r.c===code),p=$('lddetail')
 if(!x||!p)return
 const g=flowGroup(x.g),f=lv
 const hit=x.tape?.findIndex(n=>n===Math.round(x.px*100))
 const at=hit>=0?(hit<24?570:660)+(hit+1)*5:null
 const time=at?Math.floor(at/60)+':'+String(at%60).padStart(2,'0'):'—'
 p.hidden=false
 p.innerHTML='<div class="ld-title"><b>'+esc(x.n+' · '+x.c)+'</b>'+button('data-ldclose','收起 ×')+'</div>'+
 '<p>'+badge(g)+' '+esc(x.g+'　'+x.source+'　'+x.role)+'　'+esc(x.last?'最近涨停 '+x.last+(x.height?' · '+x.height+' 板':''):'未在已核验历史中匹配涨停')+'</p>'+
 '<p>'+esc('原题材线索 '+([x.reason,...x.tags].filter(Boolean).join(' · ')||'—')+'　行业 '+(x.industry||'—'))+'</p>'+
 '<p>'+esc('成交 '+f(x.amt,' 亿')+'　流通市值 '+f(x.floatCap,' 亿')+'　封单 '+f(x.fund,' 万')+'　板上成交 '+f(x.board,' 万')+'　开板 '+f(x.opens,' 次')+'　最后封板 '+(x.end||'—'))+'</p>'+
 '<p>'+esc('量 / 昨 '+f(x.vol,'×')+'　量 / 前五日均量 '+f(x.v5,'×')+'　MA5 '+f(x.ma5)+'　MA10 '+f(x.ma10)+'　5 / 10 / 20 日涨幅 '+[x.gain,x.g10,x.g20].map(n=>f(n,'%')).join(' / ')+'　距 20 日最高 '+f(x.dd,'%'))+'</p>'+
 (x.barDates?'<p>'+esc('交易日不连续，按该股实际交易日计算均线、量比与涨幅。最近五次交易 '+x.barDates.join(' · '))+'</p>':'')+
 '<div class="ld-graphs">'+lchart(x.closes,'#176750','五日收盘 · 元')+lchart(x.vols,'#ae722b','五日成交量 · 万手')+lchart(x.tape?.map(n=>n/100),'#176750','当日分时 · 5 分钟采样')+lchart(x.tapeVolume,'#ae722b','分时成交量 · 手')+'</div>'+
 '<small>'+esc(x.one?'全天同价跌停。':x.tape?'采样首次到达收盘跌停价 '+time+'，并非逐笔首封。来源 '+(x.tapeSource==='qq'?'腾讯':'东方财富'):'分时未核验，未推断首次触板时间。')+'</small>'+
 '<p>'+esc(g.guide)+'</p><p>相关事件（不推定因果）　'+(x.event&&/^https:\/\//.test(x.url)?'<a href="'+esc(x.url)+'" target="_blank" rel="noreferrer">'+esc(x.event)+' ↗</a>':'未核实')+'　<a target="_blank" rel="noreferrer" href="https://data.eastmoney.com/notices/stock/'+x.c+'.html">核对公告 ↗</a></p>'
 p.scrollIntoView({block:'nearest'})
}
function ldMetrics(pairs){
 return '<div class="ld-metrics">'+pairs.map(([k,v])=>'<div><small>'+esc(k)+'</small><b>'+esc(v)+'</b></div>').join('')+'</div>'
}
function ledger(v){
 const {summary:s,rows,repair}=loss
 const prev=s.prev,ok=prev==null?null:prev-(s.repair['待核']||0)
 const filters={'全部风险':()=>true,'新增跌停':x=>x.run===1,'连续跌停':x=>x.run>1,'昨涨今跌停':x=>x.ago===1,'前五日涨停':x=>x.ago<=5,'一字跌停':x=>x.one,'中位连板':x=>x.role==='中位连板','原核心与高标':x=>['高度核心','中军候选','独立高标'].includes(x.role)||x.height>=4}
 const groups=[...new Set(rows.map(x=>x.g))]
 const cols=[['股票','n'],['原题材 / 参考','g'],['形态','risk'],['原有地位','role'],['连跌停','run'],['收盘','px'],['涨跌 %','chg'],['总市值 亿','cap'],['换手 %','turn'],['量 / 昨','vol'],['封单 万','fund'],['开板','opens'],['最后封板','end'],['上次涨停','last']]
 v.innerHTML=lhead('跌停归档',loss.date+' · 沪深收盘跌停 · 已回溯 '+loss.history+' 日题材')+
 ldMetrics([['新增 / 连续',s.new+' / '+(rows.length-s.new)],['昨涨今跌停',s.reversal],['前五日曾涨停',s.recent],['原核心与高标',s.high],['中位连板',s.mid],['一字跌停',s.bars===rows.length?s.one:s.one+'（部分）']])+
 '<div class="mtools"><input id="ldquery" placeholder="名称、代码、概念或行业" aria-label="搜索跌停股票"><select id="ldgroup" aria-label="跌停题材">'+options(['全部题材',...groups],group||'全部题材')+'</select><select id="ldfilter" aria-label="跌停形态">'+options(Object.keys(filters),'全部风险')+'</select><small id="ldcount"></small></div>'+
 '<div id="lddetail" class="ld-panel" hidden></div><div id="ldtable"></div>'+
 lhead('昨日跌停股 · 今日反馈',repair?'已核验 '+ok+' / '+prev+' 只':'前日明细待补')+
 (repair?.length?ldMetrics([['翻红率',lratio(s.repair['翻红']||0,ok)],['续跌停率',lratio(s.repair['续跌停']||0,ok)],['仍收跌（未封）',s.repair['仍收跌']||0]])+
 ltable(['昨日跌停股','原题材','今日反馈'],repair.map(x=>lrow([esc(x.n)+'<small>'+x.c+'</small>',esc(x.g),esc(x.status)]))):'')+
 '<p class="ld-note">东方财富沪深跌停池 · 价格单位为元。点击列名排序、股名看量价和分时。放量要求日量至少为昨量 1.3 倍且不低于前五日均量。原身份按最近一次涨停截面，行业参考单列。近 20 日已核验 '+loss.history+' 个历史涨停池，日线覆盖 '+s.bars+' / '+rows.length+' 只。缺项显示 —。</p>'
 let key='run',dir=-1
 const draw=()=>{
  let q=$('ldquery').value.toLowerCase().trim(),g=$('ldgroup').value
  let a=rows.filter(x=>(g==='全部题材'||x.g===g)&&filters[$('ldfilter').value](x)&&[x.n,x.c,x.g,x.industry,x.reason,...x.tags].join(' ').toLowerCase().includes(q))
  a.sort((x,y)=>x[key]==null?Number(y[key]!=null):y[key]==null?-1:dir*(typeof x[key]==='number'?x[key]-y[key]:String(x[key]).localeCompare(y[key],'zh-CN')))
  $('ldcount').textContent=a.length+' / '+rows.length+' 只'
  $('ldtable').innerHTML=a.length?ltable(cols.map(([t,k])=>button('data-ldsort="'+k+'"',t+(key===k?(dir<0?' ↓':' ↑'):''))),a.map(x=>lrow(cols.map(([,k])=>k==='n'?ldCode(x)+'<small>'+x.c+'</small>':k==='g'?esc(x.g)+'<small>'+esc(x.source)+'</small>':typeof x[k]==='number'?lv(x[k]):esc(x[k]??'—'))))):'<p class="ld-note">'+(rows.length?'没有符合条件的记录':'已核验，当日无收盘跌停。')+'</p>'
 }
 $('ldtable').onclick=e=>{let k=e.target.closest('button')?.dataset.ldsort;if(k){dir=k===key?-dir:-1;key=k;draw()}}
 for(const id of ['ldquery','ldgroup','ldfilter'])$(id).oninput=()=>{$('lddetail').hidden=true;draw()}
 draw()
}

function lossMatrix(){
 const cells=g=>g.u.map((n,i)=>{
  const f=g.f[i],k=n==null||f==null?'missing':n&&f?'mixed':n?'up':f?'down':'flat'
  return '<span class="ld-cell ld-'+k+'">'+(n??'—')+' / '+(f??'—')+'</span>'
 })
 const rows=loss.groups.map(g=>{
  const names=lossNames(g)
  const feedback=g.anchors.map(x=>x.n+' '+lv(x.chg,'%')).join('、')
  return lrow([g.f.at(-1)?linkLoss(g.g):esc(g.g),badge(g),...cells(g),g.new,g.reversal,g.red,
   '<div class="ld-wrap">'+esc(names.map(x=>x.n+' · '+x.role).join('，')||'—')+'</div>',
   '<div class="ld-wrap">'+esc(feedback||'—')+'</div>',g.net==null?'—':esc((g.proxy||'')+' '+lv(g.net,'亿')),
   '<div class="ld-wrap">'+esc(g.guide)+'</div>'])
 })
 return lhead('五日概念热力图','涨停 / 跌停　红为涨停 · 绿为跌停 · 黄为双向分化')+
 '<p class="ld-note">点有跌停记录的概念查看个股。向右滑动可看原核心表现和资金参照。— 表示未归档，0 表示已核验为零。每日按当时主概念去重，早于首篇日报的涨停按所选日观察池回看。</p>'+
 '<div id="ldmatrix">'+ltable(['题材','压力判断',...loss.dates.map(t=>t.slice(5)),'新增跌停','昨涨今跌停','昨跌今红','跌停成员','昨日核心今日表现','资金参照净额','后续验证'],rows)+'</div>'
}
function lossBrief(){
 const s=loss.summary,n=loss.rows.length
 const ranked=loss.groups.filter(g=>!g.ref&&g.f.at(-1)>0)
 const top=ranked.slice(0,3),refs=loss.groups.filter(g=>g.ref&&g.f.at(-1)>0)
 const better=loss.groups.filter(g=>!g.ref&&g.u.at(-1)>=2&&g.u.at(-1)>g.u.at(-2)&&!g.f.at(-1)).sort((a,b)=>b.u.at(-1)-a.u.at(-1)).slice(0,3)
 const row=g=>'<div class="ld-line">'+badge(g)+' '+linkLoss(g.g)+'　'+esc('涨停 '+g.u.at(-2)+' → '+g.u.at(-1)+'，跌停 '+(g.f.at(-2)??'—')+' → '+g.f.at(-1)+'。'+lossNames(g).slice(0,4).map(x=>x.n+'（'+x.role+'）').join('、')+'。'+(g.anchors.length?'昨核心 '+g.anchors.map(x=>x.n+' '+lv(x.chg,'%')).join('、')+'。':'')+ (g.net!=null?g.proxy+'净额 '+lv(g.net,' 亿')+'。':'')+g.guide)+'</div>'
 const low=loss.rows.filter(x=>x.px<1)
 const feedback=s.prev==null?'前日跌停明细待补。':'昨跌停 '+s.prev+' 只，今日翻红 '+(s.repair['翻红']||0)+' 只、续跌停 '+(s.repair['续跌停']||0)+' 只、待核 '+(s.repair['待核']||0)+' 只。'
 return '<section class="ld-panel" id="ldbrief"><div class="ld-title"><b>亏钱效应 · '+esc(s.title)+'</b>'+button('data-tab="losses"','跌停归档 '+n+' 只 ↗')+'</div>'+
 '<p>'+esc('跌停 '+(s.prev??'—')+' → '+n+'，新增 '+s.new+' 只。原题材涉及 '+s.spread+' 个概念，其中 '+s.common+' 个涨跌停并存。'+feedback)+'</p>'+
 (tab==='daily'||tab==='rotation'?ldMetrics([['昨涨停 → 今跌停',lratio(s.reversal,s.yesterday)],['昨涨停今跌 ≥7%',lratio(s.crash,s.base)],['昨连板今跌 ≥7%',lratio(s.chainCrash,s.chain)]]):'')+
 (top.length?top.map(row).join(''):'<p>没有已归属主概念的跌停证据，暂不推断退潮。</p>')+
 (low.length>=2?'<p><b>低价股风险集中</b>　'+esc(low.length+' / '+n+' 只跌停股收盘不足 1 元，涉及'+low.slice(0,4).map(x=>x.n).join('、')+'等。价格特征与原题材交叉，单独观察连续跌停情况。')+'</p>':'')+
 (refs.length?'<p>'+esc('行业参考或待归类 '+s.unknown+' 只，'+refs.slice(0,3).map(g=>g.g+' '+g.f.at(-1)+' 只').join('、')+'。单独统计，不据此判断概念退坡。')+'</p>':'')+
 (better.length?'<p><b>逆向对照</b>　'+esc(better.map(g=>g.g+' '+g.u.at(-2)+' → '+g.u.at(-1)+' 只').join('、')+'。封板扩张且无已匹配跌停，次日核对首板晋级和中军承接，尚不能确认资金由旧主线转入。')+'</p>':'')+
 '<details><summary>判断依据与覆盖范围</summary><p>最近一次涨停确定原身份。昨日板块高度股或中军跌幅达到 5% 计为核心走弱。结合涨停收缩、核心承接、跌停扩散和资金参照分层。个股独立事件有证据后单列。日线风险比率按有行情的昨涨停股统计。已核验 '+loss.history+' / 20 日历史题材。规则推断未做胜率回测，补充分析保留原始复盘。</p></details></section>'
}
function riskOrder(rows,tier){
 if(!loss||!adjust||simulation&&data===vintage)return rows
 const bands=rows.map(tier).filter((v,i,a)=>a.indexOf(v)===i)
 return [...rows].sort((a,b)=>bands.indexOf(tier(a))-bands.indexOf(tier(b))||
  Math.max(0,flowGroup(a.g)?.risk||0)-Math.max(0,flowGroup(b.g)?.risk||0))
}
function riskText(x){
 const g=flowGroup(x.g)
 if(!g||!g.risk)return ''
 return '　'+g.state+'，'+g.f.at(-1)+' 只跌停。'+g.guide
}
let plan=null,rankMode='main',markMode='全部'
const markList=['日内龙头','避风港','断板反包','低位新突破']
const marked=c=>Object.keys(plan?.marks?.[c]||{})
const marksHtml=c=>marked(c).map(tag=>'<span class="fp-tag">'+esc(tag)+'</span>').join('')
const quoteBy=c=>data.rows.find(x=>x.c===c)
const pickLink=c=>button('data-code="'+esc(c)+'"',quoteBy(c)?.n||c)
const amount=v=>Number.isFinite(v)?v.toFixed(2)+' 亿':'—'
const signed=(v,unit='')=>Number.isFinite(v)?'<span class="'+(v>0?'fp-pos':v<0?'fp-neg':'')+'">'+(v>0?'+':'')+v.toFixed(2)+unit+'</span>':'—'
function planIntro(full=false){
 const p=plan, b=p.turnover?.breadth, top=p.rank
 const chain=Object.entries(p.chain).map(([k,n])=>(k==='1'?'首':k)+'板 '+n).join(' · ')
 const mood=p.advance==null?'上涨家数待补':'上涨 '+p.advance+' 家'
 const pulse=b?['large','small'].map(k=>(k==='large'?'大票':'小票')+'中位涨跌 '+lv(b[k]?.median,'%')).join('，'):'分组数据待核'
 const rank=top?'主板榜成交 '+amount(top.amount)+'，'+top.red+' / '+top.count+' 收涨，主力净额 '+signed(top.net,' 亿')+'。':'成交榜暂缺，保留原有量价判断。'
 const order=p.candidates.map(x=>esc(quoteBy(x.c)?.n+' · '+x.kind)).join('　→　')
 return '<section class="fp-main"><div class="fp-line"><strong>次日观察计划</strong><span>'+esc(p.date+' 收盘后 · 下一交易日')+'</span></div>'+
 '<h3>'+esc(p.style+'，'+p.summary)+'</h3><p>'+rank+' '+esc(pulse+'。'+p.interpret)+'</p>'+
 '<p><b>'+esc(p.phase)+'</b>　'+esc(mood+' · 涨停 '+data.up+' / 跌停 '+data.down+'。主板 '+chain+'。'+(p.flow||''))+'</p>'+
 (p.advance!=null&&data.phase==='数据待核'?'<small>本页按补齐的上涨家数重算温度，保留原日报。<a href="https://agu-app.com/daily/'+p.date+'" target="_blank" rel="noreferrer">查看当日口径 ↗</a></small>':'')+
 '<div class="fp-route"><b>规则初筛</b>　'+(order||'没有符合原分层的接力标的，先看情绪修复')+'</div>'+
 (full?'<p>'+esc(p.pace)+'</p>':button('data-tab="plan"','查看资金榜、风向标和验证条件 →'))+'</section>'
}
function tickets(){
 const p=plan
 const wind=(p.indicators||[]).map(x=>'<p><b>'+esc(x.label)+'</b>　'+pickLink(x.c)+' · '+esc(quoteBy(x.c).g)+'　'+esc(p.marks[x.c][x.label])+'。'+esc(x.rule)+'</p>').join('')
 const rows=p.candidates.map((x,i)=>{
  const r=quoteBy(x.c)
  return '<article class="fp-ticket"><small>0'+(i+1)+'　'+esc(x.g+' · '+x.kind)+'</small><div>'+pickLink(x.c)+' '+flag(r.tier)+' '+marksHtml(x.c)+'</div>'+
  '<small>'+esc([r.seat||r.role,'收盘 '+lv(r.px),'换手 '+lv(r.turn,'%'),'量 / 昨 '+lv(r.vol,'×')].join('　'))+'</small><p>'+esc(x.explain)+'</p><p><b>确认</b>　'+esc(x.confirm)+'</p><p><b>失效</b>　'+esc(x.cancel)+'</p></article>'
 })
 const high=p.tower.length?'主板 '+p.high+' 板 '+p.tower.map(esc).join('、')+'。先核对高标是否出现负反馈，再看低位晋级。':'主板暂无连板高度。'
 return lhead('竞价到开盘','原分档内综合排序 · 同题材最多一只')+
 '<p class="ld-note"><b>09:25</b>　'+high+'若一字无换手，只作情绪参考。<br><b>09:30–10:00</b>　对照板块中军、分时均价与放量承接，检查以下条件。</p>'+
 (rows.length?'<div class="fp-cards">'+rows.join('')+'</div>':'<p class="ld-note">不从暂缓名单强行递补。</p>')+
 '<p class="ld-note"><b>反包跟踪</b>　'+(p.repair.map(x=>pickLink(x.c)+' '+esc(x.g+' · '+x.tier+' · 收复参考 '+lv(x.threshold,' 元'))).join('　')||'没有通过板块压力复核的反包候选')+
 (p.repair.length?'。先核对板块止跌，再看能否放量站回参考价，冲高回落则不确认。':'')+'</p>'+
 (wind?'<section class="ld-panel"><b>盘中风向标 · 用来验证题材强度</b>'+wind+'</section>':'')+
 ltable(['板块风向','周期','封板','高度代表','中军候选','跌停反馈','主板成交榜反馈','板块净额 / 亿'],p.leaders.map(g=>lrow([esc(g.name),esc(g.scene),g.up,esc(g.height||'—'),esc(g.mid||'—'),esc(g.pressure||'待核'),esc(g.capital||'缺少匹配'),signed(g.net)])))
}
function capTable(){
 const p=plan,t=p.turnover,b=t?.breadth
 if(!t)return '<p class="ld-note">当日成交榜未核验，未推断资金方向。</p>'
 const bands=b?[['大票 ≥500 亿',b.large],['小票 ＜100 亿',b.small],['主板样本',b.all]]:[]
 const explanation=b?.sample?'腾讯当日行情，固定抽取代码尾数为 '+(b.tails||[3]).join('、')+' 的沪深主板股票。样本不代表全市场，未推断成交总量变化。':b?'东方财富主板记录 '+b.received+' / '+b.universe+'，仅统计有成交与市值的普通股。':'主板分组缺失。'
 return lhead('成交额前 20 · 资金方向',t.source+' · '+p.date)+
 (t.main.some(x=>x.net!=null)?'<p class="ld-note">主板榜内净流入靠前　'+esc(p.inflow.join('、')||'暂无正净额证据')+'<br>主板榜内主力净流出靠前　'+esc(p.outflow.join('、')||'暂无负净额证据')+'</p>':'<p class="ld-note">当日榜单未提供主力净额，— 表示缺失。成交额不能用于推算净买入。</p>')+
 (b?ltable(['主板总市值分组','上涨 / 样本','涨跌中位','成交额 / 亿','主力净额 / 亿'],bands.filter(([,v])=>v).map(([k,v])=>lrow([k,lratio(v.red,v.count),signed(v.median,'%'),lv(v.amount),signed(v.net)]))):'')+
 '<p class="ld-note">'+esc(explanation)+' 分组与计划排除 ST 和退市标记。成交额衡量交易活跃度，主力净额采用东方财富资金分类，不能确认机构身份。'+(p.previous?' 前一交易日主板可比成交 '+amount(p.previous)+'。':'')+'</p>'+
 '<div id="fp-ranks"></div>'+
 '<details class="fp-fold"><summary>主板榜按原题材与行业拆分</summary>'+ltable(['方向','依据','涉及股票','成交额 / 亿','净额 / 亿','价格中位','判断'],p.directions.map(x=>lrow([esc(x.g),esc(x.source),esc(x.names.join('、')),lv(x.amount),signed(x.net),signed(x.median,'%'),esc(x.bias)])))+'</details>'
}
function fillRanks(){
 const t=plan.turnover
 if(!t)return
 const rows=t[rankMode]
 $('fp-ranks').innerHTML='<div class="mtools">'+['main','wide'].map(k=>button('data-fprank="'+k+'" aria-pressed="'+(k===rankMode)+'"',k==='main'?'主板前 20':'沪深前 20 · 对照')).join('')+'<small>沪深榜中创业板、科创板共 '+t.wide.filter(x=>x.board!=='主板').length+' 席，仅供参考</small></div>'+
 ltable(['排名 · 股票','成交额 / 亿','主力净额 / 亿','涨跌','原题材或行业','收盘','换手','市值 / 亿','昨日主板排名'],rows.map((x,i)=>lrow([
 '<b>'+String(i+1).padStart(2,'0')+'　'+esc(x.n)+'</b><small>'+x.c+' · '+x.board+'</small>',lv(x.amt),signed(x.net),signed(x.chg,'%'),esc(x.theme)+'<small>'+esc(x.basis)+'</small>',lv(x.px),lv(x.turn,'%'),lv(x.cap),rankMode==='main'&&plan.hasPrior?x.lastRank||'新入榜':'—'])))
}
function fillMarks(){
 const a=Object.entries(plan.marks),selected=a.filter(([,v])=>markMode==='全部'||markMode in v)
 const tabs=['全部',...markList].map(k=>button('data-fpmark="'+k+'" aria-pressed="'+(k===markMode)+'"',k+' '+a.filter(([,v])=>k==='全部'||k in v).length)).join('')
 $('fp-marks').innerHTML='<div class="mtools">'+tabs+'</div>'+
 (selected.length?ltable(['重点股','标记','主概念','涨跌','量 / 昨','原分层','入选证据'],selected.map(([c,v])=>{
  const x=quoteBy(c)
  return lrow([pickLink(c)+'<small>'+c+'</small>',marksHtml(c),esc(x.g),signed(x.chg,'%'),lv(x.vol,'×'),esc(x.tier||'仅观察'),'<div class="ld-wrap">'+esc(Object.values(v).join('。'))+'</div>'])
 })):'<p class="ld-note">当日没有符合该定义的股票。</p>')
}
function showPlan(v){
 if(!plan){v.innerHTML='<p class="ld-note">所选日期没有已核验的次日计划。历史日期不套用最新成交榜。'+button('data-lossreload','重新读取')+'</p>';return}
 v.innerHTML=planIntro(true)+'<div id="qbox" hidden></div>'+tickets()+capTable()+
 lhead('重点股标记','风向标不等于竞价候选 · 点股名看量价')+'<div id="fp-marks"></div>'+
 '<details class="fp-fold"><summary>标记口径与排序依据</summary><p>日内龙头按同题材至少两只主板封板、最早首封分钟确定，同分钟并列。避风港要求弱市、昨日未跌、今日非涨停且涨幅至少 1%，盘中较昨收回撤不超 2%，收盘守住开盘与双均线、距高点不超 3%。断板反包为前日涨停、昨日断板、今日回封。低位新突破要求非一字首板、收盘突破前 20 日最高、较区间低点上涨不超 42%、五日涨幅不超 32%、价格不高于十日线 1.25 倍、日量至少为昨量 1.3 倍且不低于五日均量。</p><p>标记限五日池内符合价格市值条件的普通主板股。先保留原分层，再比较板块净额、成交榜中同题材标的、梯队与跌停压力。雷同板块去重。主板样本上涨不足四成视为弱市，分组缺失时参考上涨家数。个人观察计划仅用于次日验证。</p></details>'
 fillRanks();fillMarks()
}

function closeNote(){
 const r=plan?.review
 if(!r||r.date!==data.date||!Array.isArray(r.sections))return ''
 const sources=(r.sources||[]).filter(([,url])=>/^https:\/\//.test(url)).map(([name,url])=>'<a target="_blank" rel="noopener noreferrer" href="'+esc(url)+'">'+esc(name)+' ↗</a>').join('　')
 return '<section id="sessionNote" class="ld-panel"><div class="ld-title"><b>'+esc(r.title)+'</b><small>'+esc(r.date)+' · 收盘复盘</small></div>'+
 r.sections.map(([title,note])=>'<p><b>'+esc(title)+'</b>　'+esc(note)+'</p>').join('')+
 '<small>'+sources+'</small></section>'
}
function render(){
 renderBase()
 const v=$('mview')
 if(!v)return
 if(tab==='plan')return showPlan(v)
 if(plan&&tab==='daily')v.insertAdjacentHTML('afterbegin',closeNote()+planIntro())
 if(plan&&['auction','rotation','rebound'].includes(tab)){
  const msg=tab==='auction'?'竞价顺序　'+plan.focus:tab==='rotation'?plan.style+'　'+plan.interpret:'反包核对　'+(plan.repair.map(x=>quoteBy(x.c)?.n).join('、')||'暂无通过复核的标的')
  v.insertAdjacentHTML('afterbegin','<p class="ld-note">'+esc(msg)+'　'+button('data-tab="plan"','查看次日计划 →')+'</p>')
 }
}
function renderBase(){
 originalRender()
 const v=$('mview')
 if(!v||!['daily','rotation','auction','rebound','losses'].includes(tab))return
 if(!loss){
  const msg='<p class="ld-note">当日跌停明细尚未核验，概念压力暂缺。'+button('data-lossreload','重新读取')+'</p>'
  if(tab==='losses')v.innerHTML=msg
  else v.insertAdjacentHTML('afterbegin',msg)
  return
 }
 if(tab==='losses'){ledger(v);return}
 const order=('<p class="ld-note">'+(simulation&&data===vintage?'原版顺序。':(adjust?'同档内优先核对跌停压力较小的方向，保留原筛选范围与分档。':'已还原原始排序。')+button('data-ldorder',adjust?'看原排序':'结合跌停排序'))+' 板块承压时，先看昨日跌停股止跌和中军承接，再看'+(tab==='auction'?'接力与弱转强。':'个股放量收复分时均价。')+'</p>')
 const html=lossBrief()+(tab==='rotation'?lossMatrix():tab==='daily'?'':order)
 v.insertAdjacentHTML('afterbegin',html)
}

window.addEventListener('hashchange',()=>{const k=location.hash.slice(1);if(Object.hasOwn(tabs,k))change(k)})
start().then(()=>{if(Object.hasOwn(tabs,location.hash.slice(1)))box.scrollIntoView()})
})()
