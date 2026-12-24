"""Offline scoring only. Require complete independent ballots, never fill missing votes."""
from cg_agy_batch import OUT, SOURCE, MODELS, read, write, sha
from cg_router_score import metrics, join, parse
from itertools import combinations
import json


def main():
    plan = read(OUT/'plan.json')
    key = SOURCE/'key.json'
    assert sha(key) == plan['key_hash']
    cases = read(key)['answers']
    assert len(cases) == 26 and set(cases) == set(plan['files'].values())
    ballot, sessions = {}, set()
    for model in MODELS:
        votes = {}
        for name,h in plan['files'].items():
            assert sha(SOURCE/'upper'/name) == h
            row = read(OUT/model/(name[:-4]+'.json'))
            assert row['model'] == row['reported_model'] == model and row['sha256'] == h
            assert row['session'] and row['session'] not in sessions
            sessions.add(row['session'])
            parsed = parse(json.dumps(row['votes']))
            votes[h] = {z for z,v in parsed.items() if v[0]}
        ballot[model] = votes
    for name in ['regions01','regions02','geo01']:
        details = read(SOURCE.parent/name/'result.json')['details']
        assert details.keys() == cases.keys()
        assert all(details[h]['file'] == c['file'] for h,c in cases.items())
        ballot[name] = {h:set(v['anatomy']['zones']) for h,v in details.items()}

    results = {}
    def score(name, votes):
        m = metrics(cases,votes)
        missed = [c['file'] for h,c in cases.items() if c.get('zones') and not votes[h].intersection(c['zones'])]
        wrong = [c['file'] for h,c in cases.items() if c['file'] in missed and votes[h]]
        assert len(missed)+m['any_hit']==10 and len(m['flagged_approved'])+m['accepted']==10
        results[name] = dict(**m, missed=missed, wrong_zone_only=wrong,
                             miss_rate=len(missed)/10, false_alarm_rate=len(m['flagged_approved'])/10)
        print(name,len(missed),len(m['flagged_approved']),len(wrong))

    for name, votes in ballot.items():
        score(name,votes)
    for group in [MODELS,['geo01',*MODELS],['regions02',*MODELS]]:
        for size in range(2,len(group)+1):
            for subset in combinations(group,size):
                label = ' OR '.join(subset)
                if label not in results:
                    score(label,join([ballot[n] for n in subset],1))
    rows = [dict(file=c['file'],expected=c.get('zones',[]),issues=c['issues'],
                 votes={model:sorted(v[h]) for model,v in ballot.items()}) for h,c in cases.items()]
    write(OUT/'scores.json',dict(plan=sha(OUT/'plan.json'),sessions=len(sessions),results=results,rows=rows))


if __name__=='__main__':
    main()
