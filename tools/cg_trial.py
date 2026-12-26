"""Historical window benchmark only. Use tools/cg_gate.py for v2.9.2 production."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image
from export_cg_runtime_960 import MASTER_SIZES

ROOT = Path(__file__).resolve().parents[1]
CHECKS = ['window', 'eleanor', 'lydia', 'wardrobe', 'volume', 'arms', 'style', 'composition']


def save(path, data):
    with path.open('x', encoding='utf8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(folder, key):
    registry = read(ROOT / 'Art/cg_references.json')
    plan = registry['shots'][key]
    paths = [registry['assets'][r] for r in plan['roles']]
    if len(paths) != 5 or any(not p.startswith('PortraitsHD/') for p in paths[1:3]):
        raise ValueError('Expected five references with two HD portraits')
    if plan.get('isolated'):
        layout = ROOT / plan['layout']
        spec = read(layout)
        if (ROOT / paths[0] != layout.with_name('blocking.png')
                or ROOT / paths[4] != layout.with_name('materials.png')
                or spec['style'] != 'Art/cg_style_master.png'
                or paths[3] != registry['assets']['empty_pawn']):
            raise ValueError('Invalid isolated reference set')
        plan['provenance'] = {p:digest(ROOT / p) for p in
                              (plan['layout'],spec['source'],spec['style'],'tools/cg_reference_cards.ps1')}
    elif not paths[3].startswith('Textures/Items/') or paths[4] != 'Art/cg_style_master.png':
        raise ValueError('Expected runtime scene and approved style master')
    hashes = [digest(ROOT / p) for p in paths]
    if len(set(hashes)) != 5:
        raise ValueError('Duplicate input')
    folder.mkdir(parents=True, exist_ok=True)
    save(folder / 'plan.json', dict(plan, paths=paths, sha256=hashes, checks=CHECKS))
    save(folder / 'review.json', [
        dict(id=i, status='pending', failed=[], evidence='', repairs=[])
        for i in range(1, plan['count'] + 1)])


def report(folder):
    plan, rows = [read(folder / p) for p in ('plan.json', 'review.json')]
    for p, expected in plan.get('provenance', {}).items():
        if digest(ROOT / p) != expected:
            raise ValueError('Reference source changed: '+p)
    if plan.get('isolated'):
        blind = read(folder/'blind/result.json')
        if (blind['split'] != 'live' or blind['votes_sha256'] != digest(folder/'blind/votes.json')
                or blind['body_sha256'] != digest(folder/'blind/body_votes.json')):
            raise ValueError('Independent votes changed')
        checked = {v['file'] for v in blind['details'].values()}
        eligible = set(blind['shortlist'])
    if [digest(ROOT / p) for p in plan['paths']] != plan['sha256']:
        raise ValueError('Reference changed')
    if [r['id'] for r in rows] != list(range(1, plan['count'] + 1)):
        raise ValueError('Missing or repeated attempt')
    passed, seen = [], set()
    for r in rows:
        if r['status'] not in ('reviewed', 'blocked', 'error') or not r['evidence'].strip():
            raise ValueError('Incomplete review')
        if len(r['repairs']) > 2 or set(r['failed']) - set(plan['checks']):
            raise ValueError('Invalid revision count or check')
        if r['status'] != 'reviewed':
            continue
        if plan.get('isolated'):
            preview = folder / f"{r['id']}_960.png"
            ref = preview.resolve().relative_to(ROOT).as_posix()
            if ref not in checked or digest(preview) != r['preview_sha256']:
                raise ValueError('Missing review or changed preview')
            if ref not in eligible and not r['failed']:
                raise ValueError('Cannot pass a failed blind review')
        path = folder / f"{r['id']}.png"
        h = digest(path)
        if h in seen or h != r['sha256']:
            raise ValueError('Duplicate or changed draft')
        seen.add(h)
        with Image.open(path) as im:
            if MASTER_SIZES.get(im.size) != 'openai' or im.format != 'PNG':
                raise ValueError('Unsupported master')
            im.verify()
        if not r['failed']:
            passed.append(r['id'])
    return dict(first_pass=passed, attempts=len(rows), rate=len(passed)/len(rows),
                repairs=sum(len(r['repairs']) for r in rows))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--prepare', metavar='EVENT/SHOT')
    args = parser.parse_args()
    if args.prepare:
        prepare(args.folder, args.prepare)
    else:
        print(json.dumps(report(args.folder)))
