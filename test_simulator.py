import unittest
from dataclasses import replace
from simulator import Config, run, generate, percentile, POLICIES
import numpy as np

class Tests(unittest.TestCase):
    def replay(self,seq,policy='immediate',initial=(),**options):
        c=Config(requests=len(seq),base_pages=8,capacity=.125,**options)
        events=[]
        row,_=run(c,policy,seq,initial,events)
        return row,events

    def test_crossover(self):
        for init,k in [((),8),([1],16)]:
            for hits in range(25):
                seq=[0]*(hits+1)
                t=self.replay(seq,initial=init)[0]['time_ns']
                self.assertEqual(len(seq)*271-t,157*(hits-k))
                e=self.replay(seq,'oracle_min',init)[1]
                self.assertEqual(e[0]['promote'],hits>k)

    def test_cost(self):
        for init,k in [((),8),([1],16)]:
            e=self.replay([0]*(k+1),'cost',init)[1]
            self.assertEqual([i for i,x in enumerate(e) if x['promote']],[k])

    def test_threshold_and_expiry(self):
        a,ea=self.replay([1,2,1,1])
        b,eb=self.replay([1,2,1,1],'threshold',threshold=1)
        self.assertEqual((a|{'policy':'threshold'},ea),(b,eb))
        self.assertEqual(self.replay([0,1,0],'threshold',threshold=2,window=2)[0]['promotions'],0)
        self.assertTrue(self.replay([0]*8,'threshold')[1][7]['promote'])

    def test_heuristics(self):
        self.assertTrue(self.replay([2]*3,'burst')[1][-1]['promote'])
        self.assertTrue(self.replay([2]*2,'adaptive')[1][-1]['promote'])
        self.assertFalse(self.replay([1]+[2]*31,'adaptive',[1])[1][-1]['promote'])
        self.assertTrue(self.replay([1]+[2]*32,'adaptive',[1])[1][-1]['promote'])
        self.assertEqual([x['promote'] for x in self.replay([1]*3,'tpp',epoch=2)[1]],
                         [False,False,True])

    def test_histogram(self):
        self.assertEqual([percentile({1000:95,2000:5},p) for p in (50,90,95,99)],[1,1,1,2])
        r,_=self.replay([1,1,2,2])
        self.assertEqual((r['time_ns'],r['traffic_bytes'],r['local']), (1527+2783+228,12288,2))

    def test_oracle_against_scan(self):
        for seed in range(4):
            c=Config(base_pages=12,capacity=.25,requests=600,workload='uniform',seed=seed,
                     horizon=15,fixed_ns=0,bandwidth=128)
            seq=generate(c).tolist()
            for mode in ('oracle_min','oracle_lru'):
                ordered=[0,1,2]
                events=[]
                run(c,mode,seq,ordered,events)
                for i,p in enumerate(seq):
                    future=seq[i+1:i+1+c.horizon]
                    victim=None
                    if p in ordered:
                        ordered.remove(p)
                        ordered.append(p)
                    else:
                        v=ordered[0] if mode=='oracle_lru' else min(ordered,key=lambda x:(future.count(x),x))
                        if (future.count(p)-future.count(v))*157>64:
                            victim=v
                            ordered.remove(v)
                            ordered.append(p)
                    self.assertEqual(events[i]['evicted'],victim)

    def test_invariants(self):
        c=Config(requests=1003,base_pages=128,phase_length=100,window=40,short=5,horizon=31)
        for p in POLICIES:
            r,parts=run(c,p)
            self.assertEqual(sum(x['time_ns'] for x in parts),r['time_ns'])
            self.assertEqual(r['local']+r['remote'],1003)
            self.assertEqual(r['time_ns'],114*r['local']+271*r['remote']+1256*r['migrations'])
            self.assertEqual(r['promotions'],r['demotions'])
            self.assertEqual(run(replace(c,capacity=0),p)[0]['migrations'],0)
            self.assertEqual(run(replace(c,capacity=1),p)[0]['remote'],0)

    def test_trace_pairing(self):
        c=Config(requests=5000,phase_length=500,hot_probability=1,base_pages=100)
        a=generate(c)
        self.assertFalse(set(a[:500]) & set(a[500:1000]))
        self.assertTrue(np.array_equal(a,generate(replace(c,page_bytes=16384))))
        self.assertEqual(run(c,'static')[0],run(c,'static')[0])
        self.assertEqual(self.replay([0,1],'cost',remote_ns=114)[0]['promotions'],0)

    def test_granularity(self):
        c=Config(requests=4,base_pages=8,page_bytes=16384,capacity=.5,workload='sequential')
        self.assertEqual(run(c,'immediate',initial=[])[0]['local'],3)

    def test_invalid(self):
        for opts in [dict(page_bytes=0),dict(capacity=2),dict(bandwidth=0),dict(requests=-1)]:
            with self.assertRaises(ValueError):
                Config(**opts)
        with self.assertRaises(ValueError):
            generate(Config(base_pages=10,hot_fraction=.8,phase_length=5))
