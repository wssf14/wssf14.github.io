"""A security owns its risk record. A security/topic pair owns its own dated roles."""
from pathlib import Path
from collections import Counter
from datetime import date,timedelta
import json,re,time,math
import collect as c

ROOT=Path('market')
FILE=ROOT/'concepts.json'
import hashlib,theme_stats as ts
THEMES=list(ts.B)[:8]
PRIMARY={'大消费':'消费',**{n:n for n in THEMES}}
ORDER=['龙头','中军','前排','跟风','关联','封板','线索']
def read(f):return json.loads(f.read_text(encoding='utf8'))
def build(dates,seed):
    stocks={}
    def join(code,name,topic):
        obj=stocks.setdefault(code,dict(c=code,n=name,aliases=[],topics={}))
        if name!=obj['n'] and name not in obj['aliases']:obj['aliases'].append(name)
        return obj['topics'].setdefault(topic,dict(tags=[],events=[],verified=False))
    for code,name,g,tag,role,day,reason,url,*height in seed:
        if day>dates[0]:continue
        c.check(code.startswith(('00','60')) and g in THEMES and role in ORDER and url.startswith('https://'),'invalid member')
        t=join(code,name,g)
        t['verified']=True
        t['focus']=g=='华为昇腾' and code in ts.B[g]
        if tag not in t['tags']:t['tags'].append(tag)
        t['events'].append(dict(day=day,role=role,why=reason,url=url,h=height[0] if height else 0))
    for day in dates:
        d=read(ROOT/(day+'.json'))
        for r in d['rows']:
            if not r['c'].startswith(('00','60')):continue
            labels=list(dict.fromkeys([r['g'],r.get('why','')]+r.get('tags',[])))
            primary=PRIMARY.get(r['g'])
            hits={primary:r['g']} if primary else {}
            for g,pat in [('华为昇腾','昇腾|华为升腾'),('DeepSeek','deepseek'),('网络安全','网络安全|网络防护'),('电影文娱','电影|影视|院线|票房|短剧|漫剧|动画电影'),('量子科技','量子'),('机器人','机器人|具身智能'),('AI应用','AI应用|AI医疗|AI办公|AI营销|AI影视|AI漫剧|AI智能体'),('消费','^大消费$|百货零售|商超零售|休闲食品|冰雪旅游|餐饮')]:
                hit=next((z for z in labels if re.search(pat,z,re.I)),None)
                if hit:hits[g]=hit
            for topic,hit in hits.items():
                t=join(r['c'],r['n'],topic)
                if 'seen' not in t:
                    t.update(seen=day,via=hit,source=r['g'])
                    if not t['verified']:
                        t['tags']=[hit] if hit!=topic else []
                if not r['h']:continue
                e=dict(day=day,role='封板',why=f"日报主分类为{r['g']}，{r['f']} 首封，{r['h']} 板"+('，另有'+hit+'标签' if topic!=primary else ''),h=r['h'] if topic==primary else 0,f=r['f'])
                t['events'].append(e)
    for x in stocks.values():
        for g,t in x['topics'].items():
            if not t['events']:
                t['events'].append(dict(day=t['seen'],role='线索',why='观察池标签 · '+t['via']+'，当日主分类为'+t['source']))
            t['events'].sort(key=lambda a:a['day'],reverse=True)
            best=min(t['events'],key=lambda a:ORDER.index(a['role']))
            t.update(role=best['role'],best=best['day'],peak=max(e.get('h',0) for e in t['events']))
    return stocks

def batches(keys,n):
    for i in range(0,len(keys),n):yield keys[i:i+n]

def request(fn):
    time.sleep(.32)
    try:return fn()
    except Exception as e:
        print('PROBE unavailable',str(e)[:100])
        return None

def quotes(stocks,day):
    for codes in batches(sorted(stocks),40):
        raw=request(lambda:c.read('https://qt.gtimg.cn/q='+','.join(map(c.symbol,codes)),encoding='gbk'))
        for line in (raw or '').splitlines():
            a=line.split('~')
            if len(a)<46 or a[2] not in codes or not a[1]:continue
            x=stocks[a[2]]
            if a[1]!=x['n']:
                if x['n'] not in x['aliases']:x['aliases'].append(x['n'])
                x['n']=a[1]
            if a[30][:8]!=day.replace('-',''):continue
            x.update(px=c.num(a[3]),cap=c.num(a[45]),quote=day)

def finance(stocks,day):
    # Only reports filed by the market snapshot. Query a prior quarter for late filers.
    year=int(day[:4])
    periods=[str(y)+'-'+end for y in (year,year-1) for end in ('12-31','09-30','06-30','03-31')]
    for period in [t for t in periods if t<day and (date.fromisoformat(day)-date.fromisoformat(t)).days>10][:2]:
        keys=sorted(k for k,x in stocks.items() if not x.get('fin'))
        for codes in batches(keys,35):
            clause=','.join('"'+k+'"' for k in codes)
            res=request(lambda:c.read('https://datacenter-web.eastmoney.com/api/data/v1/get',
                dict(reportName='RPT_LICO_FN_CPD',columns='ALL',pageNumber=1,pageSize=100,source='WEB',client='WEB',
                     filter=f"(REPORTDATE='{period}')(SECURITY_CODE in ({clause}))")))
            for a in ((res or {}).get('result') or {}).get('data') or []:
                k=a.get('SECURITY_CODE')
                pub=(a.get('NOTICE_DATE') or '')[:10]
                if k not in codes or a['REPORTDATE'][:10]!=period or not pub or pub>day:continue
                def val(f,n=1):
                    z=a.get(f)
                    return round(z/n,5) if isinstance(z,(float,int)) and math.isfinite(z) else None
                stocks[k]['fin']=dict(period=period,pub=pub,sales=val('TOTAL_OPERATE_INCOME',1e8),
                      profit=val('PARENT_NETPROFIT',1e8),bps=val('BPS'))
        print('PROBE financial',period,len(keys),sum('fin' in x for x in stocks.values()))

def notices(stocks,day):
    since=(date.fromisoformat(day)-timedelta(days=29)).isoformat()
    for codes in batches(sorted(stocks),8):
        found=set()
        for page in range(1,6):
            res=request(lambda:c.read('https://np-anotice-stock.eastmoney.com/api/security/ann',
                dict(stock_list=','.join(codes),ann_type='A',page_index=page,page_size=100,begin_time=since,
                    end_time=day,sort_name='notice_date',sort_rule=-1)))
            rows=((res or {}).get('data') or {}).get('list')
            if not isinstance(rows,list):break
            for z in rows:
                dt=(z.get('notice_date') or '')[:10]
                title=z.get('title') or ''
                aid=z.get('art_code','')
                if not since<=dt<=day or not re.fullmatch(r'AN[0-9]+',aid):continue
                for item in z.get('codes',[]):
                    k=item.get('stock_code')
                    if k not in codes:continue
                    found.add(k)
                    if re.search('风险警示|可能被终止上市|可能触及.*退市|可能被实施.*退市|退市风险|终止上市风险|被立案|立案告知|破产重整|预重整|法院裁定受理.*重整',title):
                        stocks[k].setdefault('notice',dict(day=dt,title=title,url=f'https://data.eastmoney.com/notices/detail/{k}/{aid}.html'))
            if len(rows)<100:
                for k in found:stocks[k]['checked']=day
                break

def screen(x):
    a=x.get('fin',{})
    if re.match(r'^(?:S)?\*ST',x['n'],re.I):return '*ST','简称带退市风险警示标识'
    if re.match(r'^S?ST',x['n'],re.I):return 'ST','简称带其他风险警示标识'
    if 'notice' in x:return '公告复核','近 30 天公告标题命中风险关键词，需核对正文与进展'
    if a.get('bps') is not None and a['bps']<=0:return '财务关注','报告期末每股净资产非正'
    if (a.get('profit') or 0)<0 and a.get('sales') is not None:
        if a['sales']<(3 if x['c'].startswith(('00','60')) else 1):
            return '财务关注','累计归母亏损且营收偏低，需核对年报及扣除后收入'
        if a.get('bps') is not None and a['bps']<.5:
            return '财务关注','累计归母亏损且每股净资产低于 0.5 元'
    if not x.get('quote') or not x.get('checked') or any(a.get(k) is None for k in ('profit','sales','bps')):
        return '待核','缺少同日行情、财务数据或最近公告样本'
    return '未命中','简称、近期公告样本和财务初筛未触发提示'

def main():
    dates=read(ROOT/'archive.json')
    day=dates[0]
    version=hashlib.sha256(b''.join(Path(__file__).with_name(f).read_bytes() for f in ['members.json','theme_stats.py','library.py'])).hexdigest()[:16]
    old=read(FILE) if FILE.exists() else {}
    if old.get('date')==day and old.get('version')==version and (ROOT/'cycles.json').exists() and read(ROOT/'cycles.json').get('date')==day:
        print('PROBE already updated',day)
        return
    seed=read(Path(__file__).with_name('members.json'))
    stocks=build(dates,seed)
    quotes(stocks,day)
    # Check curated history against actual security identity. Never treat a mismatch as an alias automatically.
    approved={'002739':{'万达电影','儒意电影'},'000892':{'欢瑞世纪','欢瑞'},'000610':{'西安旅游','西旅'}}
    def plain(s):
        return re.sub(r'^(XD|XR|DR|S?\*?ST)','',re.sub(r'\s+','',s))
    for k,n,*_ in seed:
        if k not in stocks:continue
        live=plain(stocks[k]['n'])
        c.check(live==plain(n) or {plain(n),live}<=approved.get(k,set()),'confirm renamed ticker '+k+' / '+n+' / '+live)
    finance(stocks,day)
    notices(stocks,day)
    for x in stocks.values():x['risk'],x['explanation']=screen(x)
    print('PROBE library',day,len(stocks),Counter(x['risk'] for x in stocks.values()),
          'dated',sum('quote' in x for x in stocks.values()),'notices',sum('checked' in x for x in stocks.values()))
    c.check(all(k.startswith(('00','60')) and re.fullmatch('[0-9]{6}',k) and x['topics'] for k,x in stocks.items()),'invalid security')
    c.check(sum('quote' in x for x in stocks.values())>=len(stocks)*.85,'partial quote day')
    try:
        analysis=ts.run(stocks,day)
        if analysis and len(analysis['months'])>=12 and all(stocks[k].get('trend') for k in ts.B['华为昇腾']):
            staging=Path('cycles.tmp')
            staging.write_text(json.dumps(dict(date=day,version=version,**analysis),ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf8')
            staging.replace(ROOT/'cycles.json')
        else:print('::warning::Incomplete theme history')
    except Exception as err:
        print('::warning::Theme history unavailable',str(err)[:140])
    data=dict(date=day,version=version,start=dates[-1],themes=list(THEMES),stocks=list(stocks.values()))
    tmp=Path('concepts.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf8')
    tmp.replace(FILE)
if __name__=='__main__':main()
