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
