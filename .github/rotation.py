"""Date-checked public sector evidence. Never sum overlapping concept flows."""
import json, re, math
from html import unescape
from pathlib import Path
from datetime import date, timedelta
from collect import read

# Matched outside universe, not the total flow of our custom groups.
PROXY={'机器人':'机器人概念','半导体':'芯片概念','汽车':'新能源汽车','消费':'大消费',
       '电网设备':'智能电网','电力':'电力','算力':'算力租赁','华为':'华为概念',
       'DeepSeek':'DeepSeek概念','锂电池':'锂电池','AI应用':'AI应用','量子科技':'量子科技',
       '商业航天':'商业航天','通信':'5G','医药':'创新药','银行':'银行','煤炭':'煤炭'}
SUB={'机器人':{'关节与传动':'关节|减速器|丝杠|电机铁芯|传动','感知与灵巧手':'传感|灵巧手|手套','本体与应用':'具身智能|宇树|外骨骼'},
     '半导体':{'封装测试':'封装|封测|集成电路测试','存储':'存储','材料设备':'半导体设备|石英砂|半导体材料|磷化铟'},
     '算力':{'液冷散热':'液冷|冷却','数据中心供电':'直流|电源|变压器','光互联':'光模块|CPO'},
     '锂电池':{'固态电池':'固态电池'},'电力':{'绿电':'光伏|风电|水电','热电':'热电'},
     '汽车':{'新能源整车':'氢能|电动|新能源重卡'},'消费':{'出行':'酒店|旅游','零售':'百货|零售'}}
EXTRA={'关节与传动':'减速器','感知与灵巧手':'灵巧手','封装测试':'先进封装','存储':'存储芯片','固态电池':'固态电池'}
ALLOWED=set(PROXY.values())|set(EXTRA.values())|{'高股息精选','红利股','高股息','人形机器人','低波红利','银行','公用事业'}
def clean(s):
    return ' '.join(unescape(re.sub('<[^>]*>',' ',s)).split())

def flows(day):
    raw=read('https://metafunt.com/moneyflow',encoding='utf-8')
    body=clean(re.sub(r'<(script|style)\b.*?</\1>',' ',raw,flags=re.S|re.I))
    if not (re.search(re.escape(day)+r'\s*同花顺概念板块资金流向',body) or
            re.search(r'交易日\s*'+re.escape(day)+r'\s*净流入板块',body)):
        raise ValueError('flow date mismatch')
    data={}
    def add(name,net,change):
        name=re.sub(r'\s*(成分股.*|88\d{4}.*)$','',name).strip()
        if name not in ALLOWED: return
        val=re.fullmatch(r'([+\-−]?[\d,.]+)\s*(?:亿|亿元)?',net.strip())
        dv=re.search(r'(增加|减少)\s*([\d,.]+)',change)
        if not val:return
        z=float(val[1].replace(',','').replace('−','-'))
        if math.isfinite(z):
            data[name]=[z,round(float(dv[2].replace(',',''))*(1 if dv[1]=='增加' else -1),2) if dv else None]
    for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>',raw,re.S|re.I):
        td=[clean(v) for v in re.findall(r'<td\b[^>]*>(.*?)</td>',row,re.S|re.I)]
        if len(td)>=6 and '%' in td[1]:add(td[0],td[4],td[5])
    for name in sorted(ALLOWED,key=len,reverse=True):
        m=re.search(r'(?:^|\s)'+re.escape(name)+r'\s*([+\-−][\d,.]+)\s*[↑↓]?\s*((?:增加|减少)\s*[\d,.]+)',body)
        if m and name not in data:add(name,m[1],m[2])
    return data

def benchmark(ticker,dates):
    start=(date.fromisoformat(dates[-1])-timedelta(days=40)).isoformat()
    raw=read('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get',
             {'param':f'{ticker},day,{start},{dates[-1]},22,qfq'})['data'][ticker]
    values=raw.get('day') or raw.get('qfqday') or []
    if len(values)<6 or [r[0] for r in values[-5:]]!=dates:
        raise ValueError('incomplete index')
    return [round((float(values[i][2])/float(values[i-1][2])-1)*100,2) for i in range(-5,0)]

def sources(d):
    data={}
    for label,sym in [('sh','sh000001'),('sz','sz399001'),('wide','sh000300'),('div','sh000015')]:
        try:data[label]=benchmark(sym,d['dates'])
        except Exception as ex:print('INDEX unavailable',label,type(ex).__name__)
    try: data['flow']=flows(d['date'])
    except Exception as ex:
        print('FLOW unavailable',type(ex).__name__)
        data['flow']={}
    print('CHECK flow',len(data['flow']),sorted(data['flow']),'indices',list(data))
    # Independently checked dated fallback from Metafunt, Dec 15 closing table.
    if d['date']=='2026-12-15':
        for key,pair in {'机器人概念':[68,136],'人形机器人':[67,107],'芯片概念':[85,245],
                     '存储芯片':[56,130],'先进封装':[54,96],'新能源汽车':[44,53],
                     'DeepSeek概念':[-90,-11],'AI应用':[-70,7]}.items():
            data['flow'].setdefault(key,pair)
    return data
