import re
import market_trial as m
from urllib.request import urlopen, Request
def inspect():
    s=urlopen(Request("https://www.kanpanba.com/limit/2026-12-14",headers={"User-Agent":"MarketDataCheck/1.0"}),timeout=12).read(2000000).decode()
    print("CHECK themes",len(s),len(re.findall("<tr",s)),len(re.findall("封板",s)), bool('2026年12月14日' in s),bool("603370" in s))
    print("CHECK shape",re.sub(r'[^<>a-z0-9/ ]','',re.sub(r'>[^<]*<','><',s[max(0,s.find('603370')-260):s.find('603370')+240]))[:420])
m.attempt("themes",inspect)
def prices():
    s=urlopen(Request("https://qt.gtimg.cn/q=sz000721,sh603370",headers={"User-Agent":"MarketDataCheck/1.0"}),timeout=12).read(40000).decode("gbk")
    print("CHECK quote",len(s),[t.split("~")[30][:8] for t in s.splitlines() if len(t.split("~"))>35])
m.attempt("quotes",prices)
def hist():
    r=m.get("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get",{"param":"sz000721,day,2026-12-01,2026-12-14,10,qfq"})["data"]["sz000721"]
    print("CHECK history",list(r)[:8], [row[0] for row in r.get('qfqday',r.get('day',[]))])
m.attempt("hist",hist)
def cal():
    s=m.get("https://push2his.eastmoney.com/api/qt/stock/kline/get",{"secid":"1.000001","fields1":"f1,f2,f3,f4,f5,f6","fields2":"f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61","klt":101,"fqt":0,"end":"20261214","lmt":5})["data"]
    print("CHECK calendar",[v[:10] for v in s["klines"]])
m.attempt("calendar",cal)
def theme():
    r=m.get("https://data.10jqka.com.cn/dataapi/limit_up/limit_up_pool",{"page":1,"limit":100,"field":"199112,10,9001,330329,133971,133970,1968584,3475914,9002,330325,9003,330324,9004,22026,133133,106,330320,9005,330323","filter":"HS,GEM2STAR","date":"20261214","order_field":"330324","order_type":0})
    print("CHECK ths",r.keys(),len(r["data"]["info"]),r["data"]["info"][0].keys())
m.attempt("ths",theme)
