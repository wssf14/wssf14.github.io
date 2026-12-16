"""Close-only pullback study. Intraday bars are verified before any inference."""
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError
from collections import Counter
from statistics import median
from math import isfinite
from time import sleep
from collect import read, check

TIMES=[f'{m//60:02d}{m%60:02d}' for a in (570,780) for m in range(a+5,a+121,5)]

def pool(d):
    return [x for x in d['rows'] if x.get('scope') and not x['h'] and
            x.get('chg',0)<0 and any(x['path'][:-1])]

def qq(code,dates):
    s=('sh' if code.startswith('6') else 'sz')+code
    a=read('https://web.ifzq.gtimg.cn/appstock/app/day/query',{'code':s})['data'][s]['data']
    days={x['date']:x for x in a}
    def bars(date):
        z=days[date.replace('-','')]
        rows={r[0]:r for r in (p.split() for p in z['data'])}
        prev=0
        out=[]
        for t in TIMES:
            _,px,v,amt,*_=rows[t]
            v=int(float(v))
            check(v>=prev and v>0 and isfinite(float(amt)),'bad cumulative volume')
            out.append([round(float(px)*100),v-prev,round(float(amt)/v)])
            prev=v
        return out
    today=bars(dates[-1])
    try: prior=bars(dates[-2])
    except (ValueError,KeyError,TypeError): prior=None
    return today,prior

def east(code,dates):
    sid=('1.' if code.startswith('6') else '0.')+code
    p=dict(secid=sid,klt=5,fqt=0,beg=dates[-2].replace('-',''),end=dates[-1].replace('-',''),lmt=100,
           fields1='f1,f2,f3,f4,f5,f6',fields2='f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61')
    lines=read('https://push2his.eastmoney.com/api/qt/stock/kline/get',p)['data']['klines']
    data={r[0]:r for r in (line.split(',') for line in lines)}
    def bars(day):
        vol=amt=0
        out=[]
        for t in TIMES:
            r=data[day+' '+t[:2]+':'+t[2:]]
            v=int(r[5])
            vol+=v
            amt+=float(r[6])
            check(v>=0 and vol>0,'bad volume')
            out.append([round(float(r[2])*100),v,round(amt/vol)])
        return out
    today=bars(dates[-1])
    try: prior=bars(dates[-2])
    except (KeyError,ValueError,TypeError):prior=None
    return today,prior

def aligned(bars,r,i):
    if not bars or len(bars)!=48 or not r.get('vols') or not r.get('closes'):return False
    daily=r['vols'][i]*10000
    return (abs(bars[-1][0]-round(r['closes'][i]*100))<=1 and daily>0 and
            abs(sum(z[1] for z in bars)-daily)<=max(60,daily*.02))

def fetch(r,dates):
    c=r['c']
    issues=[]
    for provider in (qq,east):
        try:
            sleep(.15)
            a,b=provider(c,dates)
            check(aligned(a,r,-1),'daily mismatch')
            check(abs(100*(r['px']/r['closes'][-2]-1)-r['chg'])<.3,'reference mismatch')
            check(all(0<r['low']*100-2<=min(p,w)<=max(p,w)<=r['high']*100+2 for p,v,w in a),'range mismatch')
            prior=[sum(z[1] for z in b[:6]),sum(z[1] for z in b[-6:])] if aligned(b,r,-2) else None
            return dict(src=provider.__name__,bars=a,prior=prior),None
        except Exception as e:
            issues.append(provider.__name__+' '+type(e).__name__+' '+str(e)[:38])
    return None,' / '.join(issues)

def collect(d):
    rows=pool(d)
    prev=d.get('rebound',{})
    ready={c:z for c,z in prev.get('data',{}).items() if prev.get('date')==d['date'] and z.get('bars')}
    todo=[r for r in rows if r['c'] not in ready]
    executor=ThreadPoolExecutor(max_workers=4)
    work={executor.submit(fetch,r,d['dates']):r for r in todo}
    try:
        for job in as_completed(work,timeout=195):
            r=work[job]
            info,err=job.result()
            if info:ready[r['c']]=info
            else:print('INCOMPLETE',r['c'],err)
    except TimeoutError:
        print('Partial intraday coverage at cutoff')
    finally:
        executor.shutdown(wait=True,cancel_futures=True)
    print('INTRADAY',len(ready),'of',len(rows),Counter(z['src'] for z in ready.values()))
    return {r['c']:ready[r['c']] for r in rows if r['c'] in ready}

def evaluate(r,g,s,d):
    # Each observation is a completed 5-minute interval, quantities in lots.
    bars=s['bars']
    close=[v[0] for v in bars]
    vol=[v[1] for v in bars]
    avg=[v[2] for v in bars]
    prev=r['closes'][-2]
    p=r['px']
    op=r['open']
    ref=max(op,prev)
    i=max(k for k,v in enumerate(close) if v==min(close))
    bounce=round(100*(close[-1]/close[i]-1),2)
    loc=round(100*(p-r['low'])/(r['high']-r['low']),1) if r['high']>r['low'] else 0
    def ratio(x,y):
        return round(x/y,2) if y else None
    tail=round(100*(close[-1]/close[-7]-1),2)
    lead=[round(op*100)]+close[:-1]
    above=sum(x>=w for x,w in zip(close[-6:],avg[-6:]))
    # Compare volume associated with up/down intervals, never label it net buying.
    up=sum(v for a,b,v in zip(lead[-6:],close[-6:],vol[-6:]) if a<b)
    down=sum(v for a,b,v in zip(lead[-6:],close[-6:],vol[-6:]) if a>b)
    base=s['prior'] or [None,None]
    firstQ=ratio(sum(vol[:6]),base[0])
    tailQ=ratio(sum(vol[-6:]),base[1])
    # Up/down bars after the lowest sampled close, with a 30-minute maximum.
    recovery=range(i+1,min(48,i+7))
    active=sum(vol[j] for j in recovery if close[j]>lead[j])
    falling=sum(vol[j] for j in recovery if close[j]<lead[j])
    pace=ratio(sum(vol[j] for j in recovery),len(recovery)*median(vol))
    absorbed=len(recovery)>=3 and active>falling*1.3 and (pace or 0)>=1 and close[recovery[-1]]>=close[i]*1.01
    weak_lift=tail>.25 and tailQ is not None and tailQ<.6
    below=any(x<w for x,w in zip(close[:-6],avg[:-6]))
    held=close[-1]>=avg[-1] and above>=4
    sold=tail<-.5 and down>up and (tailQ or 0)>=1.2
    lifted=tail>=.4 and up>down and (tailQ or 0)>=1.2
    retreat=close[-1]<avg[-1] and above<=1
    gap=round((ref/p-1)*100,2)
    ago=4-max(i for i,v in enumerate(r['path']) if v)
    high=r['pos']>=80 and (r['rise20']>=45 or r['gain']>=28)
    twin=p>=max(r['ma5'],r['ma10'])
    lost=p<min(r['ma5'],r['ma10'])
    cold=d['mode']=='防守' or d.get('playbook',{}).get('fragile',False)
    peers=[x['chg'] for x in d['rows'] if x['c']!=r['c'] and x['g']==g['g'] and x.get('chg') is not None]
    relative=round(r['chg']-median(peers),2) if len(peers)>=3 else None
    old=[x['beforeRun'] for x in d['rows'] if x['oldTheme']==r['oldTheme'] and x['beforeRun']]
    role=('昨日板块最高板' if r['beforeRun']>=2 and r['beforeRun']==max(old,default=0) else
          '昨日中位连板' if r['beforeRun']>=2 else '昨日首板' if r['y'] else str(ago)+' 个交易日前封板')
    support=[]
    caution=[]
    if held:support.append('回到均价上方并企稳' if below else '尾盘守住均价')
    elif retreat:caution.append('尾盘多数时间在均价下方')
    if bounce>=1.5 and loc>=50:support.append('下探后收回日内过半失地')
    if absorbed:support.append('低点后回升时量能跟上')
    if weak_lift:caution.append('尾盘回升量不足昨日同期六成')
    if lifted:support.append('末半小时放量抬升')
    if sold:caution.append('末半小时放量走低')
    if loc<=25:caution.append('收在日内低位')
    if high:caution.append('前期涨幅大且处于高位')
    if lost:caution.append('收盘跌破双均线')
    if r['risk']=='跌停':caution.append('收盘跌停')
    if gap>6:caution.append('收复压力较大')
    if g['flowSupport']<0 and g['ns'][-1]<g['ns'][-2]:caution.append('题材降温且相关概念净流出')
    if relative is not None and relative<=-3:caution.append('明显弱于同题材样本')
    if relative is not None and relative>=2:support.append('相对同题材抗跌')
    if r['vol']>=1.3 and r['v5']>=1:
        if loc>=50 and held:support.append('全天放量且收回均价')
        elif loc<=35:caution.append('全天放量但回升不足')
    if r['turn']>=30:caution.append('高换手分歧仍大')
    if r['vol']<.8 and twin and held:support.append('缩量回踩守住双均线')
    strength=2*held+1.5*(bounce>=1.5 and loc>=50)+1.5*lifted-2*sold-retreat-1.5*(loc<=25)
    strength+=.65*absorbed-.45*weak_lift
    bias=max(-1.6,min(1.6,g['heat']*.21))+.5*g['carry']
    score=round(strength+bias+.8*twin+.6*(ago==1)+.5*(r['vol']>=1.3 and held and loc>=50)
                -.8*high-1.2*lost-.6*(r['turn']>=30)-.8*(gap>4)-.7*(ago>2)
                +max(-1,min(1,(relative or 0)*.3))-.9*cold,2)
    # A sector tailwind cannot replace observable support.
    valid=(r['risk']!='跌停' and not sold and gap<=7 and loc>=35 and not lost and
           (held or (bounce>=1.5 and tail>0 and loc>=55 and not retreat)))
    tier=('优先核对' if valid and score>=4 and held and tail>=-.3 and not (high and cold)
          else '等修复' if valid and score>=1 else '暂缓')
    env=d.get('playbook',{})
    access=g.get('access',{})
    former=(role=='昨日板块最高板')
    if former:support.append('昨日同题材最高板，先比较核心修复')
    if access.get('fading') or (env.get('shelter') and not access.get('defensive')):
        caution.append('题材退潮或资金偏向其他防守方向')
        if tier=='优先核对':tier='等修复'
        score-=1
    if (cold or env.get('late')) and not former:
        if tier=='优先核对':tier='等修复'
        if relative is not None and relative<=-3:
            tier='暂缓'
            caution.append('同题材中明显落后，等前排企稳')
        score-=.75
    if former and held and not sold:score+=.5
    score=round(score,2)
    if cold:caution.append('市场广度仍弱' if env.get('fragile') else '市场处于防守期')
    if not valid and not caution:caution.append('回升幅度或均价支撑不足')
    return dict(tier=tier,score=score,ago=ago,role=role,previous=prev,threshold=ref,gap=gap,
                afterUp=round(active/10000,2),afterDown=round(falling/10000,2),pace=pace,minutes=5*len(recovery),
                loc=loc,lowTime=TIMES[i][:2]+':'+TIMES[i][2:],lowSample=close[i]/100,
                bounce=bounce,vwap=avg[-1]/100,above=above,tail=tail,firstQ=firstQ,tailQ=tailQ,
                up=round(up/10000,2),down=round(down/10000,2),relative=relative,
                support=support,caution=caution,high=high,
                kind='冲高翻绿' if r['high']>prev else '全天未越昨收')

def analyse(d,info=None):
    rows=pool(d)
    by={g['g']:g for g in d['groups']}
    info=collect(d) if info is None else info
    ordered=[]
    missing=[]
    for r in rows:
        c=r['c']
        s=info.get(c)
        if not s or not all(r.get(k) is not None for k in ('pos','open','high','low','rise20','ma5','ma10','turn','vol','v5','gain')):
            missing.append(c)
            continue
        s.update(evaluate(r,by[r['g']],s,d))
        ordered.append(c)
    ordered.sort(key=lambda c:(['优先核对','等修复','暂缓'].index(info[c]['tier']),-info[c]['score'],c))
    d['rebound']=dict(date=d['date'],data={c:info[c] for c in ordered},order=ordered,missing=missing)
    check(set(ordered).isdisjoint(missing) and len(set(ordered+missing))==len(rows),'invalid study pool')
    check(all(aligned(info[c]['bars'],r,-1) for r in rows if (c:=r['c']) in ordered),'invalid saved bars')
    print('REBOUND',len(ordered),'of',len(rows),Counter(info[c]['tier'] for c in ordered))
    return d
