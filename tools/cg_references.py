"""R18Hub v2 search and explicit, idempotent project feedback. Local API and CLI."""
import json
import http.client
from urllib.parse import urlencode
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys
import tempfile
from PIL import Image, ImageOps

if __package__:
    from . import cg_recipe as r, cg_direction as director, cg_campaign as campaign
else:
    import cg_recipe as r, cg_direction as director, cg_campaign as campaign

HUB = Path('J:/R18Hub')
PROJECT = 'Eleanor Story Expand'


def call(*args):
    result = subprocess.run([sys.executable,'-B','-X','utf8',*map(str,args)],cwd=HUB,
                            capture_output=True,encoding='utf8',timeout=90)
    r.require(result.returncode==0, result.stderr[-600:] or 'R18Hub failed')
    return json.loads(result.stdout)


def context(spec):
    constraints = spec.get('constraints',{})
    r.require(isinstance(constraints,dict), 'Expected shot constraints object')
    return dict(project=PROJECT,shot_key=spec['event']+'/'+director.slot(spec['slot']),
                constraints=constraints)


def query(spec, **options):
    q = dict(**context(spec),role='full_composition',style='anime_2d',
             profile=spec.get('profile','game_intimate_cg'),**options)
    r.require(q['profile'] in ('game_intimate_cg','game_daily_cg'), 'Invalid game profile')
    q['constraints'] = json.dumps(q['constraints'],ensure_ascii=False)
    # Only metadata shortlist reads use the loopback API. The local CLI checks
    # root containment and hashes the selected file before binding it to a shot.
    if not q.get('with_sha256'):
        conn = http.client.HTTPConnection('127.0.0.1',8765,timeout=12)
        try:
            params = urlencode({k:v for k,v in q.items() if v is not None and v is not False})
            conn.request('GET','/api/refs/search?'+params)
            reply=conn.getresponse()
            if reply.status==200:
                rows=json.load(reply)['items']
                if all('abs_path' in item for item in rows):
                    return rows
        except (OSError,http.client.HTTPException,ValueError,KeyError):
            pass
        finally:
            conn.close()
    args = ['-m','app','ref-search','--json']
    for key,val in q.items():
        if val is not None and val is not False:
            args.append('--'+key.replace('_','-'))
            if val is not True:
                args.append(str(val))
    return call(*args)


def search(spec,tags,layout,pose,angle,limit,landscape,*,focused=False,offset=0,daily_only=False):
    """Fetch independent lanes. Scope, exclusions and work diversity survive widening."""
    r.require(1<=limit<=50 and (tags or pose or angle),'Supply tags, angle or pose and a 1–50 limit')
    r.require(type(offset) is int and 0<=offset<=50000, 'Invalid offset')
    base = dict(layout=layout,min_grade='B',limit=limit,max_per_work=2,
                orientation='landscape' if landscape else None,offset=offset)
    if daily_only:
        base['scene']='daily'
    lanes = {}
    if focused and tags and (pose or angle):
        lanes['joint']=dict(any_tags=tags,pose=pose,angle=angle)
    if tags:
        lanes['tags']=dict(any_tags=tags)
    if pose or angle:
        lanes['structure']=dict(pose=pose,angle=angle)
    if focused:
        # Query independently, interleave in the same order every run.
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs={k:pool.submit(query,spec,**base,**v) for k,v in lanes.items()}
            groups={k:f.result() for k,f in jobs.items()}
    else:
        groups={k:query(spec,**base,**v) for k,v in lanes.items()}
    seen, works = {}, {}
    for i in range(limit):
        for group, rows in groups.items():
            if i>=len(rows):
                continue
            row = rows[i]
            fid, work = row['file_id'],row['work_uid']
            if fid in seen:
                seen[fid]['matched'].append(group)
            elif len(seen)<limit and works.get(work,0)<2 and Path(row['abs_path']).is_file():
                works[work] = works.get(work,0)+1
                seen[fid] = {k:row.get(k) for k in (
                    'file_id','work_uid','work_id','abs_path','width','height','ref_grade',
                    'rank_score','risk_tags','reference_roles','history_notes','orientation',
                    'camera_angle','pose_coarse','face_visibility','flip_safe','rich_meta')}
                seen[fid]['matched'] = [group]
    return dict(**context(spec),candidates=list(seen.values()),counts={k:len(v) for k,v in groups.items()})


def verify_crop(src,pose,info,flip_safe):
    with Image.open(src) as im, Image.open(pose) as target:
        r.require(target.width*9==target.height*16,'Expected a 16:9 crop')
        rect=info.get('crop')
        x,y,u,v = rect if rect is not None else [0,0,im.width,im.height]
        r.require(all(type(n) is int for n in (x,y,u,v)) and 0<=x<u<=im.width and 0<=y<v<=im.height,
                  'Invalid source crop')
        crop = im.crop((x,y,u,v))
        if info.get('mirror'):
            r.require(info['mirror'] is True and flip_safe, 'Unsafe reference flip')
            crop = ImageOps.mirror(crop)
        r.require(crop.size==target.size and crop.convert('RGBA').tobytes()==target.convert('RGBA').tobytes(),
                  'Pose differs from approved source crop')


def validate(spec,folder):
    """Bind the exact reference to the pose by checking the lossless crop pixels."""
    entries = spec.get('hub_refs',{})
    poses = {'a':'pose'}
    if spec.get('pose_b'):
        poses['b']='pose_b'
    r.require(isinstance(entries,dict) and set(entries)<=set(poses) and
              (not entries or spec.get('mode')!='calibration'), 'Unexpected Hub routes')
    bound = {}
    for route,info in entries.items():
        fid = info['file_id']
        r.require(type(fid) is int and fid>0 and director.words(info.get('reason')), 'Missing Hub evidence')
        rows = query(spec,file_id=fid,with_sha256=True)
        r.require(len(rows)==1 and rows[0]['file_id']==fid and rows[0]['work_uid']==info['work_uid'],
                  'Reference unavailable, rejected, already used or replaced')
        row = rows[0]
        src = r.asset(row['abs_path'])
        r.require(row['sha256']==src['sha256']==info['sha256'], 'Source hash mismatch')
        r.require(info.get('crop'), 'Missing Hub crop')
        verify_crop(src['path'],folder/spec[poses[route]],info,row.get('flip_safe',False))
        bound[route] = src
    return bound


def feedback(d,state,route,decision,reason,apply=False):
    spec = state['spec']
    info = spec['hub_refs'][route]
    draft = r.read(d/'draft.request.json')
    r.require(draft['lock']==r.digest(state) and route in draft['jobs'],'Missing original request')
    key = r.read(d/'tournament.json')
    vote = r.read(d/'judge.json')
    r.require(vote['card']==r.digest(key) and key['lock']==r.digest(state),'Changed ballot')
    decision_dir = campaign.outcome_dir(d)
    outcome = decision_dir/'installed.json'
    if not outcome.is_file():
        outcome = decision_dir/'outcome.json'
    elected = None
    if outcome.exists():
        receipt = r.read(outcome)
        if receipt['outcome'] in ('approved','installed'):
            winner = receipt['candidate']
            while winner in ('repair','style'):
                parent = r.read(d/(winner+'.request.json'))['parent']
                r.require(parent in ('a','b') or (winner=='repair' and parent=='style'), 'Invalid parent')
                winner = parent
            elected = winner if state.get('pose_b') else 'a'
    if elected:
        candidate=receipt['candidate']
        r.require(candidate in ('a','b','style','repair'), 'Unknown approved candidate')
        root = d.parent/'cg-reviews'/candidate
        if not (root/'request.json').exists():
            root=d
        sealed=r.read(root/(candidate+'.verified.json'))
        r.require(all(receipt.get(k)==v for k,v in sealed.items()) and
                  sealed['candidate']==candidate and sealed['image']==r.image(d/(candidate+'.png')) and
                  all(r.asset(item['path'])==item for item in sealed['reviews']),
                  'Feedback requires unchanged verification and review evidence')
    if decision=='accepted':
        r.require(elected==route, 'Only record an explicitly approved or installed source')
        decision = {'approved':'adopted','installed':'implemented'}[receipt['outcome']]
    else:
        r.require(route!=elected and decision in ('not_selected','shot_rejected') and
                  director.words(reason) and (outcome.exists() or (d/'stopped.json').exists()),
                  'Require a closed decision and explicit reason for a non-selected source')
    routes = {route} if state.get('pose_b') else set(draft['jobs'])
    flags = [vote['views'][k]['usable'] for k,n in key['key'].items() if n in routes]
    event = dict(**context(spec),composition_reference=dict(file_id=info['file_id'],work_uid=info['work_uid']),
                 outcome=decision,slot=director.slot(spec['slot']),role_used='full_composition',
                 pipeline_version=state['pipeline'])
    if reason and decision=='shot_rejected':
        event['reject_reason']=reason
    if len(routes)==1 and len(flags)==1 and type(flags[0]) is bool:
        event['first_draft_usable']=int(flags[0])
    calls = outputs = 0
    for step in ('draft','style','repair'):
        if not (d/f'{step}.request.json').exists():
            continue
        req = r.read(d/f'{step}.request.json')
        if step!='draft' and campaign.active_branch(d) not in routes:
            continue
        for name in req['jobs']:
            if step=='draft' and name not in routes:
                continue
            calls+=1
            rec = r.read(d/f'{name}.result.json')
            r.require(rec['request']==r.digest(req),'Unbound output receipt')
            outputs+=int(rec['status']=='output')
    event.update(request_count=calls,valid_outputs=outputs)
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp)/'feedback.json'
        r.write(file,event)
        args = ['scripts/ref_feedback.py','--project',PROJECT,'--file',file]
        preview = call(*args)
        if apply:
            r.require(apply==r.digest(event),'Preview feedback first')
            return call(*args,'--apply')
        return dict(event=event,token=r.digest(event),preview=preview)
