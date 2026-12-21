"""Date-checked public sector evidence. Never sum overlapping concept flows."""
import json, re, math
from html import unescape
from pathlib import Path
from datetime import date, timedelta
from collect import read

# Matched outside universe, not the total flow of our custom groups.
PROXY={'网络安全':'网络安全','机器人':'机器人概念','半导体':'芯片概念','汽车':'新能源汽车','消费':'大消费',
       '电网设备':'智能电网','电力':'电力','算力':'算力租赁','华为':'华为概念',
       'DeepSeek':'DeepSeek概念','锂电池':'锂电池','AI应用':'AI应用','量子科技':'量子科技',
       '商业航天':'商业航天','通信':'5G','医药':'创新药','银行':'银行','煤炭':'煤炭'}
SUB={'机器人':{'关节与传动':'关节|减速器|丝杠|电机铁芯|传动','感知与灵巧手':'传感|灵巧手|手套','本体与应用':'具身智能|宇树|外骨骼'},
     '半导体':{'封装测试':'封装|封测|集成电路测试','存储':'存储','材料设备':'半导体设备|石英砂|半导体材料|磷化铟'},
     '算力':{'液冷散热':'液冷|冷却','数据中心供电':'直流|电源|变压器','光互联':'光模块|CPO'},
     '锂电池':{'固态电池':'固态电池'},'电力':{'绿电':'光伏|风电|水电','热电':'热电'},
     '汽车':{'新能源整车':'氢能|电动|新能源重卡'},'消费':{'出行':'酒店|旅游','零售':'百货|零售'}}
EXTRA={'关节与传动':'减速器','感知与灵巧手':'灵巧手','封装测试':'先进封装','存储':'存储芯片','固态电池':'固态电池'}
ALLOWED=set(PROXY.values())|set(EXTRA.values())|{'高股息精选','红利股','高股息','人形机器人','低波红利','银行','公用事业','黄金概念','水务','高速公路'}
def clean(s):
    return ' '.join(unescape(re.sub('<[^>]*>',' ',s)).split())

def flows(day):
    raw=read('https://metafunt.com/moneyflow',encoding='utf-8')
    body=clean(re.sub(r'<(script|style)\b.*?</\1>',' ',raw,flags=re.S|re.I))
    if not (re.search(re.escape(day)+r'\s*同花顺概念板块资金流向',body) or
            re.search(r'交易日\s*'+re.escape(day)+r'\s*净流入板块',body)):
        raise ValueError('flow date mismatch')
    data={}
    def add(name,net,change):
        name=re.sub(r'\s*(成分股.*|88\d{4}.*)$','',name).strip()
        if name not in ALLOWED: return
        val=re.fullmatch(r'([+\-−]?[\d,.]+)\s*(?:亿|亿元)?',net.strip())
        dv=re.search(r'(增加|减少)\s*([\d,.]+)',change)
        if not val:return
        z=float(val[1].replace(',','').replace('−','-'))
        if math.isfinite(z):
            data[name]=[z,round(float(dv[2].replace(',',''))*(1 if dv[1]=='增加' else -1),2) if dv else None]
    for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>',raw,re.S|re.I):
        td=[clean(v) for v in re.findall(r'<td\b[^>]*>(.*?)</td>',row,re.S|re.I)]
        if len(td)>=6 and '%' in td[1]:add(td[0],td[4],td[5])
    for name in sorted(ALLOWED,key=len,reverse=True):
        m=re.search(r'(?:^|\s)'+re.escape(name)+r'\s*([+\-−][\d,.]+)\s*[↑↓]?\s*((?:增加|减少)\s*[\d,.]+)',body)
        if m and name not in data:add(name,m[1],m[2])
    return data

def benchmark(ticker,dates):
    start=(date.fromisoformat(dates[-1])-timedelta(days=40)).isoformat()
    raw=read('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get',
             {'param':f'{ticker},day,{start},{dates[-1]},22,qfq'})['data'][ticker]
    values=raw.get('day') or raw.get('qfqday') or []
    if len(values)<6 or [r[0] for r in values[-5:]]!=dates:
        raise ValueError('incomplete index')
    return [round((float(values[i][2])/float(values[i-1][2])-1)*100,2) for i in range(-5,0)]

def sources(d):
    data={}
    for label,sym in [('sh','sh000001'),('sz','sz399001'),('wide','sh000300'),('div','sh000015')]:
        try:data[label]=benchmark(sym,d['dates'])
        except Exception as ex:print('INDEX unavailable',label,type(ex).__name__)
    try: data['flow']=flows(d['date'])
    except Exception as ex:
        print('FLOW unavailable',type(ex).__name__)
        data['flow']={}
    print('CHECK flow',len(data['flow']),sorted(data['flow']),'indices',list(data))
    return data

def signed(v):
    return f'{v:+.2f}'.rstrip('0').rstrip('.')

def handoffs(d,by):
    rows=d['rows']
    prior={}
    for r in rows:
        if r['beforeRun']>=4:prior.setdefault(r['oldTheme'],[]).append(r)
    events=[]
    for name,leaders in sorted(prior.items()):
        height=max(r['beforeRun'] for r in leaders)
        top=[r for r in leaders if r['beforeRun']==height]
        # A tied leader still advancing means the sector has not lost its top rung.
        if any(r['closingRun'] or r.get('limitNote') or r.get('chg') is None for r in top):continue
        g=by.get(name)
        if not g:continue
        old='、'.join(r['n'] for r in top)
        first=[r for r in rows if r['g']==name and r['h']==1 and not r['beforeRun'] and not r.get('limitNote')]
        rotation=(g['ns'][-1]>=g['ns'][-2] and g['strong']>=2)
        carry=g['carry']>0 or g['flowSupport']>0
        negative=(g['flowSupport']<0 or g['carry']<0 or any(r['chg']<=-7 for r in top))
        weak=g['ns'][-1]<g['ns'][-2]
        evidence=[]
        if rotation:evidence.append('封板数持平或增加且至少两只放量')
        elif weak:evidence.append('板块封板减少')
        if g['flowSupport']>0:evidence.append('相关概念净流入')
        if g['flowSupport']<0:evidence.append('相关概念净流出')
        if g['carry']<0:evidence.append('昨日涨停股平均下跌')
        elif g['carry']>0:evidence.append('昨日涨停股仍有溢价')
        if any(r['chg']<=-7 for r in top):evidence.append('原高标大跌')
        if d['mode']=='防守':evidence.append('市场处于防守期')
        if not evidence:evidence.append('等待板块出现更多承接')
        for r in first:
            if not r['watch']:continue
            # A break alone is never a reason to promote the entire group.
            good=rotation and carry and not negative and r['lowBase'] and r['turn']<30 and r['vol']<4
            bonus=(.5 if d['mode']=='防守' else 1.2) if good else 0
            reason='板块有承接' if good else '先看板块修复' if weak or negative else '等同梯队验证'
            if r['vol']>=4:reason+='，留意巨量分歧'
            r['handoff']=dict(leader=old,height=height,reason=reason,bonus=bonus)
            r['watch'].append('断板补涨')
        events.append(dict(g=name,leader=old,height=height,why=evidence,
            first=[r['c'] for r in first]))
    d['handoffs']=events
    print('HANDOFF',[(e['g'],e['leader'],e['height'],len(e['first'])) for e in events])
    print('SCOPE',[(x['n'],x.get('state')) for x in rows if x.get('scopePlus')])


def read_cycle(d,ctx,phase_fn):
    gs,rows=d['groups'],d['rows']
    by={g['g']:g for g in gs}
    flow=ctx.get('flow',{})
    risk=d['mode']=='防守'
    days=d['dates']
    timeline=[]
    for i,m in enumerate(d['mood']):
        sorted_groups=sorted((g for g in gs if g['ns'][i]),key=lambda g:(-g['ns'][i],g['g']))
        adv=m.get('advance')
        phase=phase_fn(d['mood'][:i+1])[0] if i else ('冰点观察' if adv is not None and adv<=1000 else '窗口首日')
        if i==len(days)-1:phase=d['phase']
        elif i:
            try:
                snapshot=json.loads((Path('market')/(days[i]+'.json')).read_text(encoding='utf-8'))
                if snapshot.get('date')==days[i]:phase=phase_fn(d['mood'][:i+1],snapshot.get('premium'))[0]
            except (OSError, ValueError):pass
        timeline.append(dict(phase=phase,top=[[g['g'],g['ns'][i]] for g in sorted_groups[:3]]))
    def last(k):
        return ctx[k][-1] if ctx.get(k) else None
    div,wide=last('div'),last('wide')
    spread=round(div-wide,2) if None not in (div,wide) else None
    weak_index=wide is not None and wide<0
    deflow=next((k for k in ('高股息精选','高股息','红利股','低波红利') if k in flow),None)
    if not risk and not weak_index:
        defensive='大盘没有明显防守压力。红利强弱仅作风格对照。'
    elif spread is None:
        defensive='指数对照缺失，暂不判定避险轮动。'
    elif spread<=0:
        defensive='红利未跑赢沪深300，暂不支持防守切换。'
    elif div<=0:
        defensive='红利相对抗跌，绝对收益仍未转正。先观察防守需求，不能据此认定资金流入。'
    elif deflow and flow[deflow][0]>0:
        defensive='红利相对走强，相关概念也录得正净额，防守轮动的证据增强。'
    else:
        defensive='红利逆势走强，关注防守轮动。仍需同向资金数据验证。'
    context=dict(**ctx,timeline=timeline,spread=spread,defensive=defensive,deflow=deflow)
    prior_flows=[]
    for day in days[:-1]:
        try:
            archive=json.loads((Path('market')/(day+'.json')).read_text(encoding='utf-8'))
            prior_flows.append(archive.get('rotation',{}).get('flow',{}) if archive['date']==day else {})
        except (OSError, ValueError, KeyError):
            prior_flows.append({})
    is_thin=risk and (weak_index or (d.get('premium') or 0)<0)
    from statistics import median
    shelter=[]
    for g in gs:
        name=g['g']
        ns=g['ns']
        n,m=ns[-1],ns[-2]
        same=[r for r in rows if r['g']==name]
        now=[r for r in same if r['h']]
        # Coverage is the previous session's original group, not today's survivors.
        old=[r for r in rows if r.get('old')==name and r.get('chg') is not None]
        avg=round(sum(r['chg'] for r in old)/len(old),2) if old else None
        breadth=sum(r['chg']>0 for r in old)
        label=PROXY.get(name,name)
        net,delta=flow.get(label,[None,None])
        series=[f.get(label,[None])[0] for f in prior_flows]+[net]
        fresh=max(ns[:3])<=1 and m<=1 and n>=2
        rebound=max(ns[:-2])>m and n>m
        prev_hot=max(ns[:-1])>=4
        if not n: scene='退潮' if prev_hot else '休整'
        elif n<m and prev_hot: scene='高位分歧' if g['k'] else '降温'
        elif fresh:scene='新题材试探'
        elif n>m and m>=5 and m>ns[-3] and n>=max(ns[-3:]):scene='持续扩散'
        elif rebound:scene='回流修复'
        elif n>m:scene='主线扩散' if n>=5 and m>=3 else '扩散'
        elif n>=4 and g['k']:scene='持续活跃'
        elif n<m:scene='收缩'
        else:scene='局部轮动'
        strong=g['strong']
        branches=[]
        for sub,pat in SUB.get(name,{}).items():
            members=[x for x in same if re.search(pat,' '.join(x['tags']+[x['why']]))]
            hits=[x['n'] for x in members if x['h']]
            before=sum(x['path'][-2] for x in members)
            if not hits:continue
            branches.append(dict(name=sub,prev=before,names=hits,proxy=EXTRA.get(sub)))
        # Only use tag co-occurrence as evidence for thematic overlap.
        links={}
        for r in now:
            for tag in sorted(set(r['tags'])):
                if tag!=name and tag in by and max(by[tag]['ns'][:-1])>=3:
                    links.setdefault(tag,[]).append(r['n'])
        # A broad outside proxy is not an exact match and receives less weight.
        proxy_weight=.5 if name in ('汽车','算力','消费','通信') else 1
        fund=0 if net is None else proxy_weight*((1 if net>0 else -1 if net<0 else 0)*1.6+
            (.4 if delta is not None and delta>0 and net>0 else -.4 if delta is not None and delta<0 and net<0 else 0))
        if net is not None and series[-2] is not None:
            if net>0 and series[-2]>0:fund+=.4*proxy_weight
            if net<0 and series[-2]<0:fund-=.4*proxy_weight
        carry=0 if len(old)<2 else (.75 if avg>0 and 2*breadth>=len(old) else -1 if avg<0 else 0)
        structure=min(n,6)*.55+min(strong,4)*.4+min(g['k'],2)*.5+max(-2,min(2,n-m))*.45
        shock= -1 if g['drain'] and n<m and not (net and net>0) else 0
        support=0
        if name in ('银行','公用事业','电力','煤炭','黄金','交运','水务','高速公路','医药','消费'):
            gains=[r['chg'] for r in same if r.get('chg') is not None]
            if gains:
                med=round(median(gains),2)
                broad=len(gains)>=3 and sum(v>0 for v in gains)*2>len(gains)
                relative=broad and med>0 and wide is not None and med>wide
                bid=relative and net is not None and net>0 and (weak_index or risk)
                if bid and spread is not None and spread>0 and div>0:support=.7
                tag=('样本较少' if len(gains)<3 else '防守轮动待确认' if bid else
                     '相对走强，待验证资金' if relative else '未见普遍走强')
                shelter.append(dict(name=name,size=len(gains),median=med,status=tag,relative=relative))
        # Compare relative participation, not only absolute counts.
        k0=sum(x['y']>=2 for x in rows if x.get('old')==name)
        share=round(100*n/d['up'],2) if d['up'] else None
        prevShare=round(100*m/d['counts'][-2],2) if d['counts'][-2] else None
        stable=share is not None and prevShare is not None and share>=prevShare*.90
        resilient=bool(n>=4 and n<=m and stable and g['k']>=2 and g['k']>=k0 and strong>=2 and
                       carry>0 and fund>=0 and not g['drain'])
        focused=bool(1<=n<=3 and n<m and g['k'] and carry>0 and fund>0 and not g['drain'])
        if resilient:scene='主线分歧偏强'
        elif focused:scene='缩圈待验证'
        g.update(resilient=resilient,focused=focused,kBefore=k0,share=share,prevShare=prevShare)
        heat=round(structure+fund+carry+shock+support+int(resilient),2)
        checks=[]
        if support:checks.append('防守风格占优，观察是否有更多同类股跟上')
        if n and n>m and net is not None and net<0:checks.append('封板增加但资金净额为负，注意局部抱团')
        if n and g['k']==0:checks.append('全是首板，先看能否走出二板')
        elif n>=5 and g['k']==1:checks.append('只有一只连板，需更多首板晋级')
        elif n and g['k']==n:checks.append('没有新增首板，先看后排补位')
        if old and avg<0:checks.append('昨日封板股平均回报为负，留意兑现')
        if net is None:checks.append('缺少对应资金净额，先用封板与成交验证')
        if g['drain']:checks.append('中位掉队，若原核心企稳且新增首板回补，可重新评估')
        if not checks:checks.append('看前排溢价能否传到中军和后排')
        g.update(scene=scene,heat=heat,proxy=label,net=net,series=series,delta=delta,avg=avg,positive=breadth,
                 sample=len(old),branches=branches,links=links,checks=checks,
                 shelter=support,hotBefore=prev_hot,flowSupport=fund,carry=carry)
    hot=sorted((g for g in gs if g['ns'][-1]>=2),key=lambda g:(-g['heat'],-g['ns'][-1],g['g']))
    cooled=sorted((g for g in gs if g['hotBefore'] and g['ns'][-1]<g['ns'][-2] and not (g['resilient'] or g['focused'])),
                  key=lambda x:x['ns'][-1]-x['ns'][-2])
    context['shelter']=sorted(shelter,key=lambda s:(not s['relative'],-s['size']))
    context['cooled']=[g['g'] for g in cooled]
    context['emerging']=[g['g'] for g in hot if g['scene']=='新题材试探']
    context['recovering']=[g['g'] for g in hot if g['scene']=='回流修复']
    d['directions']=[g['g'] for g in hot[:4]]
    handoffs(d,by)
    candidates=[r for r in rows if r['watch']]
    for r in candidates:
        g=by[r['g']]
        n=g['ns'][-1]
        reasons=[g['scene']]
        if g['net'] is not None:reasons.append(g['proxy']+'净额'+signed(g['net'])+'亿')
        if g['shelter']:reasons.append('防守方向相对走强')
        if g['carry']<0:reasons.append('昨日封板股承压')
        adj=0
        if r.get('scopePlus'):reasons.append('总市值不足100亿')
        if r.get('handoff'):
            event=r['handoff']
            reasons.append(event['leader']+str(event['height'])+'板断板，'+event['reason'])
            adj+=event['bonus']
        if is_thin:
            if r['excess']:adj-=2;reasons.append('退潮期防兑现')
            if r['h']==1 and n>=3 and r['confirmed']:adj+=1;reasons.append('分歧后回封')
            if n<=2 and g['flowSupport']<=0:adj-=1;reasons.append('同向支撑偏弱')
        elif d['phase'] in ('回暖','冰点后回暖','发酵') and r['h']==2 and g['strong'] and n>=2:
            adj+=1;reasons.append('情绪修复且有板块配合')
        if cooled and g['scene'] in ('持续扩散','回流修复','新题材试探','主线扩散') and g['flowSupport']>0 and g['strong']>=2:
            adj+=.6
            reasons.append('热点降温时有放量和净流入配合')
        if g['drain']:
            reasons.append('原方向待修复')
        # No blanket points for another group's failure.
        r['contextScore']=round(.8*g['heat']+adj,2)
        r['priority']=round(r['score']+r['contextScore'],2)
        r['rationale']=reasons
    from leadership import apply
    ranked=apply(d,context)
    d['ranked']=[r['c'] for r in ranked]
    for event in d['handoffs']:
        event['first'].sort(key=lambda c:d['ranked'].index(c) if c in d['ranked'] else len(rows))
    context['firstLook']=[r['c'] for r in ranked if r['tier']=='先看承接'][:3]
    context['cautious']=is_thin
    d['rotation']=context
    print('ROTATION',d['date'],d['directions'],context['firstLook'],context['cooled'])
    return d
