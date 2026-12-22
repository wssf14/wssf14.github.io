"""Collect five completed sessions and prepare a static research note."""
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

def calendar(day,n=5):
    start=(datetime.fromisoformat(day)-timedelta(days=max(35,3*n))).date().isoformat()
    rows=read('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get',
              {'param':f'sh000001,day,{start},{day},{max(25,n)},qfq'})['data']['sh000001']
    dates=sorted({r[0] for r in (rows.get('day') or rows['qfqday']) if start<=r[0]<=day})
    check(len(dates)>=5,'missing index sessions')
    return dates[-n:]

def in_scope(code):
    # Match the Shanghai/Shenzhen A-share scope of the five-day theme pool.
    return code.startswith(('00','30','60','68'))

# Dated full-session suspensions only. Don't reinterpret a stale prior close as a new seal.
# 603360 https://money.finance.sina.com.cn/corp/view/vCB_AllBulletinDetail.php?id=12773765&stockid=603360
SUSPENDED={'2026-12-22':{'603360'}}
def pool(day,kind,order,latest=None,details=False):
    # Compare counts and membership internally, never store the raw API response.
    for size in (10000,50):
        rows=[]
        for i in range(60):
            data=read('https://push2ex.eastmoney.com/'+kind,dict(
                ut='7eea3edcaed734bea9cbfc24409ed989',dpt='wz.ztzt',Pageindex=i,
                pagesize=size,sort=order,date=day.replace('-','')))['data']
            check(str(data['qdate']).replace('-','')in (day.replace('-',''),(latest or day).replace('-','')),'source date not current')
            rows.extend(data['pool'])
            n=int(data['tc'])
            if len(rows)>=n or not data['pool']:
                break
            time.sleep(.5)
        codes={str(r['c']) for r in rows}
        if len(rows)==len(codes)==n and all(re.fullmatch(r'\d{6}',c) for c in codes):
            outside=sorted(c for c in codes if not in_scope(c))
            if outside:
                print('CHECK outside SH/SZ',day,kind,outside)
                codes.difference_update(outside)
                rows=[r for r in rows if r['c'] in codes]
            if details:
                return rows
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
            last=int(x.get('last_limit_up_time') or 0)
            last=datetime.fromtimestamp(last/1000 if last>1e11 else last,CN) if last else None
            end=last.strftime('%H:%M') if last and last.date()==ts.date() and last>=ts else ''
            result[code]=dict(end=end,n=str(x['name'])[:14],t=round(rate,2),f=ts.strftime('%H:%M'),
                              reason=str(x.get('reason_type') or ''),z=int(x['open_num']) if x.get('open_num') is not None else -1)
        if len(data['info'])<100 or len(result)==int(data.get('total',-1) or -1):
            break
        time.sleep(.5)
    result={c:r for c,r in result.items() if in_scope(c)}
    check(result,'no records')
    return result


# Each stock counts once in the primary theme. Preserve secondary themes.
RULES=[
 ('网络安全','网络安全|数据安全|信息安全|网安|网络防护|数据加密|密码安全|商用密码|安全软件'),
 ('量子科技','量子科技|量子计算|量子通信|量子安全|量子加密|抗量子'),
 ('机器人','机器人|人形|宇树|灵巧手|减速器|丝杠|关节电机'),
 ('电网设备','变压器|特高压|电网|输配电|电力设备'),
 ('电力','电力|水电|火电|发电|热电|核电|风电|绿电'),
 ('算力','算力|服务器|AIDC|数据中心|液冷|光模块|GPU|CPO|算电协同|智算'),
 ('华为','华为|昇腾|鸿蒙|海思|鲲鹏|华为汽车'),
 ('半导体','半导体|光刻胶|芯片|晶圆|存储器|封测|石英砂'),
 ('DeepSeek','DeepSeek|深度求索'),('商业航天','商业航天|卫星互联网|火箭'),
 ('锂电池','锂电|固态电池|电解液|锂矿'),('消费','大消费|旅游|餐饮|乳业|零售|食品|白酒'),
 ('汽车','整车|汽车零部件|智能驾驶|汽车电子')]
def collect(day):
    heads=retry(lambda:topics(day),True) or {}
    stocks=retry(lambda:ths(day))
    for c,x in stocks.items():
        head,desc=heads.get(c,('',''))
        raw=x.pop('reason')
        parts=[w.strip()[:18] for w in re.split(r'[+、，,;；/ ]+',raw+' '+desc) if w.strip() and w not in ('其他','-')]
        found={}
        for part in parts+[head]:
            for label,pat in RULES:
                if re.search(pat,part,re.I):
                    found.setdefault(label,part)
        base=next(iter(found),None) or head or (parts[0] if parts else '待归类')
        x['g']=base
        x['tags']=list(dict.fromkeys([k for k in found if k!=base]+[w for w in [head]+parts if w and w!=base]))[:4]
        x['why']=found.get(base,head or base)
    check(sum(r['g']!='待归类' for r in stocks.values())>=.9*len(stocks),'insufficient concept coverage')
    print('CHECK theme session',day,len(stocks))
    return stocks

def symbol(c):
    return ('sh' if c.startswith('6') else 'bj' if c[0] in '489' else 'sz')+c

def num(s):
    try:
        x=float(s)
        return round(x,2) if math.isfinite(x) and x>0 else None
    except (ValueError,TypeError):
        return None

def quotes(codes,day):
    res={}
    for i in range(0,len(codes),45):
        syms=','.join(map(symbol,codes[i:i+45]))
        raw=retry(lambda:read('https://qt.gtimg.cn/q='+syms,encoding='gbk'),True)
        for line in (raw or '').splitlines():
            a=line.split('~')
            if len(a)<46 or a[30][:8]!=day.replace('-','') or a[2] not in codes:
                continue
            px,prev,amount,turn,cap=map(num,[a[3],a[4],a[37],a[38],a[45]])
            if px and prev:
                res[a[2]]=dict(px=px,cap=cap,turn=turn,amt=amount or 0,chg=round(100*(px/prev-1),2))
        time.sleep(.6)
    print('CHECK quotes',len(res),'/',len(codes))
    return res

def candles(c,dates,px,height,extra=False):
    s=symbol(c)
    end=dates[-1]
    start=(datetime.fromisoformat(end)-timedelta(days=130)).date().isoformat()
    raw=read('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get',{'param':f'{s},day,{start},{end},75,qfq'})['data'][s]
    rows=raw.get('qfqday') or raw.get('day') or []
    stamps=[r[0] for r in rows[-5:]]
    check(len(rows)>=20 and stamps==sorted(set(stamps)) and stamps[-1]==end,'invalid last trade')
    if extra:
        # Never forward-fill a suspended session or treat a stale close as today's.
        check(all(t in dates or t<dates[0] for t in stamps),'not a trading session')
        if px is None:check(stamps[-2:]==dates[-2:],'missing prior close')
    else:
        check(stamps==dates,'not enough aligned candles')
    op,cl,hi,lo,v=[[float(r[j]) for r in rows] for j in range(1,6)]
    if px is None and extra: px=cl[-1]
    check(abs(px-cl[-1])<.021 and min(cl[-20:]+v[-10:])>0 and all(math.isfinite(x) for x in cl+v+hi+lo+op),'price check')
    ma=lambda n:round(sum(cl[-n:])/n,2)
    high,low=max(hi[-20:]),min(lo[-20:])
    ratios=[round(v[i]/v[i-1],3) for i in range(1,len(v)) if v[i-1]>0]
    h=min(height,len(ratios))
    one=lambda i:hi[i]==lo[i] and cl[i]>cl[i-1]
    more={}
    if extra:
        more=dict(barDates=stamps,g10=round(100*(px/cl[-11]-1),2),
                  g20=round(100*(px/cl[-21]-1),2) if len(cl)>20 else None,
                  dd=round(100*(px/high-1),2),change=round(100*(px/cl[-2]-1),2))
    return dict(**more,ma5=ma(5),ma10=ma(10),hi20=round(high,2),lo20=round(low,2),
      pos=round(100*(px-low)/(high-low),1) if high>low else 100,
      gain=round(100*(px/cl[-6]-1),2),base=round(100*(px/cl[-min(60,len(cl))]-1),1),
      vol=ratios[-1],v5=round(5*v[-1]/sum(v[-6:-1]),2),
      closes=[round(x,2) for x in cl[-5:]],vols=[round(x/10000,2) for x in v[-5:]],
      high=round(hi[-1],2),low=round(lo[-1],2),open=round(op[-1],2),
      flat=one(-1),pair=height>=2 and one(-1) and one(-2),
      bursts=sum(x>=1.3 for x in ratios[-h:]) if h else 0,
      prevVol=ratios[-2],prevFlat=one(-2),preHigh=round(max(hi[-21:-1]),2) if len(hi)>=21 else None)

# Historical counts of rising issues excluding ST, verified against dated Agu summaries.
BASE={'2026-12-09':977,'2026-12-10':4558,'2026-12-11':2817,'2026-12-14':3655,'2026-12-15':2106,'2026-12-16':1452,
      '2026-12-17':2690,'2026-12-18':1536,'2026-12-21':4585}  # Dated Agu ex-ST summaries
def advances(d):
    if d in BASE:
        return BASE[d]
    raw=read('https://agu-app.com/daily/'+d,encoding='utf-8')
    text=re.sub(r'\s+','',unescape(re.sub(r'<[^>]*>','',raw)))
    y,m,dd=map(int,d.split('-'))
    if f'{y}年{m}月{dd}日' in text:
        hit=re.search(r'上涨([\d,]+)家',text)
        if hit:
            return int(hit[1].replace(',',''))

def breadth(dates,pools,down):
    cache={}
    for d in dates[:-1]:
        f=out/(d+'.json')
        if f.exists():
            old=json.loads(f.read_text())
            cache.update({e['date']:e for e in old.get('mood',[])})
            cache.setdefault(d,dict(date=d,down=old['down'],advance=BASE.get(d)))
    result=[]
    for d,p in zip(dates,pools):
        item=cache.get(d,{})
        fall=item.get('down')
        if d==dates[-1]:
            fall=down
        if fall is None:
            r=retry(lambda:pool(d,'getTopicDTPool','fund:asc',dates[-1]),True)
            if r is not None:
                fall=len(r)
        adv=item.get('advance') or retry(lambda:advances(d),True)
        result.append(dict(date=d,up=len(p),down=fall,advance=adv))
    return result

def main(now=None):
    now=now or datetime.now(CN)
    # If a scheduled job was delayed past midnight, finish the previous session.
    session=(now-timedelta(hours=9)).date()
    day=session.isoformat()
    print('CHECK Beijing',now.isoformat(),'session',day)
    if 9<=now.hour<20 or session.weekday()>4:
        print('Outside evening window')
        return
    datefile=out/(day+'.json')
    if datefile.exists() and len(json.loads(datefile.read_text())['dates'])==5:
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
    for values,stamp,confirmed in [(heights,day,pools[-1]),(yesterday,dates[-2],pools[-2])]:
        for code in SUSPENDED.get(stamp,()):
            check(code not in confirmed,'suspension conflicts with confirmed trading '+code)
            if code in values:
                print('CHECK removed stale suspension',stamp,code)
                del values[code]
    print('CHECK membership',len(heights),len(pools[-1]),len(yesterday),len(pools[-2]),
          'today differences',sorted(set(heights)^set(pools[-1])),
          'prior differences',sorted(set(yesterday)^set(pools[-2])))
    check(set(heights)==set(pools[-1]) and set(yesterday)==set(pools[-2]),'current or previous stock pool mismatch')
    check(not set(heights)&(down|broken),'conflicting market status')
    for c,h in heights.items():
        check(h>=1 and all((c in pools[-i])==(i<=h) for i in range(1,min(6,h+2))), f'sequence mismatch {c} height {h}')
    codes=sorted(set().union(*pools))
    q=quotes(codes,day)
    check(len(q)>=len(codes)*.95,'insufficient closing coverage')
    mood=breadth(dates,pools,len(down))
    print('CHECK mood',mood)
    rows=[]
    import concurrent.futures as cf
    def details(code):
        time.sleep(.65)
        path=[int(code in p) for p in pools]
        x=dict(next(p[code] for p in reversed(pools) if code in p))
        height=heights.get(code,0)
        prev=0
        for p in pools[-2::-1]:
            if code not in p:
                break
            prev+=1
        old=pools[-2].get(code,{})
        x.update(c=code,h=height,path=path,y=prev,old=old.get('g'),prevZ=old.get('z'),prevEnd=old.get('end'),
                 risk='跌停' if code in down else '炸板' if code in broken else '')
        if code in SUSPENDED.get(day,()):
            x.update(risk='停牌',state='停牌',skip='停牌')
        elif code in q:
            x.update(q[code])
            candles_data=retry(lambda:candles(code,dates,x['px'],height),True)
            if candles_data:
                x.update(candles_data)
        return x
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        rows=list(ex.map(details,codes))
    size=sum('ma10' in r for r in rows)
    print('CHECK five-day bars',size,'/',len(rows),'caps',sum(bool(r.get('cap')) for r in rows))
    check(size>=len(rows)*.85,'missing history')
    rows.sort(key=lambda r:(-r['h'],r['f'],r['c']))
    raw=dict(date=day,dates=dates,counts=list(map(len,pools)),up=len(heights),broken=len(broken),down=len(down),
             level=max(heights.values()),streak=sum(v>=2 for v in heights.values()),prev=sum(x['y']>=2 for x in rows),
             advanced=sum(v>=3 for v in heights.values()),quoteCount=len(q),mood=mood,rows=rows)
    out.mkdir(exist_ok=True)
    Path('session.json').write_text(json.dumps(raw,ensure_ascii=False,separators=(',',':')),encoding='utf-8')


if __name__=='__main__':
    main()
