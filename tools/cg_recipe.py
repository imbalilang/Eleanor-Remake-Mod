"""v3.0.0 shot inputs. Derive focused references from the project pack, never from a prior draft."""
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
VERSION = 'v3.0.0'
PREVIOUS = 'v2.9.2'
OPENAI = 'openai/gpt-image-2.6-flare'
GROK = 'x-ai/grok-imagine-image-2.0'
SEED = 'bytedance-seed/seedream-5-5'
HUNYUAN = 'tencent/hy-image-v3.5-preview'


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


GARMENT_STATES = ('', 'intact', 'match_ref', 'pulled_down_covered')
SCENE_MODES = ('', 'replace_bg')


def make_dual_identity_tile(face_tile, body_tile):
    """Compose [HD Face | Armless Torso Body Anchor] at matched height."""
    th = max(face_tile.height, 360)
    fw = max(1, round(face_tile.width * (th / max(1, face_tile.height))))
    bw = max(1, round(body_tile.width * (th / max(1, body_tile.height))))
    f_res = face_tile.resize((fw, th), Image.Resampling.LANCZOS)
    b_res = body_tile.resize((bw, th), Image.Resampling.LANCZOS)
    gap = 8
    combo = Image.new('RGBA', (fw + gap + bw, th), (238, 238, 238, 255))
    combo.paste(f_res, (0, 0), f_res)
    combo.paste(b_res, (fw + gap, 0), b_res)
    return combo


def contract(spec, *, pack=None):
    people = ' and '.join(p['char'].title() for p in spec['cast'])
    subject = 'One adult woman' if len(spec['cast']) == 1 else 'Two adult women'
    scene_mode = str(spec.get('scene_mode') or '').strip()
    require(scene_mode in SCENE_MODES, f'Unsupported scene_mode {scene_mode!r}')
    if spec.get('light_box'):
        lighting = ' Match the light and material swatch in Image 4.'
    elif scene_mode == 'replace_bg':
        lighting = ' Replace Image 1 background with the room architecture, furniture layout and lighting of Image 4 while keeping Image 1 poses and framing.'
        if pack:
            sc = str(((pack.get('world_contract') or {}).get('scene_contracts') or {}).get(spec.get('scene', ''), '') or '').strip()
            if sc and len(sc.split()) <= 40:
                lighting += f' Room anchors: {sc.rstrip(".")}.'
    else:
        lighting = ''
    garment_state = str(spec.get('garment_state') or '').strip()
    require(garment_state in GARMENT_STATES, f'Unsupported garment_state {garment_state!r}')
    raw=spec['direction']
    if isinstance(raw,dict):
        fields=('composition','performance','wardrobe','setting')
        require(set(raw)==set(fields) and all(isinstance(v,str) and v.strip() for v in raw.values()),
                'Provide composition, performance, wardrobe and setting')
        direction='\n\n'.join(k.title()+'. '+raw[k].strip() for k in fields)
    else:
        direction=raw.strip()
    require(re.search('[a-zA-Z]', direction) and not re.search(
        r'(?i)shojo[- ]manga|sh[oō]jo[- ]manga|\bimage\s*\d|(?:\bno\b.*){2}|negative prompt', direction),
        'Use one positive English scene and expression direction')
    support=spec.get('support','')
    if support:
        require(isinstance(support,str) and support.strip() and re.search('[a-zA-Z]',support)
                and not re.search(r'(?i)image\s*\d',support),'Describe the partial support in English')
        subject = 'Main subject, adult woman'
        direction='Partially visible supporting figure. '+support.strip()+' '+direction
    if garment_state == 'match_ref':
        base_body = (
            'Strictly preserve Image 1 pose, framing, hand paths, leg arrangement, garment drape and camera pitch unchanged. '
            'Replace only the faces, hair and warm pixel-cel rendering using Image 2, and apply fabric colors and details from Image 3 in matching character order. '
            'Keep the identity reference limited to facial proportions and hair. '
            'Use only the accessories specified for this scene.'
        )
    else:
        base_body = (
            'Follow Image 1 for pose, framing, contact points and camera pitch. Render the complete setting '
            'at this angle with natural gravity, surface pressure, contact shadows and flowing hair. '
            'Match the faces, hair and warm pixel-cel rendering in Image 2. '
            'Use Image 3 for exact clothing and accessories, in matching character order. '
            'Preserve the visible silhouette, gaze direction, weight and contact surfaces. '
            'Keep the identity reference limited to facial proportions and hair. '
            'Use only the accessories specified for this scene.'
        )
    if garment_state == 'pulled_down_covered':
        base_body += ' Keep the garment loosened or slipped off the shoulder while the fabric edge or posture cleanly covers the peaks.'
    if pack and (spec.get('lock_body_anchor') or garment_state == 'pulled_down_covered'):
        anchors = []
        for p in spec['cast']:
            ba = str((pack.get('characters') or {}).get(p['char'], {}).get('body_anchor') or '').strip()
            if ba and len(ba.split()) <= 24:
                anchors.append(f"{p['char'].title()}: {ba.rstrip('.')}.")
        if anchors:
            base_body += ' Body proportions: ' + ' '.join(anchors)
    prompt = (
        f'{subject}, {people}. Finished full-bleed 16:9 visual novel event illustration. '
        + base_body
        + lighting + ' ' + direction)
    require(80 <= len(prompt.split()) <= 300, f'Draft must contain 80–300 words, got {len(prompt.split())}')
    return prompt


def prepare_inputs(folder, dest, spec):
    pack = read(PACK)
    selection = spec.get("director", {}).get("author_selection")
    extra_sources = []
    if selection:
        # A selected draft has no installed slot yet. Bind the author's source and its
        # exact 16:9 working crop separately, never substitute it for a shipped CG.
        require(spec.get('mode') == 'calibration' and not (ROOT/'Art/cg-chapters'/(spec['event']+'.json')).exists(),
                'Only unregistered candidate calibrations accept an author selection')
        src = image(ROOT/selection['source'])
        require(Path(src['path']).is_relative_to(ROOT/'output/cg-reuse-audit/候选')
                and src['sha256'] == selection['sha256'], 'Selected draft changed')
        extra_sources.append(src)
        # Only add missing wardrobe cards, sourced from the project's own HD portraits.
        local = folder/'wardrobe.json'
        if local.exists():
            supplement = read(local)
            additions = set(supplement['outfit_masters']) - set(pack['outfit_masters'])
            require(additions and additions <= {p['outfit'] for p in spec['cast']}, 'Unexpected wardrobe')
            for name in additions:
                item = supplement['outfit_masters'][name]
                require(set(item)=={'character','display_name','design_master','contract'}
                        and (ROOT/item['design_master']).resolve(strict=True).parent == ROOT/'PortraitsHD',
                        'Use an installed HD portrait for missing wardrobe')
                pack['outfit_masters'][name] = item
            require(supplement == pack, 'Original pack fields must be unchanged')
            extra_sources.append(asset(local))
    require(pack.get("schema") == "game-art-pipeline-project-pack/v2.9.2","Wrong asset pack version")
    require(Path(pack['project_root']).resolve() == ROOT, 'Pack belongs to another project')
    require(spec['event'] and spec['slot'] and spec['inspected'] is True,
            'Review the source poses, outfits and scene before locking')
    require(not set(spec).difference({'event','slot','inspected','cast','pose','scene','light_box','direction',
                                     'chapter_prev','detail_boxes','lower_box','shot_type','alternate','hunyuan','peer','mode','original','pose_b','cast_b','continuity',
                                     'director','chapter','hub_refs','constraints','profile','tilt_reason','target','edit_boxes','campaign','original_boxes','standalone_reason','framing','support','light_source',
                                     'garment_state','scene_mode','lock_body_anchor','allow_wide_swatch','allow_aging_words','allow_tight_identity_trim','require_adversarial_qa'}),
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
    hunyuan = spec.get('hunyuan', False)
    require(type(alternate) is bool, 'alternate must be boolean')
    require(type(hunyuan) is bool, 'hunyuan must be boolean')
    route = 'hunyuan' if hunyuan else ('alternate' if alternate or set(outfits).intersection(policy['alternate_outfits']) else 'standard')
    models = policy['routes'][route]
    expected_a = HUNYUAN if route == 'hunyuan' else (SEED if route == 'alternate' else OPENAI)
    require(models == [expected_a, GROK], 'Invalid model pair')
    shot = spec.get('shot_type', 'intimate')
    if len(chars)==2 and shot=='intimate':
        shot = 'dual'
    require(shot in ('intimate','dual','fullbody','wide','pov_headless') and
            (shot != 'dual' or len(chars)==2), 'Invalid shot_type or cast')
    if 'framing' in spec or 'support' in spec:
        require(spec.get('framing')=='head_shoulders' and shot=='intimate' and len(chars)==1
                and not spec.get('lower_box'), 'Head-and-shoulders requires one main face without lower body')
        if 'support' in spec:
            require(mode!='calibration' and isinstance(spec['support'],str) and spec['support'].strip(),
                    'Supporting figure needs a description for a new composition')
    original = None
    if mode != 'new':
        original = image(ROOT/spec['original'])
        orig = Path(original['path'])
        if selection:
            require(orig == folder.resolve()/'selected.png' and not orig.is_relative_to(ROOT/'Textures'),
                    'Keep the selected draft in the shot directory')
            with Image.open(src['path']) as source, Image.open(orig) as base:
                w,h = source.size
                unit = min(w//16,h//9)
                x,y = (w-unit*16)//2,(h-unit*9)//2
                if 'crop' in selection:
                    x,y,unit = selection['crop']
                    require(all(type(v) is int for v in (x,y,unit)) and
                            0 <= x <= w-unit*16 and 0 <= y <= h-unit*9 and
                            unit*16 >= w*.9 and unit*9 >= h*.9, 'Use only a small 16:9 trim')
                require(base.size==(unit*16,unit*9) and source.convert('RGB').crop(
                    (x,y,x+unit*16,y+unit*9)).tobytes()==base.convert('RGB').tobytes(),
                    'Selected base must be the exact registered 16:9 source crop')
        else:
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
        with Image.open(pose_b['path']) as im:
            require(im.width*9 == im.height*16, 'Pre-crop Image 1B to 16:9')
        require(not Path(pose_b['path']).is_relative_to(ROOT/'Textures/Items'), 'Use an external pose B')
        require(pose_b['sha256'] != pose['sha256'], 'Duplicate pose B')
    with Image.open(pose['path']) as im:
        require(im.width*9 == im.height*16, 'Pre-crop Image 1 to 16:9 before locking')
    scene = ROOT/pack['world_contract']['scene_refs'][spec['scene']]
    style = pack['style_master']
    peer = style['peer_tier_benchmarks'][spec.get('peer','cg02_intimacy')]
    sources = [asset(PACK), image(scene), image(ROOT/style['master_image']), image(ROOT/peer)]
    sources.extend(extra_sources)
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
            # A costume card may describe a CG crop, but it is never an identity master.
            if variant['path'] in (c['hd_face_master'],c.get('facial_expression_sheet')):
                face, rect = ROOT/variant['path'], variant['crop']
            else:
                face, rect = ROOT/c['hd_face_master'], c['master_face_crop_norm']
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
        identity=crop(face,rect)
        trim=p.get('identity_trim')
        if (trim is None and p.get('expr') and p['outfit']=='eleanor_revolution_undersuit'
                and face==ROOT/c.get('facial_expression_sheet','') and not variant):
            # Keep the outer eyelashes. Hide only the corners of the expression grid
            # where earrings and the maid hair ornament would leak into the identity tile.
            w,h=identity.size
            for l,r in [(0,.20),(.81,1)]:
                identity.paste((0,0,0,0),(round(w*l),round(h*.72),round(w*r),h))
            trim=[.025,.10,.96,.98]
        if trim is not None:
            box(trim)
            require(trim[2]-trim[0]>=.55 and trim[3]-trim[1]>=.55,'Keep the face identifiable')
            identity=identity.crop(tuple(round(x*n) for x,n in zip(trim,identity.size*2)))
        garment_state = str(spec.get('garment_state') or '').strip()
        if (spec.get('lock_body_anchor') or garment_state == 'pulled_down_covered') and c.get('body_master'):
            body_src = ROOT/c['body_master']
            sources.append(image(body_src))
            body_tile = crop(body_src, c.get('body_master_crop_norm', [0.28, 0.16, 0.72, 0.56]))
            faces.append(make_dual_identity_tile(identity, body_tile))
        else:
            faces.append(identity)
        require(p['outfit_box'][1] > 0, 'Crop away face and unwanted jewelry from outfit')
        clothing.append(crop(outfit, p['outfit_box']))
        for detail in p.get('accessories',[]):
            src=detail['source']
            allowed={'outfit':outfit,'design':ROOT/o['design_master']}
            if original:
                allowed['original']=Path(original['path'])
            for i,item in enumerate(spec.get('chapter_prev',[])):
                allowed[f'peer{i}']=ROOT/item
            require(src in allowed and detail['name'].strip(),'Use an authorized costume detail')
            rect=detail['box']
            box(rect)
            require((rect[2]-rect[0])*(rect[3]-rect[1])<=.12,'Only a close detail is allowed')
            clothing.append(crop(allowed[src],rect))
    refs = [pose, strip(dest/'identity.png', faces), strip(dest/'outfit.png', clothing)]
    if 'light_source' in spec:
        require(spec.get('light_box') and spec['light_source'] in ('scene','original'),
                'Choose scene or installed original as lighting source')
        if spec['light_source']=='original':
            require(original,'Missing original for scene swatch')
            scene=Path(original['path'])
    if spec.get('light_box'):
        l,t,r,b = spec['light_box']
        require((r-l)*(b-t) < .5, 'Image 4 must be a face-free light swatch')
        refs.append(strip(dest/'light.png', [crop(scene, spec['light_box'])]))
    elif spec.get('scene_mode') == 'replace_bg':
        with Image.open(scene) as raw_loc:
            loc_im = raw_loc.convert('RGB')
            if max(loc_im.size) > 1280:
                loc_im.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
            loc_out = dest/'location.png'
            loc_im.save(loc_out)
        refs.append(image(loc_out))
    if selection and not spec.get('light_box'):
        swatch = selection.get('style_box')
        if swatch:
            refs.append(strip(dest/'style-swatch.png', [crop(sources[2]['path'], swatch)]))
        else:
            refs.append(sources[2])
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
    return dict(**({'wardrobe_pack':asset(local)['path']} if selection and local.exists() else {}),
                pipeline=VERSION, policy='evidence-v1', spec=spec, mode=mode, original=original, pose_b=pose_b, shot_type=shot, route=route, models=models,
                chars=','.join(chars), outfits=','.join(outfits),
                face_boxes=';'.join(box(p['face_box']) for p in cast),
                expr=','.join(p.get('expr','') for p in cast),
                refs=refs, sources=sources, style=sources[2], peer=sources[3], previous=previous,
                prompt=contract(spec, pack=pack) if mode!="calibration" else edit_prompt(spec))


def preflight(state, refs, prompt):
    if __package__:
        from . import cg_prompt_gate as prompt_gate
    else:
        import cg_prompt_gate as prompt_gate
    paths = [r['path'] for r in refs]
    for ref in refs:
        require(image(ref['path']) == ref, 'Reference changed')
    # Base64 data URIs, prompt, model metadata and JSON overhead.
    size = sum(4*((Path(p).stat().st_size+2)//3) for p in paths)
    require(size + len(json.dumps(prompt)) + 4096 < read(PACK)['provider_policy']['max_post_bytes'],
            'OpenRouter POST would exceed the 16 MB limit')
    if prompt == state.get('prompt'):
        pack_data = read(state.get('wardrobe_pack', PACK))
        gate = prompt_gate.evaluate_spec_and_prompt(state['spec'], prompt, route=state.get('route', ''), pack=pack_data)
        if not gate['passed']:
            raise ValueError(prompt_gate.format_report(gate))
    run_script('preflight_pack.py', 'check', '--pack', state.get('wardrobe_pack',PACK), '--chars', state['chars'],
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
              + ("Use Image 4 for the local material and scene lighting. " if spec.get('light_box') else
                 "Image 4 supplies only the fine illustrated surface finish, not its subject, pose or setting. "
                 if spec.get('director',{}).get('author_selection') else "")
              + "Retain all existing silhouettes, edge transitions, contact shadows and the original color palette. Keep the same warm fine pixel lines and clean shading at native resolution. "
              "Return a full-bleed 16:9 illustration. Requested change: " + spec['target'].strip())
    require(80 <= len(prompt.split()) <= 300, 'Calibration prompt must have 80–300 words')
    return prompt


def branch(state, name):
    if name != 'b' or not state.get('pose_b'):
        return state
    return dict(state, refs=[state['pose_b'], *state['refs'][1:]],
                face_boxes=';'.join(map(box,state['spec']['cast_b'])))
