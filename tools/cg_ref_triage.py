"""Summarize regional triage separately from exact blind-test predictions. No changes to votes."""
import argparse
from pathlib import Path
from cg_blind import sha, read, write

REGION={'extra_digit':'hands','hands':'hands','profile':'face','neck':'neck',
        'style':'style','texture':'surface','stockings':'stockings','waist':'waist',
        'cut':'cut','perspective':'scene'}


def summarize(folder):
    if sha(folder/'votes.json')!=read(folder/'seal.json')['votes']:
        raise ValueError('Changed votes')
    votes=read(folder/'votes.json')
    rows=read(folder/'result.json')['rows']
    if {r['token'] for r in rows}!=set(votes):
        raise ValueError('Coverage mismatch')
    report=[]
    for row in rows:
        v=votes[row['token']]
        # Explicit local changes only. A missing keypoint or global drift cannot locate a defect.
        zones={s.split(':')[-1] for s in v['alerts'] if ':' in s}
        if 'hand_contour' in zones:
            zones.add('hands')
        zones &= set(REGION.values())
        expected=row['expected'] or []
        localized=[x for x in expected if REGION.get(x) in zones]
        report.append(dict(name=row['name'],regions=sorted(zones),localized=localized,
                           missing_fingers='finger_coverage' in v['alerts'],
                           review=v['action']!='candidate',labelled=bool(expected)))
    bad=[r for r in report if r['labelled']]
    summary=dict(queued=sum(r['review'] for r in report),all=len(report),
                 known_bad_queued=sum(r['review'] for r in bad),known_bad=len(bad),
                 region_hits=sum(len(r['localized']) for r in bad),
                 localized_images=sum(bool(r['localized']) for r in bad))
    write(folder/'triage.json',dict(summary=summary,rows=report))
    print(summary,[(r['name'],r['localized']) for r in bad if r['localized']])


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('run',type=Path)
    summarize(cli.parse_args().run)
