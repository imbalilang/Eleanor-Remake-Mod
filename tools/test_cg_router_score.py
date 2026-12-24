import unittest
from cg_router_score import join, metrics
from cg_router_review import parse, ZONES
import json


class RouterScoring(unittest.TestCase):
    def test_missing_is_not_pass(self):
        db = {'a':{'file':'a','issues':[]}, 'b':{'file':'b','issues':['anatomy'],'zones':['arms']}}
        r = metrics(db,{'b':{'hands'}})
        self.assertEqual((r['accepted'],r['any_hit'],r['valid']),(0,0,1))

    def test_partial(self):
        db = {'b':{'file':'b','issues':['anatomy'],'zones':['arms','legs']}}
        r = metrics(db,{'b':{'arms'}})
        self.assertEqual((r['any_hit'],r['full_hit']),(1,0))

    def test_ensemble(self):
        ballots=[{'a':{'arms'},'b':set()},{'a':{'hands'}},{'a':{'hands','support'}}]
        self.assertEqual(join(ballots,2),{'a':{'hands'}})
        self.assertEqual(join(ballots,1),{'a':{'hands','arms','support'}})

    def test_schema(self):
        good = {k:[False,'ok'] for k in ZONES}
        self.assertEqual(parse(json.dumps(good)),good)
        good['arms']=['false','ok']
        with self.assertRaises(ValueError):
            parse(json.dumps(good))


if __name__=='__main__':
    unittest.main()
