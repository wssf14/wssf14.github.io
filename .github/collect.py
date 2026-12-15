"""Collect four completed sessions and prepare a static research note."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from html import unescape
import json, math, re, sys, time
from urllib.request import Request, urlopen
from urllib.parse import urlencode

CN = timezone(timedelta(hours=8))
out = Path('market')
def check(ok, reason):
    if not ok:
        raise ValueError(reason)

def read(url, params=None, encoding=None):
    if params:
        url += '?' + urlencode(params)
    with urlopen(Request(url,headers={'User-Agent':'MarketDataCheck/1.0'}),timeout=15) as res:
        raw=res.read(5_000_000)
    return raw.decode(encoding,errors='replace') if encoding else json.loads(raw)

def retry(fn, optional=False):
    for i in range(2):
        try:
            return fn()
        except Exception as e:
            print('CHECK retry',type(e).__name__,getattr(e,'code',''))
            if i and not optional:
                raise
            time.sleep(1)

def calendar(day):
    start=(datetime.fromisoformat(day)-timedelta(days=35)).date().isoformat()
    rows=read('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get',
              {'param':f'sh000001,day,{start},{day},25,qfq'})['data']['sh000001']
    dates=sorted({r[0] for r in (rows.get('day') or rows['qfqday']) if start<=r[0]<=day})
    check(len(dates)>=4,'missing index sessions')
    return dates[-4:]

def pool(day,kind,order):
    # Compare counts and membership internally, never store the raw API response.
    for size in (10000,50):
        rows=[]
        for i in range(60):
            data=read('https://push2ex.eastmoney.com/'+kind,dict(
                ut='7eea3edcaed734bea9cbfc24409ed989',dpt='wz.ztzt',Pageindex=i,
                pagesize=size,sort=order,date=day.replace('-','')))['data']
            check(str(data['qdate']).replace('-','')==day.replace('-',''),'source date not current')
            rows.extend(data['pool'])
            n=int(data['tc'])
            if len(rows)>=n or not data['pool']:
                break
            time.sleep(.5)
        codes={str(r['c']) for r in rows}
        if len(rows)==len(codes)==n and all(re.fullmatch(r'\d{6}',c) for c in codes):
            if kind=='getTopicZTPool':
                return {str(r['c']):int(r['lbc']) for r in rows}
            if kind=='getYesterdayZTPool':
                return {str(r['c']):int(r.get('ylbc') or r.get('lbc') or 0) for r in rows}
            return codes
        time.sleep(1)
    raise ValueError('duplicate/incomplete pool')

def topics(day):
    html=read('https://www.kanpanba.com/limit/'+day,encoding='utf-8')
    y,m,d=map(int,day.split('-'))
    check(f'{y}年{m}月{d}日' in html,'theme date')
    result={}
    clean=lambda s: unescape(re.sub('<[^>]+>','',s)).strip()
    for chunk in re.split(r'<h2\b[^>]*>',html,flags=re.I)[1:]:
        title=re.sub(r'\s*\d+\s*只.*$','',clean(chunk.split('</h2>')[0])).strip()
        for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>',chunk,re.S|re.I):
            td=[clean(t) for t in re.findall(r'<td\b[^>]*>(.*?)</td>',row,re.S|re.I)]
            code=re.search(r'/stock/(\d{6})',row)
            if code and len(td)>=5 and td[3]=='封板':
                result[code[1]]=(title[:18],td[-1])
    check(result,'no thematic grouping')
    return result

def ths(day):
    result={}
    for page in range(1,20):
        data=read('https://data.10jqka.com.cn/dataapi/limit_up/limit_up_pool',
          dict(page=page,limit=100,field='199112,10,9001,330329,133971,133970,1968584,3475914,9002,330325,9003,330324,9004,22026,133133,106,330320,9005,330323',
               filter='HS,GEM2STAR',date=day.replace('-',''),order_field='330324',order_type=0))['data']
        for x in data['info']:
            code=str(x['code']).zfill(6)
            check(code not in result and re.fullmatch(r'\d{6}',code),'duplicate or invalid code')
            stamp=int(x['first_limit_up_time'])
            ts=datetime.fromtimestamp(stamp/1000 if stamp>1e11 else stamp,CN)
            check(ts.date().isoformat()==day,'stale first seal')
            rate=float(x['turnover_rate'])
            check(math.isfinite(rate) and rate>=0,'turnover')
            result[code]=dict(n=str(x['name'])[:14],t=round(rate,2),f=ts.strftime('%H:%M'),
                              reason=str(x.get('reason_type') or ''),z=int(x.get('open_num') or 0))
        if len(data['info'])<100 or len(result)==int(data.get('total',-1) or -1):
            break
        time.sleep(.5)
    check(result,'no records')
    return result

def classify(group, reason):
    label=group or re.split(r'[+、，,/；;]',reason)[0].strip()[:14]
    for pattern,tag in [('deepseek','DeepSeek'),('机器人|灵巧手|减速器|丝杠','机器人'),
                        ('变压器|特高压|电网设备','电网设备'),('热电联产|火电|水电','电力'),
                        ('液冷|算力租赁','AI算力'),('商业航天|卫星互联网','商业航天')]:
        if re.search(pattern,reason,re.I):
            return tag
    return label or '待归类'

def collect(day):
    labels=retry(lambda:topics(day),True) or {}
    rows=retry(lambda:ths(day))
    for code,r in rows.items():
        head,reason=labels.get(code,('',''))
        reason=reason+' '+r.pop('reason')
        r['g']=classify(head,reason)
        r['tags']=list(dict.fromkeys(t for t in [head]+re.split(r'[+、，,/；; ]+',reason)
                                     if t and t!=r['g'] and len(t)<=12))[:2]
    print('CHECK session',day,'stocks',len(rows),'mapped',sum(r['g']!='待归类' for r in rows.values()))
    check(sum(r['g']!='待归类' for r in rows.values())>=len(rows)*.9,'concept coverage too low')
    return rows

def quotes(codes,day):
    out={}
    for i in range(0,len(codes),45):
        syms=[('sh' if c[0]=='6' else 'bj' if c[0] in '489' else 'sz')+c for c in codes[i:i+45]]
        raw=retry(lambda:read('https://qt.gtimg.cn/q='+','.join(syms),encoding='gbk'),True)
        for line in (raw or '').splitlines():
            a=line.split('~')
            if len(a)<39 or a[30][:8]!=day.replace('-','') or a[2] not in codes:
                continue
            try:
                close,prev,op,hi,lo,amount=map(float,[a[3],a[4],a[5],a[33],a[34],a[37]])
                if not (hi>=close>=lo>0 and prev>0 and op>0 and math.isfinite(amount)):
                    continue
                out[a[2]]=dict(change=round(100*(close/prev-1),2),loc=round((close-lo)/(hi-lo),2) if hi>lo else None,
                               red=close>op,amount=amount)
            except (ValueError,ZeroDivisionError):
                continue
        time.sleep(.6)
    print('CHECK quotes',len(out),'/',len(codes))
    return out

def analyse(dates,pools,heights,broken,down,q):
    allcodes=sorted(set().union(*pools))
    records=[]
    for code in allcodes:
        hit=[int(code in p) for p in pools]
        last=max(i for i,v in enumerate(hit) if v)
        r=dict(pools[last][code])
        quote=q.get(code,{})
        height=heights.get(code,0)
        loc=quote.get('loc')
        gain=quote.get('change')
        if height:
            state='回封跟踪' if r['z']>=2 else '延续观察' if height>=2 else '首板观察'
            if height==1 and any(hit[:2]) and not hit[-2]:
                state='再板确认'
        elif code in down or code in broken:
            state='风险观察'
        elif gain is None:
            state='行情待核'
        elif gain<=-5 or (loc is not None and loc<.25 and gain<-2):
            state='风险观察'
        elif loc is not None and loc>=.7 and gain>0 and quote['red'] and last>=1:
            state='反包观察'
        else:
            state='等待修复'
        records.append(dict(**r,c=code,path=hit,h=height,state=state,
                            risk='跌停' if code in down else '炸板' if code in broken else '',
                            strength=('收近高位' if loc>=.7 else '收近低位' if loc<=.25 else '收于中段') if loc is not None else '',
                            amt=quote.get('amount',0)))
    records.sort(key=lambda r:(-r['h'],r['f'],r['c']))
    groups=[]
    for name in {r['g'] for r in records}:
        ns=[sum(r['path'][i] for r in records if r['g']==name) for i in range(4)]
        current=[r for r in records if r['g']==name and r['h']]
        n,m=ns[-1],ns[-2]
        lead=current[0] if current else None
        mid=max((x for x in current[1:] if x['amt']>0),key=lambda x:x['amt'],default=None)
        count=sum(r['h']>=2 for r in current)
        stage=('暂无封板' if not n else '新出现' if not m and not sum(ns[:2]) else '修复' if not m
               else '扩散' if n>m else '分歧' if n<m and count else '收缩' if n<m else '延续' if count else '轮动')
        groups.append(dict(g=name,ns=ns,stage=stage,k=count,lead=lead['n'] if lead else '',mid=mid['n'] if mid else ''))
        for r in current:
            r['role']='独立' if n==1 else '高度' if r==lead else '中军候选' if r==mid else '梯队' if r['h']>1 else '首板'
    for r in records:
        r.pop('amt')
    groups.sort(key=lambda t:(-t['ns'][-1],-t['k'],t['g']))
    n=len(heights)
    prev=sum(c in pools[1] for c in pools[2])
    advanced=sum(v>=3 for v in heights.values())
    check(advanced<=prev,'invalid transition')
    return dict(date=dates[-1],dates=dates,counts=list(map(len,pools)),up=n,broken=len(broken),down=len(down),
                level=max(heights.values()),streak=sum(h>1 for h in heights.values()),prev=prev,advanced=advanced,
                quoteCount=len(q),rows=records,groups=groups)

def commentary(r):
    active=[t for t in r['groups'] if t['ns'][-1]]
    a=active[0]
    n=r['up']
    rate=100*n/(n+r['broken'])
    text=[[f"{a['g']}封板最多，{r['level']} 板为全场最高",
           f"收盘封板 {n} 只，其中首板 {n-r['streak']} 只，连板 {r['streak']} 只。触板后封住的比例为 {rate:.1f}%。前一交易日的 {r['prev']} 只连板股中，有 {r['advanced']} 只继续晋级。"]]
    for t in active[:4]:
        m,n=t['ns'][-2:]
        watch=('首板能否晋级、强势股分歧后能否回封。若只剩高位股独立冲高，扩散信号减弱。' if n>m
               else '原有梯队能否稳住并出现新增首板。若高度与封板数继续下降，修复条件尚未出现。' if n<m
               else '能否有更多同方向个股接力。若高度股断板且后排没有补位，需重新评估。')
        text.append([t['g']+' · '+t['stage'],f"封板数从 {m} 只变为 {n} 只，连板 {t['k']} 只。按连板高度和首封时间排在前面的是{t['lead']}。下一日看"+watch])
    for st,tip in [('反包观察','曾经封板，今天收涨且收在日内区间上部。看能否收复前高并获得板块配合，跌破今天低点则修复信号减弱。'),
                   ('风险观察','出现炸板、跌停、明显回撤或弱势收盘。先看能否收复失地，不能由此推断资金意图。')]:
        hits=[x for x in r['rows'] if x['state']==st]
        if hits:
            hits.sort(key=lambda x:(-sum(x['path']),-max(i for i,h in enumerate(x['path']) if h),x['c']))
            text.append([st+f" · {len(hits)} 只",'、'.join(x['n'] for x in hits[:4])+'。'+tip])
    return text

def main():
    now=datetime.now(CN)
    # If a scheduled job was delayed past midnight, finish the previous session.
    session=(now-timedelta(hours=6)).date()
    day=session.isoformat()
    print('CHECK Beijing',now.isoformat(),'session',day)
    if 6<=now.hour<20 or session.weekday()>4:
        print('Outside evening window')
        return
    datefile=out/(day+'.json')
    if datefile.exists():
        print('Archive already present',day)
        return
    dates=retry(lambda:calendar(day))
    if dates[-1]!=day:
        print('CHECK no new index session',dates[-1])
        return
    pools=[collect(d) for d in dates]
    heights=retry(lambda:pool(day,'getTopicZTPool','fbt:asc'))
    yesterday=retry(lambda:pool(day,'getYesterdayZTPool','zs:desc'))
    broken=retry(lambda:pool(day,'getTopicZBPool','fbt:asc'))
    down=retry(lambda:pool(day,'getTopicDTPool','fund:asc'))
    check(set(heights)==set(pools[-1]) and set(yesterday)==set(pools[-2]),'current or previous stock pool mismatch')
    check(not set(heights)&(down|broken),'conflicting market status')
    for c,h in heights.items():
        check(h>=1 and all((c in pools[-i])==(i<=h) for i in range(1,min(5,h+2))), 'sequence mismatch')
    codes=sorted(set().union(*pools))
    q=quotes(codes,day)
    check(len(q)>=len(codes)*.95,'insufficient closing coverage')
    report=analyse(dates,pools,heights,broken,down,q)
    report['brief']=commentary(report)
    check(all(report['counts'][i]==sum(r['path'][i] for r in report['rows'])==sum(g['ns'][i] for g in report['groups']) for i in range(4)), 'archive totals mismatch')
    print('CHECK close',dates,report['counts'],len(codes),len(broken),len(down),report['advanced'],report['prev'])
    print('CHECK themes',[(r['g'],r['ns'],r['lead'],r['mid']) for r in report['groups'][:7]])
    print('CHECK states',[(k,sum(r['state']==k for r in report['rows'])) for k in sorted(set(r['state'] for r in report['rows']))])
    out.mkdir(exist_ok=True)
    datefile.write_text(json.dumps(report,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    days=sorted((p.stem for p in out.glob('????-??-??.json') if re.fullmatch(r'20\d\d-\d\d-\d\d',p.stem)),reverse=True)
    (out/'archive.json').write_text(json.dumps(days),encoding='utf-8')

if __name__=='__main__':
    main()
