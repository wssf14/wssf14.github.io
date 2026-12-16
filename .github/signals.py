"""Rank conditional watchlists. All decisions use the completed session only."""
import json
from pathlib import Path

def check(ok,why):
    if not ok:
        raise ValueError(why)

def cycle(a,premium=None):
    p,x=a[-2:]
    drop=x['down']-p['down'] if p['down'] is not None and x['down'] is not None else None
    gain=x['up']-p['up']
    adv=x.get('advance')
    y=p.get('advance')
    cold=adv is not None and adv<=1000
    if drop is not None and drop>=5 and gain<=0 and (adv is None or y is None or adv<=y or (premium is not None and premium<0)):
        return ('冰点待确认' if cold else '退潮','防守','跌停增加且封板未扩张，先看亏钱效应能否收敛。')
    if cold:
        return '冰点待确认','防守','上涨家数不足或等于一千。冰点可以延续，先看次日下跌范围能否收窄。'
    if drop is None or adv is None:
        return '数据待核','谨慎','情绪序列不全，暂不确认回暖。'
    if x['down']>=15:
        if drop<0 and premium is not None and premium>0:
            return '弱市局部修复','谨慎','跌停减少，昨日封板股平均收益转正或维持正值。跌停仍多，优先核对有承接的主线前排。'
        if drop>=0 and gain<0 and y is not None and adv<y:
            return '退潮','防守','上涨和涨停家数同步下降，跌停仍多且未减少。先核对核心能否止跌。'
        return '弱市分歧','谨慎','跌停仍多，广度与接力未同步改善。分别看板块强度和个股承接。'
    if y is not None and adv>y and drop<=0 and (gain>0 or y<=1000):
        if y<=1000: return '冰点后回暖','观察','普涨修复，观察昨日核心的开盘溢价和新首板能否晋级。'
        if adv>=4000 and x['up']>=70: return '高潮候选','谨慎','普涨且涨停集中，留意次日兑现与高位掉队。'
        return '发酵' if x['up']>=60 else '回暖','观察','上涨家数增加，跌停未扩大，观察主线能否形成持续梯队。'
    return '分歧','谨慎','广度、封板数和跌停压力尚未同步改善，留意高开后回落。'

def groups(rows):
    result=[]
    for name in sorted({r['g'] for r in rows}):
        same=[r for r in rows if r['g']==name]
        ns=[sum(r['path'][i] for r in same) for i in range(5)]
        now=sorted([r for r in same if r['h']],key=lambda r:(-r['h'],r['f'],r['c']))
        n,m=ns[-1],ns[-2]
        k=sum(r['h']>=2 for r in now)
        first=n-k
        lead=now[0] if n else None
        mid=max((r for r in now[1:] if r.get('amt')),key=lambda r:r['amt'],default=None)
        strong=sum(r.get('vol',0)>=1.3 and not r.get('flat') for r in now)
        prev=[r for r in rows if r.get('old')==name]
        floor=max((r['y'] for r in prev),default=0)
        middle=[r for r in prev if 2<=r['y']<floor]
        lost=sum(not r['h'] or r.get('chg',0)<0 for r in middle)
        drain=len(prev)>=4 and len(middle)>=2 and lost*2>=len(middle)
        trend=('暂无封板' if not n else '新出现' if not m and not sum(ns[:3]) else '修复' if not m
               else '扩散' if n>m else '分歧' if n<m and k else '收缩' if n<m else '延续' if k else '轮动')
        if n>=3 and k and first and strong>=2 and n>=m:
            view='梯队延续候选'
        elif n>=3 and n>m and strong>=1:
            view='扩散待接力'
        elif n>=2 and k and not first:
            view='缺少新首板'
        elif n<m:
            view='防掉队'
        else:
            view='看持续性'
        result.append(dict(g=name,ns=ns,stage=trend,k=k,strong=strong,view=view,
                           lead=lead['n'] if lead else '',mid=mid['n'] if mid else '',
                           yesterday=len(prev),middle=len(middle),lost=lost,drain=drain))
        for r in same:
            r['role']='前期成员' if not r['h'] else '独立' if n==1 else ('龙头候选' if r['h']>=2 else '首封代表') if r==lead else '中军候选' if r==mid else '跟风梯队'
    return sorted(result,key=lambda g:(-g['ns'][-1],-g['k'],-g['strong'],g['g']))

def main_board(r):
    return r['c'].startswith(('00','60')) and 'ST' not in r['n'].upper() and '退' not in r['n']

def eligible(r):
    p=r.get('px') or 0
    cap=r.get('cap') or 0
    return main_board(r) and 0<p<40 and (p<=30 or 0<cap<100)

def histories(d,previous=None):
    # Match the previous *trading day*. A five-session membership vector
    # alone can only see four consecutive boards before the current day.
    prev=d['dates'][-2]
    if previous is None:
        try:previous=json.loads((Path('market')/(prev+'.json')).read_text(encoding='utf-8'))
        except (OSError, ValueError):previous={}
    archive={x['c']:x for x in previous.get('rows',[]) if previous.get('date')==prev}
    for r in d['rows']:
        for key in ('mild','lunch','excess','accelerating','seat','seatWhy','tier','decision','skip','priority','rationale','contextScore','handoff','scopePlus','limitNote'):
            r.pop(key,None)
        old=archive.get(r['c'],{})
        r['priorSeal']=old.get('f') if old.get('h') else None
        r['beforeRun']=max(r['y'],old.get('closingRun',old.get('h',0)),r['h']-1)
        r['oldTheme']=r.get('old') or old.get('g') or r['g']
        r['closingRun']=r['h']
        if main_board(r) and r['beforeRun'] and r.get('closes') and (r.get('chg') or 0)>9:
            # Compare in cents with half-up rounding. Never rewrite the vendor pool.
            last=round(r['closes'][-2]*100)
            close=round(r['px']*100)
            if close==(last*11+5)//10 and abs((close/last-1)*100-r['chg'])<=.12:
                r['closingRun']=max(r['h'],r['beforeRun']+1)
                if r['closingRun']!=r['h']:
                    r['limitNote']='收盘价连续达涨停价 '+str(r['closingRun'])+' 天，涨停池与收盘口径不同。保留池内原数，单列跟踪，不作断板或新首板。'
        if r['beforeRun']>=4 and not r['h'] and not r['closingRun'] and (r.get('chg') is None or
                (r['chg']>9 and main_board(r) and not r.get('closes'))):
            r['limitNote']='前高标收盘状态待核，不触发断板补涨。'
        if r.get('limitNote') and r['closingRun']:
            r['role']='收盘高度观察'
    d['limitReview']=[x['c'] for x in d['rows'] if x.get('limitNote')]

def classify(r,g):
    h=r['h']
    main=main_board(r)
    r['scope']=eligible(r)
    r['scopePlus']=r['scope'] and r['px']>30
    r['score']=0
    r['confirmed']=r['z']>0 or r['end']>r['f']
    r['watch']=[]
    if not r['scope']:
        r['state']='仅板块'
        r['skip']='非普通沪深主板' if not main else '收盘价缺失' if not r.get('px') else '股价达到40元' if r['px']>=40 else '市值缺失' if not r.get('cap') else '超过30元且总市值达到100亿'
        return
    if not all(r.get(k) is not None for k in ('ma10','ma5','turn','cap','vol','v5','pos','gain')):
        r['state']='待核验'
        r['skip']='行情或指标不完整'
        return
    p=r['px']
    v=r['vol']
    heat=g['ns'][-1]
    mass=r['turn']
    r['rise20']=round((p/r['lo20']-1)*100,1)
    r['lowBase']=r['rise20']<=42 and r['gain']<=32 and p/r['ma10']<=1.25
    r['position']='低位起步' if r['lowBase'] else '高位' if r['rise20']>=60 or r['gain']>=40 else '中位'
    r['trend']='多头排列' if p>=r['ma5']>=r['ma10'] else '站上双线' if p>=max(r['ma5'],r['ma10']) else '双线下方' if p<min(r['ma5'],r['ma10']) else '均线之间'
    if r.get('limitNote'):
        r['state']='收盘高度观察' if r['closingRun'] else '待核验'
        r['skip']=r['limitNote']
        return
    if not h:
        r['state']='风险观察' if r['risk'] or r.get('chg',0)<=-5 else '未封板'
        if not r['risk'] and v>=1.3 and r['v5']>=1 and r['chg']>0 and p>r['open'] and p>=max(r['ma5'],r['ma10']) and p>=r['low']+.7*(r['high']-r['low']) and r['high']>r['low'] and heat>=2:
            r['state']='修复待确认'
        return
    reasons=[]
    if r['pair']:reasons.append('连续一字')
    elif r['flat']:reasons.append('一字无换手验证')
    # Observation exceptions cannot enter the primary list on their own.
    r['mild']=h==2 and 1<v<1.3 and r['v5']>=1 and '09:25'<=r['f']<='10:00' and r['end']<='10:30'
    r['lunch']=(h==1 and '13:00'<=r['f']<='13:05' and r['end']<='13:10' and
                r['lowBase'] and v>=1.3 and r['v5']>=1 and 0<mass<25)
    r['accelerating']=bool(h==2 and r['priorSeal'] and r['priorSeal']>='10:30' and
                           '09:25'<=r['f']<='10:00' and r['end']<='10:15')
    r['excess']=(v>=4 or mass>=30 or r.get('prevFlat',False) or
                 (r['bursts']>=2 and (r['position']=='高位' or mass>=25 or (r.get('prevVol') or 0)>=4)))
    if not r['lunch']:
        if r['f']>='13:00':reasons.append('午后首封')
        elif r['end']>='13:00':reasons.append('午后回封')
    if not r['f'] or r['f']<'09:25':reasons.append('首封信息待核')
    if not r['end'] or r['end']<r['f']:reasons.append('回封信息缺失')
    if v<1:reasons.append('缩量')
    elif v<1.3 and not r['mild']:reasons.append('较昨日放量不足')
    if r['v5']<1:reasons.append('低于前五日均量')
    if p<min(r['ma5'],r['ma10']):reasons.append('双线下方')
    if r['bursts']>=3:reasons.append('连板已三次放量')
    if reasons:
        r['skip']='、'.join(reasons)
        r['state']='排除'
        return
    r['state']='一进二' if h==1 else '二进三' if h==2 else '高位跟踪'
    r['watch'].append(r['state'])
    if (r['z']>=1 or r['end']>r['f']) and r['end']>=r['f']:r['watch'].append('弱转强待验')
    if h==2 and r['lowBase']:r['watch'].append('低位二进三')
    if r['mild']:r['watch'].append('温和放量')
    if r['lunch']:r['watch'].append('午后开盘观察')
    if r['accelerating']:r['watch'].append('封板提前')
    if r['excess']:r['watch'].append('兑现风险')
    elif r['bursts']>=2:r['watch'].append('连续放量')
    r['score']=sum([2*r['lowBase'],
        2*(r['trend']=='多头排列'),int(3<=mass<=22),2*int(r['confirmed']),
        int(r['v5']>=1.3),int(g['k']>0),
        -2*(r['bursts']>=2 and r['excess']),-2*(mass>=30),-2*(v>=4)])

def analyse(d,context=None,previous=None):
    rows=d['rows']
    for r in rows:
        if any(t in ('间接持股宇树','宇树科技','宇树') for t in r['tags']):
            r['tags']=list(dict.fromkeys([r['g']]+r['tags']))
            r['g']='机器人'
            r['why']='宇树产业链或股权关联'
        if r.get('vol') and r.get('vols') and r['vols'][-2]>0:
            check(r['vol']>0 and len(r['closes'])==5 and abs(r['closes'][-1]-r['px'])<=.021,'price consistency')
    check(len(rows)==len({x['c'] for x in rows}) and d['up']==sum(bool(x['h']) for x in rows),'bad membership')
    gs=d['groups']=groups(rows)
    by={g['g']:g for g in gs}
    histories(d,previous)
    drains=[g['g'] for g in gs if g['drain']]
    for r in rows:
        r.pop('transfer',None)
        classify(r,by[r['g']])
    shortlist=sorted([r for r in rows if r['watch']],key=lambda r:(-r['score'],r['px'],r['c']))
    d['ranked']=[x['c'] for x in shortlist]
    d['rules']='cycle-2'
    d['drains']=drains
    previous=[r['chg'] for r in rows if r['y'] and r.get('chg') is not None]
    d['premium']=round(sum(previous)/len(previous),2) if previous else None
    d['premiumN']=len(previous)
    d['profit']=sum(x>0 for x in previous)
    d['phase'],d['mode'],d['outlook']=cycle(d['mood'],d['premium'])
    from rotation import read_cycle, sources
    read_cycle(d,context if context is not None else sources(d),cycle)
    check(all(d['counts'][i]==sum(r['path'][i] for r in rows)==sum(g['ns'][i] for g in gs) for i in range(5)),'archive totals mismatch')
    check(all(x['scope'] and x['vol']>1 and x['v5']>=1 and (x['vol']>=1.3 or x['mild']) and not x['flat'] and
              (x['end']<'13:00' or x['lunch']) and (not (x['mild'] or x['lunch']) or x['tier']!='先看承接') for x in shortlist),'watch filters')
    print('CHECK analysed',d['date'],d['phase'],len(rows),'directions',d['directions'],'rotation',drains)
    ranked_rows={r['c']:r for r in shortlist}
    for c in d['ranked']:
        x=ranked_rows[c]
        print('WATCH',x['n'],x['g'],x['watch'],x['tier'],x['priority'])
    return d

def publish(d):
    from rebound import analyse as track_pullbacks
    track_pullbacks(d)
    root=Path('market')
    root.mkdir(exist_ok=True)
    check(d['date']==d['dates'][-1] and len(d['dates'])==5,'bad report date')
    (root/(d['date']+'.json')).write_text(json.dumps(d,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    (root/'archive.json').write_text(json.dumps(sorted((f.stem for f in root.glob('????-??-??.json')),reverse=True)),encoding='utf-8')

def main(target):
    f=Path('session.json')
    if f.exists():
        raw=json.loads(f.read_text(encoding='utf-8'))
        check(raw['date']==target,'unexpected session date')
        publish(analyse(raw))
    else:
        # Re-evaluate a previously archived session on upgrade or late flow data.
        from collect import advances, retry
        from rotation import sources
        report=Path('market')/(target+'.json')
        if report.exists():
            d=json.loads(report.read_text(encoding='utf-8'))
            if len(d.get('dates',[]))==5 and d.get('rules')=='cycle-2':
                ctx=sources(d)
                previous=d.get('rotation',{})
                refreshed=False
                for item in d['mood']:
                    if item.get('advance') is None:
                        count=retry(lambda:advances(item['date']),True)
                        if isinstance(count,int) and count>=0:
                            item['advance']=count
                            refreshed=True
                            print('CHECK recovered breadth',item['date'],count)
                if refreshed or 'playbook' not in d or 'handoffs' not in d or 'rebound' not in d or d['rebound'].get('missing') or 'rotation' not in d or set(ctx['flow'])-set(previous.get('flow',{})) or any(k in ctx and k not in previous for k in ('sh','sz','wide','div')):
                    prior={k:previous[k] for k in ('sh','sz','wide','div') if k in previous}
                    ctx={**prior,**ctx,'flow':{**previous.get('flow',{}),**ctx['flow']}}
                    publish(analyse(d,ctx))
                else:
                    print('No new session or additional context.')

if __name__=='__main__':
    from collect import CN, datetime, timedelta
    main((datetime.now(CN)-timedelta(hours=9)).date().isoformat())
