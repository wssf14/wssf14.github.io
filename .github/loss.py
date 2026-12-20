"""Dated SH/SZ close-only loss ledger. Does not edit original journals."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
import json, time, traceback
import collect as c
import pressure
import rebound

ROOT=Path('market')
OUT=ROOT/'loss'
UNKNOWN='待归类'
def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

@lru_cache(None)
def journal(day):
    f=ROOT/(day+'.json')
    return read(f) if f.exists() else None

def saved(day):
    p=OUT/(day+'.json')
    if p.exists():
        x=read(p)
        if x.get('date')==day and x.get('version')==1:
            return x

def label(group):
    return {'大消费':'消费','人形机器人':'机器人'}.get(group,group) or UNKNOWN

@lru_cache(None)
def past(day):
    old=journal(day)
    if old:
        return {x['c']:x for x in old['rows'] if x['h']}
    # Before the first journal use only dated seal reasons, never today's membership.
    time.sleep(.35)
    return c.retry(lambda:c.collect(day),True)

def identity(code,hist):
    for i,(date,pool) in enumerate(hist):
        if not pool or code not in pool:continue
        a=pool[code]
        peers=[p for p in pool.values() if p['g']==a['g']]
        run=a.get('h')
        role='原涨停成员'
        if run:
            high=max(p['h'] for p in peers)
            if len(peers)>1 and high>=2 and run==high:role='高度核心'
            elif a.get('seat')=='中军候选' or a.get('role') in ('中军候选','中军'):role='中军候选'
            elif run>=2 and run<high:role='中位连板'
            elif run>=2:role='独立高标'
            elif a.get('seat')=='主动前排':role='主动前排'
            else:role='首板成员'
        return dict(g=label(a['g']),tags=a.get('tags',[]),last=date,ago=i+1,height=run,
                    role=role,source='原涨停题材',reason=a.get('why',''))
    return dict(g=UNKNOWN,tags=[],role='未匹配',source='待核实')

def normalize(r,hist,day,overrides):
    code=r['c']
    convert=lambda k,f=1:round(float(r[k])/f,2) if r.get(k) is not None else None
    t=str(r.get('lbt') or '').zfill(6)
    x=dict(c=code,n=r['n'],px=convert('p',1000),chg=convert('zdp'),turn=convert('hs'),
           cap=convert('tshare',1e8),floatCap=convert('ltsz',1e8),amt=convert('amount',1e8),
           fund=convert('fund',1e4),board=convert('fba',1e4),run=int(r['days']),
           opens=r.get('oc'),end=t[:2]+':'+t[2:4] if '092500'<=t<='150000' else None,
           industry=r.get('hybk') or '',**identity(code,hist))
    c.check(x['px']>0 and -35<x['chg']<0 and x['run']>=1,'bad price or status '+code)
    if x['g']==UNKNOWN and x['industry']:
        x.update(g='行业·'+x['industry'],source='行业参考')
    note=overrides.get(day,{}).get(code,{})
    if note.get('theme'):
        x.update(original=dict(g=x['g'],source=x['source']),g=note['theme'],source='人工复核')
    if note.get('event') and note.get('url','').startswith('https://'):
        x.update(event=note['event'],url=note['url'],isolated=note.get('isolated') is True)
    return x

def enrich(x,dates):
    time.sleep(.32)
    a=c.retry(lambda:c.candles(x['c'],dates,x['px'],0,True),True)
    if a:
        x.update({k:a[k] for k in ('ma5','ma10','pos','dd','gain','g10','g20','closes','vols','vol','v5','high','low','open')})
        if a['barDates']!=dates:x['barDates']=a['barDates']
        x['one']=x['high']==x['low']
        if not x['one']:
            z,_=rebound.fetch(x,dates)
            if z:
                x['tape']=[v[0] for v in z['bars']]
                x['tapeVolume']=[v[1] for v in z['bars']]
                x['tapeSource']=z['src']
    x['risk']=('一字跌停' if x.get('one') else '连续跌停' if x['run']>=2 else
               '放量跌停' if x.get('vol',0)>=1.3 and x.get('v5',0)>=1 else
               '缩量跌停' if x.get('vol',1)<.8 else '反复开板' if (x['opens'] or 0)>=3 else '收盘跌停')
    return x

def daily_change(code,day):
    # Require an explicit dated return when a five-day window is incomplete.
    sid=('1.' if code.startswith('6') else '0.')+code
    stamp=day.replace('-','')
    res=c.read('https://push2his.eastmoney.com/api/qt/stock/kline/get',dict(
        secid=sid,klt=101,fqt=0,beg=stamp,end=stamp,lmt=2,fields1='f1,f2,f3,f4,f5,f6',
        fields2='f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61'))['data']
    r=res['klines'][-1].split(',')
    c.check(res['code']==code and r[0]==day and -35<float(r[8])<35,'return mismatch')
    return dict(change=float(r[8]))

def recover(old,codes,dates):
    if old['c'] in codes:return '续跌停'
    time.sleep(.3)
    a=c.retry(lambda:c.candles(old['c'],dates,None,0,True),True)
    if not a:
        a=c.retry(lambda:daily_change(old['c'],dates[-1]),True)
        if not a:return '待核'
    return '翻红' if a['change']>0 else '收平' if a['change']==0 else '仍收跌'

def collect(day,latest,overrides):
    d=journal(day)
    dates=c.retry(lambda:c.calendar(day,21))
    c.check(dates[-1]==day and dates[-len(d['dates']):]==d['dates'],'calendar mismatch '+day)
    raw=c.retry(lambda:c.pool(day,'getTopicDTPool','fund:asc',latest,details=True))
    codes={r['c'] for r in raw}
    c.check(len(raw)==len(codes)==d['down'] and not codes.intersection(r['c'] for r in d['rows'] if r['h']),'down count or status mismatch')
    hits={r['c'] for r in d['rows'] if r.get('risk')=='跌停'}
    c.check(hits<=codes,'mismatched five-day stocks')
    hist=[(t,past(t)) for t in dates[-2::-1]]
    rows=[normalize(r,hist,day,overrides) for r in raw]
    prior=saved(dates[-2])
    with ThreadPoolExecutor(max_workers=4) as ex:
        rows=list(ex.map(lambda x:enrich(x,dates[-5:]),rows))
        repair=None
        if prior:
            repair=[dict(c=r['c'],n=r['n'],g=r['g'],status=s)
                    for r,s in zip(prior['rows'],ex.map(lambda x:recover(x,codes,dates[-5:]),prior['rows']))]
    for r in rows:
        if prior:r['continued']=any(p['c']==r['c'] for p in prior['rows'])
    print('LOSS collected',day,len(rows),'matched',sum('last' in r for r in rows),
          'bars',sum('vol' in r for r in rows),'tape',sum('tape' in r for r in rows),'history',sum(bool(p) for _,p in hist))
    return dict(date=day,version=1,notes=overrides.get(day,{}),dates=dates[-5:],history=sum(bool(p) for _,p in hist),rows=rows,repair=repair)

def validate(x,d):
    rows=x['rows']
    c.check(x['date']==d['date']==x['dates'][-1] and len(rows)==len({a['c'] for a in rows})==d['down'],'loss validation')
    c.check(all(c.in_scope(r['c']) and r['chg']<0 and r.get('last','')<d['date'] for r in rows),'invalid member')
    json.dumps(x,allow_nan=False)

def main():
    OUT.mkdir(exist_ok=True)
    dates=read(ROOT/'archive.json')
    fixes=read(Path('.github/loss_notes.json')) if Path('.github/loss_notes.json').exists() else {}
    changed=set()
    for day in reversed(dates[:20]):
        try:
            data=saved(day)
            patched=False
            if data and not data.get('barReview') and (any('vol' not in x for x in data['rows']) or any(p['status']=='待核' for p in data.get('repair') or [])):
                patched=True
                data['barReview']=True
                for r in data['rows']:
                    if 'vol' not in r:enrich(r,data['dates'])
                for p in data.get('repair') or []:
                    if p['status']=='待核':
                        p['status']=recover(p,{r['c'] for r in data['rows']},data['dates'])
            if data and data.get('notes',{})!=fixes.get(day,{}):
                # Amend sourced annotations without refetching or changing the archived tape.
                for x in data['rows']:
                    entry=fixes.get(day,{}).get(x['c'],{})
                    if x.get('original'):
                        x.update(x.pop('original'))
                    for key in ('event','url','isolated'):x.pop(key,None)
                    if entry.get('theme'):
                        x['original']=dict(g=x['g'],source=x['source'])
                        x.update(g=entry['theme'],source='人工复核')
                    if entry.get('event') and entry.get('url','').startswith('https://'):
                        x.update(event=entry['event'],url=entry['url'],isolated=entry.get('isolated') is True)
                data['notes']=fixes.get(day,{})
                patched=True
            if not data:
                data=collect(day,dates[0],fixes)
            elif data.get('analysis')==2:
                if data['repair'] is None and saved(data['dates'][-2]):
                    data=collect(day,dates[0],fixes)
                elif not patched and day!=dates[0] and not any(t in changed for t in data['dates']):continue
            data.update(pressure.analyse(data,journal(day),journal,saved,label),analysis=2)
            print('LOSS pressure',day,data['summary'])
            for i,t in enumerate(data['dates']):
                p=data if day==t else saved(t)
                if p:c.check(sum(g['f'][i] for g in data['groups'])==len(p['rows']),'heatmap total')
            c.check(sum(g['u'][-1] for g in data['groups'])==journal(day)['up'],'bad up total')
            validate(data,journal(day))
            changed.add(day)
            temp=Path('loss.tmp')
            temp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8')
            temp.replace(OUT/(day+'.json'))
        except Exception:
            traceback.print_exc()
            print('::warning::Loss coverage pending for '+day)

if __name__=='__main__':
    main()
