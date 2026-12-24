import unittest
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
import cg_ref_vision as vision
from cg_blind import write,read,sha


class ReviewTests(unittest.TestCase):
    def test_routing(self):
        c=dict(landmark_px={'13':75,'1':40},edges={'cut':{'p90':55},'hands':None,'face':None})
        self.assertEqual(vision.route(dict(comparisons={'original':c})),['hands','hip','legs','head'])

    def test_objective_scoring(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'answers').mkdir()
            labels={'a':dict(name='A',group='main',image_sha256='h',issues=['extra_digit','perspective','texture'],severe=['extra_digit']),
                    'b':dict(name='B',group='main',image_sha256='b',issues=[],severe=[])}
            write(root/'key.json',labels)
            plan=dict(samples={k:dict(zones=['hands'],sha256=v['image_sha256']) for k,v in labels.items()},key=sha(root/'key.json'))
            write(root/'plan.json',plan)
            answers={}
            for key in labels:
                path=root/'answers'/(key+'.json')
                write(path,{'vote':{'failed':['hands'],'evidence':'test'}})
                answers[key]=sha(path)
            write(root/'seal.json',dict(plan=sha(root/'plan.json'),answers=answers))
            def score():
                with patch.object(vision,'BASE',root),patch.object(vision,'OUT',root),patch.object(vision,'check',return_value=plan),patch('builtins.print'):
                    vision.score()
            score()
            result=read(root/'result.json')
            row=result['rows'][0]
            self.assertEqual(row['missed_after_crop'],['extra_digit'])
            self.assertEqual(row['missed_without_crop'],['texture'])
            self.assertEqual(row['missed_whole'],['perspective'])
            self.assertEqual(result['summary']['total']['false_blocks'],1)
            self.assertEqual(result['summary']['total']['hits'],0)
            self.assertEqual(result['summary']['total']['severe_missed'],['A'])
            (root/'answers/a.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'Wrong image or answer'):
                score()


if __name__=='__main__':
    unittest.main()
