"""Compare two frozen regional passes on identical samples and appearance votes."""
import argparse
from collections import Counter
from pathlib import Path
from cg_blind import read


def triage(first, second):
    """Route disagreements to review, never count them as correct decisions."""
    summary = compare(first, second)
    result = dict(summary=summary, review=[], reject=[], candidate=[])
    for h, a in first['details'].items():
        b = second['details'][h]
        left, right = a['anatomy']['zones'], b['anatomy']['zones']
        if set(left) != set(right) or bool(a['failed']) != bool(b['failed']):
            result['review'].append(dict(file=a['file'], first=left, second=right))
        elif a['failed']:
            result['reject'].append(a['file'])
        else:
            result['candidate'].append(a['file'])
    return result


def compare(first, second):
    a,b = first['details'],second['details']
    if a.keys()!=b.keys() or not a:
        raise ValueError('Different samples')
    agreement = Counter()
    for h,old in a.items():
        new = b[h]
        if (old['expected'] != new['expected'] or old['evidence'] != new['evidence']
                or set(old['failed'])-{'anatomy'} != set(new['failed'])-{'anatomy'}):
            raise ValueError('Labels or appearance votes changed')
        x,y = set(old['anatomy']['zones']),set(new['anatomy']['zones'])
        agreement['images'] += 1
        agreement['same_release'] += bool(old['failed']) == bool(new['failed'])
        agreement['same_zones'] += x == y
        agreement['union'] += len(x|y)
        agreement['intersection'] += len(x&y)
    return dict(agreement)


if __name__ == '__main__':
    from cg_blind import write
    p=argparse.ArgumentParser()
    p.add_argument('batches',nargs=2,type=Path)
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    report=triage(*(read(d/'result.json') for d in args.batches))
    if args.out:
        write(args.out,report)
    print(report['summary'])
