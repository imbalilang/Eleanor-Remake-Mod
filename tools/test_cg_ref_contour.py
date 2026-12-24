import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import unittest
import cv2 as cv
import numpy as np
from cg_ref_contour import BASE,load,source_points,register,compare,edges,distmap,read,sha
from cg_contour_residual import translate,diagnose


class ContourTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.im=load(BASE/'public/reference.png')
        cls.pts=source_points(cls.im)

    def test_identical(self):
        reg,meta=register(self.im,self.pts)
        self.assertEqual((meta['dx'],meta['dy'],meta['scale']),(0,0,1))
        v=compare(self.im,reg,self.im,self.pts)
        self.assertFalse(any(z['flag'] or z.get('changed') for z in v['zones'].values()))

    def test_full_shift(self):
        img=cv.warpAffine(self.im,np.float32([[1,0,9],[0,1,-6]]),(1024,576))
        _,meta=register(img,self.pts)
        self.assertEqual((meta['dx'],meta['dy']),(9,-6))

    def test_joint_shift(self):
        img=cv.warpAffine(self.im,np.float32([[1,0,8],[0,1,5]]),(1024,576))
        p=np.concatenate([self.pts['far_hand'],self.pts['near_hand']])
        step=translate(distmap(*edges(img)),p)
        self.assertEqual(step.tolist(),[8,5])

    def test_missing_strokes(self):
        im=self.im.copy()
        im[200:295,25:110]=110
        d=diagnose(im,self.pts)
        self.assertGreater(d['far_hand']['missing'],.30)
        self.assertLess(d['hips']['missing'],.01)

    def test_original_not_just_previous(self):
        im=self.im.copy()
        im[200:295,25:110]=110
        r=compare(self.im,im,im,self.pts)
        self.assertTrue(r['zones']['far_hand']['flag'])
        self.assertFalse(r['zones']['far_hand']['changed'])


if __name__=='__main__':
    unittest.main()
