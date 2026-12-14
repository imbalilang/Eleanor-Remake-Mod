"""Verify 1.61 artwork, bindings and offline evidence. Only --write updates the snapshot."""
import argparse
import csv
import json
import re
import sys
import zipfile
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from pack_hd_portraits import BASES, read_index

SNAPSHOT = HERE / 'inventory.json'
ORIGINALS = HERE / 'originals'
ADOPTION = HERE.parent / 'approved-assets-2026-12-13' / 'approved.json'
PACKAGE = ROOT / 'dist/EleanorRomance-1.61.zip'
OLD = ROOT / 'docs/美术资源登记_1.56_2026-12-03.json'
SD, HD = 'Textures/Items', 'PortraitsHD'


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(name):
    return (ROOT / name).read_text(encoding='utf-8-sig')


def release_source(name):
    """Only replaced 1.61 files have an archived copy. The ZIP still checks all pixels."""
    saved = ORIGINALS / name
    return saved if saved.is_file() else ROOT / name


def digest(data):
    return sha256(data).hexdigest()


def png(data):
    with Image.open(BytesIO(data)) as im:
        require(im.format == 'PNG', 'Expected PNG')
        return im.copy()


def patch_index(data):
    records = {}
    for row in csv.reader(data.decode('utf-8-sig').splitlines()):
        if not row or row[0].startswith('#'):
            continue
        require(len(row) in (4, 9) and row[0] not in records, str(row))
        records[row[0]] = row
    return records


def compare_casual_aliases():
    """Compare the two in-game callers with the images resolved through BaseKey in 1.61."""
    resolver = (ORIGINALS / 'PortraitExpression.cs.txt').read_text(encoding='utf-8-sig')
    require(re.search(r'case "eleanor2":\s*case "eleanor3":\s*return "eleanor1_no_earrings";',
                      resolver), '1.61 casual portrait mapping changed')
    samples = []
    for number, mood in ((2, 'serious'), (3, 'sad')):
        default = f'cp_portrait_eleanor{number}'
        variant = f'er_expr_eleanor1_no_earrings_{mood}'
        counts = {}
        for folder in (SD, HD):
            with Image.open(release_source(f'{folder}/{default}.png')) as a, \
                 Image.open(release_source(f'{folder}/{variant}.png')) as b:
                delta = ImageChops.difference(a.getchannel('A'), b.getchannel('A'))
                counts[folder] = sum(delta.histogram()[1:])
        samples.append(dict(default=default, resolved=variant, differing_alpha_pixels=counts))
    return samples


def check_catalog(plan, files):
    """Cross-check the hand-written review entries against the project and release files."""
    catalog = (HERE / 'catalog.js').read_text(encoding='utf-8')
    groups = {group: json.loads(body) for group, body in re.findall(
        r'^const (\w+) = (\[.*?^\])', catalog, re.M | re.S)}
    entries = [row['k'] for group in groups.values() for row in group]
    expected = {Path(f['file']).stem for f in files if f['family'] != 'expression'}
    require(len(entries) == len(expected) and set(entries) == expected, 'Review entry list')
    cues = json.loads(read('Content/cg_expressions_v1.json'))['scenes']
    counts = Counter()
    for a in groups['scenes']:
        key = a['k']
        v = plan[key]
        for field, target in [('n', 'slot'), ('id', 'scene'), ('title', 'title'),
                              ('kind', 'usage'), ('route', 'route')]:
            require(a[field] == v[target], key + ' ' + field)
        require(a['binding'] in v['binding'] and len(a['caption']) == 4, key + ' in review')
        require(a['cues'] == sum(map(len, cues.get(a['id'], {}).values())), key + ' cues')
        counts[a['action']] += 1
    print('Review:', len(entries), 'entries, CG', dict(counts))


def scenes():
    """Compare the plan, direct scene bindings and texture keys. Exclude UI layout lists."""
    plan = {}
    for line in read('docs/CG_CURRENT_PLAN.md').splitlines():
        if line.startswith('### '):
            route = re.search(r'（(E\d+)', line).group(1)
        if not re.match(r'^\| \d+ \|', line):
            continue
        number, title, scene, how, name = [v.strip(' \x60') for v in line.strip('|').split('|')]
        key = Path(name).stem
        require(key not in plan, key)
        usage = 'chapter' if how.startswith('独立') else 'ending' if how.startswith('结局') else 'story'
        plan[key] = dict(route=route, slot=int(number), title=title, scene=scene, usage=usage)
    require(Counter(v['route'] for v in plan.values()) == {k: 9 for k in ('E1', 'E3', 'E4', 'E9')}, 'CG plan')
    chapters = dict(re.findall(r'\{"(\w+)", "(er_event_\w+)"\}', read('src/ChapterVisits.cs')))
    require(chapters == {v['scene']: k for k, v in plan.items() if v['usage'] == 'chapter'}, 'ChapterVisits.Art')
    require(set(chapters) == set(re.findall(r'new CgChapter\("(\w+)"', read('src/ChapterScripts.g.cs'))), 'CG chapters')
    src = {f.name: read(f) for f in sorted((ROOT / 'src').glob('*.cs'))
           if f.name not in ('StoryCgOverlay.cs', 'CgAlbum.cs') and not f.name.endswith('.g.cs')}
    for k, row in plan.items():
        refs = ['src/' + f for f, s in src.items() if '"' + k + '"' in s]
        require(refs and (('src/EndingPages.cs' in refs) == (row['usage'] == 'ending')), 'Binding ' + k)
        row['binding'] = refs
    return plan


def provenance(plan, hashes):
    # An old approval can precede a documented local retouch. Keep both paths.
    log = 'Art/earring-continuity-2026-11-27/retouch_manifest.json'
    ears = {Path(a['asset']).stem: a for a in json.loads(read(log))['assets']}
    extra = {
        'er_event_harem_rivals_cg': 'Art/eleanor-lydia-rivals-cg-2026-11-25/circled-thumb-retouch-2026-11-28/repair.json',
        'er_event_love_book_cg': 'Art/eleanor-shy-romance-book-cg-2026-11-18/earring-retouch-2026-11-28/repair.json',
        'er_event_maid_soundcheck_cg': 'Art/eleanor-first-performance-cg-2026-11-26/pixel_calibration_v7.json',
        'er_event_love_water_cut_cg': 'CG/sophia_cooking_station_nutrifruit_alcove_960x540.png',
    }
    for path in sorted((ROOT / 'Art').rglob('APPROVED.json')):
        a = json.loads(read(path))
        k = a.get('asset_key')
        if k not in plan:
            continue
        row = plan[k]
        row['approval'] = path.relative_to(ROOT).as_posix()
        if 'master' in a:
            master = a['master']
            row['recorded_master_size'] = master.get('size')
            row['recorded_master'] = master.get('file')
        old, now = a.get('runtime_sha256'), hashes[SD + '/' + k + '.png']
        if old == now:
            row.update(evidence='approval_sha256', record=row['approval'])
        elif k in ears and ears[k]['source_sha256'] == old and ears[k]['final_sha256'] == now:
            row.update(evidence='earring_retouch_sha256', record=log)
    for k, row in plan.items():
        if 'evidence' in row:
            continue
        row['evidence'] = 'unresolved'
        if k in extra and (ROOT / extra[k]).exists():
            now = hashes[SD + '/' + k + '.png']
            ref = extra[k]
            if ref.endswith('.png') and digest((ROOT / ref).read_bytes()) == now:
                row.update(evidence='identical_preview', record=ref)
            elif ref.endswith('.json') and now in read(ref):
                row.update(evidence='other_record_sha256', record=ref)


def audit():
    index_file = release_source(HD + '/index.csv')
    index = read_index(index_file)
    plan = scenes()
    paths = {p.relative_to(ROOT).as_posix() for folder in (SD, HD) for p in (ROOT / folder).glob('*.png')}
    paths.add('preview.png')
    for change in json.loads(read(ADOPTION))['files']:
        name = change['file']
        require(digest((ROOT / name).read_bytes()) == change['sha256'], 'Adopted asset changed: ' + name)
        if change['before'] is None:
            paths.remove(name)
        else:
            require(digest((ORIGINALS / name).read_bytes()) == change['before'], 'Lost 1.61 asset: ' + name)
    portraits = {Path(p).stem for p in paths if p.startswith(SD + '/')
                 and Path(p).stem.startswith(('cp_portrait_', 'er_portrait_', 'er_expr_'))}
    require(portraits == set(index) == {Path(p).stem for p in paths if p.startswith(HD + '/')}, 'HD key set')
    require(set(plan) == {Path(p).stem for p in paths if Path(p).stem.startswith(('er_event_', 'er_ending_'))}, 'CG key set')
    old = json.loads(read(OLD))
    original = {r['file']: r['sha256'] for block in ('textures_items', 'portraits_hd') for r in old[block]}
    files, hashes = [], {}

    @lru_cache(12)
    def base(tier, parent):
        return png(release_source(f'{tier}/{parent}.png').read_bytes())

    with zipfile.ZipFile(PACKAGE) as z:
        def packaged(name):
            return z.read('EleanorRomance/' + name)
        names = [n.removeprefix('EleanorRomance/') for n in z.namelist() if n.lower().endswith('.png')]
        require(len(names) == len(paths) and set(names) == paths, 'ZIP PNG list')
        raw_index = packaged(HD + '/index.csv')
        packed = patch_index(raw_index)
        require(set(packed) == portraits, 'ZIP HD index')
        dll = digest(packaged('EleanorRomance.dll'))
        for path in sorted(paths):
            tier, key = path.rpartition('/')[0], Path(path).stem
            data, payload = release_source(path).read_bytes(), packaged(path)
            source = png(data)
            hashes[path] = h = digest(data)
            record = dict(file=path, size=list(source.size), mode=source.mode, bytes=len(data),
                          sha256=h, zip_png_bytes=len(payload))
            if tier == HD:
                row = packed[key]
                require(index[key] == row[:4], key + ' placement')
                record['packed_row'] = row
                record['zip_png_sha256'] = digest(payload)
            if key in portraits:
                kind = 'expression' if key.startswith('er_expr_') else 'portrait'
                require(source.mode == 'RGBA' and source.size == ((1470, 1070) if tier == HD else (288, 212)), path)
                if kind == 'expression':
                    parent = BASES[key.removeprefix('er_expr_').rsplit('_', 1)[0]]
                    record['base'] = parent
                    require(index[parent][1:] == index[key][1:], key + ' anchor mismatch')
                    diff = ImageChops.difference(base(tier, parent), source)
                    require(diff.getchannel('A').getbbox() is None, path + ' alpha')
                    bounds = diff.getbbox(alpha_only=False)
                    require(bounds, path + ' no expression change')
                    record['rgba_change_xyxy'] = list(bounds)
                record['alpha_xyxy'] = list(source.getbbox())
            elif key in plan:
                kind = 'ending_cg' if plan[key]['usage'] == 'ending' else 'event_cg'
                require(source.mode == 'RGB' and source.size == (960, 540), path)
            elif path == 'preview.png':
                kind = 'cover'
            else:
                kind = 'icon'
                require(source.size == (64, 64) and source.mode == 'RGBA', path)
                record['alpha_xyxy'] = list(source.getbbox())
                if key == 'eleanor_bracelet':
                    require(source.getbbox()[1] >= 16 and source.getbbox()[3] <= 48, 'Bracelet strip clips art')
            if tier == HD and kind == 'expression':
                require(len(row) == 9 and row[4] == parent, path + ' parent')
                x, y, w, height = map(int, row[5:])
                top = source.height - y - height
                piece = png(payload)
                require(piece.mode == 'RGBA' and piece.size == (w, height), path + ' patch dimensions')
                # Outside the diff rectangle the base is identical. Check the whole patch inside.
                require((x, top, x + w, top + height) == bounds, path + ' patch bounds')
                require(piece.tobytes() == source.crop(bounds).tobytes(), path + ' patch data')
            else:
                require(payload == data, 'ZIP bytes differ ' + path)
                if tier == HD:
                    require(len(row) == 4, path + ' base expected')
            record['family'] = kind
            files.append(record)
    provenance(plan, hashes)
    check_catalog(plan, files)
    samples = compare_casual_aliases()
    print('Casual portraits: differing alpha pixels', [r['differing_alpha_pixels'] for r in samples])
    stats = {tier: dict(Counter(r['family'] for r in files if r['file'].startswith(tier + '/'))) for tier in (SD, HD)}
    results = dict(version='1.61', date='2026-12-12', package=PACKAGE.name, zip_sha256=digest(PACKAGE.read_bytes()),
                   dll_sha256=dll, source_index_sha256=digest(index_file.read_bytes()),
                   packed_index_sha256=digest(raw_index), counts=stats, cover='preview.png',
                   removed_since_1_56=sorted(set(original) - paths),
                   changed_since_1_56=sorted(k for k, v in original.items() if k in hashes and hashes[k] != v),
                   casual_alias_samples=samples, cg=plan, files=files)
    print(stats, '+ preview.png')
    print('CG', dict(Counter(v['usage'] for v in plan.values())), dict(Counter(v['evidence'] for v in plan.values())))
    print('1.56 -> 1.61:', len(results['removed_since_1_56']), 'removed,', len(results['changed_since_1_56']), 'updated.')
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Write reviewed 1.61 snapshot to this folder')
    args = parser.parse_args()
    result = audit()
    if args.write:
        SNAPSHOT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    else:
        require(result == json.loads(read(SNAPSHOT)), '1.61 snapshot differs. Check inputs and local Art/ records.')
        print('PASS: all 1.61 artwork and local evidence match the snapshot.')
