"""Check financial disclosure data coverage before integrating the library."""
from collect import read, symbol
def results(key,f):
    try:
        x=f()
        print('PROBE',key,str(x)[:1250])
    except Exception as e:print('PROBE',key,str(e)[:150])
def finance():
    return read('https://datacenter-web.eastmoney.com/api/data/v1/get',dict(reportName='RPT_LICO_FN_CPD',columns='ALL',filter="(REPORTDATE='2026-09-30')",pageNumber=1,pageSize=100,source='WEB',client='WEB'))
def notices():
    return read('https://np-anotice-stock.eastmoney.com/api/security/ann',dict(stock_list='000610,000721,600543',begin_time='2026-01-01',end_time='2026-12-21',ann_type='A',page_index=1,page_size=100,sort_name='notice_date',sort_rule=-1))
if __name__=='__main__':
    results('finance',finance)
    results('notice',notices)
    results('price',lambda:read('https://qt.gtimg.cn/q=sz000610,sz000721,sz000158',encoding='gbk'))
