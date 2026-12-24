import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
from cg_blind import read, sha, write
from cg_ref_trial import prepare, score, metrics


class BlindTrial(unittest.TestCase):
    def test_wrong_reason_is_miss(self):
        row=dict(name='x',hits=[],flags=['hands'],expected=['extra_digit'],
                 severe=['extra_digit'],severe_missed=['extra_digit'])
        stat=metrics([row])
        self.assertEqual((stat['intercepted'],stat['hits'],stat['known']),(1,0,1))
        self.assertEqual(stat['severe_missed'],['x'])
        self.assertFalse(stat['meets_observed_targets'])

    def test_unlabelled_not_approved(self):
        r=metrics([dict(name='x',hits=[],flags=['style'],expected=None,severe=[],severe_missed=[])])
        self.assertIsNone(r['false_block_rate'])
        self.assertIsNone(r['defect_recall'])

    def test_lock_and_redaction(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            p=root/'author_rejected.png'
            Image.new('RGB',(32,32)).save(p)
            run=root/'run'
            cat=dict.fromkeys(('reference','outfit','portrait','style'),str(p))
            cat['rows']=[dict(name='bad',path=str(p),issues=['style'])]
            prepare(run,cat)
            token=next(iter(read(run/'key.json')))
            public=run/'public'
            self.assertEqual([x.name for x in (public/token).iterdir()],['image.png'])
            write(run/'votes.json',{})
            write(run/'seal.json',dict(votes=sha(run/'votes.json')))
            with self.assertRaisesRegex(ValueError,'predictions'):
                score(run)
            (public/token/'image.png').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'Inputs'):
                score(run)

    def test_duplicate(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            p=root/'img.png'
            Image.new('RGB',(32,32)).save(p)
            cat=dict.fromkeys(('reference','outfit','portrait','style'),str(p))
            cat['rows']=[dict(name='bad',path=str(p))]*2
            with self.assertRaisesRegex(ValueError,'Duplicate'):
                prepare(root/'run',cat)


if __name__=='__main__':
    unittest.main()
