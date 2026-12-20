"""Check dated limit-down pool, field coverage and SH/SZ scope."""
import collect as c
from pathlib import Path
import json

def inspect(day):
    res=c.read('https://push2ex.eastmoney.com/getTopicDTPool',dict(
        ut='7eea3edcaed734bea9cbfc24409ed989',dpt='wz.ztzt',Pageindex=0,
        pagesize=10000,sort='fund:asc',date=day.replace('-','')))['data']
    rows=[x for x in res['pool'] if c.in_scope(x['c'])]
    print('LOSS',day,res['qdate'],res['tc'],len(rows),rows[:1])
    print('LOSS names',[(x['c'],x['n']) for x in rows])

if __name__=='__main__':
    dates=json.loads(Path('market/archive.json').read_text())[:5]
    for day in dates:
        c.retry(lambda:inspect(day),True)
    for endpoint in ['limit_down_pool','limit_up_pool']:
        try:
            p=c.read('https://data.10jqka.com.cn/dataapi/limit_up/'+endpoint,
               dict(page=1,limit=100,field='199112,10,9001,330329,133971,133970,1968584,9002,330324,9004,22026,106,330320,9005,330323',
                    filter='HS,GEM2STAR',date=dates[0].replace('-',''),order_field='330324',order_type=0))
            print('PROBE',endpoint,str(p)[:440])
        except Exception as e:
            print('PROBE',endpoint,e)
