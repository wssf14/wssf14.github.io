"""Closing snapshots only. All amounts and capitalization in CNY 100m."""
from datetime import datetime
from pathlib import Path
from statistics import median
import json, time, math
import collect as c

ROOT=Path('market')
def read(path):
    return json.loads(path.read_text(encoding='utf-8'))
def save(path,data):
    path.parent.mkdir(exist_ok=True)
    temp=Path('amount.tmp')
    temp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8')
    temp.replace(path)
def board(code):
    if code.startswith(('00','60')):return '主板'
    if code.startswith('30'):return '创业板'
    if code.startswith('68'):return '科创板'
    return None
def ordinary(x):
    return x['board']=='主板' and 'ST' not in x['n'].upper() and '退' not in x['n']
def num(v,scale=1):
    return round(v/scale,5) if isinstance(v,(int,float)) and math.isfinite(v) else None
def east(page=1,main=False):
    return c.read('https://push2.eastmoney.com/api/qt/clist/get',
        dict(pn=page,pz=100,po=1,np=1,fltt=2,invt=2,fid='f6',
             fs='m:0+t:6,m:1+t:2' if main else 'm:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23',
             fields='f12,f14,f2,f3,f6,f8,f20,f62,f100,f124',
             ut='bd1d9ddb04089700cf9c27f6f7426281'))['data']
def convert(r,day):
    stamp=datetime.fromtimestamp(int(r['f124']),c.CN)
    c.check(stamp.date().isoformat()==day and stamp.hour>=15,'not target close '+str(stamp))
    x=dict(c=r['f12'],n=r['f14'],board=board(r['f12']),px=num(r['f2']),chg=num(r['f3']),
           amt=num(r['f6'],1e8),turn=num(r['f8']),cap=num(r['f20'],1e8),
           net=num(r.get('f62'),1e8),industry=r.get('f100') or '')
    c.check(x['px'] and x['amt'] and x['chg'] is not None and x['board'],'missing quote')
    return x
def ranked(rows):
    c.check(len(rows)==len({x['c'] for x in rows}),'duplicate code')
    c.check(all(b['amt']<=a['amt'] for a,b in zip(rows,rows[1:])),'amount order')
    wide=rows[:20]
    main=[r for r in rows if r['board']=='主板'][:20]
    c.check(len(wide)==len(main)==20,'incomplete coverage')
    return wide,main
def fallback(day):
    raw=c.read('https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData',
               dict(page=1,num=100,sort='amount',asc=0,node='hs_a',symbol='',_s_r_a='page'))
    rows=[dict(c=r['code'],n=r['name'],board=board(r['code']),amt=round(float(r['amount'])/1e8,5),
               px=float(r['trade']),industry='',net=None) for r in raw if board(r['code'])]
    wide,main=ranked(rows)
    needed={x['c'] for x in wide+main}
    quotes=c.quotes(sorted(needed),day)
    for x in rows:
        if x['c'] in needed:
            q=quotes[x['c']]
            c.check(abs(q['px']-x['px'])<.011 and abs(q['amt']/1e4-x['amt'])<=.002*x['amt'],'dated crosscheck failed')
            x.update(chg=q['chg'],cap=q['cap'],turn=q['turn'])
    return wide,main

def stats(items):
    if not items:return None
    size=len(items)
    return dict(count=size,red=sum(x['chg']>0 for x in items),
                median=round(median(x['chg'] for x in items),2),
                amount=round(sum(x['amt'] for x in items),2),
                net=round(sum(x['net'] for x in items),2) if all(x['net'] is not None for x in items) else None)
def style(rows):
    eligible=[x for x in rows if ordinary(x) and x['cap']]
    return dict(large=stats([x for x in eligible if x['cap']>=500]),
                small=stats([x for x in eligible if x['cap']<100]),all=stats(eligible))

def full_breadth(day,main):
    rows=[]
    total=None
    for page in range(1,61):
        time.sleep(1.2)
        result=c.retry(lambda:east(page,True),True)
        if not result:
            print('PROBE missing page',page)
            if not total or page*100-len(rows)>400:raise ValueError('incomplete')
            if page*100>=total:break
            continue
        if total is None:total=result['total']
        c.check(total==result['total'] and total>2000,'invalid main universe')
        rows.extend(result['diff'])
        if page*100>=total:break
    c.check(len(rows)==len({x['f12'] for x in rows})>=total*.9,'incomplete main universe')
    liquid=[convert(x,day) for x in rows if (num(x.get('f6')) or 0)>0 and num(x.get('f2'))]
    c.check(all(x['board']=='主板' for x in liquid) and len(liquid)>=.9*total,'main scope')
    c.check([x['c'] for x in liquid[:20]]==[x['c'] for x in main],'top twenty conflict')
    return dict(**style(liquid),universe=total,received=len(rows),active=len(liquid))

def breadth(day,main):
    try:
        return full_breadth(day,main)
    except Exception as err:
        print('PROBE use systematic sample',repr(err))
    # Sample codes before observing returns. All stats are labelled as a sample.
    keys=[f'{n:06d}' for start,end in [(0,4000),(600000,606000)] for offset in (3,6,9) for n in range(start+offset,end,10)]
    rows=[]
    for i in range(0,len(keys),45):
        part=keys[i:i+45]
        raw=c.retry(lambda:c.read('https://qt.gtimg.cn/q='+','.join(map(c.symbol,part)),encoding='gbk'),True)
        for line in (raw or '').splitlines():
            a=line.split('~')
            if len(a)<46 or a[2] not in part or a[30][:8]!=day.replace('-','') or a[30][8:12]<'1500':continue
            px,prev,amt,cap=map(c.num,[a[3],a[4],a[37],a[45]])
            if px and prev and cap and amt:
                rows.append(dict(c=a[2],n=a[1],board='主板',cap=cap,amt=amt/10000,
                                 chg=round(100*(px/prev-1),2),net=None))
        time.sleep(.6)
    c.check(len(rows)==len(set(x['c'] for x in rows))>=730,'thin dated sample')
    return dict(**style(rows),sample=True,tails=[3,6,9],active=len(rows))

def capture(day):
    try:
        raw=east()['diff']
        wide,main=ranked([convert(r,day) for r in raw if board(r['f12'])])
        src='东方财富'
    except Exception as err:
        print('PROBE primary',repr(err))
        wide,main=fallback(day)
        src='新浪榜单 · 腾讯收盘核验'
    print('PROBE rank',day,src,[(x['c'],x['n'],x['industry']) for x in main[:10]])
    data=dict(date=day,source=src,wide=wide,main=main)
    save(ROOT/'turnover'/(day+'.json'),data)
    try:data['breadth']=breadth(day,main)
    except Exception as err:print('PROBE breadth unavailable',repr(err))
    print('PROBE breadth',data.get('breadth'))
    return data

def main():
    day=read(ROOT/'archive.json')[0]
    path=ROOT/'turnover'/(day+'.json')
    if path.exists():
        data=read(path)
        if data['date']==day and (not data.get('breadth') or (data['breadth'].get('sample') and not data['breadth'].get('tails'))):
            data['breadth']=breadth(day,data['main'])
            print('PROBE recovered',data['breadth'])
            save(path,data)
    else:
        data=capture(day)
        save(path,data)
if __name__=='__main__':
    main()
