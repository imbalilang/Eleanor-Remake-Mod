import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import unittest
from cg_zones import ROOT,read,sha,Audit,ARCH,MAID,frame,CROP
import numpy as np

D=ROOT/'Art/qa/ref05-run'


class ZoneTest(unittest.TestCase):
    def test_integrity(self):
        for name,h in read(D/'seal.json').items():
            self.assertEqual(sha(D/name),h)
        for name,h in read(D/'lock.json')['profiles'].items():
            self.assertEqual(sha(D.parent/'contours'/(name+'.json')),h)

    def test_regression(self):
        old=ROOT/'Art/qa/ref04'
        d=read(old/'diagnostic.json')['samples']
        r=read(D/'2028.json')
        for name,v in read(old/'result.json')['rows'].items():
            for hand in ('near_hand','far_hand'):
                self.assertEqual(d[v['token']]['zones'][hand]['missing'],r[name]['zones'][hand]['residual'])

    def test_reference(self):
        for key in ('2030','067104_1'):
            a=Audit(key)
            r=a.measure(ROOT/a.cfg['source'])
            self.assertTrue(all(z['residual']==0 for z in r['zones'].values()))

    def test_coverage(self):
        r=read(D/'067104_1.json')
        self.assertIn('hip',r['master']['unmeasured'])
        self.assertNotIn('residual',r['master']['zones']['hip'])
        self.assertIn('leg_split',read(D/'2030-v3.json')['V3']['unmeasured'])

    def test_export(self):
        for k in ('2030-v3','067104-approved'):
            r=read(D/(k+'.json'))['runtime']
            self.assertFalse(r['strict_shape'])
            for z in ('grip','palm'):
                self.assertLess(r['zones'][z]['residual'],.03)

    def test_crop_mask(self):
        im,v=frame(ARCH/'CG03-master.png',(1024,1024),'crop')
        self.assertEqual(im.shape,(1024,1024))
        self.assertFalse(v[:210].any())
        self.assertFalse(v[790:].any())
        self.assertTrue(v[216:786,4:-4].all())

    def test_hands_coupled(self):
        for name in ('2030','2030-v3','067104_1','067104-approved'):
            for r in read(D/(name+'.json')).values():
                self.assertEqual(r['zones']['grip']['shift'],r['zones']['palm']['shift'])


if __name__=='__main__':
    unittest.main()

