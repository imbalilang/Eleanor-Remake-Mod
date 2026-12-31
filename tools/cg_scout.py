"""Composition reference selection. Retrieval is discovery, never visual approval."""
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote
if __package__:
    from . import cg_recipe as r, cg_direction as director, cg_references as hub
else:
    import cg_recipe as r, cg_direction as director, cg_references as hub

DIR = '.cg-refs'
SCHEMA = 'composition-review/1'
SOURCES = ('author_gallery','cloud_gallery','official','artbooks')
EVIDENCE = ('appeal','camera_and_support','silhouette_and_costume','crop_and_gaze',
            'continuity','preserve','replace')
GATES = ('adult_illustration','original_seen','pose_readable','contact_valid',
         'transferable','crop_seen','distinct_shot')


def brief(plan):
    r.require(plan['action'] in ('NEW','REDESIGN'),'Scout only new compositions and redesigns')
    spec=plan['spec']
    return dict(**hub.context(spec),profile=spec.get('profile','game_intimate_cg'),
                cast=[[c['char'],c['outfit']] for c in spec['cast']],
                framing=spec.get('framing'),support=spec.get('support'),
                scene=spec['scene'],shot_type=spec.get('shot_type','intimate'),
                action=plan['action'],reason=spec['director']['reason'],intent=spec['director']['preserve'],
                continuity=spec['continuity'],playback=plan.get('playback'))


def bd2(spec):
    """Join the slot and grade tables. Keep negative examples visible as warnings."""
    index=r.ROOT/'Art/BD2_CG_INDEX.md'
    if not index.is_file():
        return {},{}
    slot=director.slot(spec['slot'])
    event=None
    items,grades={},{}
    link=r'\[([\w-]+)\]\(file:///([^)]+)\)'
    for line in index.read_text(encoding='utf-8-sig').splitlines():
        if not line.startswith('|'):
            continue
        cells=[s.strip() for s in line[1:].removesuffix('|').split('|')]
        if len(cells)==5 and 'CG' in cells[0]:
            found=re.search(r'\x60(\w+)\x60',cells[0])
            if found:
                event=found[1]
            if event==spec['event'] and slot in cells[0]:
                for col in cells[2:]:
                    for ident,path in re.findall(link,col):
                        items['bd2:'+ident]=dict(path=unquote(path))
        if len(cells)==6 and (m:=re.match(link,cells[0])):
            grades['bd2:'+m[1]]=dict(grade=cells[1].split()[0],pose=cells[2],fit=cells[4],
                                     note=cells[5],path=unquote(m[2]))
    return {k:grades.get(k,v) for k,v in items.items()},grades


def crop_hint(width,height):
    if not width or not height:
        return None
    n=min(width//16,height//9)
    return dict(max_size=[16*n,9*n],width_retained=round(16*n/width,3),
                height_retained=round(9*n/height,3))


def template():
    return dict(source='',crop=None,mirror=False,checks=dict.fromkeys(GATES,'UNCERTAIN'),
                evidence=dict.fromkeys(EVIDENCE,''))


def scout(folder,*,author=None,tags=None,pose=None,angle=None,limit=12,landscape=False,offset=0,layout=None,daily_only=False):
    r.require(not folder.resolve().is_relative_to(r.ROOT/'Textures'), 'Use a separate work directory')
    r.require(not (folder/r.LEDGER).exists(),'Cannot change reference search after lock')
    plan=director.plan(folder)
    job=brief(plan)
    spec=plan['spec']
    fixed=author or []
    r.require(len(fixed)<=2 and len(set(fixed))==len(fixed),'One designated source per route')
    where=folder/DIR
    review=where/'review.json'
    if review.exists():
        old=r.read(review)
        r.require(old['brief']==r.digest(job) and old['author']==fixed,
                  'Search intent changed. Use a fresh working directory')
    if fixed:
        r.require(not (tags or pose or angle or offset or landscape or layout or daily_only),
                  'Do not mix author direction and autonomous retrieval')
        inputs={}
        for key in fixed:
            if key.startswith('hub:'):
                rows=hub.query(spec,file_id=int(key[4:]),with_sha256=True)
                r.require(len(rows)==1,'Unavailable designated reference')
                inputs[key]=r.image(rows[0]['abs_path'])
            else:
                inputs[key]=r.image(folder/key)
        result=dict(designated=inputs)
    else:
        r.require(director.words(tags) and (director.words(pose) or director.words(angle)),
                  'Supply scene/action tags and a separate pose or angle')
        layout=layout or ('duo_2girls' if len(spec['cast'])==2 else 'solo_1girl')
        r.require(layout in ('duo_2girls','solo_1girl','couple_1m1f','group'),'Unsupported subject layout')
        params=dict(tags=tags,layout=layout,pose=pose,angle=angle,limit=limit,
                    landscape=landscape,offset=offset,daily_only=daily_only)
        hits,_=bd2(spec)
        try:
            found=hub.search(spec,focused=True,**params)
        except (OSError,subprocess.TimeoutExpired) as exc:
            found=dict(candidates=[],counts={},unavailable=type(exc).__name__)
        for x in found['candidates']:
            x['source']='hub:'+str(x['file_id'])
            x['crop_hint']=crop_hint(x.get('width'),x.get('height'))
        for x in hits.values():
            x['available']=Path(x['path']).is_file()
            x['eligible']=x['available'] and x.get('grade') in ('A','B')
        found['joint_shortlist']=sum('joint' in x['matched'] for x in found['candidates'])
        found['advice']=('Hub unavailable. Check local sources.' if 'unavailable' in found else
                         'Inspect originals and compare framing.' if found['joint_shortlist'] else
                         'No joint match. Review the separate lanes or change one filter.')
        result=dict(query=params,bd2=hits,hub=found)
    packet=dict(schema=SCHEMA,brief=job,**result)
    where.mkdir(exist_ok=True)
    path=where/('pool-'+r.digest(packet)+'.json')
    if not path.exists():
        r.write(path,packet)
    if not review.exists():
        names=['a','b'] if len(fixed)==2 or spec.get('pose_b') else ['a']
        entries={name:template() for name in names}
        for name,key in zip(names,fixed):
            entries[name]['source']=key
        r.write(review,dict(schema=SCHEMA,brief=r.digest(job),author=fixed,reviewer='',
                            sources={} if fixed else dict.fromkeys(SOURCES,''),
                            alternatives=[],only_one_reason='',routes=entries))
    return dict(pool=str(path),review=str(review),**packet)


def shortlist(where,form):
    pool,files,designated={},[],{}
    for path in sorted(where.glob('pool-*.json')):
        data=r.read(path)
        r.require(path.stem=='pool-'+r.digest(data) and data['schema']==SCHEMA
                  and r.digest(data['brief'])==form['brief'], 'Search packet changed')
        files.append(r.asset(path))
        r.require(bool(form['author'])==('designated' in data),'Changed source mode')
        if form['author']:
            r.require(data['designated']==(designated or data['designated']),'Author source changed')
            designated=data['designated']
        else:
            pool.update({x['source']:x for x in data['hub']['candidates']})
    r.require(files,'Missing retrieval evidence')
    return pool,files,designated


def decision(folder,spec,plan):
    if spec.get('mode')=='calibration':
        return None
    where=folder/DIR
    review=where/'review.json'
    r.require(review.is_file(),'Run ref-scout and inspect the originals before lock')
    form=r.read(review)
    job=brief(dict(plan,spec=spec))
    r.require(form['schema']==SCHEMA and form['brief']==r.digest(job) and
              director.words(form['reviewer']), 'Missing reviewer or stale reference brief')
    routes=form['routes']
    r.require(set(routes)==({'a','b'} if spec.get('pose_b') else {'a'}),
              'Each distinct pose requires its own review')
    fixed=form['author']
    pool,files,designated=shortlist(where,form)
    chosen=[routes[name]['source'] for name in sorted(routes)]
    r.require(all(director.words(x) for x in chosen) and len(set(chosen))==len(chosen),
              'Choose one distinct composition per route')
    if fixed:
        r.require(fixed==chosen and set(fixed)==set(designated),'Author source changed')
    else:
        r.require(all(director.words(form['sources'].get(k)) for k in SOURCES),
                  'Document gallery, official and artbook coverage or concrete availability limits')
        alternatives=form['alternatives']
        r.require(alternatives or len(routes)==2 or director.words(form['only_one_reason']),
                  'Compare alternatives or explain a sparse result')
        seen=set(chosen)
        for item in alternatives:
            key=item['source']
            r.require(director.words(key) and key not in seen and
                      item['decision'] in ('RESERVE','DETAIL','REJECT') and director.words(item['reason']),
                      'Invalid or duplicate alternative')
            if key.startswith('hub:'):
                r.require(key in pool,'Unknown Hub alternative')
            seen.add(key)
    _,grades=bd2(spec)
    bound={}
    hub_entries=spec.get('hub_refs',{})
    pose_hashes=set()
    for branch,item in routes.items():
        source=item['source']
        r.require(type(item.get('mirror',False)) is bool,'Expected a boolean flip flag')
        r.require(all(item['checks'].get(k)=='PASS' for k in GATES),
                  'Unresolved eligibility, anatomy, contact, transfer, crop or continuity')
        r.require(all(director.words(item['evidence'].get(k)) for k in EVIDENCE),
                  'Missing visual evidence for '+branch)
        pose=folder/spec['pose' if branch=='a' else 'pose_b']
        pose_hash=r.asset(pose)['sha256']
        r.require(pose_hash not in pose_hashes,'Identical poses should use a shared route')
        pose_hashes.add(pose_hash)
        if spec.get('original'):
            r.require(pose_hash!=r.asset(r.ROOT/spec['original'])['sha256'],
                      'Installed asset cannot be Image 1')
        if source.startswith('hub:'):
            ref=hub_entries.get(branch)
            r.require(ref and source=='hub:'+str(ref['file_id']), 'Hub ID must match the reviewed route')
            if fixed:
                r.require(designated[source]['sha256']==ref['sha256'],'Designated Hub original changed')
            else:
                r.require(source in pool and pool[source]['work_uid']==ref['work_uid'],
                          'Hub winner is not from this search')
            r.require(item.get('crop') in (None,ref['crop']) and
                      item.get('mirror',False)==ref.get('mirror',False),'Inconsistent Hub crop or flip')
        else:
            r.require(branch not in hub_entries,'Do not mix local and Hub provenance')
            path=folder/source
            if source.startswith('bd2:'):
                r.require(source in grades and grades[source]['grade'] in ('A','B'),
                          'Use only an A/B full composition from the project index')
                path=Path(grades[source]['path'])
            file=r.image(path)
            original=Path(file['path'])
            r.require(not original.is_relative_to(r.ROOT/'Textures'), 'Installed asset cannot be Image 1')
            if fixed:
                r.require(designated[source]==file,'Author original changed')
            else:
                indexed=next((v for v in grades.values() if original==Path(v['path'])),None)
                r.require(not indexed or indexed['grade'] in ('A','B'), 'Excluded indexed reference')
                r.require(all(original!=Path(x['abs_path']) for x in pool.values()),
                          'Use the retrieved Hub ID, not a local path')
            hub.verify_crop(original,pose,item,True)
            bound[branch]=file
    return dict(schema=SCHEMA,review=r.asset(review),pools=files,originals=bound,
                sources=chosen,reviewer=form['reviewer'],evidence=routes)


def recheck(selection):
    for ref in [selection['review'],*selection['pools'],*selection['originals'].values()]:
        r.require(r.asset(ref['path'])==ref,'Reference source or decision changed after lock')
