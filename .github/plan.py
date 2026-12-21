"""A close-only observation overlay. Never re-label a prior call from later prices."""
from collections import Counter,defaultdict
import json
from turnover import read, save, ROOT, ordinary, board, stats
import signals
from collect import check

def regime(b,rank,previous):
    if not b or not b.get('large') or not b.get('small'):
        return '大小盘待核','主板分组行情不足。只看榜内成交与原有情绪，不推断大小盘轮动。'
    l,s=b['large'],b['small']
    up=lambda a:a['red']/a['count']>=.55 and a['median']>0
    weak=lambda a:a['red']/a['count']<=.5 and a['median']<=0
    if min(l['count'],s['count'])<20:return '样本不足','大小盘样本不足，暂缓判断。'
    liquid=rank and rank['red']>rank['count']/2 and (rank['net'] or 0)>0
    if up(l) and liquid:
        return '大票与活跃资金共振','大市值股多数上涨，活跃主板股多数收红且主力净额为正。短线延续有支持，继续核对中军量能。'
    if weak(l) and up(s):
        steady=previous and b['all']['amount']<=previous['all']['amount']*1.03
        return ('存量轮动倾向' if steady else '小票占优'),('主板成交未明显放大。' if steady else '尚不能确认存量博弈。')+'大票偏弱，小票活跃，缩短观察窗口，冲高不扩散就下调预期。'
    if up(l):
        return '大票偏强，净额待确认','大票有承接，活跃榜未形成同步正反馈。核对量价能否从中军扩散到前排。'
    if weak(l) and weak(s):
        return '大小票同步偏弱','两组上涨均不占多数。先观察跌停收敛与高标止跌，单只高开不代表板块修复。'
    return '大小票分化','两组尚未形成一致优势，以有资金配合的板块前排和中军为验证点。'

def mark(rows,weak):
    pool=[x for x in rows if signals.main_board(x)]
    leaders=defaultdict(list)
    for x in pool:
        if x['h'] and x.get('f'):leaders[x['g']].append(x)
    tags={}
    for x in pool:
        if not x.get('scope') or not x.get('px'):continue
        a={}
        peers=leaders[x['g']]
        if x['h'] and len(peers)>=2 and x.get('f')==min(p['f'] for p in peers):
            tie=sum(p['f']==x['f'] for p in peers)>1
            a['日内龙头']=x['f']+(' 并列首封' if tie else ' 首封')+'，同题材主板封板 '+str(len(peers))+' 只'
        if x['path'][-3:]==[1,0,1] and not x.get('beforeRun') and not x.get('limitNote'):
            a['断板反包']='前日封板、昨日断板、今日重新封板'
        if (x['h']==1 and x.get('lowBase') and not x.get('flat') and x.get('preHigh')
                and x['px']>x['preHigh'] and x.get('vol',0)>=1.3 and x.get('v5',0)>=1):
            a['低位新突破']=f"收盘 {x['px']} 突破前20日高点 {x['preHigh']}，量为昨量 {x['vol']:.2f} 倍"
        if (weak and not x['h'] and not x.get('risk') and x.get('chg',-1)>=1 and
            x.get('ma5') and x['px']>=x['ma5'] and x['px']>=x.get('open',float('inf')) and
            x['px']>=x.get('high',float('inf'))*.97 and x.get('ma10') and x['px']>=x['ma10']
            and x.get('closes') and x['low']>=x['closes'][-2]*.98 and x['closes'][-2]>=x['closes'][-3]):
            a['避风港']=f"弱市收涨 {x['chg']}%，守住开盘与五日线，距日高不超 3%"
        if a:tags[x['c']]=a
    return tags

def flows(day,d,snap):
    lookup={r['c']:r for r in d['rows']}
    rows=snap['main']
    for x in rows+snap['wide']:
        r=lookup.get(x['c'])
        if r and r['g']!='待归类':
            x['theme']=r['g']
            x['basis']='五日涨停'
        else:
            x['theme']=x['industry'] if x.get('industry') not in ('','-') else '待核'
            x['basis']='行业参考'
    parts=defaultdict(list)
    for x in rows:
        if ordinary(x):parts[(x['theme'],x['basis'])].append(x)
    out=[]
    for (name,source),items in parts.items():
        a=stats(items)
        net=a['net']
        bias=('净额缺失' if net is None else '量价偏强' if net>0 and a['median']>0 else
              '量价承压' if net<0 and a['median']<0 else '价格与净额分化')
        out.append(dict(g=name,source=source,bias=bias,names=[x['n'] for x in items],**a))
    return sorted(out,key=lambda a:-a['amount'])

def plan(d,snap,loss,previous,adv):
    day=d['date']
    temp=[dict(x) for x in d['mood']]
    if temp[-1].get('advance') is None:temp[-1]['advance']=adv
    phase=signals.cycle(temp,d.get('premium'))[0]
    b=snap.get('breadth') if snap else None
    main=stats([x for x in snap['main'] if ordinary(x)]) if snap else None
    prior=previous.get('breadth') if previous else None
    if prior and (not b or prior.get('sample') or b.get('sample') or prior['received']!=prior['universe'] or b['received']!=b['universe']):prior=None
    style,interpret=regime(b,main,prior)
    weak=(b['all']['red']<b['all']['count']*.4 if b else (temp[-1].get('advance') is not None and temp[-1]['advance']<2000))
    tags=mark(d['rows'],weak)
    directions=flows(day,d,snap) if snap else []
    by={x['g']:x for x in directions if x['source']=='五日涨停'}
    pressure={g['g']:g for g in (loss or {}).get('groups',[])}
    groups={g['g']:g for g in d['groups']}
    stocks={x['c']:x for x in d['rows']}
    if temp[-2].get('down') is None:temp[-2]['down']=d['down']
    stress=phase in ('退潮','冰点待确认','弱市分歧','数据待核') or style=='大小票同步偏弱' or d['down']-temp[-2]['down']>=5
    def context(g):
        name=g['g']
        p=pressure.get(name,{})
        flow=by.get(name,{})
        weight={'量价偏强':1,'量价承压':-1}.get(flow.get('bias'),0)
        penalty=max(0,p.get('risk',0))
        if g.get('net') is not None:weight+=1 if g['net']>0 else -1 if g['net']<0 else 0
        return weight-penalty,flow,p
    def key(x):
        g=groups[x['g']]
        s,_,p=context(g)
        core=x.get('seat') in ('高度龙头候选','中军候选','主动前排','二板前排')
        score=s+int(core)+int('日内龙头' in tags.get(x['c'],{}))+int(g.get('k',0)>0)
        if stress and not core:score-=2
        if style in ('存量轮动倾向','小票占优') and x.get('lowBase') and core:score+=1
        return (x.get('tier')!='先看承接',-score,d['ranked'].index(x['c']))
    pool=[stocks[k] for k in d.get('ranked',[]) if stocks[k].get('scope') and stocks[k].get('tier') in ('先看承接','等确认')]
    pool.sort(key=key)
    chosen=[]
    for x in pool:
        g=groups[x['g']]
        _,f,p=context(g)
        if p.get('risk',0)>=3 or any(z['g']==x['g'] for z in chosen):continue
        text=f"{g.get('scene',g['stage'])}，涨停 {g['ns'][-2]} → {g['ns'][-1]}，连板 {g['k']} 只"
        if p:text+='，'+p['state']+'（跌停 '+str(p['f'][-1])+' 只）'
        if f:text+='。主板榜内 '+ '、'.join(f['names'])+'，'+f['bias']
        if g.get('net') is not None:text+=f"。{g['proxy']}参照净额 {g['net']:+.2f} 亿"
        kind='一进二' if x['h']==1 else '二进三' if x['h']==2 else '高标延续'
        if '弱转强待验' in x['watch']:kind+=' · 弱转强'
        ref=g.get('mid') if g.get('mid')!=x['n'] else g.get('lead')
        confirm=('昨日分歧回封，核对竞价能否高开、量能能否跟上' if '弱转强待验' in x['watch'] else '核对竞价强度能否领先同梯队，开盘回踩有无承接')
        if ref:confirm+='，同步看'+ref+'能否稳住'
        if g['k']==0:confirm+='，首板群需出现晋级'
        if (p.get('risk') or 0)>=2:confirm+='，先等昨跌停股止跌'
        if (g.get('net') or 0)<0 and f.get('bias')=='量价偏强':
            confirm+='，榜内个股与板块净额背离，需更多同题材个股跟进'
        elif (g.get('net') or 0)<0:
            confirm+='，若板块持续净流出则降低优先级'
        if stress:confirm+='，单股高开不算确认'
        chosen.append(dict(c=x['c'],g=x['g'],kind=kind,explain=text+'。',confirm=confirm+'。',
            cancel=f"开盘放量跌破昨收 {x['px']:.2f} 元且未快速收回，或板块跌停扩散，撤销强势预期。"))
        if len(chosen)==3:break
    indicators=[]
    for label in ('日内龙头','避风港','断板反包','低位新突破'):
        items=[stocks[c] for c in tags if label in tags[c]]
        if not items:continue
        def importance(x):
            g=groups[x['g']]
            return (x.get('tier') in ('先看承接','等确认'),not x.get('flat'),x.get('tier')!='暂缓',
                    context(g)[0],g['ns'][-1],x.get('amt') or 0)
        r=max(items,key=importance)
        check_at={'日内龙头':'看同题材能否跟随首封股走强，孤立高开不确认。',
                  '避风港':f"若指数再转弱，看能否守住昨收 {r['px']} 元并继续强于指数。",
                  '断板反包':'看回封后是否留有溢价，再次低开走弱则修复存疑。',
                  '低位新突破':f"回踩前高 {r.get('preHigh','—')} 元时看是否缩量企稳，放量跌回则突破失效。"}
        indicators.append(dict(c=r['c'],label=label,rule=check_at[label]))
    rb=d.get('rebound',{})
    repair=[]
    for code in rb.get('order',[]):
        x=stocks[code]
        z=rb['data'][code]
        if z['tier']=='暂缓' or not x.get('scope') or pressure.get(x['g'],{}).get('risk',0)>=2:continue
        repair.append(dict(c=code,tier=z['tier'],threshold=z.get('threshold'),g=x['g']))
        if len(repair)==2:break
    towers=sorted([x for x in d['rows'] if signals.main_board(x) and x['h']>=2],key=lambda x:(-x['h'],x['f']))
    high=towers[0]['h'] if towers else 0
    tower=[x['n'] for x in towers if x['h']==high][:3]
    main_chain=Counter(x['h'] for x in d['rows'] if signals.main_board(x) and x['h'])
    leaders=[]
    for g in sorted(groups.values(),key=lambda g:-g['ns'][-1]):
        if g['ns'][-1]<2:continue
        _,f,p=context(g)
        leaders.append(dict(name=g['g'],scene=g.get('scene',g['stage']),up=g['ns'][-1],height=g['lead'],mid=g['mid'],
             pressure=p.get('state'),capital=f.get('bias'),net=g.get('net')))
        if len(leaders)==4:break
    caution='先看风险收敛' if stress else '先看防守中军' if d.get('playbook',{}).get('shelter') else '验证前排延续'
    previous_rank={x['c']:i+1 for i,x in enumerate(previous['main'])} if previous else {}
    if snap:
        for x in snap['main']:x['lastRank']=previous_rank.get(x['c'])
    topNet=sorted([x for x in (snap or {}).get('main',[]) if ordinary(x) and x['net'] is not None],key=lambda x:x['net'])
    inflow=[x['n'] for x in topNet[::-1] if x['net']>0][:3]
    outflow=[x['n'] for x in topNet if x['net']<0][:3]
    pace='若高开后量价背离或冲高回落，优先观察，不把短线轮动外推为持续主升。' if stress or style in ('小票占优','存量轮动倾向') else '若高标承接稳定、中军同步放量走强，再核对前排持续性。'
    groupnames='、'.join(z['g'] for z in chosen)
    return dict(date=day,version=1,phase=phase,advance=temp[-1].get('advance'),stress=stress,
        summary=caution,style=style,interpret=interpret,flow=d.get('playbook',{}).get('flow'),pace=pace,
        turnover=snap,rank=main,directions=directions,inflow=inflow,outflow=outflow,
        previous=prior['all']['amount'] if prior else None,hasPrior=bool(previous_rank),
        chain=main_chain,high=high,tower=tower,marks=tags,leaders=leaders,
        indicators=indicators,candidates=chosen,repair=repair,loss=bool(loss),
        focus=groupnames if groupnames else '暂无满足条件的接力方向')

def validate(out,d):
    check(out['date']==d['date'],'plan day')
    known={x['c'] for x in d['rows'] if x.get('scope') and signals.eligible(x)}
    check(set(out['marks'])<=(known) and all(x['c'] in known for x in out['candidates']+out['repair']),'scope violation')
    snap=out['turnover']
    if snap:
        check(out['date']==snap['date'],'quote day')
        for key in ['wide','main']:
            rows=snap[key]
            check(len(rows)==len({x['c'] for x in rows})==20 and all(x['amt']>=y['amt'] for x,y in zip(rows,rows[1:])),'rank')
            check(all(board(x['c'])==x['board'] and (key!='main' or x['board']=='主板') for x in rows),'board')

def optional(folder,day):
    path=ROOT/folder/(day+'.json')
    if not path.exists():return None
    obj=read(path)
    return obj if obj['date']==day else None

def main():
    day=read(ROOT/'archive.json')[0]
    d=read(ROOT/(day+'.json'))
    if len(d.get('dates',[]))<5:return
    snap=optional('turnover',day)
    # Dated supplement only; the original report keeps its original temperature.
    adv={'2026-12-18':1536}.get(day)
    out=plan(d,snap,optional('loss',day),optional('turnover',d['dates'][-2]),adv)
    # Preserve the supplementary dated close review across same-day refreshes.
    review=optional('reviews',day)
    if review and review.get('date')==day:
        out['review']=review
    validate(out,d)
    save(ROOT/'plans'/(day+'.json'),out)
    print('PLAN',day,out['phase'],out['style'],out['focus'],len(out['marks']),'marked',bool(snap))
    if not snap:print('::warning::Turnover snapshot pending for '+day)
if __name__=='__main__':main()
