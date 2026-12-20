"""Probe coverage of public ranked A-share closing snapshots."""
import collect as c
from datetime import datetime

def test(name,fn):
    try:
        a=fn()
        print('PROBE',name,len(a),str(a[0])[:340],str(a[-1])[:80])
    except Exception as err:print('PROBE',name,type(err).__name__,str(err)[:80])

EM='https://push2.eastmoney.com/api/qt/clist/get'
def east():
    return c.read(EM,dict(pn=1,pz=100,po=1,np=1,fltt=2,invt=2,fid='f6',
        fs='m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23',fields='f12,f14,f2,f3,f6,f8,f20,f62,f100,f124',
        ut='bd1d9ddb04089700cf9c27f6f7426281'))['data']['diff']

def sina():
    return c.read('https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData',
                  dict(page=1,num=100,sort='amount',asc=0,node='hs_a',symbol='',_s_r_a='page'))

if __name__=='__main__':
    test('east',east)
    test('sina',sina)
    test('quote',lambda:list(c.quotes(['300308','002384','000158'],'2026-12-18').values()))
    test('jicai',lambda:[c.read('https://jicaiai.com/stock/',encoding='utf-8')[:350]])
