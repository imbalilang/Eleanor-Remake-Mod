"""Offline comparison of frozen appearance votes."""
from cg_agy_appearance import QA, OUT, MODELS, AXES, packet, read, write, sha
from statistics import median


def main():
    plan=read(OUT/'plan.json')
    assert plan['key']==sha(QA/'regions01/key.json')
    key=read(QA/'regions01/key.json')
    data=packet()
    votes={'previous':key['look']}
    sessions=set()
    duration={}
    for model in MODELS:
        ballots={}
        seconds=[]
        for h,(pics,task) in data.items():
            assert plan['files'][h]==dict(prompt=task,images={f.name:sha(f) for f in pics})
            r=read(OUT/model/(h[:12]+'.json'))
            assert r['sha256']==h and r['model']==r['reported_model']==model
            assert r['reads']>=len(pics) and r['session'] and r['session'] not in sessions
            sessions.add(r['session'])
            seconds.append(r['seconds'])
            ballots[h]=r['vote']
        duration[model]=median(seconds)
        votes[model]=ballots
    rows={h:dict(file=c['file'],issues=c['issues'],votes={m:b[h]['failed'] for m,b in votes.items()})
          for h,c in key['answers'].items()}
    good={h for h,c in rows.items() if not c['issues']}
    assert len(good)==10
    results={}
    for label,axes in [(a,[a]) for a in AXES]+[('three',AXES[:3])]:
        expected={h:set(r['issues'])&set(axes) for h,r in rows.items() if set(r['issues'])&set(axes)}
        for group in [[m] for m in votes]+[['previous',m] for m in MODELS]+[MODELS,list(votes)]:
            name='+'.join(group)
            flags={h:set(axes).intersection(set().union(*(r['votes'][m] for m in group))) for h,r in rows.items()}
            misses=sorted(h for h,issues in expected.items() if not flags[h]&issues)
            wrong=sorted(h for h in good if flags[h])
            results.setdefault(label,{})[name]=dict(positive=len(expected),misses=misses,
                false_positives=wrong,controls=len(good),miss_rate=len(misses)/len(expected),
                false_positive_rate=len(wrong)/len(good))
            print(label,name,len(misses),len(expected),len(wrong))
    report=dict(sessions=len(sessions),median_seconds=duration,results=results,rows=rows)
    dest=OUT/'scores.json'
    if dest.exists():
        if read(dest)!=report:
            raise ValueError('Frozen scores differ from recalculation')
    else:
        write(dest,report)


if __name__=='__main__':
    main()
