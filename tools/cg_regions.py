"""Run independent upper and core reviews on previously frozen packets."""
import argparse
import secrets
import subprocess
from pathlib import Path
from cg_blind import ROOT, read, write, sha, combine

REGIONS = {'upper': ('arms', 'hands'), 'core': ('torso', 'legs', 'support')}


def prepare(dest, sources):
    images, answers, look, hashes = {}, {}, {}, set()
    for src in sources:
        key, result = read(src/'key.json'), read(src/'result.json')
        if (sha(src/'votes.json') != result['votes_sha256']
                or sha(ROOT/'Art/qa/appearance.md') != key['separate']['rules']['appearance.md']):
            raise ValueError('Unfrozen appearance results')
        original = read(src/'votes.json')
        for token, case in key['answers'].items():
            p = src/'public'/token/'image.png'
            h = sha(p)
            if h in hashes or h != key['files'][token+'/image.png']:
                raise ValueError('Duplicate or changed input')
            hashes.add(h)
            images[h], answers[h], look[h] = p, case, original[token]
    dest.mkdir(parents=True, exist_ok=False)
    maps = {}
    for group in REGIONS:
        (dest/group).mkdir()
        order = list(images)
        secrets.SystemRandom().shuffle(order)
        maps[group] = {secrets.token_hex(4): h for h in order}
        for name, h in maps[group].items():
            (dest/group/(name+'.png')).write_bytes(images[h].read_bytes())
    write(dest/'key.json',dict(maps=maps, answers=answers, look=look,
                               rules=sha(ROOT/'Art/qa/regions.md')))


def evaluate(key, votes):
    merged = {h:dict(zones=[]) for h in key['answers']}
    for group, zones in REGIONS.items():
        mapping = key['maps'][group]
        if (set(mapping) != set(votes[group]) or set(mapping.values()) != set(merged)
                or len(mapping) != len(merged)):
            raise ValueError('Missing or duplicate image')
        for name, h in mapping.items():
            check = votes[group][name]
            if set(check) != set(zones):
                raise ValueError(name)
            reasons = []
            for zone in zones:
                flag, evidence = check[zone]
                if type(flag) is not bool or not evidence.strip():
                    raise ValueError(name)
                if flag:
                    merged[h]['zones'].append(zone)
                reasons.append(zone+' '+evidence)
            merged[h][group] = ' / '.join(reasons)
    packet = dict(split='regression', answers=key['answers'],
                  separate=dict(mapping={h:h for h in merged}))
    result = combine(packet,key['look'],merged)
    result.update(rules=key['rules'])
    return result


def detail(dest, boxes):
    local = dest/'boxes.json'
    if boxes.resolve() != local.resolve():
        write(local, read(boxes))
    subprocess.run(['pwsh','-NoProfile','-File',str(ROOT/'tools/cg_detail.ps1'),
                    str(dest.resolve())],check=True)
    write(dest/'detail-lock.json',dict(rules=sha(ROOT/'Art/qa/detail.md'), boxes=sha(local),
          files={p.relative_to(dest).as_posix():sha(p) for p in dest.glob('*-detail/*.png')}))


def geometry_lock(dest):
    return dict(rules=sha(ROOT/'Art/qa/geometry.md'),
                render=sha(ROOT/'tools/cg_geometry_chart.ps1'),
                measurements=sha(dest/'geometry-summary.json'),
                files={p.relative_to(dest).as_posix():sha(p)
                       for p in dest.glob('*-geo/*.png')})


def geometry(dest, data, fetch=False, reuse=False):
    from cg_geometry import infer, coverage
    if not reuse:
        infer(dest/'upper',data,fetch)
        subprocess.run(['pwsh','-NoProfile','-File',str(ROOT/'tools/cg_geometry_chart.ps1'),
                        str(dest.resolve()),str(data.resolve())],check=True)
    hashes=read(dest/'key.json')['answers']
    write(dest/'geometry-summary.json',coverage(data, hashes))
    lock=geometry_lock(dest)
    if len(lock['files']) != 2*len(hashes):
        raise ValueError('Incomplete charts')
    write(dest/'geometry-lock.json',lock)


def finish(dest):
    key = read(dest/'key.json')
    if sha(ROOT/'Art/qa/regions.md') != key['rules']:
        raise ValueError('Rules changed')
    votes = {}
    for group, mapping in key['maps'].items():
        for name, h in mapping.items():
            if sha(dest/group/(name+'.png')) != h:
                raise ValueError(name)
        votes[group] = read(dest/(group+'.json'))
    result = evaluate(key, votes)
    if (dest/'upper-geo').exists() or (dest/'geometry-lock.json').exists():
        lock = read(dest/'geometry-lock.json')
        if geometry_lock(dest)!=lock:
            raise ValueError('Geometry input changed')
        result['geometry']=dict(rules=lock['rules'],measurements=lock['measurements'],
                                packet=sha(dest/'geometry-lock.json'))
    if (dest/'boxes.json').exists():
        lock = read(dest/'detail-lock.json')
        if (lock['rules'] != sha(ROOT/'Art/qa/detail.md') or lock['boxes'] != sha(dest/'boxes.json')
                or len(lock['files']) != 2*len(key['answers'])
                or any(sha(dest/p) != h for p,h in lock['files'].items())):
            raise ValueError('Detail packet changed')
        result.update(detail_rules=lock['rules'], boxes=lock['boxes'])
    result['ballots'] = {g:sha(dest/(g+'.json')) for g in REGIONS}
    write(dest/'result.json', result)
    print({k:v for k,v in result.items() if k not in ('details','zone_misses','body_false_rejects')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('dest',type=Path)
    parser.add_argument('--prepare',nargs='+',type=Path)
    parser.add_argument('--boxes',type=Path)
    parser.add_argument('--geometry',action='store_true')
    parser.add_argument('--fetch',action='store_true',help='Fetch verified pose models if missing')
    args = parser.parse_args()
    if args.prepare:
        prepare(args.dest,args.prepare)
        if args.boxes:
            detail(args.dest,args.boxes)
        if args.geometry:
            geometry(args.dest,args.dest/'geometry-data',args.fetch)
    else:
        finish(args.dest)
