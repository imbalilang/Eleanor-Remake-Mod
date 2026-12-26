"""Read pre-v2.6 receipts and validate historical exports. No provider or CLI."""
import hashlib
import json
from pathlib import Path
import sys
if __package__:
    from .cg_legacy_recipe import compile_lines, TASKS
else:
    from cg_legacy_recipe import compile_lines, TASKS
import subprocess

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
LABEL = {
    'base': 'edit this current frame, preserve everything outside requested changes',
    'pose': 'original composition, silhouette, contact points and perspective only',
    'identity': 'approved HD portrait, face and hair of the first adult character',
    'second': 'approved HD portrait, face and hair of the second adult character',
    'outfit': 'body proportions, clothing and accessories only',
    'scene': 'location, light and continuity only',
    'style': 'sole rendering master, colored stepped contours, grouped highlights and tonal clusters only',
}
GROUP = dict(draft='draft', identity='character', outfit='character',
             scene='render', expand='expand', style='render', pose='repair', detail='repair')
LEDGER = 'cg-gate'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write(path, obj):
    # Exclusive creation also prevents two dispatchers reserving the same number.
    with path.open('x', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def asset(path):
    p = (ROOT / path).resolve(strict=True)
    with Image.open(p) as im:
        im.verify()
    return dict(path=p.as_posix(), sha256=hashlib.sha256(p.read_bytes()).hexdigest())


def snapshot(folder):
    s = read(folder / 'shot.json')
    dual = s.get('dual', False)
    require(type(dual) is bool and len(s['refs']) == 5, 'Expected five locked references')
    roles = ('pose', 'identity', 'second' if dual else 'outfit', 'scene', 'style')
    refs = dict(zip(roles, map(asset, s['refs'])))
    require(len({r['sha256'] for r in refs.values()}) == 5, 'Duplicate references')
    for role, ref in refs.items():
        path = Path(ref['path'])
        if role != 'pose':
            require(path.is_relative_to(ROOT), 'Project asset required: '+role)
        if role in ('identity', 'second'):
            require(path.is_relative_to(ROOT/'PortraitsHD'), 'HD portrait required: '+role)
    require(Path(refs['style']['path']) == ROOT/'Art/cg_style_master.png', 'Wrong style master')
    if 'composition_reference' in s:
        require(refs['pose']['sha256'] == s['composition_reference']['sha256'], 'Original changed')
    used = s.get('used', {})
    calls = s.get('calls', 0)
    limit = s.get('limit', 8)
    require(all(type(n) is int and n >= 0 for n in [calls, limit, *used.values()])
            and set(used) <= set(GROUP.values()) and calls <= limit
            and calls <= sum(used.values()) and all(n <= calls for n in used.values())
            and s.get('remaining', limit-calls) == limit-calls, 'Reconcile prior calls by stage')
    return dict(event=s['event'], slot=s['slot'], refs=refs, used=used, calls=calls, limit=limit)


def lock(folder):
    require(not folder.resolve().is_relative_to(Path(__file__).resolve().parents[1]), 'Legacy ledgers are read-only')
    state = snapshot(folder)
    directory = folder/LEDGER
    directory.mkdir(exist_ok=True)
    write(directory/'lock.json', state)
    return state


def historical_pose(folder, ref):
    """The original CG02 file was replaced at runtime by the archived V20."""
    if (folder.resolve() == ROOT/'Art/revolution-departure-repaint/departure-cg02'
            and ref['path'] == (ROOT/'Textures/Items/er_event_revolution_departure_cg_2.png').as_posix()
            and ref['sha256'] == '8164e8a108925bfd0470728a1c4eaa81545c33eb960c5bd2125dfb1c43cf38af'):
        return folder/LEDGER/'opening-pose.png'
    return None


def checked(folder):
    state = read(folder/LEDGER/'lock.json')
    live = snapshot(folder)
    original = state['refs']['pose']
    archived = historical_pose(folder, original)
    if archived and live['refs']['pose'] != original:
        v20 = '85d4d662374551f61fe339a821bff7ef3566891420ae0182d487a83e845edad3'
        current = live['refs']['pose']
        updated = ROOT/'Art/archive/rev-departure-2026-12-26'
        require(current['path'] == original['path'] and (
                current['sha256'] == v20 or (
                    current['sha256'] == asset(updated/'CG02-revolution_departure_cg_2-final-960.png')['sha256']
                    and asset(updated/'replaced_originals/er_event_revolution_departure_cg_2_orig.png')['sha256'] == v20))
                and asset(archived)['sha256'] == original['sha256']
                and shot_inputs(folder, state, 23)['refs']['pose'] != original,
                'Check V20 deployment and original pose archive')
        live['refs']['pose'] = original
    require(live == state, 'Locked files, roles or opening balance changed')
    return state


def build(folder, state, spec):
    require(set(spec) <= {'tasks', 'base', 'provider', 'outfit', 'scene'}, 'Do not supply manual paths or prompt')
    tasks = spec['tasks']
    require(isinstance(tasks, dict) and tasks and set(tasks) <= GROUP.keys(), 'Unknown task')
    draft = 'draft' in tasks
    require((draft and len(tasks) == 1 and 'base' not in spec) or
            (not draft and 'base' in spec), 'Draft alone or edit with base required')
    refs = state['refs']
    dual = 'second' in refs
    wanted = set(refs) if draft else set(tasks)
    if tasks in ({'style':'wakeup_closeup'}, {'style':'wakeup_soft_crop'}, {'style':'wakeup_head'}, {'style':'wakeup_head_local'}):
        require(state['event']=='love_night_stay' and state['slot']=='CG02' and not dual
                and spec==dict(base='09.png',tasks=tasks), 'Expected V09 built-in edit')
        soft=tasks['style']!='wakeup_closeup'
        source=asset('PortraitsHD/er_expr_eleanor1_no_earrings_soft.png') if soft else refs['identity']
        face=asset(folder/('soft-no-earrings-face.png' if soft else 'portrait-face.png'))
        box=(488,226,920,588) if soft else (470,210,930,590)
        if tasks['style'] in ('wakeup_head','wakeup_head_local'):
            face=asset(folder/'soft-no-earrings-head.png')
            box=(382,10,1008,592)
        with Image.open(source['path']) as src, Image.open(face['path']) as dst:
            require(dst.size==(box[2]-box[0],box[3]-box[1]) and src.crop(box).convert('RGBA').tobytes()
                    ==dst.convert('RGBA').tobytes(), 'Portrait crop mismatch')
        refs=dict(refs,identity=face)
        wanted={'identity','style'}
    if tasks in ({'style':'wakeup_face'}, {'style':'wakeup_portrait'}):
        require(state['event']=='love_night_stay' and state['slot']=='CG02' and not dual
                and spec.get('provider')=='Grok' and spec.get('base')=='09.png',
                'Expected approved wakeup V09 face repair')
        wanted={'identity','style'}
    if tasks in ({'style':'face_only'}, {'style':'surfaces_only'}):
        require(state['event']=='revolution_departure' and state['slot']=='CG02'
                and spec.get('provider','ImageGen')=='ImageGen' and set(spec)<={'tasks','base','provider'},
                'Invalid regional calibration')
        if tasks['style']=='face_only':
            wanted={'identity'}
    if tasks in ({'style':'portrait_light'}, {'style':'departure_materials'}, {'style':'departure_finish'}):
        require(not dual, 'Single portrait required')
        wanted.add('identity')
    if not draft and set(tasks) - {'style'}:
        wanted.add('pose')
    if tasks=={'detail':'departure_head'}:
        require(state['event']=='revolution_departure' and state['slot']=='CG03'
                and set(spec)=={'base','tasks'} and not dual
                and asset(folder/spec['base'])==asset('Art/revolution-night-2026-12-17/departure_v1_cg03.png'),
                'Wrong historical head repair source')
        wanted={'identity'}
    if dual and 'identity' in wanted:
        wanted.add('second')
    if dual and 'outfit' in wanted:
        wanted.update(('identity', 'second', 'scene'))
    if spec.get('scene') in ('corner_mat','departure_portrait_mat'):
        refs = dict(refs,scene=asset('Art/archive/revolution-jacket-2026-12-22/CG02-960.png'))
    images = {} if draft else {'base': asset(folder/spec['base'])}
    images.update((k, v) for k, v in refs.items() if k in wanted)
    require(len({r['sha256'] for r in images.values()}) == len(images), 'Duplicate edit input')
    labels = dict(LABEL)
    if tasks == {'detail':'restore_seated_contour'}:
        require(state['event']=='revolution_departure' and state['slot']=='CG03'
                and spec['base']=='07.png' and set(spec)=={'base','tasks'}, 'Wrong seated repair source')
        images['contour'] = asset(folder/'04.png')
        labels['contour'] = 'exact seated waist, hip and thigh outline guide only'
    if tasks == {'detail':'restore_grip'}:
        require(state['event']=='revolution_departure' and state['slot']=='CG03'
                and spec['base']=='05.png' and set(spec)=={'base','tasks'}, 'Wrong repair source')
        images['grip'] = asset(folder/'04.png')
        labels['grip'] = 'copy only the two overlapping hands from this earlier frame'
    if tasks in ({'style':'departure_materials'}, {'style':'surfaces_only'}):
        require(state['event']=='revolution_departure' and state['slot']=='CG02', 'Wrong material reference')
        images['materials'] = asset('Art/archive/revolution-barracks-2026-12-20/CG02-master.png')
        labels['materials'] = 'material response of fabric, red mattress and steel only'
    if dual:
        labels['scene'] = 'established costumes of both characters, location and lighting only'
    if draft:
        labels['pose'] = 'source image to edit, preserve everything except face and hair'
        for role in ('outfit','scene','style'):
            labels[role] = 'inactive for this pass, ignore entirely'
    lines = [f'Image {i}: {labels[k]}.' for i, k in enumerate(images, 1)]
    lines.extend(compile_lines(spec, dual))
    if tasks=={'style':'wakeup_head_local'}:
        local=dict(base=asset(folder/'V09-head.png'),identity=images['identity'],style=asset(folder/'CG01-head-style.png'))
        require(local['base']['sha256']=='ffe33df6bbed61c8baed29176e46a26c97d4c886c051094f2b7dfe7106791f90','V09 head changed')
        with Image.open(images['style']['path']) as src, Image.open(local['style']['path']) as dest:
            require(src.crop((160,0,610,360)).convert('RGB').tobytes()==dest.convert('RGB').tobytes(),'Style crop changed')
        images=local
    provider = spec.get('provider', 'ImageGen')
    require(provider == 'ImageGen' or (provider == 'Grok' and
            (draft or set(tasks) in ({'style'}, {'style', 'outfit', 'scene'}) or
             (state['event']=='revolution_departure' and state['slot']=='CG02' and
              set(tasks) in ({'outfit'}, {'scene'}, {'expand'})))), 'Invalid provider')
    if provider == 'Grok' and not draft and not dual:
        lines.append('Keep the exact same adult woman, the exact same character and pose. One person only. No text, no watermark.')
    return dict(template=2, provider=provider, groups=sorted({GROUP[t] for t in tasks}), images=images,
                args=dict(prompt='\n'.join(lines),
                          referenced_image_paths=[a['path'] for a in images.values()]))


def extension(folder, state, number, spec, packet):
    path = folder/LEDGER/f'{number:04}.authorization.json'
    if not path.exists():
        return {}
    grant = read(path)
    require(grant.get('instruction', '').strip() and grant.get('number') == number
            and grant.get('event') == state['event'] and grant.get('slot') == state['slot']
            and grant.get('provider') == packet['provider']
            and grant.get('tasks') == sorted(spec['tasks'])
            and grant.get('base') == packet['images'].get('base'),
            'Extra authorization does not match this request')
    return {'authorization': grant}


def direct_departure(folder, state, number, grant):
    return (folder.resolve() == ROOT/'Art/revolution-departure-repaint/departure-cg02'
            and state['event'] == 'revolution_departure' and state['slot'] == 'CG02'
            and (21 <= number <= 27 or number == 29 or 31 <= number <= 39) and grant.get('provider') == 'Grok'
            and grant.get('number') == number and grant.get('direct_grok')
            == '你可以直接从OpenRouter的Grok开始生成')


def departure_rolled_pass(rows, number, grant, spec, packet):
    """Count every request, including blocked and errored calls, in the V23 restart."""
    require(grant.get('instruction') == '追加 5 次，换装最多 2 次，换景、扩图、画风校准各 1 次'
            and packet['profile']['name'] == 'departure-232602', 'Wrong departure restart grant')
    previous = [r for r in rows if r['number'] >= 33]
    stage = packet['stage']
    def step(row):
        p = row['packet']
        if p.get('provider')=='LocalMask':
            if row['number']==35 and p.get('repair')=='departure_waist_hand':
                return 'wrist'
            if row['number']==38 and p.get('repair')=='departure_center':
                return 'center'
        return p['stage']
    sequence = [step(r) for r in previous] + [stage]
    require(len(sequence) == number - 32 and any(
        sequence == plan[:len(sequence)] for plan in (
            ['outfit','outfit','wrist','scene','expand','center','style'],
            ['outfit','outfit','wrist','scene','expand','style'],
            ['outfit','scene','expand','style'], ['outfit','outfit','scene','expand','style'])),
            'Departure restart stage exhausted or out of order')
    presets = {'outfit': ('match', {'outfit':'departure_rolled'}),
               'scene': ('replace', {'scene':'departure_portrait_mat'}),
               'expand': ('portrait_sides', {}), 'style': ('departure_pixels' if number==39 else 'master', {})}
    task, options = presets[stage]
    parent = 23 if stage == 'outfit' else number - 1
    provider = packet['provider']
    require((provider == 'Grok' or (provider == 'LocalMask' and number == 34 and stage == 'outfit'))
            and spec == dict(provider=provider, tasks={stage:task}, base=f'cg-gate/{parent:04}.png', **options),
            'Expected the locked departure restart preset and parent')


def shot_inputs(folder, state, number):
    """Apply an author's locked composition change from its first call onward."""
    for i in range(number, state['calls'], -1):
        path = folder/LEDGER/f'{i:04}.authorization.json'
        if not path.exists():
            continue
        grant = read(path)
        if 'new_pose' in grant:
            pose = grant['new_pose']
            require(grant['tasks'] == ['draft'] and grant['number'] == i
                    and (grant['provider'] == 'ImageGen' or
                         (i in (21, 23) and direct_departure(folder, state, i, grant)))
                    and asset(pose['path']) == pose,
                    'Invalid replacement composition')
            return dict(state, refs=dict(state['refs'], pose=pose))
    return state


def profile_for(state, name=None):
    pose = state['refs']['pose']
    for path in sorted((ROOT/'Art/qa/contours').glob('*.json')):
        if (name and path.stem != name) or (not name and path.stem == 'departure-232602_suit'):
            continue
        cfg = read(path)
        if cfg.get('sha256') != pose['sha256']:
            continue
        require(asset(cfg['source']) == pose, 'Contour source mismatch')
        zones = cfg['zones']
        strict = [k for k,v in zones.items() if v[0] == 'strict']
        require(len(strict) >= 2 and len(set(cfg['anchors'])) >= 2
                and set(cfg['anchors']) <= zones.keys(), 'Incomplete contour profile')
        return dict(name=path.stem, checksum=digest(cfg), pose=pose['sha256'],
                    roles={k:v[0] for k,v in zones.items()})
    raise ValueError('Register original pose in Art/qa/contours before dispatch')


def wrist_packet(folder, state, spec):
    """One local edge repair. V23 is the approved parent, V34 supplies the masked layers."""
    require(folder.resolve() == ROOT/'Art/revolution-departure-repaint/departure-cg02'
            and spec == dict(provider='LocalMask', base='cg-gate/0023.png',
                             tasks={'detail':'departure_waist_hand'}), 'Wrong wrist repair source')
    ledger = folder/LEDGER
    prior = read(ledger/'0034.request.json')
    source = asset(ledger/'0034.png')
    require(prior['spec'] == dict(provider='LocalMask', base=spec['base'],
                                  tasks={'outfit':'match'}, outfit='departure_rolled')
            and source == read(ledger/'0034.result.json')['image']
            and prior['packet']['images']['pose'] == state['refs']['pose']
            and prior['packet']['images']['base'] == asset(folder/spec['base']),
            'Unverified V34 mask')
    return dict(template=2,provider='LocalMask',groups=['repair'],stage='outfit',
                repair='departure_waist_hand',images=dict(base=prior['packet']['images']['base'],
                pose=state['refs']['pose'],masked=source),args=dict(referenced_image_paths=[]),
                profile=profile_for(state),approved_profile=profile_for(state,'departure-232602_suit'),
                script_sha256=hashlib.sha256((folder/'departure_wrist.py').read_bytes()).hexdigest(),
                boxes=[[625,807,810,1027],[538,1021,715,1136],[223,865,362,1100]])


def check_wrist_pixels(packet, path):
    from PIL import ImageChops
    with Image.open(packet['images']['masked']['path']) as ref, Image.open(path) as out:
        require(out.size==ref.size and out.mode==ref.mode=='RGB', 'Wrist canvas changed')
        diff = ImageChops.difference(ref, out)
        require(diff.crop(packet['boxes'][0]).getbbox(), 'Missing wrist repair')
        for box in packet['boxes']:
            diff.paste((0,0,0), tuple(box))
        require(not diff.getbbox(), 'Pixels changed outside wrist and seam masks')


def check_portrait_center(packet, path):
    with Image.open(packet['images']['base']['path']) as ref, Image.open(path) as out:
        require(ref.size==(864,1152) and out.size==(2048,1152) and ref.mode==out.mode=='RGB'
                and out.crop((592,0,1456,1152)).tobytes()==ref.tobytes(),
                'Center portrait pixels changed')


def production_packet(folder, state, spec):
    if spec.get('tasks') == {'detail':'departure_center'}:
        require(folder.resolve()==ROOT/'Art/revolution-departure-repaint/departure-cg02'
                and spec==dict(provider='LocalMask',base='cg-gate/0036.png',
                               tasks={'detail':'departure_center'}), 'Expected V36 center')
        ledger=folder/LEDGER
        prior=read(ledger/'0037.request.json')
        sides=asset(ledger/'0037.png')
        require(prior['spec']==dict(provider='Grok',base=spec['base'],tasks={'expand':'portrait_sides'})
                and prior['packet']['images']['base']==asset(folder/spec['base'])
                and prior['packet']['images']['pose']==state['refs']['pose']
                and sides==read(ledger/'0037.result.json')['image'], 'Invalid side panels')
        return dict(template=2,provider='LocalMask',groups=['repair'],stage='expand',
                    repair='departure_center',images=dict(**prior['packet']['images'],sides=sides),
                    args=dict(referenced_image_paths=[]),profile=profile_for(state),
                    approved_profile=profile_for(state,'departure-232602_suit'),
                    script_sha256=hashlib.sha256((folder/'departure_center.py').read_bytes()).hexdigest())
    if spec.get('tasks') == {'detail':'departure_waist_hand'}:
        return wrist_packet(folder, state, spec)
    if spec.get('provider') == 'LocalMask' and spec.get('outfit') == 'departure_rolled':
        require(folder.resolve() == ROOT/'Art/revolution-departure-repaint/departure-cg02'
                and spec == dict(provider='LocalMask', base='cg-gate/0023.png',
                                 tasks={'outfit':'match'}, outfit='departure_rolled'),
                'Expected V23 body and V33 costume mask')
        packet = production_packet(folder, state, dict(spec, provider='Grok'))
        packet['provider'] = 'LocalMask'
        packet['script_sha256'] = hashlib.sha256((folder/'departure_rolled.py').read_bytes()).hexdigest()
        packet['costume'] = asset(folder/LEDGER/'0033.png')
        request = read(folder/LEDGER/'0033.request.json')
        require(packet['costume'] == read(folder/LEDGER/'0033.result.json')['image']
                and request['spec'] == dict(spec,provider='Grok')
                and packet['images'] == request['packet']['images'], 'V33 costume input mismatch')
        return packet
    if spec.get('provider') == 'LocalMask' and spec.get('tasks') == {'scene':'replace'}:
        require(folder.resolve() == ROOT/'Art/revolution-departure-repaint/departure-cg02'
                and spec == dict(provider='LocalMask', base='cg-gate/0028.png',
                                 tasks={'scene':'replace'}, scene='departure_portrait_mat'),
                'Expected V28 foreground and V29 room')
        packet = production_packet(folder, state, dict(spec, provider='Grok'))
        packet['provider'] = 'LocalMask'
        packet['script_sha256'] = hashlib.sha256((folder/'departure_scene.py').read_bytes()).hexdigest()
        packet['background'] = asset(folder/LEDGER/'0029.png')
        require(packet['background']==read(folder/LEDGER/'0029.result.json')['image']
                and packet['images']==read(folder/LEDGER/'0029.request.json')['packet']['images'],
                'Scene inputs must match V29')
        return packet
    if spec.get('provider') == 'LocalMask':
        require(folder.resolve() == ROOT/'Art/revolution-departure-repaint/departure-cg02'
                and spec == dict(provider='LocalMask', base='cg-gate/0023.png',
                                 tasks={'outfit':'match'}, outfit='departure_folded_tab'),
                'Local mask is only for departure V23')
        packet = production_packet(folder, state, dict(spec, provider='Grok'))
        packet['provider'] = 'LocalMask'
        packet['script_sha256'] = hashlib.sha256((folder/'departure_mask.py').read_bytes()).hexdigest()
        return packet
    packet = build(folder, state, spec)
    if spec['tasks']=={'detail':'departure_head'}:
        return dict(packet,stage='detail',repair='departure_head',region='departure_head',
                    profile=profile_for(dict(refs={'pose':packet['images']['base']})))
    if spec['tasks']=={'detail':'restore_seated_contour'}:
        return dict(packet,stage='outfit',repair='restore_seated_contour',profile=profile_for(state))
    if spec['tasks']=={'detail':'restore_grip'}:
        return dict(packet,stage='outfit',repair='restore_grip',profile=profile_for(state))
    require(len(spec['tasks'])==1 and next(iter(spec['tasks'])) in STAGES, 'One pipeline stage required')
    packet['stage'] = next(iter(spec['tasks']))
    packet['profile'] = profile_for(state)
    if packet['profile']['name'] == 'departure-232602' and (
            spec.get('outfit') in ('departure_drape', 'departure_folded_tab', 'departure_rolled') or
            packet['stage'] in ('scene', 'expand', 'style')):
        packet['approved_profile'] = profile_for(state, 'departure-232602_suit')
    if spec['tasks']=={'style':'wakeup_head_local'}:
        packet['local_inputs']=packet['images']
        packet['images']=dict(packet['images'],base=asset(folder/'09.png'),style=state['refs']['style'])
        packet['portrait_source']=asset('PortraitsHD/er_expr_eleanor1_no_earrings_soft.png')
        packet['region']='wakeup_face'
        packet['crop_profile']=profile_for(dict(refs=dict(pose=read(folder/LEDGER/'0005.crop.json')['output'])))
    if spec['tasks'] in ({'style':'wakeup_soft_crop'}, {'style':'wakeup_head'}):
        packet['portrait_source']=asset('PortraitsHD/er_expr_eleanor1_no_earrings_soft.png')
    if spec['tasks'] in ({'style':'wakeup_face'}, {'style':'wakeup_portrait'}, {'style':'wakeup_closeup'}, {'style':'wakeup_soft_crop'}, {'style':'wakeup_head'}):
        packet['region']='wakeup_face'
        packet['crop_profile']=profile_for(dict(refs=dict(pose=read(folder/LEDGER/'0005.crop.json')['output'])))
    if spec['tasks']=={'style':'departure_finish'}:
        require(state['event']=='revolution_departure' and state['slot']=='CG02'
                and packet['provider']=='ImageGen', 'Wrong finishing pass')
        packet['region']='departure_finish'
        packet['crop_profile']=profile_for(dict(refs=dict(pose=read(folder/LEDGER/'0011.crop.json')['output'])))
        packet['approved_profile']=profile_for(dict(refs=dict(pose=read(folder/LEDGER/'0019.request.json')['packet']['images']['base'])))
    if spec['tasks'] in ({'style':'face_only'}, {'style':'surfaces_only'}):
        packet['region'] = spec['tasks']['style']
        packet['crop_profile'] = profile_for(dict(refs=dict(pose=read(folder/LEDGER/'0011.crop.json')['output'])))
        if packet['region']=='surfaces_only':
            packet['approved_profile'] = profile_for(dict(refs=dict(pose=packet['images']['base'])))
    if packet['stage']=='style':
        base = packet['images']['base']
        for record in (folder/LEDGER).glob('*.crop.json'):
            crop = read(record)
            if crop['output'] != base:
                continue
            x,y,w,h = crop['cropXYWH']
            with Image.open(crop['source']['path']) as src, Image.open(base['path']) as dst:
                require(0<=x and 0<=y and x+w<=src.width and y+h<=src.height and
                        dst.size==(w,h) and w*9==h*16 and
                        src.crop((x,y,x+w,y+h)).convert('RGBA').tobytes()==dst.convert('RGBA').tobytes(),
                        'Invalid crop')
            packet['crop'] = crop
            packet['crop_profile'] = profile_for(dict(refs=dict(pose=base)))
            break
    return packet


def history(folder, state):
    directory = folder/LEDGER
    rows = []
    for i, file in enumerate(sorted(directory.glob('*.request.json')), state['calls']+1):
        require(file.name == f'{i:04}.request.json', 'Ledger gap')
        row = read(file)
        inputs = shot_inputs(folder, state, i)
        require(row.get('authorization') == extension(folder, state, i, row['spec'], row['packet']).get('authorization')
                and row['lock'] == digest(state) and row['number'] == i, 'Request changed')
        if row['packet'].get('template') == 2:
            require(row['packet'] == production_packet(folder, inputs, row['spec']), 'Request or base changed')
        else:
            legacy = read(Path(__file__).with_name('cg_legacy_requests.json'))
            require(legacy.get(digest(row)) == file.relative_to(ROOT).as_posix(), 'Unknown legacy request')
            for ref in row['packet']['images'].values():
                if asset(ref['path']) != ref:
                    archived = historical_pose(folder, ref)
                    require(archived and asset(archived)['sha256'] == ref['sha256'], 'Legacy input changed')
        result = directory/f'{i:04}.result.json'
        if result.exists():
            receipt = read(result)
            require(receipt['request'] == digest(row), 'Receipt mismatch')
            row['result'] = receipt
        rows.append(row)
    return rows


STAGES = ('draft','outfit','scene','expand','style')


def check_chain(folder, rows, packet):
    stage = packet['groups']
    if stage == ['draft']:
        return
    base = packet['images']['base']
    if packet.get('repair')=='departure_head':
        original=read(ROOT/'Art/revolution-night-2026-12-17/cg03-shots.json')[0]
        require(base['sha256']==original['export']['input_sha256']
                and packet['images']['identity']==asset(original['referenced_image_paths'][1])
                and packet['profile']==profile_for(dict(refs={'pose':base})), 'Historical reference mismatch')
        return
    if 'crop' in packet:
        base = packet['crop']['source']
    parent = next((r for r in reversed(rows) if r.get('result',{}).get('image') == base), None)
    require(parent and parent['packet'].get('template')==2 and parent['packet']['profile']==packet['profile'],
            'Need verified output of preceding stage with same original')
    if packet.get('repair')=='restore_seated_contour':
        require(parent['number']==7 and parent['packet'].get('repair')=='restore_grip'
                and parent['packet']['images']['grip']==packet['images']['contour'], 'Wrong seated contour donor')
        check_chain(folder, rows[:rows.index(parent)], parent['packet'])
        return
    if packet.get('repair')=='restore_grip':
        require(parent['number']==5 and parent['packet']['stage']=='outfit' and
                parent['packet']['images']['base']==packet['images']['grip'], 'Wrong grip donor')
        check_chain(folder, rows[:rows.index(parent)], parent['packet'])
        return
    prev = STAGES.index(parent['packet']['stage'])
    if 'region' in packet:
        expected = 'portrait_light' if packet['region']=='face_only' else 'face_only'
        if packet['region']=='wakeup_face':
            require(parent['number']==9 and parent['packet']['provider']=='Grok', 'Expected V09')
            expected='wakeup_pixels'
        if packet['region']=='departure_finish':
            require(parent['number']==19, 'Expected V19')
            expected='surfaces_only'
        require(parent['spec']['tasks']=={'style':expected} and
                parent['packet'].get('crop_profile')==packet['crop_profile'], 'Wrong regional parent')
    elif 'crop' in packet:
        require(STAGES[prev]=='scene' and packet['stage']=='style','Wrong crop source stage')
    else:
        require(prev + 1 < len(STAGES) and packet['stage'] == STAGES[prev+1], 'Wrong stage order')
    verify(folder, parent['number'], base['path'], intermediate=True)


def simulate(folder, spec, token=None):
    """Reconstruct a legacy request for regression fixtures only."""
    require(not folder.resolve().is_relative_to(Path(__file__).resolve().parents[1]), 'Legacy ledgers are read-only')
    state = checked(folder)
    rows = history(folder, state)
    require(all('result' in r for r in rows), 'Previous attempt unresolved')
    packet = production_packet(folder, shot_inputs(folder, state, state['calls'] + len(rows) + 1), spec)
    if packet['stage']=='scene':
        require(spec['tasks']=={'scene':'replace'} and spec.get('scene') not in ('counter','deep_counter'),
                'Keep original frame during scene replacement')
    if rows and rows[-1]['result']['status'] in ('blocked', 'error'):
        prev = rows[-1]
        require(set(prev['spec']['tasks']) <= set(spec['tasks'])
                and prev['spec'].get('base') == spec.get('base'),
                'Retry cannot drop tasks or change base')
    number = state['calls'] + len(rows) + 1
    extra = extension(folder, state, number, spec, packet)
    if packet.get('repair')=='departure_head':
        require(number==9 and extra, 'One authorized head repair only')
    # Keep request IDs contiguous. Only actual images consume production slots.
    outputs = [r for r in rows if r['result']['status'] == 'output'
               and r['packet']['provider'] != 'LocalMask']
    if len(rows)>=2 and all(r['result']['status'] in ('blocked','error') for r in rows[-2:]):
        require(extra, 'Stage stopped after two consecutive failures')
    require(state['calls'] + len(outputs) < state['limit'] or extra, 'Shot budget exhausted')
    for group in packet['groups']:
        used = state['used'].get(group, 0) + sum(group in r['packet']['groups'] for r in outputs)
        require(used < 2 or extra, 'Stage exhausted: '+group)
    if packet.get('repair')=='departure_center':
        require(number==38 and rows[-1]['result'].get('image')==packet['images']['sides']
                and extra.get('authorization',{}).get('scope')=='恢复 V36 原幅，仅拼接 V37 两侧环境，不调用模型'
                and rows[-1]['authorization']['instruction']=='追加 5 次，换装最多 2 次，换景、扩图、画风校准各 1 次',
                'Expected V37 side-panel repair')
        require(failures(packet['approved_profile'],measure(packet['approved_profile'],
                packet['images']['sides']['path']))==['hip'], 'Expected V37 hip drift')
    elif packet.get('repair')=='departure_waist_hand':
        require(number==35 and rows[-1]['result'].get('image')==packet['images']['masked']
                and extra.get('authorization',{}).get('instruction')=='按你建议的继续'
                and extra['authorization'].get('scope')=='仅局部手绘修补 V34，不调用模型'
                and rows[-1]['authorization']['instruction']=='追加 5 次，换装最多 2 次，换景、扩图、画风校准各 1 次',
                'Expected local wrist repair after V34')
        require(failures(packet['approved_profile'], measure(packet['approved_profile'],
                packet['images']['masked']['path'])) == ['waist_hand'], 'Expected only wrist drift')
    elif packet['provider']=='LocalMask' and number==34:
        departure_rolled_pass(rows,number,extra.get('authorization',{}),spec,packet)
        require(packet.get('costume') == rows[-1]['result'].get('image')
                and 'costume' in packet, 'V33 costume required')
    elif packet['provider']=='LocalMask':
        require((number,packet['stage']) in ((28,'outfit'),(30,'scene')) and extra
                and packet['profile']['name']=='departure-232602', 'Unexpected local mask')
    elif packet['provider']=='Grok' and spec['tasks']=={'style':'departure_materials'}:
        grant = extra.get('authorization', {})
        require(grant.get('explicit_materials') is True and
                list(packet['images'])==['base','identity','style','materials'] and
                grant.get('images_digest')==digest(packet['images']) and
                rows and rows[-1]['packet']['provider']=='ImageGen' and
                rows[-1]['result']['status']=='blocked' and
                rows[-1]['spec']['tasks']=={'style':'master'} and
                all(packet['images'][k]==v for k,v in rows[-1]['packet']['images'].items()),
                'One-shot four-reference approval required')
    elif packet['provider']=='Grok' and spec['tasks']=={'style':'portrait_light'}:
        grant = extra.get('authorization', {})
        require(grant.get('explicit_portrait_light') is True and
                list(packet['images'])==['base','identity','style'] and
                grant.get('images_digest')==digest(packet['images']) and
                rows and rows[-1]['packet']['provider']=='Grok' and
                rows[-1]['spec']['tasks']=={'style':'master'} and
                rows[-1]['result']['status']=='output' and
                all(packet['images'][k]==v for k,v in rows[-1]['packet']['images'].items()),
                'One-shot portrait and lighting approval required for identical base and master')
    elif packet.get('region')=='wakeup_face':
        grant=extra.get('authorization',{})
        authorized = (number==10 if spec['tasks']=={'style':'wakeup_face'} else
                      number>10 and grant.get('preset')==spec['tasks']['style'])
        require(authorized and grant.get('explicit_wakeup_face') is True
                and list(packet['images'])==['base','identity','style']
                and grant.get('images_digest')==digest(packet['images']),
                'Expected authorized V09 face repair with matching references')
    elif number >= 33 and direct_departure(folder, state, number, extra.get('authorization', {})):
        departure_rolled_pass(rows, number, extra['authorization'], spec, packet)
    elif direct_departure(folder, state, number, extra.get('authorization', {})):
        if number == 27:
            require(extra['authorization']['instruction'] == '追加 1 次换装，保留 3 次完成后续阶段'
                    and packet['stage'] == 'outfit' and spec.get('base') == 'cg-gate/0023.png',
                    'Expected one V23 outfit retry')
        if number >= 29:
            require(extra['authorization']['instruction'] == '追加 1 次换装，保留 3 次完成后续阶段'
                    and packet['stage'] == {29:'scene', 31:'expand', 32:'style'}[number]
                    and spec.get('base') == f'cg-gate/{number-1:04}.png',
                    'Expected the next reserved departure stage')
        require(sum(row['number'] >= 21 for row in outputs) < (9 if number >= 27 else 8),
                'Departure extension exhausted')
        if packet['stage'] == 'draft':
            require(spec['tasks']['draft'] in ('transfer','departure_expression')
                    and len(packet['images']) == 5, 'Expected five-image departure draft')
        else:
            require(number >= 24 and packet['profile']['name']=='departure-232602'
                    and spec['tasks'] in ({'outfit':'match'}, {'scene':'replace'},
                                          {'expand':'portrait_sides'}, {'style':'master'}),
                    'Only the approved departure sequence is available')
    elif packet['provider'] == 'Grok':
        require(rows and rows[-1]['result']['status'] == 'blocked'
                and rows[-1]['packet']['provider'] == 'ImageGen', 'No blocked built-in request')
        if 'draft' in spec['tasks']:
            require(rows[-1]['packet']['groups'] == ['draft'], 'No blocked built-in draft')
            require(rows[-1]['packet']['args'] == packet['args'], 'Fallback changed inputs')
        else:
            scope = 'explicit_style_transfer' if set(spec['tasks']) == {'style'} else 'explicit_five_image_calibration'
            require(extra.get('authorization', {}).get(scope) is True
                    and len(packet['images']) == (2 if scope == 'explicit_style_transfer' else 5)
                    and rows[-1]['spec']['tasks'] == spec['tasks']
                    and rows[-1]['packet']['images'] == packet['images'],
                    'Grok style pass requires one-shot author approval and identical inputs')
    target = packet['images'].get('base') or packet['images']['pose']
    if 'crop' in packet:
        require(extra.get('authorization',{}).get('crop')==digest(packet['crop']), 'Crop approval required')
    profile = packet.get('approved_profile') or packet.get('crop_profile',packet['profile'])
    failed = failures(profile, measure(profile, target['path']))
    # Expansion always rechecks the exact parent and its signed review in check_chain.
    require(not failed or packet['stage']=='expand' or
            (packet.get('repair')=='restore_grip' and failed==['far_hand']),
            'Contour drift before dispatch: '+str(failed))
    check_chain(folder, rows, packet)
    row = dict(number=number, lock=digest(state), spec=spec, packet=packet, **extra)
    if token is None:
        return dict(token=digest(row), **row)
    require(token == digest(row), 'Preview changed or already used')
    directory = folder/LEDGER
    write(directory/f'{number:04}.request.json', row)
    return dict(number=number, args=packet['args'])


def finish(folder, number, status, evidence):
    require(not folder.resolve().is_relative_to(Path(__file__).resolve().parents[1]), 'Legacy ledgers are read-only')
    rows = history(folder, checked(folder))
    require(rows and rows[-1]['number'] == number and 'result' not in rows[-1], 'No pending call')
    require(status in ('blocked', 'error', 'output') and evidence.strip(), 'Missing evidence')
    receipt = dict(request=digest(rows[-1]), status=status, evidence=evidence)
    if status == 'output':
        receipt['image'] = asset(folder/evidence)
        require(receipt['image']['sha256'] not in
                {r['sha256'] for r in rows[-1]['packet']['images'].values()}, 'Input as output')
    write(folder/LEDGER/f'{number:04}.result.json', receipt)
    return receipt


def measure(profile, path):
    import importlib.util
    python = sys.executable if importlib.util.find_spec('cv2') else 'B:/ComfyUI-aki-v3.2/python/python.exe'
    args = [python, str(Path(__file__).with_name('cg_zones.py')), profile['name'], str(path)]
    run = subprocess.run(args, capture_output=True, text=True)
    require(run.returncode == 0, 'Contour check failed: '+run.stderr[-500:])
    result = json.loads(run.stdout)
    require(result['image'] == asset(path)['sha256'], 'Wrong contour output')
    return result


def failures(profile, result):
    require({k:z['role'] for k,z in result['zones'].items()} == profile['roles'],
            'Incomplete contour measurements')
    return [k for k,z in result['zones'].items() if z['role']=='strict' and z['state']!='within']


def inspect_output(folder, number):
    state = checked(folder)
    rows = history(folder, state)
    row = next((r for r in rows if r['number'] == number), None)
    require(row and row.get('result', {}).get('status') == 'output', 'No output receipt')
    inputs = shot_inputs(folder, state, number)
    profile = row['packet'].get('approved_profile') or row['packet'].get('crop_profile') or profile_for(inputs)
    if row['packet'].get('repair')=='departure_head':
        inputs=dict(inputs,refs=dict(inputs['refs'],pose=row['packet']['images']['base']))
        profile=profile_for(inputs)
    output = row['result']['image']
    require(asset(output['path']) == output, 'Output changed')
    if row['packet'].get('repair')=='departure_waist_hand':
        check_wrist_pixels(row['packet'],output['path'])
    if row['packet'].get('repair')=='departure_center':
        check_portrait_center(row['packet'],output['path'])
    result = measure(profile, output['path'])
    failed = failures(profile, result)
    if 'region' in row['packet'] or row['spec']['tasks'] in ({'scene':'replace'},{'expand':'sides'},{'expand':'portrait_sides'},{'style':'master'},{'style':'departure_pixels'},{'style':'portrait_light'},{'style':'departure_materials'}):
        with Image.open(output['path']) as im:
            w,h = im.size
        if row['spec']['tasks']=={'scene':'replace'}:
            with Image.open(row['packet']['images']['base']['path']) as im:
                ratio = im.width/im.height
        else:
            ratio = 16/9
        if abs(w/h-ratio) > 0.005:
            failed.append('framing')
    report = dict(request=digest(row), profile=profile, pose=inputs["refs"]["pose"], output=output, comparison=result,
                  failed=failed, portrait=row['packet'].get('portrait_source',inputs['refs']['identity']), style=inputs['refs']['style'])
    return row, report


def review(folder, number):
    row, report = inspect_output(folder, number)
    return dict(token=digest(report), required_checks=sorted(review_axes(folder,row,report)), **report)


def review_axes(folder, row, report):
    axes = {'face','clothing','scene','style','contacts','anatomy'}
    if 'second' in checked(folder)['refs']:
        axes.add('second_face')
    if 'base' in row['spec']:
        axes.add('prior')
    zones = report['comparison']['zones']
    axes.update('zone.'+k for k,z in zones.items() if z['state']!='within')
    return axes


def validate_review(folder, row, report, evidence):
    token = digest(report)
    require(evidence.get('token') == token, 'Review no longer matches this comparison')
    axes = review_axes(folder, row, report)
    notes = evidence.get('checks', {})
    require(isinstance(notes,dict), 'Invalid checks')
    require(set(notes)==axes and all(isinstance(v,str) and len(v.strip())>=8 for v in notes.values())
            and len(set(notes.values())) == len(axes) and evidence.get('decision')=='pass',
            'Missing visual checks: '+str(sorted(axes-set(notes))))
    return dict(token=token, reviewed=sorted(axes))


def verify(folder, number, image, intermediate=False):
    row, report = inspect_output(folder, number)
    require(asset(folder/image) == row['result']['image'], 'Output changed')
    approval = folder/LEDGER/f'{number:04}.author.json'
    next_step = ('expand' if row['packet'].get('stage')=='scene' else
                 'edge_aa' if row['packet'].get('region')=='departure_finish' else
                 'surfaces_only' if row['packet'].get('region')=='face_only' else None)
    accepted = intermediate and next_step and approval.is_file()
    if accepted:
        grant = read(approval)
        require(grant.get('token')==digest(report) and grant.get('failed')==report['failed']
                and grant.get('instruction','').strip() and grant.get('next')==next_step
                and 'framing' not in report['failed'], 'Invalid author acceptance')
    require(not report['failed'] or accepted, 'Strict contour failure: '+str(report['failed']))
    path = folder/LEDGER/f'{number:04}.review.json'
    require(path.is_file(), 'Missing visual review')
    evidence = read(path)
    if accepted:
        require(grant['review']==digest(evidence), 'Review changed since acceptance')
        supplement = grant.get('additional_checks', {})
        require(not set(supplement).intersection(evidence['checks']), 'Cannot overwrite review')
        evidence = dict(evidence,decision='pass',checks={**evidence['checks'],**supplement})
    validate_review(folder, row, report, evidence)
    require(intermediate or row['packet'].get('region')!='face_only', 'Material pass pending')
    require(row['packet'].get('template')==2, 'Historical request is review only')
    require(intermediate or row['packet']['stage']=='style' or
            (number==9 and row['packet'].get('repair')=='departure_head'), 'Incomplete staged CG')
    if row['packet']['stage']!='draft':
        earlier = [r for r in history(folder,checked(folder)) if r['number']<number]
        check_chain(folder, earlier, row['packet'])
    return dict(number=number, tasks=list(row['spec']['tasks']), inputs=list(row['packet']['images']))


def verify_export(image):
    """Keep legacy exports intact. Managed shots require a matching master receipt."""
    path = Path(image).resolve()
    for folder in path.parents:
        if (folder/LEDGER).exists():
            rows = history(folder, checked(folder))
            info = asset(path)
            row = next((r for r in rows if r.get('result', {}).get('image') == info), None)
            require(row, 'Unverified CG master')
            verify(folder, row['number'], path)
            return
        if folder == ROOT:
            break


def audit(state, tasks, saved):
    spec = dict(tasks={k: next(iter(TASKS[k])) for k in tasks})
    if 'draft' not in tasks:
        spec['base'] = saved['refs'][0]
    packet = build(ROOT, state, spec)
    actual = [asset(p) for p in saved['refs']]
    missing = [k for k, v in packet['images'].items() if v not in actual]
    require(actual == list(packet['images'].values()), 'Wrong order or missing: '+', '.join(missing))
    return dict(paths_match=True)
