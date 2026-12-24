"""Single-frame, local-only 2028 contour diagnostics. No automatic acceptance."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import argparse
import json
from cg_ref_contour import ORIGIN,ROOT,load,source_points,register,compare,read,sha
from cg_contour_residual import diagnose


def review(path,previous=None):
    src=Path(read(ROOT/'Art/archive/revolution-barracks-2026-12-20/APPROVED.json')['shots']['CG02']['composition_reference']['path'])
    if sha(src)!=ORIGIN:
        raise ValueError('Reference mismatch')
    ref=load(src)
    pts=source_points(ref)
    current,reg=register(load(path),pts)
    old=register(load(previous),pts)[0] if previous else None
    diff=compare(ref,current,old,pts)['zones']
    residual=diagnose(current,pts)
    hands=['far_hand','near_hand']
    return dict(reference=ORIGIN,image=sha(path),previous=sha(previous) if previous else None,
                registration=reg,shape_review=[k for k in hands if residual[k]['missing']>.3],
                offset_at_limit=max(map(abs,residual['far_hand']['shift']))==16,
                new_changes=[k for k,z in diff.items() if z.get('changed')],
                original_and_previous=diff,after_translation=residual,auto_accept=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('candidate',type=Path)
    cli.add_argument('--previous',type=Path)
    args=cli.parse_args()
    print(json.dumps(review(args.candidate,args.previous),indent=2))
