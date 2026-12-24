import unittest
import numpy as np
from cg_geometry import consensus, width, measure


class GeometryTests(unittest.TestCase):
    def test_stability(self):
        p=np.array([[[40,50],[80,60],[2,0]],[[41,51],[5,5],[1,0]],[[42,52],[8,20],[1,0]]])
        q=consensus(p,np.ones((3,3)),(100,100),100)
        self.assertEqual(list(q),[0])
        self.assertEqual(q[0][:2],[41,51])
        self.assertEqual(consensus(p,np.zeros((3,3)),(100,100),100),{})

    def test_ribbon(self):
        sample=np.zeros((160,160,3),dtype=float)
        a,b=np.array([80,20]),np.array([80,140])
        self.assertIsNone(width(sample,a,b))
        sample[:,60:100]=255
        self.assertAlmostEqual(width(sample,a,b),40,delta=4)
        self.assertAlmostEqual(width(sample,b,a),40,delta=4)
        self.assertIsNone(width(sample,b,b))

    def test_partial(self):
        pts={5:[10,10],7:[40,50],9:[80,80],6:[90,10],11:[40,90],12:[80,90]}
        r=measure(pts,np.zeros((120,120,3)))
        self.assertEqual(r['Larm']['length'],[50,50])
        self.assertEqual(r['axis'],dict(shoulders=80,hips=40,delta=[10.,80.]))
        self.assertNotIn('Lleg',r)
        self.assertNotIn('Rarm',r)

    def test_no_points(self):
        self.assertEqual(measure({},np.zeros((120,120,3))),{})


if __name__=='__main__':
    unittest.main()
