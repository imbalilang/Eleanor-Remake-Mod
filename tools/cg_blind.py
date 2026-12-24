"""Prepare anonymous CG review packets, then score frozen decisions offline."""
import argparse
import hashlib
import json
import secrets
import subprocess
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
AXES = ('identity', 'anatomy', 'wardrobe', 'scene', 'style')


def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def write(p, data):
    with p.open('x', encoding='utf8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def clean(src, dest):
    # Lossless RGB review copy with no original filename, EXIF or text chunks.
    with Image.open(src) as im:
        if 'A' in im.getbands():
            matte = Image.new('RGB', im.size, '#56545a')
            matte.paste(im, mask=im.getchannel('A'))
            im = matte
        out = im.convert('RGB')
        out.info.clear()
        out.save(dest)


def prepare(folder, split, catalog, separate=False, risk=False):
    db = read(catalog)
    cases = db['cases']
    seen = set()
    selected = []
    for c in cases:
        group = db['groups'][c['group']]
        with Image.open(ROOT / c['file']) as im:
            if im.size != (960, 540):
                raise ValueError(c['file'])
            key = hashlib.sha256(im.convert('RGB').tobytes()).hexdigest()
        if key in seen or (not group['faces'] and not group.get('no_face')) or len(c['eyes']) != 4 * len(group['faces']):
            raise ValueError('Duplicate pixels or missing eye coordinates')
        seen.add(key)
        if group['split'] == split:
            selected.append(c)
    if not selected:
        raise ValueError('Empty split')
    secrets.SystemRandom().shuffle(selected)
    folder.mkdir(parents=True, exist_ok=False)
    pub = folder / 'public'
    pub.mkdir()
    clean(ROOT / 'Art/cg_style_master.png', pub / 'style.png')
    answers, tasks = {}, {}
    for c in selected:
        group = db['groups'][c['group']]
        token = secrets.token_hex(4)
        dest = pub / token
        dest.mkdir()
        clean(ROOT / c['file'], dest / 'image.png')
        if group.get('scene'):
            clean(ROOT / group['scene'], dest / 'scene.png')
        anchors = []
        for i, face in enumerate(group['faces']):
            name, *pts = db['references'][face]
            if not name.startswith('PortraitsHD/'):
                raise ValueError('Use HD portraits only')
            clean(ROOT / name, dest / f'face{i}.png')
            anchors.append([pts, c['eyes'][4*i:4*i+4]])
        if anchors:
            write(dest / 'anchors.json', anchors)
        tasks[token] = group['brief']
        answers[token] = c
    write(pub / 'tasks.json', tasks)
    subprocess.run(['pwsh', '-NoProfile', '-File', str(ROOT / 'tools/cg_eye_check.ps1'),
                    str(pub.resolve())], check=True)
    files = {p.relative_to(pub).as_posix(): sha(p) for p in pub.rglob('*') if p.is_file()}
    packet = dict(split=split, answers=answers, files=files,
                  catalog=sha(catalog), rubric=sha(ROOT / 'Art/qa/rubric.md'))
    if separate or risk:
        packet.update(separate=make_body_packet(folder, answers, risk))
    write(folder / 'key.json', packet)


def ratio(n, d):
    return None if not d else round(n/d, 4)


def score(key, reviews):
    if set(reviews) != set(key['answers']):
        raise ValueError('Missing or unexpected review')
    tp = tn = pos = neg = 0
    details = {}
    axes = {a: [0, 0] for a in AXES}
    for token, c in key['answers'].items():
        row = reviews[token]
        flags = row['failed']
        if (not isinstance(flags, list) or set(flags) - set(AXES)
                or not row['evidence'].strip() or len(flags) != len(set(flags))):
            raise ValueError(token)
        if key['split'] == 'live':
            details[token] = dict(file=c['file'], **row)
            continue
        issues = set(c['issues'])
        if issues - set(AXES):
            raise ValueError('Unknown label')
        if issues:
            neg += 1
            tn += bool(flags)
        else:
            pos += 1
            tp += not flags
        for a in issues:
            axes[a][1] += 1
            axes[a][0] += a in flags
        details[token] = dict(file=c['file'], expected=c['issues'], **row)
    if key['split'] == 'live':
        return dict(split='live', shortlist=[r['file'] for r in details.values()
                                             if not r['failed']], details=details)
    rates = dict(reject_rate=ratio(tn, neg), accept_rate=ratio(tp, pos))
    required = ('anatomy', 'scene', 'wardrobe')
    missing = [a for a in required if not axes[a][1]]
    missed = [a for a in required if axes[a][0] < axes[a][1]]
    status = 'incomplete' if missing or not pos or not neg else 'met'
    if missed or (neg and tn/neg < .90) or (pos and tp/pos < .80):
        status = 'failed'
    return dict(split=key['split'], rejected=[tn, neg], accepted=[tp, pos],
                **rates, hit_by_axis=axes, missing=missing, missed=missed,
                target=status, details=details)


ZONES = {'arms', 'hands', 'torso', 'legs', 'support'}


def make_body_packet(folder, answers, risk=False):
    body = folder / 'body'
    body.mkdir()
    ids = list(answers)
    secrets.SystemRandom().shuffle(ids)
    mapping = {}
    for token in ids:
        name = secrets.token_hex(4)
        mapping[name] = token
        (body / (name+'.png')).write_bytes((folder/'public'/token/'image.png').read_bytes())
    names = ('appearance.md','risk.md') if risk else ('appearance.md','anatomy.md','structure-v2.md')
    rules = {n: sha(ROOT / 'Art/qa' / n) for n in names}
    return dict(mapping=mapping, rules=rules)


def retry_body(src, dest):
    """Reblind the structure pass only. Never copy earlier anatomy votes."""
    key = read(src / 'key.json')
    old = read(src / 'votes.json')
    if sha(src/'votes.json') != read(src/'result.json')['votes_sha256']:
        raise ValueError('Appearance votes changed')
    if key['separate']['rules']['appearance.md'] != sha(ROOT/'Art/qa/appearance.md'):
        raise ValueError('Appearance rules changed')
    dest.mkdir(parents=True, exist_ok=False)
    for name, digest in key['files'].items():
        p = src/'public'/name
        if sha(p) != digest:
            raise ValueError(name)
        out = dest/'public'/name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(p.read_bytes())
    key['separate'] = make_body_packet(dest, key['answers'], risk=True)
    write(dest/'key.json', key)
    write(dest/'votes.json', old)


def combine(key, look, body):
    mapping = key['separate']['mapping']
    if (set(mapping) != set(body) or set(look) != set(key['answers'])
            or set(mapping.values()) != set(look) or len(mapping) != len(look)):
        raise ValueError('Incomplete split review')
    merged = {}
    misses = []
    partial = []
    pending = []
    for name, token in mapping.items():
        b, a = body[name], look[token]
        zones = b['zones']
        if 'risk.md' in key['separate'].get('rules', {}):
            u = b['uncertain']
            if not isinstance(u, list) or set(u)-ZONES or set(u).intersection(zones):
                raise ValueError('Invalid uncertainty')
            if u and not zones and not a['failed']:
                pending.append(token)
        if (not isinstance(zones, list) or set(zones) - ZONES or
                len(set(zones)) != len(zones) or 'anatomy' in a['failed']
                or not b['upper'].strip() or not b['core'].strip()):
            raise ValueError('Invalid separate ballot '+name)
        expected = set(key['answers'][token].get('zones', []))
        if expected - ZONES:
            raise ValueError('Invalid expected zones')
        if expected and not expected.intersection(zones):
            misses.append(token)
        elif expected - set(zones):
            partial.append(token)
        merged[token] = dict(failed=a['failed'] + (['anatomy'] if zones else []),
                             evidence=a['evidence'], anatomy=b)
    result = score(key, merged)
    result['pending'] = pending
    if key['split'] == 'live':
        result['shortlist'] = [c['file'] for t,c in result['details'].items()
                               if t not in pending and not c['failed']]
    elif pending:
        withheld = sum(not key['answers'][t]['issues'] for t in pending)
        result['accepted'][0] -= withheld
        result['accept_rate'] = ratio(*result['accepted'])
        if withheld and result['accept_rate'] < .8:
            result['target'] = 'failed'
    if key['split'] != 'live':
        result['zone_misses'] = misses
        result['zone_partial'] = partial
        count = sum(bool(c.get('zones')) for c in key['answers'].values())
        result['zone_hits'] = [count-len(misses), count]
        result['body_false_rejects'] = [
            t for t, c in key['answers'].items() if not c['issues'] and merged[t]['anatomy']['zones']]
        if misses or partial:
            result['target'] = 'failed'
    return result


def finish(folder):
    key = read(folder / 'key.json')
    if key.get('rubric') and sha(ROOT / 'Art/qa/rubric.md') != key['rubric']:
        raise ValueError('Rubric changed after preparation')
    for name, expected in key['files'].items():
        if sha(folder / 'public' / name) != expected:
            raise ValueError('Packet changed')
    path = folder / 'votes.json'
    data = read(path)
    if 'separate' in key:
        for name, expected in key['separate']['rules'].items():
            if sha(ROOT / 'Art/qa' / name) != expected:
                raise ValueError('Rules changed')
        for name, token in key['separate']['mapping'].items():
            if sha(folder/'body'/(name+'.png')) != key['files'][token+'/image.png']:
                raise ValueError('Body packet changed')
        body = folder / 'body_votes.json'
        report = combine(key, data, read(body))
        report.update(body_sha256=sha(body), rules=key['separate']['rules'])
    else:
        report = score(key, data)
    report.update(votes_sha256=sha(path), catalog=key['catalog'], rubric=key.get('rubric'))
    write(folder / 'result.json', report)
    print(json.dumps({k:v for k,v in report.items() if k != 'details'}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--prepare', choices=['calibration', 'holdout', 'live','regression','validation'])
    parser.add_argument('--separate', action='store_true')
    parser.add_argument('--risk', action='store_true', help='Split review including uncertainty')
    parser.add_argument('--retry-body', type=Path)
    parser.add_argument('--catalog', type=Path, default=ROOT / 'Art/qa/history.json')
    args = parser.parse_args()
    if args.retry_body:
        retry_body(args.retry_body, args.folder)
    elif args.prepare:
        prepare(args.folder, args.prepare, args.catalog, args.separate, args.risk)
    else:
        finish(args.folder)
