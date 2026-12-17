"""Historical regressions plus adverse cases. No requests for new market data."""
import copy
import json
import unittest
from pathlib import Path
from signals import analyse, classify, cycle

class CycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw={}
        cls.out={}
        for day in ('15','16'):
            d=json.loads(Path('market/2026-12-'+day+'.json').read_text(encoding='utf-8'))
            cls.raw[day]=copy.deepcopy(d)
            ctx={k:d['rotation'][k] for k in ('sh','sz','wide','div','flow')}
            cls.out[day]=analyse(d,ctx)

    def lookup(self,day,code):
        return next(x for x in self.out[day]['rows'] if x['c']==code)

    def test_timing(self):
        r=self.lookup('15','002133')
        self.assertEqual(r['tier'],'等确认')
        self.assertTrue(r['lunch'])
        self.assertTrue(self.lookup('15','600376')['mild'])
        self.assertEqual(self.lookup('15','600376')['tier'],'等确认')
        for base,change in [(r,dict(f='13:06',end='13:06')),(r,dict(end='14:30')),
                (r,dict(flat=True)),(r,dict(bursts=3)),(r,dict(turn=31)),
                (self.lookup('15','600376'),dict(vol=.99)),
                (self.lookup('15','600376'),dict(v5=.8))]:
            item=dict(base,**change)
            classify(item,dict(ns=[4],k=1))
            self.assertFalse(item['watch'])

    def test_context(self):
        d=self.out['16']
        self.assertEqual(d['phase'],'弱市局部修复')
        self.assertEqual(cycle(d['mood'],-1)[0],'弱市分歧')
        self.assertEqual(self.out['15']['phase'],'退潮')
        g=next(x for x in d['groups'] if x['g']=='机器人')
        self.assertTrue(g['resilient'])
        self.assertEqual((g['kBefore'],g['k']),(1,4))
        self.assertEqual(self.lookup('16','002133')['tier'],'先看承接')
        self.assertTrue(self.lookup('16','002133')['accelerating'])
        for code in ('600877','603926'):
            self.assertEqual(self.lookup('16',code)['tier'],'等确认')
        self.assertTrue(self.lookup('16','603926')['excess'])
        self.assertFalse(self.lookup('16','600877')['excess'])
        self.assertFalse(self.lookup('16','600376')['watch'])

    def test_contradictory_evidence(self):
        for net in (-10,None):
            c=copy.deepcopy(self.raw['16'])
            ctx={k:c['rotation'][k] for k in ('sh','sz','wide','div','flow')}
            if net is None:ctx['flow']={}
            else:ctx['flow']['机器人概念']=[net,-12]
            analyse(c,ctx)
            self.assertNotIn('002133',c['rotation']['firstLook'])
        for d in self.out.values():
            self.assertTrue(all(x['scope'] and x['px']<40 and x['vol']>1 and not x['flat'] for x in d['rows'] if x['watch']))
            self.assertEqual(sum(d['playbook']['counts']),len(d['ranked']))

class JournalTests(unittest.TestCase):
    def test_release(self):
        from journal import wait_seconds, target
        from datetime import datetime, timedelta
        for stamp,delay in [('2026-12-17T14:59:59+08:00',0),('2026-12-17T15:00:00+08:00',18000),
                           ('2026-12-17T10:58:00+00:00',3720),('2026-12-17T19:59:59+08:00',1),
                           ('2026-12-17T20:00:00+08:00',0),('2026-12-18T00:27:00+08:00',0),
                           ('2026-12-19T17:00:00+08:00',0)]:
            now=datetime.fromisoformat(stamp)
            self.assertEqual(wait_seconds(now),delay)
            if delay or stamp.startswith(('2026-12-17T20','2026-12-18T00')):
                self.assertEqual(target(now+timedelta(seconds=delay)),('2026-12-17',True))

    def test_pool_scope(self):
        from collect import pool
        from unittest.mock import patch
        rows=[dict(c=c,lbc=1) for c in ('920876','600376','002133','300001','688001')]
        with patch('collect.read',return_value={'data':dict(qdate=20261217,tc=len(rows),pool=rows)}):
            for kind in ['getTopicZTPool','getYesterdayZTPool','getTopicDTPool','getTopicZBPool']:
                self.assertEqual(set(pool('2026-12-17',kind,'fbt:asc')),{'600376','002133','300001','688001'})

if __name__=='__main__':
    unittest.main()
