"""Monthly samples and directional co-movement. All measures use main-board proxies."""
from datetime import date,timedelta
from statistics import mean,median
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
import math,time,json
from pathlib import Path
import collect as c

B={
 "华为昇腾": [
  "600410",
  "000158",
  "002261",
  "600839"
 ],
 "DeepSeek": [
  "605398",
  "002881",
  "600126",
  "002261",
  "600797"
 ],
 "网络安全": [
  "601360",
  "002268",
  "002212",
  "002912",
  "002439",
  "003029"
 ],
 "电影文娱": [
  "603103",
  "002905",
  "600977",
  "002739",
  "001330",
  "601595"
 ],
 "消费": [
  "000759",
  "600693",
  "600778",
  "600814",
  "002277"
 ],
 "量子科技": [
  "000555",
  "003029",
  "603232",
  "002212",
  "002583"
 ],
 "机器人": [
  "002050",
  "601689",
  "603667",
  "002896",
  "003021",
  "002031"
 ],
 "AI应用": [
  "002131",
  "603598",
  "600986",
  "002264",
  "002153"
 ],
 "算力": [
  "603881",
  "600126",
  "002929",
  "000815",
  "600797"
 ],
 "电力": [
  "600011",
  "600027",
  "600795",
  "601991",
  "600900"
 ]
}
EXTRA={'603881':'数据港','002929':'润建股份','000815':'美利云','600011':'华能国际','600027':'华电国际','600795':'国电电力','601991':'大唐发电','600900':'长江电力'}
PAIRS=[
 ('算力','电力','智算中心用电、绿电交易和算电协同。核对电力自身的气温与电价催化。'),
 ('华为昇腾','算力','国产算力设备向数据中心与租赁扩散。'),
 ('DeepSeek','算力','模型部署向推理资源需求传导，也可能因效率提升而减弱。'),
 ('DeepSeek','华为昇腾','国产模型与国产算力适配，核对部署进展。'),
 ('DeepSeek','AI应用','新模型发布后，跟踪软件接入与商业化。'),
 ('AI应用','电影文娱','生成式视频与内容制作共振，另查票房驱动。'),
 ('AI应用','网络安全','模型应用扩张可能带来数据保护需求，安全事件也能独立驱动。'),
 ('网络安全','量子科技','关注后量子密码迁移，区分安全需求与量子计算突破。'),
 ('电影文娱','消费','节假日档期与线下零售可能共享客流催化。'),
 ('华为昇腾','机器人','具身模型训练与推理需求，需有机器人产业自身催化。')]
def series(code,day):
    sym=c.symbol(code) if code!='index' else 'sh000001'
    until=date.fromisoformat(day)
    out={}
    for i in range(2):
        if i and len(out)<100:break
        end=until-timedelta(days=630*i)
        start=end-timedelta(days=629)
        for attempt in range(2):
            try:
                time.sleep(.18+.5*attempt)
                limit=550
                if attempt and not i:
                    start=end-timedelta(days=130)
                    limit=75
                res=c.read('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get',{'param':f'{sym},day,{start},{end},{limit},qfq'})['data'][sym]
                rows=res.get('qfqday') or res['day']
                z={r[0]:(float(r[2]),float(r[5])) for r in rows if str(start)<=r[0]<=str(end) and float(r[2])>0}
                if not z:raise ValueError('empty prices')
                out.update(z)
                break
            except Exception as e:
                if attempt:print('SKIP prices',code,i,str(e)[:60])
    return out

def change(p,a,b):
    if a in p and b in p:
        v=(p[b][0]/p[a][0]-1)*100
        if math.isfinite(v):return v
def aggregate(vals,n):
    a=[v for v in vals if v is not None]
    if len(a)>=max(3,math.ceil(n*.75)):return mean(a)
def run(stocks,day):
    codes=sorted(set(sum(B.values(),[])))
    assert all(k.startswith(('00','60')) and (k in stocks or k in EXTRA) for k in codes)
    with ThreadPoolExecutor(3) as pool:
        price=dict(zip(codes+['index'],pool.map(lambda k:series(k,day),codes+['index'])))
    market=price.pop('index')
    ds=sorted(market)
    print('THEMES K lines',len(ds),sum(day in x for x in price.values()),len(codes))
    if len(ds)<61 or ds[-1]!=day:return {}
    for k,p in price.items():
        if k not in stocks or day not in p:continue
        x=stocks[k]
        if x.get('px') and abs(x['px']-p[day][0])>.03:continue
        x['trend']={str(n):round(change(p,ds[-1-n],day),2) for n in [1,5,20] if ds[-1-n] in p}
    months=defaultdict(list)
    for i,d in enumerate(ds):months[d[:7]].append(i)
    # Short query fallback: reuse only complete months for an identical basket.
    path=Path('market/cycles.json')
    saved=json.loads(path.read_text(encoding='utf8')) if path.exists() else {}
    hist={k:v for k,v in saved.get('months',{}).items()
          if saved.get('basket')==B and k<saved['date'][:7] and k<day[:7]}
    for month in list(months)[-37:]:
        ii=months[month]
        if ii[0]<20:continue
        a,b=ds[ii[0]-1],ds[ii[-1]]
        ref=change(market,a,b)
        book={}
        for g,ks in B.items():
            if g=='DeepSeek' and month<'2025-02':continue
            moves=[change(price[k],a,b) for k in ks]
            avg=aggregate(moves,len(ks))
            if avg is None:continue
            vs=[]
            for k in ks:
                p=price[k]
                if not all(d in p for d in ds[ii[0]-20:ii[-1]+1]):continue
                before=mean(p[d][1] for d in ds[ii[0]-20:ii[0]])
                if before>0:vs.append(mean(p[ds[j]][1] for j in ii)/before)
            book[g]=dict(ret=round(avg,2),ex=round(avg-ref,2),n=sum(v is not None for v in moves),
                 vol=round(median(vs),2) if len(vs)>=max(3,math.ceil(len(ks)*.75)) else None)
        if month not in hist or len(book)>=len(hist[month]['values']):
            hist[month]=dict(index=round(ref,2),values=book)
    hist={k:hist[k] for k in sorted(hist)[-37:]}
    if day[:7] not in hist or len(hist[day[:7]]['values'])<8:return {}
    def edge(s,t):
        overlap=set(B[s])&set(B[t])
        def daily(g):
            ks=[k for k in B[g] if k not in overlap]
            values=[]
            for a,b in zip(ds[-61:-1],ds[-60:]):
                r=aggregate([change(price[k],a,b) for k in ks],len(ks))
                values.append(None if r is None else r-change(market,a,b))
            return values
        x,y=daily(s),daily(t)
        def counts(lag):
            vals=[(u,v) for u,v in zip(x,y[lag:]) if u is not None and v is not None]
            return [sum(u>0 and v>0 for u,v in vals),sum(u>0 for u,v in vals),sum(v>0 for u,v in vals),len(vals)]
        return dict(same=counts(0),later=counts(1),skip=sorted(overlap),
             recent=[[d,round(u,2) if u!=None else None,round(v,2) if v!=None else None] for d,u,v in zip(ds[-5:],x[-5:],y[-5:])])
    return dict(names={k:stocks[k]['n'] if k in stocks else EXTRA[k] for k in codes},basket=B,
        start=ds[-60],months=hist,pairs=[dict(a=a,b=b,why=w,ab=edge(a,b),ba=edge(b,a)) for a,b,w in PAIRS])
