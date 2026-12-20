"""Loss pressure is conditional on the prior ladder and today's surviving leaders."""
from collections import Counter
CORE={'高度核心','中军候选','独立高标'}

def phase(a,b,loss,prior,broken,held,mid,flow,repair):
    shrinking=a<b
    rising=prior is not None and loss>prior
    exitflow=flow is not None and flow<0
    if loss and shrinking and broken and not held and (rising or exitflow or loss>=2):
        return 3,'退坡风险高','原核心重挫且封板收缩。等高标止跌、跌停减少和新首板回补。'
    if loss and held and broken:
        return 1,'核心分化','原核心涨跌分化。观察承压的核心能否修复，若其余前排也转弱，退坡风险增加。'
    if loss and held:
        if mid or loss>=2:
            return 1,'内部淘汰','核心仍有承接，压力集中在部分成员。观察中位股能否止跌、低位能否晋级。'
        return 1,'局部分歧','核心仍有承接，先看负反馈能否止于个别成员。'
    if loss and (broken or mid>=2 or (shrinking and (rising or loss>=2)) or (loss>=2 and exitflow)):
        return 2,'退坡待确认','留意亏损向中军和前排扩散。若新增跌停收敛且核心修复，重新评估。'
    if loss and a>=b and a:
        return 1,'强弱分化','涨停仍有支撑，核对低位新股与老高标能否同时获得承接。'
    if loss:
        return 1,'局部承压','先核实个股事件和跌停扩散范围，暂不足以确认板块退潮。'
    if prior and repair and a>=b and a:
        return -1,'止跌修复','昨跌停股有翻红，观察能否传到中军和连板梯队。'
    if prior:return 0,'跌停收敛','继续观察昨跌停股能否止跌，暂不确认回流。'
    if a>b and a>=2:
        return 0,'封板扩张','比较新首板晋级和资金延续性。'
    return 0,'封板收缩' if shrinking else '观察','结合原有梯队与量价判断。'

def analyse(data,d,journal,saved,label):
    dates=data['dates']
    down=[saved(day) for day in dates[:-1]]+[data]
    books=[journal(day) for day in dates]
    ups=[]
    for day,book in zip(dates,books):
        if book:
            ups.append(Counter(label(r['g']) for r in book['rows'] if r['h']))
        elif day in d['dates']:
            i=d['dates'].index(day)
            ups.append(Counter(label(r['g']) for r in d['rows'] if r['path'][i]))
        else:ups.append(None)
    falls=[Counter(r['g'] for r in x['rows']) if x else None for x in down]
    names=set().union(*(set(p) for p in ups+falls if p))
    by={label(g['g']):g for g in d['groups']}
    stocks={x['c']:x for x in d['rows']}
    losses=data['rows']
    repair=data['repair'] or []
    groups=[]
    for name in sorted(names):
        u=[v[name] if v is not None else None for v in ups]
        f=[v[name] if v is not None else None for v in falls]
        rows=[x for x in losses if x['g']==name]
        exposed=[x for x in rows if not x.get('isolated')]
        mid=sum(x['role']=='中位连板' for x in exposed)
        core=[r['n'] for r in exposed if r['role'] in CORE]
        anchors=[]
        if books[-2]:
            peers=[x for x in books[-2]['rows'] if x['h'] and label(x['g'])==name]
            height=max((x['h'] for x in peers),default=0)
            for x in peers:
                if (height>=2 and x['h']==height) or x.get('seat')=='中军候选' or x.get('role') in ('中军候选','中军'):
                    now=stocks.get(x['c'],{})
                    if any(z.get('isolated') and z['c']==x['c'] for z in rows):continue
                    anchors.append(dict(n=x['n'],chg=now.get('chg'),sealed=bool(now.get('h'))))
        weak=any((x['chg'] or 0)<=-5 for x in anchors)
        held=any(x['sealed'] or (x['chg'] or 0)>0 for x in anchors)
        g=by.get(name,{})
        red=sum(x['g']==name and x['status']=='翻红' for x in repair)
        risk,state,guide=phase(u[-1],u[-2] or 0,len(exposed),f[-2],core or weak,held,mid,g.get('net'),red)
        ref=name.startswith('行业·') or name=='待归类'
        if ref:risk,state,guide=0,'仅供对照','没有确认原炒作概念，不计入概念退坡信号。'
        elif rows and not exposed:risk,state,guide=0,'独立事件','已单独标注个股事件，不外推板块。'
        groups.append(dict(g=name,u=u,f=f,core=core,mid=mid,anchors=anchors,red=red,ref=ref,
            reversal=sum(x.get('ago')==1 for x in rows),new=sum(x['run']==1 for x in rows),
            risk=risk,state=state,guide=guide,net=g.get('net'),proxy=g.get('proxy')))
    groups.sort(key=lambda g:(g['ref'],-g['risk'],-g['f'][-1],-g['u'][-1],-sum(n or 0 for n in g['u'])))
    prior=down[-2]
    counts=Counter(r['status'] for r in repair)
    high=sum(x['role'] in CORE or (x.get('height') or 0)>=4 for x in losses)
    yesterday=[x for x in d['rows'] if x['path'][-2]]
    known=[x for x in yesterday if x.get('chg') is not None]
    chain=[x for x in known if (x.get('y') or 0)>=2]
    losers={r['c'] for r in losses}
    reversals=sum(x['c'] in losers for x in yesterday)
    unknown=sum(g['f'][-1] for g in groups if g['ref'])
    delta=len(losses)-len(prior['rows']) if prior else None
    spread=sum(g['f'][-1]>0 and not g['ref'] for g in groups)
    new=sum(r['run']==1 for r in losses)
    title=('前日明细待补' if delta is None else '跌停增加' if delta>0 else '跌停收敛' if delta<0 else '跌停持平')
    if delta is not None and delta>0 and u_count(ups[-1])>u_count(ups[-2]):
        title='涨跌停同步增加'
    if delta is not None and delta<0 and counts['翻红']>0:title='跌停收敛，出现修复'
    return dict(groups=groups,summary=dict(title=title,prev=len(prior['rows']) if prior else None,
        new=new,high=high,mid=sum(x['role']=='中位连板' for x in losses),reversal=reversals,
        recent=sum((x.get('ago') or 99)<=5 for x in losses),yesterday=len(yesterday),
        crash=sum(r['chg']<=-7 for r in known),base=len(known),chain=len(chain),
        chainCrash=sum(r['chg']<=-7 for r in chain),spread=spread,unknown=unknown,
        repair=dict(counts),one=sum(r.get('one',False) for r in losses),
        bars=sum('vol' in r for r in losses),common=sum(g['f'][-1]>0 and g['u'][-1]>0 and not g['ref'] for g in groups)))

def u_count(counter):
    return sum((counter or {}).values())
