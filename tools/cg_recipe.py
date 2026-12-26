"""v2.9.2 shot inputs. Derive focused references from the project pack, never from a prior draft."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'skills/game-art-pipeline'
PACK = SKILL / 'packs/eleanor_story_expand.json'
LEDGER = 'cg-gate'
VERSION = 'v2.9.2'
OPENAI = 'openai/gpt-image-2.6-flare'
GROK = 'x-ai/grok-imagine-image-2.0'
SEED = 'bytedance-seed/seedream-5-5'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write(path, data):
    with path.open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def asset(path):
    p = Path(path).resolve(strict=True)
    return dict(path=p.as_posix(), sha256=hashlib.sha256(p.read_bytes()).hexdigest())


def image(path):
    with Image.open(path) as im:
        im.verify()
    return asset(path)


def run_script(script, *args):
    cmd = [sys.executable, '-B', '-X', 'utf8', str(SKILL/'scripts'/script), *map(str, args)]
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace')
    require(result.returncode == 0, result.stderr[-1500:] or result.stdout[-800:] or script)


def box(values):
    l, t, r, b = values
    require(0 <= l < r <= 1 and 0 <= t < b <= 1, 'Expected normalized l,t,r,b')
    return ','.join(map(str, values))


def crop(src, rect):
    box(rect)
    with Image.open(src) as im:
        region = im.crop(tuple(round(x*n) for x, n in zip(rect, im.size*2)))
        require(min(region.size) > 0, 'Empty reference crop')
        return region.convert('RGBA')


def strip(path, tiles):
    # One image per authority, including for a two-person shot. No aspect changes.
    sheet = Image.new('RGB', (sum(t.width for t in tiles), max(t.height for t in tiles)), '#eeeeee')
    x = 0
    for tile in tiles:
        sheet.paste(tile, (x, 0), tile)
        x += tile.width
    sheet.save(path)
    return image(path)


def contract(spec):
    people = ' and '.join(p['char'].title() for p in spec['cast'])
    subject = 'One adult woman' if len(spec['cast']) == 1 else 'Two adult women'
    lighting = ' Match the light and material swatch in Image 4.' if spec.get('light_box') else ''
    direction = spec['direction'].strip()
    require(re.search('[a-zA-Z]', direction) and not re.search(
        r'(?i)shojo[- ]manga|sh[oō]jo[- ]manga|\bimage\s*\d|(?:\bno\b.*){2}|negative prompt', direction),
        'Use one positive English scene and expression direction')
    prompt = (
        f'{subject}, {people}. Finished full-bleed 16:9 visual novel event illustration. '
        'Follow Image 1 for pose, framing, contact points and camera pitch. Render the complete setting '
        'at this angle with natural gravity, surface pressure, contact shadows and flowing hair. '
        'Match the faces, hair and warm pixel-cel rendering in Image 2. '
        'Use the exact clothing cuts, materials and accessories in Image 3, in matching character order.'
        + lighting + ' ' + direction)
    require(80 <= len(prompt.split()) <= 130, f'Draft must contain 80–130 words, got {len(prompt.split())}')
    return prompt


def prepare_inputs(folder, dest):
    spec, pack = read(folder/'shot.json'), read(PACK)
    require(pack.get("schema") == "game-art-pipeline-project-pack/v2.9.2","Wrong asset pack version")
    require(Path(pack['project_root']).resolve() == ROOT, 'Pack belongs to another project')
    require(spec['event'] and spec['slot'] and spec['inspected'] is True,
            'Review the source poses, outfits and scene before locking')
    require(not set(spec).difference({'event','slot','inspected','cast','pose','scene','light_box','direction',
                                     'chapter_prev','detail_boxes','lower_box','shot_type','alternate','peer','mode','original','pose_b','cast_b','continuity',
                                     'tilt_reason','target','edit_boxes','campaign','original_boxes','standalone_reason'}),
            'Unknown or obsolete shot fields')
    mode = spec.get('mode', 'new')
    require(mode in ('new','redesign','calibration'), 'Invalid mode')
    require((mode == 'new') == ('original' not in spec), 'Specify installed original for redesign/calibration only')
    require(all(isinstance(spec.get(k),str) and spec[k].strip() for k in ('event','slot','campaign')),
            'Specify event, slot and stable campaign ID')
    continuity = spec.get('continuity', {})
    require(set(continuity) == {'costume','props','space','light','performance'} and
            all(isinstance(v,str) and v.strip() for v in continuity.values()), 'Missing continuity contract')
    if mode == 'calibration':
        require(spec.get('target','').strip() and spec.get('edit_boxes') and not spec.get('pose_b'),
                'Calibration needs one target and editable regions')
        for region in spec['edit_boxes']:
            box(region)
    else:
        require(not spec.get('edit_boxes') and not spec.get('target'), 'Unexpected calibration fields')
    cast = spec['cast']
    chars = [p['char'] for p in cast]
    outfits = [p['outfit'] for p in cast]
    require(1 <= len(chars) <= 2 and len(set(chars)) == len(chars), 'Expected one or two distinct characters')
    require(all(outfits) and spec['scene'], 'Missing outfit or scene')
    policy = pack['provider_policy']
    alternate = spec.get('alternate', False)
    require(type(alternate) is bool, 'alternate must be boolean')
    route = 'alternate' if alternate or set(outfits).intersection(policy['alternate_outfits']) else 'standard'
    models = policy['routes'][route]
    require(models == [SEED if route == 'alternate' else OPENAI, GROK], 'Invalid v2.9.2 model pair')
    shot = spec.get('shot_type', 'intimate')
    if len(chars)==2 and shot=='intimate':
        shot = 'dual'
    require(shot in ('intimate','dual','fullbody','wide','pov_headless') and
            (shot != 'dual' or len(chars)==2), 'Invalid shot_type or cast')
    original = None
    if mode != 'new':
        original = image(ROOT/spec['original'])
        orig = Path(original['path'])
        require(orig.parent == ROOT/'Textures/Items' and orig.name.startswith('er_event_'),
                'Original must be an installed event CG')
    require(bool(spec.get('pose_b')) == bool(spec.get('cast_b')), 'Pose B needs its own face boxes')
    if spec.get('cast_b'):
        require(len(spec['cast_b']) == len(chars),'One box per character for B')
        for rect in spec['cast_b']:
            box(rect)
    pose = image(folder/spec['pose'])
    if mode == 'calibration':
        require(pose == original, 'Calibration must start at installed original')
    elif Path(pose['path']).is_relative_to(ROOT/'Textures/Items'):
        raise ValueError('Select an external pose for new/redesign')
    pose_b = image(folder/spec['pose_b']) if spec.get('pose_b') else None
    if pose_b:
        require(not Path(pose_b['path']).is_relative_to(ROOT/'Textures/Items'), 'Use an external pose B')
        require(pose_b['sha256'] != pose['sha256'], 'Duplicate pose B')
    with Image.open(pose['path']) as im:
        require(im.width*9 == im.height*16, 'Pre-crop Image 1 to 16:9 before locking')
    scene = ROOT/pack['world_contract']['scene_refs'][spec['scene']]
    style = pack['style_master']
    peer = style['peer_tier_benchmarks'][spec.get('peer','cg02_intimacy')]
    sources = [asset(PACK), image(scene), image(ROOT/style['master_image']), image(ROOT/peer)]
    faces, clothing = [], []
    for p in cast:
        c = pack['characters'][p['char']]
        o = pack['outfit_masters'][p['outfit']]
        require(o['character'] == p['char'], 'Outfit does not belong to character')
        sources.append(image(ROOT/c['hd_face_master']))
        if c.get('facial_expression_sheet'):
            sources.append(image(ROOT/c['facial_expression_sheet']))
        variant = o.get('face_variants',{}).get(p.get('expr'))
        if variant:
            face, rect = ROOT/variant['path'], variant['crop']
        elif p.get('expr'):
            row, col = c['facial_expressions'][p['expr']]
            rows, cols = c['facial_grid']
            face = ROOT/c['facial_expression_sheet']
            rect = [(col+.12)/cols, (row+.20)/rows, (col+.88)/cols, (row+.97)/rows]
        else:
            face = ROOT/c['hd_face_master']
            rect = c['master_face_crop_norm']
        outfit = ROOT/o.get('fullbody_standing', o['design_master'])
        sources.extend([image(face), image(outfit), image(ROOT/o['design_master'])])
        faces.append(crop(face, rect))
        require(p['outfit_box'][1] > 0, 'Crop away face and unwanted jewelry from outfit')
        clothing.append(crop(outfit, p['outfit_box']))
    refs = [pose, strip(dest/'identity.png', faces), strip(dest/'outfit.png', clothing)]
    if spec.get('light_box'):
        l,t,r,b = spec['light_box']
        require((r-l)*(b-t) < .5, 'Image 4 must be a face-free light swatch')
        refs.append(strip(dest/'light.png', [crop(scene, spec['light_box'])]))
    require(len({ref['sha256'] for ref in refs}) == len(refs), 'Duplicate reference')
    previous = [image(ROOT/p) for p in spec.get('chapter_prev', [])]
    if mode != 'new':
        require((previous or spec.get('standalone_reason','').strip()) and all(r['sha256'] != original['sha256'] for r in previous),
                'Include adjacent shots, excluding the target, for continuity review')
    if mode == 'redesign':
        require(len(spec.get('original_boxes', []))==len(chars),'Mark incumbent faces for comparison')
        for rect in spec['original_boxes']:
            box(rect)
    for rect in spec.get('detail_boxes', []):
        box(rect)
    if spec.get('lower_box'):
        box(spec['lower_box'])
    return dict(pipeline=VERSION, spec=spec, mode=mode, original=original, pose_b=pose_b, shot_type=shot, route=route, models=models,
                chars=','.join(chars), outfits=','.join(outfits),
                face_boxes=';'.join(box(p['face_box']) for p in cast),
                expr=','.join(p.get('expr','') for p in cast),
                refs=refs, sources=sources, style=sources[2], peer=sources[3], previous=previous,
                prompt=contract(spec) if mode!="calibration" else edit_prompt(spec))


def preflight(state, refs, prompt):
    paths = [r['path'] for r in refs]
    for ref in refs:
        require(image(ref['path']) == ref, 'Reference changed')
    # Base64 data URIs, prompt, model metadata and JSON overhead.
    size = sum(4*((Path(p).stat().st_size+2)//3) for p in paths)
    require(size + len(json.dumps(prompt)) + 4096 < read(PACK)['provider_policy']['max_post_bytes'],
            'OpenRouter POST would exceed the 16 MB limit')
    run_script('preflight_pack.py', 'check', '--pack', PACK, '--chars', state['chars'],
               '--outfit', state['outfits'], '--scene', state['spec']['scene'], '--check-refs', *paths)


STYLE_PROMPT = (
    'Keep the exact characters, expressions, pose, clothing, setting, composition and lighting of Image 1. '
    'Match only the surface rendering of Image 2. Use crisp warm dark brown one to one and a half pixel '
    'outlines, three to five clean cel shading planes, grouped hair highlights, luminous matte skin, '
    'fine diagonal cheek hatches and clear cloth folds. Preserve the original camera angle, contact points, '
    'natural gravity, finger positions, individual silhouettes and the direction of every cast shadow. '
    'Deliver a finished full-bleed 16:9 visual novel illustration.')

def edit_prompt(spec):
    prompt = ("Edit only the requested local detail of Image 1. Outside that change preserve the original framing, "
              "camera angle, expression, body proportions, gestures, contact points and lighting. "
              "Image 2 establishes the character identity, including the proportions of the eyes, "
              "midface and jaw. Image 3 establishes the correct clothing and accessories. "
              + ("Use Image 4 for the local material and scene lighting. " if spec.get('light_box') else "")
              + "Retain all existing silhouettes, edge transitions, contact shadows and the original color palette. Keep the same warm fine pixel lines and clean shading at native resolution. "
              "Return a full-bleed 16:9 illustration. Requested change: " + spec['target'].strip())
    require(80 <= len(prompt.split()) <= 130, 'Calibration prompt must have 80–130 words')
    return prompt


def branch(state, name):
    if name != 'b' or not state.get('pose_b'):
        return state
    return dict(state, refs=[state['pose_b'], *state['refs'][1:]],
                face_boxes=';'.join(map(box,state['spec']['cast_b'])))
