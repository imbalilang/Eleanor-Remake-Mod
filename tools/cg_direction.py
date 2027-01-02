"""Decisions and evidence kept out of generation prompts. No provider calls."""
import json
from pathlib import Path
import re

if __package__:
    from . import cg_recipe as r
else:
    import cg_recipe as r

MODES = {'NEW':'new', 'REDESIGN':'redesign', 'LOCAL_FIX':'calibration', 'CALIBRATE':'calibration'}
AXES = 'identity expression anatomy composition costume rendering performance'.split()
REDESIGN_AXES = 'identity expression composition costume space rendering'.split()


def validate_upgrade(row, *, eligible=True):
    r.require(set(row)==set(REDESIGN_AXES),'Compare all six axes with the incumbent')
    for axis,cell in row.items():
        r.require(words(cell.get('evidence')) and cell.get('change') in ('SAME','BETTER','WORSE','UNCERTAIN'),
                  'Missing comparison: '+axis)
        if eligible:
            r.require(cell['change'] in ('SAME','BETTER'),'Regression vs incumbent: '+axis)
    if eligible:
        r.require(any(x['change']=='BETTER' for x in row.values()),'No improvement over incumbent')


def upgrade_form():
    return {k:dict(change='UNCERTAIN',evidence='') for k in REDESIGN_AXES}


CONTINUITY = {'costume','props','space','light','performance'}
QUESTIONS = ('visible_issue','source_check','benefit','risk')


def words(x):
    return isinstance(x,str) and bool(x.strip())


def slot(value):
    m = re.fullmatch(r'(?:CG)?([0-9]{1,2})',str(value),re.I)
    r.require(m and int(m[1]),'Expected a numbered shot, e.g. 02 or CG02')
    return f'CG{int(m[1]):02d}'


def decision(spec):
    info = spec['director']
    action = info['action']
    r.require(words(info.get('reason')) and action in {*MODES,'KEEP','RESELECT'},
              'Choose a disposition and state why')
    if action in MODES:
        r.require(spec.get('mode','new') == MODES[action], 'Disposition does not match production mode')
        r.require(words(info.get('preserve')), 'State what makes this shot work')
        if MODES[action]=='calibration':
            challenge(info['challenge'])
    return action


def challenge(form):
    r.require(form.get('decision')=='FIX' and form.get('axis') in AXES and
              all(words(form.get(k)) for k in QUESTIONS),
              'Only FIX with evidence of visible issue, source, benefit, risk and target axis permits an edit')
    return form['axis']


def plan(folder):
    raw = r.read(folder/'shot.json')
    action = decision(raw)
    if action not in MODES:
        return dict(action=action, dispatchable=False, reason=raw['director']['reason'])
    spec = dict(raw)
    key = slot(spec['slot'])
    event = spec['event']
    r.require(re.fullmatch('[A-Za-z0-9_-]+',event), 'Use the project event key')
    r.require(event!='harem_bath','Use the registered event dual_night_bath')
    shared = r.ROOT/'Art/cg-chapters'/(event+'.json')
    chapter = folder/spec['chapter'] if spec.get('chapter') else shared
    record = dict(action=action,dispatchable=True,shot_sha=r.digest(raw),spec=spec)
    if not chapter.is_file():
        r.require(not spec.get('chapter') and words(spec.get('standalone_reason')),
                  'Provide a shared chapter plan or explain why the shot stands alone')
        return record
    r.require(not shared.is_file() or chapter.resolve()==shared.resolve(), 'Use the registered chapter plan')
    data = r.read(chapter)
    shots, paths = data['shots'], data['paths']
    kind = data['kind']
    r.require(data['event']==event and kind in ('sequence','montage','exclusive')
              and key in shots and isinstance(paths,list) and paths, 'Invalid chapter or slot')
    r.require((kind=='exclusive' and len(paths)>1) or (kind!='exclusive' and len(paths)==1),
              'Use separate playback paths for exclusive branches')
    r.require(all(isinstance(p,list) and p and len(p)==len(set(p)) for p in paths)
              and set().union(*map(set,paths))==set(shots)
              and len(set(map(tuple,paths)))==len(paths), 'Missing, duplicate or unknown playback slot')
    r.require(all(slot(k)==k and words(v.get('beat')) for k,v in shots.items()),
              'Define each shot and its distinct beat')
    current = shots[key]
    relevant = [p for p in paths if key in p]
    order = list(dict.fromkeys(s for p in relevant for s in p if s!=key))
    peers = [shots[s]['image'] for s in order if shots[s].get('image')]
    r.require(len(peers)==len(set(peers)), 'Repeated chapter image')
    r.require('chapter_prev' not in spec and 'continuity' not in spec,
              'Chapter supplies continuity and peer images, remove duplicate shot fields')
    if current.get('image') and (r.ROOT/current['image']).is_file():
        r.require(spec.get('original'), 'Existing shot needs a redesign or calibration, not new')
    if current.get('image') and spec.get('original'):
        r.require((r.ROOT/current['image']).resolve()==(r.ROOT/spec['original']).resolve(),
                  'Installed target does not match chapter slot')
    if current.get('cast'):
        r.require(sorted(x['char'] for x in spec['cast'])==sorted(current['cast']), 'Wrong cast for this branch')
    shared_facts = data['continuity']
    changes = current.get('changes',{})
    r.require(set(shared_facts)==CONTINUITY and set(changes)<=CONTINUITY and
              all(words(x) for x in shared_facts.values()),'Invalid continuity inheritance')
    spec.update(continuity={**shared_facts,**changes}, chapter_prev=peers)
    if not peers:
        spec['standalone_reason']='No available peer images on this playback path'
    record.update(chapter=r.asset(chapter), playback=dict(kind=kind,paths=relevant,
                  beats={s:shots[s]['beat'] for s in [key,*order]}))
    return record


def comparison(base, axis, target):
    r.require(axis in AXES and words(target), 'Incomplete comparison target')
    return dict(base=base,axis=axis,target=target)


def review_form(audit):
    return {key:{k:dict(change='UNCERTAIN',evidence='') for k in AXES}
            for key in audit.get('comparisons',{})}


def no_regression(audit, form):
    comparisons = audit.get('comparisons',{})
    answers = form.get('comparisons',{})
    r.require(set(answers)==set(comparisons), 'Missing baseline comparison')
    for name, target in comparisons.items():
        row = answers[name]
        r.require(set(row)==set(AXES), 'Incomplete protected axes')
        for k in AXES:
            v = row[k]
            r.require(words(v.get('evidence')) and v['change'] in ('SAME','BETTER'),
                      f'Unresolved regression vs {name}: {k}')
        r.require(row[target['axis']]['change']=='BETTER', 'Edit must improve target vs '+name)
    if audit.get('playback'):
        r.require(words(form.get('playback_note')), 'Check the shot in playback order')
    if 'protection' in audit:
        regions=form.get('protected_regions',{})
        r.require(set(regions)==set(audit['protection']['regions']), 'Missing protected region')
        for key, cell in regions.items():
            r.require(cell.get('status')=='PASS' and words(cell.get('evidence')),
                      'Unresolved protected region: '+key)


def chapter_check():
    """Check registered shot IDs against the current entry point, cuts and album."""
    def source(name):
        return (r.ROOT/'src'/name).read_text(encoding='utf-8-sig')
    first=dict(re.findall(r'\{"(\w+)", "(er_event_\w+)"\}',source('ChapterVisits.cs')))
    album=source('CgAlbum.cs')
    scripts=source('ChapterScripts.g.cs')
    blocks={s.split('"',1)[0]:s for s in scripts.split('new CgChapter("')[1:]}
    summary={}
    for file in sorted((r.ROOT/'Art/cg-chapters').glob('*.json')):
        data=r.read(file)
        event=file.stem
        r.require(data['event']==event, 'Invalid chapter filename')
        cuts=re.findall(r'切图\s+(er_event_\w+)',blocks[event])
        entry=re.search(r'Chapter\("'+re.escape(event)+r'"([^)]*)\)',album)
        r.require(entry and re.findall(r'"(er_event_\w+)"',entry[1])==cuts, 'Album cut mismatch: '+event)
        ids=[first[event],*cuts]
        shots=data['shots']
        expected={slot(i):f'Textures/Items/{key}.png' for i,key in enumerate(ids,1)}
        r.require({k:v['image'] for k,v in shots.items()}==expected and
                  all((r.ROOT/p).is_file() for p in expected.values()),'Runtime mismatch: '+event)
        branches=blocks[event].split('new CgChoice(')[1:]
        paths=[[slot(1)]+[slot(ids.index(cut)+1) for cut in re.findall(r'切图\s+(er_event_\w+)',branch)]
               for branch in branches] or [list(expected)]
        r.require(paths==data['paths'],'Branch path mismatch: '+event)
        summary[event]=len(ids)
    r.require(summary,'Missing chapter plans')
    return dict(chapters=len(summary),shots=sum(summary.values()),events=summary)


def asset_impact(target=''):
    """Cross-event dependency graph & downstream impact scanner (migrated from story_state_facts DAG discipline)."""
    pack = r.read(r.PACK)
    chapters_dir = r.ROOT/'Art/cg-chapters'
    chapters = {}
    image_usage = {}
    dangling = []
    for f in sorted(chapters_dir.glob('*.json')):
        data = r.read(f)
        ev = data['event']
        chapters[ev] = data
        for skey, sinfo in data.get('shots', {}).items():
            img = sinfo.get('image', '')
            if img:
                image_usage.setdefault(img, []).append(f'{ev}:{skey}')
                if not (r.ROOT/img).is_file():
                    dangling.append(dict(kind='chapter_image', ref=f'{ev}:{skey}', path=img))
    duplicate_frames = {img: refs for img, refs in image_usage.items() if len(refs) > 1}

    # Check pack asset paths for dangling references
    pack_refs = {}
    for ck, cd in (pack.get('characters') or {}).items():
        for fld in ('hd_face_master', 'facial_expression_sheet', 'body_master'):
            p = cd.get(fld)
            if p:
                pack_refs.setdefault(p, []).append(f'char:{ck}.{fld}')
                if not (r.ROOT/p).is_file():
                    dangling.append(dict(kind='pack_char', ref=f'char:{ck}.{fld}', path=p))
    for ok, od in (pack.get('outfit_masters') or {}).items():
        for fld in ('design_master', 'fullbody_standing', 'bodysuit_ref'):
            p = od.get(fld)
            if p:
                pack_refs.setdefault(p, []).append(f'outfit:{ok}.{fld}')
                if not (r.ROOT/p).is_file():
                    dangling.append(dict(kind='pack_outfit', ref=f'outfit:{ok}.{fld}', path=p))
    for sk, sp in ((pack.get('world_contract') or {}).get('scene_refs') or {}).items():
        if sp:
            pack_refs.setdefault(sp, []).append(f'scene:{sk}')
            if not (r.ROOT/sp).is_file():
                dangling.append(dict(kind='pack_scene', ref=f'scene:{sk}', path=sp))
    sm = (pack.get('style_master') or {}).get('master_image')
    if sm:
        pack_refs.setdefault(sm, []).append('style:master_image')
        if not (r.ROOT/sm).is_file():
            dangling.append(dict(kind='pack_style', ref='style:master_image', path=sm))

    # Optional query impact for a specific asset path, character key, outfit key, scene key, or event key
    q = str(target or '').strip()
    impacted = []
    if q:
        q_norm = q.replace('\\', '/')
        if q in chapters:
            data = chapters[q]
            impacted.append(dict(type='event', event=q, paths=data.get('paths', []),
                                 shots={k: v.get('image') for k, v in data.get('shots', {}).items()}))
        for img, refs in image_usage.items():
            if q_norm in img or Path(img).stem == q_norm:
                impacted.append(dict(type='chapter_frame', image=img, slots=refs,
                                     sync_files=['src/ChapterVisits.cs', 'src/CgAlbum.cs', 'src/ChapterScripts.g.cs',
                                                 'Art/cg-chapters/*.json', 'Localization/*.csv']))
        for p, owners in pack_refs.items():
            if q_norm in p or any(q_norm == o.split(':', 1)[1].split('.', 1)[0] for o in owners):
                impacted.append(dict(type='pack_authority', path=p, owners=owners))
        # Also scan active unlocked/locked v3 shot.json files under Art/
        for sj in sorted((r.ROOT/'Art').glob('*/shot.json')):
            try:
                spec = r.read(sj)
            except Exception:
                continue
            blob = json.dumps(spec, ensure_ascii=False)
            if q_norm in blob:
                impacted.append(dict(type='shot_workspace', folder=sj.parent.relative_to(r.ROOT).as_posix(),
                                     event=spec.get('event'), slot=spec.get('slot'), locked=(sj.parent/'cg-gate/lock.json').is_file()))

    return dict(
        chapters=len(chapters),
        tracked_frames=len(image_usage),
        duplicate_frames=duplicate_frames,
        dangling_assets=dangling,
        query=q or None,
        impacted=impacted,
    )


def sync_check():
    """Compare only shipped files, ignoring CRLF, caches and machine-local extras."""
    local = Path.home()/'.agents/skills/game-art-pipeline'
    missing, changed = [], []
    for path in sorted(r.SKILL.rglob('*')):
        if not path.is_file() or path.suffix not in ('.md','.py','.yaml','.json'):
            continue
        rel = path.relative_to(r.SKILL)
        other = local/rel
        if not other.is_file():
            missing.append(rel.as_posix())
        elif other.read_bytes().replace(b'\r\n',b'\n')!=path.read_bytes().replace(b'\r\n',b'\n'):
            changed.append(rel.as_posix())
    ver = re.search(r'(?m)^  version: (\S+)',(r.SKILL/'SKILL.md').read_text(encoding='utf8'))
    r.require(ver and 'v'+ver[1]==r.VERSION, 'Project skill and gate versions differ')
    lock_ok, lock_errs = True, []
    lock_script = r.SKILL/'scripts/art_surface_lock.py'
    if lock_script.is_file() and (r.SKILL/'resources/art_surface_lock.json').is_file():
        import importlib.util
        spec_mod = importlib.util.spec_from_file_location('_art_surface_lock', lock_script)
        mod = importlib.util.module_from_spec(spec_mod)
        spec_mod.loader.exec_module(mod)
        lock_ok, lock_errs = mod.verify_art_surface_lock()
    return dict(pipeline=r.VERSION, project_authoritative=True, synced=not (missing or changed),
                missing=missing,changed=changed, surface_lock_ok=lock_ok, surface_lock_errors=lock_errs)
