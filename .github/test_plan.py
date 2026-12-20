"""Positioning, point-in-time ranking and next-day plan invariants."""
import unittest
from copy import deepcopy
import plan, turnover as t

class PlanTests(unittest.TestCase):
    def test_tags(self):
        base=dict(c='000001',g='A',n='测试',scope=True,h=1,f='09:30',path=[0,0,1,0,1],
                  lowBase=True,px=10,preHigh=9.9,vol=1.5,v5=1.2)
        other=dict(base,c='600001',path=[0,0,0,0,1],vol=.7,f='09:31')
        extra=dict(base,c='300001',f='09:25')
        tags=plan.mark([base,other,extra],False)
        self.assertEqual(set(tags[base['c']]),{'断板反包','日内龙头','低位新突破'})
        self.assertNotIn(other['c'],tags)
        self.assertNotIn(extra['c'],tags)
        self.assertNotIn('断板反包',plan.mark([dict(base,beforeRun=2),other],False)[base['c']])
        shelter=dict(other,h=0,chg=2,ma5=9,ma10=9,open=9.95,high=10,low=9.8,closes=[8,9,9.7,9.8,10])
        self.assertFalse(plan.mark([shelter],False))
        self.assertIn('避风港',plan.mark([shelter],True)[other['c']])

    def test_style(self):
        hot=dict(red=65,count=100,median=.9,amount=1000,net=5)
        cold=dict(hot,red=30,median=-1.2)
        b=dict(large=hot,small=cold,all=hot)
        self.assertEqual(plan.regime(b,hot,None)[0],'大票与活跃资金共振')
        b.update(large=cold,small=hot)
        self.assertEqual(plan.regime(b,hot,None)[0],'小票占优')
        self.assertEqual(plan.regime(b,hot,b)[0],'存量轮动倾向')
        self.assertEqual(plan.regime(None,hot,None)[0],'大小盘待核')

    def test_archive(self):
        day='2026-12-18'
        d=t.read(t.ROOT/(day+'.json'))
        snap=plan.optional('turnover',day)
        self.assertIsNotNone(snap)
        loss=plan.optional('loss',day)
        a=plan.plan(d,deepcopy(snap),loss,None,1536)
        plan.validate(a,d)
        for x in snap['wide']:
            if x['board']!='主板':x.update(chg=99,net=10000)
        b=plan.plan(d,snap,loss,None,1536)
        for key in ('rank','candidates','style','marks','directions'):self.assertEqual(a[key],b[key])
        self.assertTrue(all(r['board']=='主板' for r in snap['main']))
        self.assertTrue(all(r['tier']!='暂缓' for r in d['rows'] if r['c'] in {x['c'] for x in a['candidates']}))
        snap['date']='2026-12-17'
        with self.assertRaises(ValueError):plan.validate(b,d)

if __name__=='__main__':unittest.main()
