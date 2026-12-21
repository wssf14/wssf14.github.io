"""A security owns its risk record. A security/topic pair owns its own dated roles."""
from pathlib import Path
from collections import Counter
from datetime import date,timedelta
import json,re,time,math
import collect as c

ROOT=Path('market')
FILE=ROOT/'concepts.json'
THEMES={
 '华为系':r'华为|鸿蒙|鲲鹏|昇腾|海思|问界|鸿蒙智行',
 '消费':r'^大?消费$|零售|百货|食品|旅游|文旅|餐饮|乳业|白酒|酒店|免税|家电|景区',
 '量子科技':r'量子',
 '机器人':r'机器人|宇树|灵巧手|丝杠|人形|具身智能|减速器',
 'AI应用':r'AI应用|智能体|AI营销|AI医疗|AI办公|AI教育|AI影视|AI漫剧|AI设计|AI金融|银行AI|AI创作|AI智能支付'
}
PRIMARY={'华为':'华为系','大消费':'消费',**{n:n for n in THEMES}}
BRANCH={
 '华为系':'昇腾|鸿蒙|海思|问界|鲲鹏|星闪|HiPlay|AI停车|智能音箱',
 '消费':'冰雪旅游|免税|百货零售|商超|餐饮|酒店|旅游|乳业|白酒|黄酒|饮料|零售|景区|食品|调味品|化妆品|家电|文旅|户外用品|体育产业|超市|玻璃门体|健身器材|粮油',
 '量子科技':'抗量子密码|后量子密码|量子通信|量子通讯|量子计算|原子钟|数字身份|安全芯片|光器件|信息安全|数字人民币|密码算法|应急通信|银行核心系统',
 '机器人':'宇树|人形机器人|减速器|丝杠|灵巧手|外骨骼|机器人视觉|工业机器人|传感器|电机轴|手术机器人|机器人零部件|机器人加工|传动|具身智能|控制器|机器人关节|机器人电机|微型电机',
 'AI应用':'AI智能体|智能体|AI营销|AI医疗|AI办公|AI教育|AI影视|AI漫剧|AI设计|AI金融|银行AI|AI创作|端侧AI|协同办公|医疗|金融科技|数据中心运维|IP文创|智慧药房|短剧|AI智能支付'
}
ORDER=['龙头','中军','前排','跟风','关联']
def read(f):return json.loads(f.read_text(encoding='utf8'))
def build(dates,seed):
    stocks={}
    def join(code,name,topic):
        obj=stocks.setdefault(code,dict(c=code,n=name,aliases=[],topics={}))
        if name!=obj['n'] and name not in obj['aliases']:obj['aliases'].append(name)
        return obj['topics'].setdefault(topic,dict(tags=[],events=[]))
    for code,name,g,tag,role,day,reason,url in seed:
        if day>dates[0]:continue
        t=join(code,name,g)
        t['tags'].append(tag)
        t['events'].append(dict(day=day,role=role,why=reason,url=url))
    for day in dates:
        d=read(ROOT/(day+'.json'))
        meta={g['g']:g for g in d['groups']}
        for r in d['rows']:
            labels=list(dict.fromkeys([r['g'],r.get('why','')]+r.get('tags',[])))
            primary=PRIMARY.get(r['g'])
            for topic,pat in THEMES.items():
                hit=next((w for w in labels if re.search(pat,w,re.I)),None)
                if not hit and primary!=topic:continue
                t=join(r['c'],r['n'],topic)
                sub=[w for w in labels if re.search(BRANCH[topic],w,re.I) and w!=topic]
                if not sub and hit and hit not in (topic,'华为','大消费'):sub=[hit]
                if not sub and primary==topic:sub=[w for w in labels if w and w!=r['g']][:1]
                t['tags']=list(dict.fromkeys(t['tags']+sub))[:8]
                if 'seen' not in t:
                    t.update(seen=day,via=hit or r['g'],source=r['g'])
                if not r['h'] or primary!=topic:continue
                g=meta[r['g']]
                n=g['ns'][-1]
                lead=g.get('lead')==r['n']
                mid=g.get('mid')==r['n']
                if lead and n>=2 and r['h']>=2:
                    role,why='龙头',f"{r['h']} 连板，{n} 只封板股中的高度代表"
                elif mid and n>=2:
                    role,why='中军','高度代表以外同组封板股成交额居首' if r.get('amt') else '当日复盘中军候选'
                elif n>=2 and (lead or r['h']>=2 or r.get('seat') in ('主动前排','二板前排') or r['f']<='09:35'):
                    role,why='前排',f"{r['f']} 首封，"+(str(r['h'])+' 连板' if r['h']>1 else '板块首板前排')
                elif n>=3 and not lead and not mid:
                    role,why='跟风',f"{r['f']} 首封，{n} 只封板股中的后排成员"
                else:
                    role,why='关联','同组样本较少，暂不判断领涨地位'
                e=dict(day=day,role=role,why=why,h=r['h'],f=r['f'],size=n)
                if r.get('amt'):e['amt']=round(r['amt']/10000,2)
                t['events'].append(e)
    for x in stocks.values():
        for g,t in x['topics'].items():
            if not t['events']:
                t['events'].append(dict(day=t['seen'],role='关联',why='五日观察池标签 · '+t['via']+'，当日主分类为'+t['source']))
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
    if FILE.exists() and read(FILE).get('date')==day:
        print('PROBE already updated',day)
        return
    seed=read(Path(__file__).with_name('members.json'))
    stocks=build(dates,seed)
    quotes(stocks,day)
    finance(stocks,day)
    notices(stocks,day)
    for x in stocks.values():x['risk'],x['explanation']=screen(x)
    print('PROBE library',day,len(stocks),Counter(x['risk'] for x in stocks.values()),
          'dated',sum('quote' in x for x in stocks.values()),'notices',sum('checked' in x for x in stocks.values()))
    c.check(all(c.in_scope(k) and re.fullmatch('[0-9]{6}',k) and x['topics'] for k,x in stocks.items()),'invalid security')
    c.check(sum('quote' in x for x in stocks.values())>=len(stocks)*.85,'partial quote day')
    data=dict(date=day,start=dates[-1],themes=list(THEMES),stocks=list(stocks.values()))
    tmp=Path('concepts.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf8')
    tmp.replace(FILE)
if __name__=='__main__':main()
