"""Offline invariants for archive totals, pressure and historical cut-offs."""
import unittest
import loss
import pressure

class PressureTest(unittest.TestCase):
    def test_disagreement(self):
        phase=pressure.phase
        self.assertEqual(phase(8,18,1,0,True,True,0,-1,0)[1],'核心分化')
        self.assertEqual(phase(8,18,1,0,False,True,0,-1,0)[1],'局部分歧')
        self.assertEqual(phase(2,8,3,1,True,False,2,-1,0)[0],3)
        self.assertEqual(phase(6,3,0,2,False,False,0,0,1)[0],-1)
        self.assertEqual(phase(8,18,0,None,True,False,0,-1,0)[0],0)

    def test_ledger(self):
        for day in loss.read(loss.ROOT/'archive.json'):
            book=loss.journal(day)
            x=loss.saved(day)
            if x is None:continue
            loss.validate(x,book)
            a=pressure.analyse(x,book,loss.journal,loss.saved,loss.label)
            self.assertEqual(sum(g['f'][-1] for g in a['groups']),book['down'])
            self.assertEqual(sum(g['u'][-1] for g in a['groups']),book['up'])
            self.assertTrue(all(t<=day for t in x['dates']))
            self.assertTrue(all(not g['risk'] for g in a['groups'] if g['ref']))
            if x['repair'] is not None:
                self.assertEqual(len(x['repair']),len(loss.saved(x['dates'][-2])['rows']))

if __name__=='__main__':
    unittest.main()
