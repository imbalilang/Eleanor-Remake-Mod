"""Score-free first read. Only cold/ leaves the coordinator's workspace."""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat

if __package__:
    from . import cg_recipe as r, cg_direction as director
else:
    import cg_recipe as r, cg_direction as director


SCHEMA = 'cold-v1'
QUESTIONS = {
    'identity': '对照立绘逐人看眼型、中脸、下颌与神态。区分表情变化和换脸感。',
    'support': '沿可见肢体追到支点。交代接触归属、关节朝向、粗细与腰胯连接。',
    'surface': '选一个最容易露馅的局部，与同尺寸正式图比轮廓、明暗分区和纹理。',
    'continuity': '按播放顺序检查衣饰结构、道具与空间。说明有依据的变化，勿把另一个时点当成本镜硬要求。',
}


def facts(state):
    """Copy only objective facts on traversable paths. No direction, intent or old votes."""
    spec, plan = state['spec'], state['plan']
    slot = director.slot(spec['slot'])
    result = dict(current=slot, cast=[p['char'] for p in spec['cast']],
                  facts=spec['continuity'], questions=QUESTIONS)
    peers = {}
    if 'playback' in plan:
        chapter = r.read(Path(plan['chapter']['path']))
        paths = plan['playback']['paths']
        result.update(kind=chapter['kind'], paths=paths, shots={})
        for key in dict.fromkeys(k for path in paths for k in path):
            shot = chapter['shots'][key]
            changes = shot.get('changes', {})
            r.require(set(changes) <= director.CONTINUITY and all(map(director.words, changes.values())),
                      'Invalid shot facts for '+key)
            row = dict(beat=shot['beat'], facts={**chapter['continuity'], **changes})
            if key != slot and shot.get('image'):
                row['frame'] = 'peer-'+key+'.png'
                peers[row['frame']] = r.image(r.ROOT/shot['image'])
            result['shots'][key] = row
        r.require(result['shots'][slot]['facts']==spec['continuity'], 'Current shot facts changed')
        r.require(list(peers.values())==state['previous'], 'Playback image mismatch')
    else:
        peers = {f'peer-{i}.png': p for i,p in enumerate(state['previous'],1)}
        result['unordered_scene_refs'] = list(peers)
    return result, peers


def questions(state):
    return ['identity/'+p['char'] for p in state['spec']['cast']] + ['support','surface','continuity']


def prepare(d, state, card):
    folder = d/'cold'
    folder.mkdir()
    context, peers = facts(state)
    context['views'] = list(card['key'])
    context['use'] = ('portrait 是逐人立绘脸，identity 是本镜身份参考，均不锁表情。'
                      'costume 仅核服装，style 仅核画法。peer 仅按所属镜头使用。'
                      '看不到的细节说明遮挡，禁止猜测。')
    context['rubric_discipline'] = (
        '【硬伤与软观察严格分层】只有具备肉眼可举证冲突的显性缺陷才判 FAIL/LOCAL/UNCERTAIN；'
        '合理的近景景别收束、960 下采样轻微柔化、暖光反光高光或纯主观构图偏好一律记入 soft_notes（最多 2 条，不阻断 CLEAR）。'
    )
    pack = r.read(r.PACK)
    for person in context['cast']:
        anchor=pack['characters'][person]
        face=r.crop(r.ROOT/anchor['hd_face_master'],anchor['master_face_crop_norm'])
        face.info.clear()
        face.save(folder/f'portrait-{person}.png')
    r.write(folder/'facts.json',context)
    inputs = {'identity.png':state['refs'][1], 'costume.png':state['refs'][2],
              'style.png':state['style'], **peers}
    for k, name in card['key'].items():
        inputs['view-'+k+'.png'] = card['images'][name]
    for filename, ref in inputs.items():
        with Image.open(ref['path']) as source:
            im = source.convert('RGB')
            if filename not in ('identity.png','costume.png'):
                im = im.resize((960,540),Image.Resampling.LANCZOS)
            im.info.clear()
            im.save(folder/filename)
    files = {p.name:r.asset(p)['sha256'] for p in folder.iterdir()}
    r.write(folder/'observations.json', dict(reviewer='',views={
        k:{q:dict(status='PENDING', evidence='') for q in questions(state)} for k in card['key']}))
    return files


def evaluate(d, state, card):
    folder = d/'cold'
    r.require({p.name for p in folder.iterdir()}==set(card['cold'])|{'observations.json'},
              'Unexpected or missing file in blind packet')
    for name, h in card['cold'].items():
        r.require(r.asset(folder/name)['sha256']==h, 'Changed cold reference: '+name)
    form = r.read(folder/'observations.json')
    r.require({'reviewer','views'} <= set(form) <= {'reviewer','views','soft_notes'}
              and director.words(form['reviewer'])
              and set(form['views'])==set(card['key']), 'Incomplete cold read')
    if 'soft_notes' in form:
        sn = form['soft_notes']
        r.require(isinstance(sn, list) and len(sn) <= 2 and all(isinstance(x, str) for x in sn),
                  'soft_notes must be a list of at most 2 non-blocking strings')
    decisions = {}
    for k, row in form['views'].items():
        r.require(set(row)==set(questions(state)), 'Missing cold checks')
        alerts, seen = {}, set()
        for axis, cell in row.items():
            r.require(set(cell)=={'status','evidence'} and director.words(cell['evidence'])
                      and cell['status'] in ('CLEAR','LOCAL','FAIL','UNCERTAIN'),
                      'Incomplete cold observation: '+axis)
            note = cell['evidence'].strip()
            r.require(note not in seen, 'Give separate evidence for '+axis)
            seen.add(note)
            if cell['status']!='CLEAR':
                alerts[axis]=cell['status']
        if not alerts:
            decisions[k]='CLEAR'
        elif alerts in ({'support':'LOCAL'},{'surface':'LOCAL'}):
            decisions[k]='LOCAL'
        else:
            decisions[k]='HOLD'
    return dict(card=r.digest(card), answers=r.digest(form), decisions=decisions)


def check(d, state, card, ballot):
    result = evaluate(d,state,card)
    r.require(result==r.read(d/'cold.sealed.json'), 'Cold evidence changed after sealing')
    for key, decision in result['decisions'].items():
        view = ballot['views'][key]
        if view['usable']:
            r.require(decision=='CLEAR', 'Cold alert cannot be scored usable')
        if key==str(ballot['best']) and decision!='CLEAR':
            r.require(decision=='LOCAL' and state['mode']!='calibration'
                      and director.words(view.get('repairable')), 'Unresolved cold alert')
    return r.digest(result)


def protected_regions(state, runtime, dest):
    """Locate changes, never infer a defect from colour distance alone."""
    size=(960,540)
    with Image.open(state['original']['path']) as src, Image.open(runtime) as dst:
        before, after = [im.convert('RGB').resize(size,Image.Resampling.LANCZOS) for im in (src,dst)]
    def coords(box):
        left,top,right,bottom=(round(x*n) for x,n in zip(box,size*2))
        r.require(right>left and bottom>top, 'Region smaller than one runtime pixel')
        return left,top,right,bottom
    mask=Image.new('L',size,255)
    for rect in state['spec']['edit_boxes']:
        left,top,right,bottom=coords(rect)
        mask.paste(0,(left,top,right,bottom))
    delta=ImageChops.difference(before,after)
    def measure(box, protected=False):
        area=mask.crop(box)
        n=area.histogram()[255]
        if protected and not n:
            return None
        patch=delta.crop(box)
        outside=round(sum(ImageStat.Stat(patch,area).mean)/3,3) if n else None
        return dict(box=list(box),protected_pixels=n,scope='protected' if protected else 'full',
                    protected_mae=outside,
                    mae=outside if protected else round(sum(ImageStat.Stat(patch).mean)/3,3))
    # Score by the sum of protected error so a sliver at an edit boundary can't
    # conceal a changed face or hand elsewhere. Include faces independently.
    regions={}
    if state['shot_type']!='pov_headless':
        for person in state['spec']['cast']:
            regions['face/'+person['char']]=measure(coords(person['face_box']))
    for i,rect in enumerate(state['spec'].get('detail_boxes',[]),1):
        regions[f'detail/{i}']=measure(coords(rect))
    tiles=(measure((x,y,x+96,y+90),True) for y in range(0,540,90) for x in range(0,960,96))
    peak=max((t for t in tiles if t),key=lambda t:t['mae']*t['protected_pixels'],default=None)
    r.require(peak,'No protected pixels at runtime dimensions')
    regions['peak']=peak
    board=Image.new('RGB',(900,220*len(regions)),'#242429')
    draw=ImageDraw.Draw(board)
    for i,(key,item) in enumerate(regions.items()):
        box=tuple(item['box'])
        draw.text((8,i*220+3),key+'   BEFORE / AFTER / '+item['scope'].upper()+' ABS DIFF x3',fill='white')
        diff=delta.crop(box)
        if item['scope']=='protected':
            diff=ImageChops.composite(diff, Image.new('RGB',diff.size), mask.crop(box))
        for j,im in enumerate([before.crop(box),after.crop(box),diff.point(lambda x:min(x*3,255))]):
            ratio=min(298/im.width,196/im.height)
            im=im.resize((max(1,round(im.width*ratio)),max(1,round(im.height*ratio))),Image.Resampling.NEAREST)
            board.paste(im,(j*300+(300-im.width)//2,i*220+20))
    board.save(dest)
    return dict(regions=regions, board=r.image(dest))
