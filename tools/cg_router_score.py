"""Compare blind model votes. No network or credentials."""
from collections import Counter
from itertools import combinations
from cg_router_review import OUT, SOURCE, MODELS, ZONES, read, write, sha, parse
import json


def metrics(cases, votes):
    hits, partial, accepted, flagged = [], [], [], []
    by_zone = {k:[0,0] for k in ZONES}
    for h,c in cases.items():
        expected = set(c.get('zones',[]))
        for z in expected:
            by_zone[z][1] += 1
        if h not in votes:
            continue
        found = votes[h]
        for z in expected & found:
            by_zone[z][0] += 1
        if expected:
            if expected & found:
                hits.append(c['file'])
                if expected-found:
                    partial.append(c['file'])
        elif not c['issues']:
            (flagged if found else accepted).append(c['file'])
    return dict(valid=len(votes), any_hit=len(hits), full_hit=len(hits)-len(partial),
                accepted=len(accepted), by_zone=by_zone, hits=hits, partial=partial,
                flagged_approved=flagged)


def join(ballots, threshold):
    return {h:{z for z,n in Counter(z for b in ballots for z in b[h]).items()
               if n>=threshold} for h in set.intersection(*(set(b) for b in ballots))}


def main():
    plan = read(OUT/'plan.json')
    if sha(SOURCE/'key.json')!=plan['key_hash']:
        raise ValueError('Changed key')
    cases = read(SOURCE/'key.json')['answers']
    if set(cases)!=set(plan['files'].values()):
        raise ValueError('Changed corpus')
    results, model_votes = {}, {}
    for model in MODELS:
        votes, errors, paths, costs = {}, {}, {}, []
        for filename,h in plan['files'].items():
            p = OUT/model.split('/')[1]/(filename[:-4]+'.json')
            r = read(p)
            if h!=r['sha256'] or r['model']!=model:
                raise ValueError(p)
            costs.append(r['cost'])
            paths[h]=p.relative_to(OUT).as_posix()
            if 'votes' not in r or r['actual']!=model or r.get('finish')!='stop':
                errors[filename]=r.get('error',r.get('finish'))
                continue
            record=parse(json.dumps(r['votes']))
            votes[h]={k for k,v in record.items() if v[0]}
        model_votes[model]=votes
        results[model]=dict(**metrics(cases,votes),errors=errors,
                            usd=round(sum(x or 0 for x in costs),9),
                            unknown_cost=costs.count(None),paths=paths)
    for n in (2,3):
        for group in combinations(MODELS,n):
            for threshold in range(1,n+1):
                key=str(threshold)+' of '+','.join(group)
                results[key]=metrics(cases,join([model_votes[m] for m in group],threshold))
    for k,v in results.items():
        print(k,v['valid'],v['any_hit'],v['full_hit'],v['accepted'],v.get('usd',''))
    write(OUT/'scores.json',dict(plan=sha(OUT/'plan.json'), results=results))


if __name__=='__main__':
    main()
