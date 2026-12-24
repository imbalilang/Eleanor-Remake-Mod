import unittest
import copy
from cg_review_compare import compare, triage
from cg_blind import score, combine
from cg_regions import evaluate, REGIONS


class TestBlind(unittest.TestCase):
    def setUp(self):
        self.key = {'split': 'holdout', 'answers': {
            'x': {'file': 'one', 'issues': ['identity', 'scene']},
            'y': {'file': 'two', 'issues': []}}}
        self.votes = {'x': {'failed': ['style'], 'evidence': 'line'},
                      'y': {'failed': [], 'evidence': 'matches'}}

    def test_wrong_reason(self):
        r = score(self.key, self.votes)
        self.assertEqual(r['rejected'], [1, 1])
        self.assertEqual(r['accepted'], [1, 1])
        self.assertEqual(r['hit_by_axis']['identity'], [0, 1])
        self.assertEqual(r['hit_by_axis']['anatomy'], [0, 0])

    def test_invalid_votes(self):
        for invalid in ({}, {'x': self.votes['x']}, dict(self.votes, z={}),
                        dict(self.votes, x={'failed': ['other'], 'evidence': 'reason'}),
                        dict(self.votes, x={'failed': [], 'evidence': ' '})):
            with self.assertRaises(ValueError):
                score(self.key, invalid)

    def test_live(self):
        self.key['split'] = 'live'
        for c in self.key['answers'].values():
            del c['issues']
        r = score(self.key, self.votes)
        self.assertEqual(r['shortlist'], ['two'])
        self.assertNotIn('accept_rate', r)

    def test_miss(self):
        self.votes['x']['failed'] = []
        self.votes['y']['failed'] = ['wardrobe']
        r = score(self.key, self.votes)
        self.assertEqual(r['reject_rate'], 0)
        self.assertEqual(r['accept_rate'], 0)

    def split_votes(self):
        self.key['separate'] = {'mapping': {'a':'y', 'b':'x'}}
        self.key['answers']['x'].update(issues=['anatomy','wardrobe','scene'], zones=['arms'])
        self.votes['x']['failed'] = ['wardrobe','scene']
        return {k:dict(zones=[], upper='elbow', core='hips') for k in ['a','b']}

    def test_zone_required(self):
        body = self.split_votes()
        body['b']['zones'] = ['legs']
        r = combine(self.key, self.votes, body)
        self.assertEqual(r['target'], 'failed')
        self.assertEqual(r['zone_misses'], ['x'])
        body['b']['zones'] = ['arms']
        self.assertEqual(combine(self.key, self.votes, body)['target'], 'met')

    def test_split_invalid(self):
        body = self.split_votes()
        for invalid in ({},dict(body,b=dict(body['b'],upper='')),
                        dict(body,b=dict(body['b'],zones=['head']))):
            with self.assertRaises(ValueError):
                combine(self.key, self.votes, invalid)
        self.votes['x']['failed'] = ['anatomy']
        with self.assertRaises(ValueError):
            combine(self.key, self.votes, body)

    def test_split_live(self):
        body = self.split_votes()
        self.key['split'] = 'live'
        body['a']['zones'] = ['legs']
        self.assertEqual(combine(self.key, self.votes, body)['shortlist'], [])

    def test_uncertain_not_counted(self):
        body = self.split_votes()
        self.key['separate']['rules'] = {'risk.md':'test'}
        for b in body.values():
            b['uncertain'] = ['arms']
        self.votes['x']['failed'] = []
        result = combine(self.key, self.votes, body)
        self.assertEqual(result['zone_hits'], [0,1])
        self.assertEqual(result['accepted'], [0,1])
        self.assertEqual(result['rejected'], [0,1])
        self.key['split'] = 'live'
        self.assertEqual(combine(self.key, self.votes, body)['shortlist'], [])

    def test_partial_zone_match(self):
        body = self.split_votes()
        self.key['answers']['x']['zones'].append('torso')
        body['b']['zones'] = ['arms']
        self.assertEqual(combine(self.key, self.votes, body)['target'], 'failed')

    def test_regions(self):
        self.split_votes()
        self.key.update(look=self.votes, rules='frozen',
                        maps={'upper':{'1':'x','2':'y'}, 'core':{'1':'y','2':'x'}})
        votes = {g:{n:{z:[False,'ok'] for z in zones} for n in ('1','2')}
                 for g,zones in REGIONS.items()}
        votes['upper']['1']['arms'] = [True,'elbow']
        first = evaluate(self.key,votes)
        self.assertEqual(first['target'], 'met')
        votes['core']['1']['legs'] = [True,'knee']
        self.assertEqual(evaluate(self.key,votes)['accepted'], [0,1])
        delta = compare(first,evaluate(self.key,votes))
        self.assertEqual(delta['same_release'], 1)
        self.assertEqual(delta['union'], 2)
        routing = triage(first,evaluate(self.key,votes))
        self.assertEqual(len(routing['review']), 1)
        self.assertEqual(routing['candidate'], [])
        other = copy.deepcopy(first)
        other['details']['x']['expected'] = []
        with self.assertRaises(ValueError):
            compare(first,other)
        del votes['core']['1']['torso']
        with self.assertRaises(ValueError):
            evaluate(self.key,votes)


if __name__ == '__main__':
    unittest.main()
