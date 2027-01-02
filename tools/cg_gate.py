"""Project CG gate v3.0.0. Only dispatch contacts paid providers."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time

from PIL import Image, ImageFilter

if __package__:
    from . import cg_recipe as recipe, cg_review as qa, cg_legacy_gate as legacy, cg_campaign as campaign
    from . import cg_direction as director, cg_references as hub, cg_scout as scout
    from . import cg_prompt_gate as prompt_gate, cg_diagnostics as diagnostics, cg_adversarial_qa as adv_qa
    from .cg_recipe import LEDGER, VERSION, ROOT, OPENAI, GROK, SEED, HUNYUAN, asset, image, digest, read, write, require
else:
    import cg_recipe as recipe, cg_review as qa, cg_legacy_gate as legacy, cg_campaign as campaign
    import cg_direction as director, cg_references as hub, cg_scout as scout
    import cg_prompt_gate as prompt_gate, cg_diagnostics as diagnostics, cg_adversarial_qa as adv_qa
    from cg_recipe import LEDGER, VERSION, ROOT, OPENAI, GROK, SEED, HUNYUAN, asset, image, digest, read, write, require

ROUTER = Path.home()/'.agents/skills/openrouter-image-gen/scripts/openrouter_image.mjs'
CCODEZH_CLI = Path.home()/'.agents/skills/codexzh-image/scripts/image.mjs'
CCODEZH_OPENAI_MODEL = 'gpt-image-2.6-1k'
CCODEZH_DEFAULT_BASE_URL = 'https://api.ccodezh.com/v1'
OPENAI_CHANNELS = ('openrouter', 'ccodezh')
DRAFTS = ('a', 'b')
STEPS = ('draft', 'style', 'repair')
CANDIDATES = (*DRAFTS, 'style', 'repair')
OPTIONS = {
    OPENAI: {'quality': 'high'},
    GROK: {'resolution': '1K', 'quality': 'medium'},
    SEED: {'resolution': '1.5K'},
    HUNYUAN: {'resolution': '1K'},
}
ESTIMATED_COST_USD = {
    OPENAI: 0.08,
    CCODEZH_OPENAI_MODEL: 0.08,
    GROK: 0.04,
    SEED: 0.05,
    HUNYUAN: 0.03,
    'imagegen': 0.08,
}


def _resolve_openai_channel(openai_channel: str = '') -> str:
    ch = (openai_channel or os.environ.get('CG_OPENAI_CHANNEL', '') or 'openrouter').strip().lower()
    require(ch in OPENAI_CHANNELS, f'Unsupported openai channel {ch!r}; expected one of {OPENAI_CHANNELS}')
    return ch


def _ccodezh_subprocess_env(key_file: str = '') -> dict:
    """Resolve api.ccodezh.com credentials into a child-only env dict without logging secrets."""
    kf = (key_file or os.environ.get('CCODEZH_IMAGE_KEY_FILE', '')).strip()
    base_url, api_key = '', ''
    if kf:
        p = Path(kf)
        require(p.is_file(), f'ccodezh key file not found: {p}')
        base_url, api_key = adv_qa._load_key_file(p)
    base_url = (base_url or os.environ.get('CCODEZH_API_BASE_URL', '') or os.environ.get('CODEXZH_API_BASE_URL', '') or CCODEZH_DEFAULT_BASE_URL).strip().rstrip('/')
    if not base_url.endswith('/v1'):
        base_url += '/v1'
    api_key = (api_key or os.environ.get('CCODEZH_API_KEY', '') or os.environ.get('CODEXZH_API_KEY', '')).strip()
    require(bool(api_key), 'Missing ccodezh image API key (pass --ccodezh-key-file or set CCODEZH_IMAGE_KEY_FILE / CCODEZH_API_KEY)')
    env = dict(os.environ)
    env['CODEXZH_API_BASE_URL'] = base_url
    env['CODEXZH_API_KEY'] = api_key
    return env


def _is_hunyuan_ledger_image(path: Path) -> bool:
    """Detect whether a reference image originates from a prior Hunyuan generation receipt."""
    try:
        p = Path(path).resolve()
    except OSError:
        return False
    receipt = p.parent / f'{p.stem}.result.json'
    if receipt.is_file():
        try:
            rec = read(receipt)
            return rec.get('model') == HUNYUAN
        except Exception:
            return False
    return False


def _estimate_request_bytes(refs, prompt: str) -> int:
    return sum(4 * ((Path(ref['path']).stat().st_size + 2) // 3) for ref in refs) + len(json.dumps(prompt)) + 4096


def input_review(folder, state, *, prepare=False):
    """Inspect actual attachment strips before sealing them. Never alter caller sources."""
    names=['identity','costume']+(['scene'] if len(state['refs'])==4 else [])
    binding=dict(spec=digest(state['spec']),prompt=state['prompt'],
                 sheets={name:ref['sha256'] for name,ref in zip(names,state['refs'][1:])},
                 poses=[x['sha256'] for x in (state['refs'][0],state.get('pose_b')) if x])
    dest=folder/scout.DIR/('inputs-'+digest(binding)[:16])
    card=dest/'inspection.json'
    if prepare:
        dest.mkdir(parents=True,exist_ok=True)
        if not card.exists():
            for name,ref in zip(names,state['refs'][1:]):
                shutil.copyfile(ref['path'],dest/(name+'.png'))
            write(card,dict(binding=binding,reviewer='',checks={
                name:dict(keep='',exclude='',status='UNCERTAIN') for name in names}))
        return dict(inspection=str(card),sheets=[str(dest/(n+'.png')) for n in names],
                    prompt=state['prompt'],words=len(state['prompt'].split()))
    require(card.is_file(),'Run ref-check and inspect the actual reference sheets before lock')
    form=read(card)
    require(form['binding']==binding and director.words(form['reviewer'])
            and set(form['checks'])==set(names),'Stale or incomplete input review')
    for name,row in form['checks'].items():
        require(row['status']=='PASS' and director.words(row['keep']) and director.words(row['exclude'])
                and image(dest/(name+'.png'))['sha256']==binding['sheets'][name],
                'Check scope and contamination in '+name)
    return asset(card)


def reference_check(folder):
    require(not (folder/LEDGER).exists() and not folder.resolve().is_relative_to(recipe.ROOT/'Textures'),
            'Use an unlocked working folder')
    plan=director.plan(folder)
    require(plan['dispatchable'],'No production for KEEP or RESELECT')
    spec=plan.pop('spec')
    data=dict(composition=scout.decision(folder,spec,plan),hub_sources=hub.validate(spec,folder))
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        state=recipe.prepare_inputs(folder,Path(tmp),spec)
        pack = read(state.get('wardrobe_pack', recipe.PACK))
        face_tiles = []
        if len(spec.get('cast', [])) >= 2:
            for p in spec['cast']:
                c = pack['characters'][p['char']]
                fsrc = ROOT / c['hd_face_master']
                if fsrc.is_file():
                    face_tiles.append((p['char'], recipe.crop(fsrc, c['master_face_crop_norm'])))
        gate_res = prompt_gate.evaluate_spec_and_prompt(spec, state['prompt'], face_tiles=face_tiles, route=state.get('route', ''), pack=pack)
        require(gate_res['passed'], prompt_gate.format_report(gate_res))
        data['prompt_gate'] = gate_res
        if state['mode']!='calibration':
            data.update(input_review(folder,state,prepare=True))
    return data


def lock(folder):
    folder = folder.resolve(strict=True)
    dest = folder/LEDGER
    require(not dest.exists(), 'Existing ledger, cannot relock')
    sync = director.sync_check()
    if not sync['synced']:
        print('Local skill differs. Using the authoritative project copy. Run sync-check.',file=sys.stderr)
    require(not folder.is_relative_to(ROOT/'Textures'), 'Use a separate work directory')
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        stage = Path(tmp)/'inputs'
        stage.mkdir()
        plan = director.plan(folder)
        require(plan['dispatchable'], 'No production for KEEP or RESELECT')
        spec=plan.pop('spec')
        composition=scout.decision(folder,spec,plan)
        sources=hub.validate(spec,folder)
        state = recipe.prepare_inputs(folder, stage, spec)
        state.update(plan=plan,composition=composition,hub_sources=sources,
                     cold_read=campaign.cold.SCHEMA)
        campaign.cold.facts(state)  # Validate peer facts before any paid dispatch.
        if state['mode']!='calibration':
            state['sources'].append(input_review(folder,state))
        if state['mode']=='calibration':
            state.update(route='builtin_calibration', models=['imagegen'])
        measured = []
        for name in (DRAFTS if state['pose_b'] else ('a',)):
            route = recipe.branch(state,name)
            recipe.preflight(route, route['refs'], route['prompt'])
            params = ['stage0-check','--refs',route['refs'][0]['path'],'--shot-type',route['shot_type'],
                      '--people',len(state['spec']['cast'])]
            if state['mode']=='redesign':
                params.extend(['--orig-cg',state['original']['path']])
            if state['spec'].get('tilt_reason','').strip():
                params.append('--allow-tilt')
            recipe.run_script('build_tournament_strip.py', *params)
            metrics, = qa.board(route, route['refs'][0], stage, 'pose' if name=='a' else 'pose_b', initial=True)
            qa.check_metrics(route, read(Path(metrics['path'])), initial=True)
            measured.append(metrics)
        state['measurement'] = measured[0]
        state['measurements'] = measured
        for ref in [*state['refs'][1:], *measured]:
            if Path(ref['path']).parent == stage:
                ref['path'] = (dest/Path(ref['path']).name).as_posix()
        write(stage/'lock.json', state)
        stage.rename(dest)
    return state


def checked(folder, *, historical=False):
    state = read(folder/LEDGER/'lock.json')
    require(state.get('pipeline') == VERSION or (historical and state.get('pipeline') in (recipe.PREVIOUS,'v2.6')),
            'Legacy ledger is read-only. Start a new v3 shot.')
    if state['pipeline']==VERSION:
        plan = director.plan(folder)
        require(plan.pop('spec') == state['spec'] and plan==state['plan'], 'Shot or chapter changed after lock')
        if state.get('composition'):
            scout.recheck(state['composition'])
        for src in state['hub_sources'].values():
            require(asset(src['path'])==src, 'Hub source changed')
    else:
        require(state['spec'] == read(folder/'shot.json'), 'Shot changed after lock')
    for ref in [*state['refs'], *state['sources'], *state['previous'], *state.get('measurements',[state['measurement']]), state.get('pose_b'), state.get('original')]:
        if not ref:
            continue
        if (state['pipeline']==recipe.PREVIOUS and Path(ref['path'])==recipe.PACK
                and asset(recipe.PACK)!=ref):
            snapshot = recipe.SKILL/'packs/history'/(ref['sha256']+'.json')
            require(snapshot.is_file() and asset(snapshot)['sha256']==ref['sha256'], 'Missing exact historical pack')
            continue
        require(asset(ref['path']) == ref, 'Locked input changed: '+ref['path'])
    return state


def request(d, state, step):
    row = read(d/f'{step}.request.json')
    require(row['lock'] == digest(state) and row['step'] == step, 'Request mismatch')
    return row


def output(d, state, name):
    require(name in CANDIDATES, 'Unknown candidate')
    step = 'draft' if name in DRAFTS else name
    row = request(d, state, step)
    result = read(d/f'{name}.result.json')
    if name=='repair' and state['pipeline'] in (VERSION,recipe.PREVIOUS):
        require(result['inspection'].strip() and result['zoom']==image(d/'patch-zoom.png') and
                result['raw']==image(d/'patch.png'), 'Repair evidence missing or changed')
    expected_channel = (row.get('job_channels') or {}).get(name, row['channel'])
    require(result['request'] == digest(row) and result['model'] == row['jobs'][name]
            and result['options'] == row['options'][name] and result['channel'] == expected_channel
            and result['status'] == 'output', 'Missing valid output')
    ref = image(d/f'{name}.png')
    require(result['image'] == ref, 'Candidate changed')
    if step != 'draft':
        require(row['base'] == output(d, state, row['parent']), 'Parent changed')
    return ref


def triage(d, state, name):
    ref = output(d, state, name)
    file = d/'qa'/f'{name}_metrics.json'
    if not file.exists():
        require(state['pipeline']==VERSION and not (d/'stopped.json').exists(), 'Missing read-only historical triage')
        branch = name if name in DRAFTS else campaign.active_branch(d)
        qa.board(recipe.branch(state,branch), ref, file.parent, name)
    report = read(file)
    require(report['sha256'] == ref['sha256'], 'Stale triage')
    issues=qa.check_metrics(state, report)
    result=asset(file)
    if issues:
        result.update(status='REVIEW_REQUIRED',issues=issues)
    return result


def select(folder, name, score, reason):
    d, state = folder/LEDGER, checked(folder)
    require(not (d/'stopped.json').exists(), 'Stopped round')
    require(name in DRAFTS and 8 <= score <= 10 and reason.strip(), 'Select a draft with H0 >= 8 and evidence')
    elected, judgment = campaign.judge(d,state)
    require(name==elected, 'Selection differs from anonymous comparison')
    form=read(d/'judge.json')
    require(score==form['views'][str(form['best'])]['score'], 'Use the sealed anonymous score')
    row = request(d, state, 'draft')
    for branch in row['jobs']:
        receipt = read(d/f'{branch}.result.json')
        require(receipt['request'] == digest(row), 'Unrelated receipt')
        if receipt['status'] == 'output':
            output(d, state, branch)
    choice = dict(winner=name, judgment=judgment, score=score, reason=reason, triage=triage(d,state,name),
                  image=output(d,state,name))
    write(d/'selection.json', choice)
    return choice


def winner(d, state, *, review_only=False):
    if (d/'stopped.json').exists():
        require(review_only and state['pipeline'] in (VERSION,recipe.PREVIOUS) and
                read(d/'stopped.json')['lock'] == digest(state), 'Stopped round')
    choice = read(d/'selection.json')
    name = choice['winner']
    if state['pipeline'] in (VERSION,recipe.PREVIOUS):
        require(campaign.judge(d,state)==(name,choice['judgment']), 'Changed comparison')
    require(name in DRAFTS and 8 <= choice['score'] <= 10 and choice['reason'].strip()
            and choice['triage'] == triage(d,state,name) and choice['image'] == output(d,state,name),
            'Selection changed')
    if state['pipeline']==VERSION and (d/'promotion.json').exists():
        sealed=read(d/'promotion.json')
        require(sealed==reserve_choice(d,state,choice,sealed['reason']), 'Promotion evidence changed')
        return sealed['winner']
    return name


def reserve_choice(d,state,choice,reason):
    require(state['mode']!='calibration' and reason.strip(),'Explain why the winner failed')
    first=choice['winner']
    card=read(d/'tournament.json')
    form=read(d/'judge.json')
    backup='b' if first=='a' else 'a'
    index=next((k for k,n in card['key'].items() if n==backup),None)
    require(index is not None, 'No second output')
    view=form['views'][index]
    require(view['usable'] and view['score']>=8 and view['verdict']==form['verdict']
            and view['defects']==0, 'Runner-up did not independently qualify')
    audit=checked_audit(d,state,first)
    failures=[]
    for role in ('producer','critic'):
        path=d/f'{first}.{role}.json'
        review=read(path)
        if (review['audit']==digest(audit) and review['reviewer'].strip()
                and any(v['status']=='FAIL' and v['evidence'].strip()
                        for k,v in review['checks'].items() if k in qa.CHECKS)):
            failures.append(asset(path))
    require(failures,'Record a substantiated failed check on the original winner first')
    return dict(winner=backup,reason=reason,score=view['score'],selection=digest(choice),
                failures=failures,triage=triage(d,state,backup),image=output(d,state,backup))


def promote(folder,reason):
    d,state=folder/LEDGER,checked(folder)
    first=winner(d,state)
    require(not any((d/f).exists() for f in ('promotion.json','outcome.json','style.request.json','repair.request.json'))
            and not verified_path(d,first).exists() and not (folder/'cg-reviews'/first/'request.json').exists(),
            'Promote only once, before editing, reassessment or approval')
    result=reserve_choice(d,state,read(d/'selection.json'),reason)
    write(d/'promotion.json',result)
    return result


def repair_inputs(d, state, name, ref, spec):
    audit = checked_audit(d, state, name)
    qa.check_metrics(state, read(Path(audit['files'][0]['path'])), final=True)
    require(spec['audit'] == digest(audit) and spec['sfw'] is True and spec['defects'] == 1
            and spec['area'] in ('hand','shoulder') and spec['evidence'].strip(),
            'Require one documented isolated hand/shoulder issue and a safe crop')
    x,y,size = spec['tile']
    l,t,r,b = spec['mask']
    with Image.open(ref['path']) as src:
        require(all(type(n) is int for n in (x,y,size,l,t,r,b)) and min(x,y) >= 0
                and x+size <= src.width and y+size <= src.height
                and 0 <= l < r <= size and 0 <= t < b <= size
                and 20*(r-l)*(b-t) <= src.width*src.height, 'Mask exceeds tile or 5% pixel limit')
        tile = src.crop((x,y,x+size,y+size))
        path = d/'tile.png'
        tile.save(path)
    area = spec['area']
    prompt = (f'Refine the single visible {area} in this square detail. Preserve its exact gesture, '
              'orientation, point of contact and outline. Make the joint connections anatomically clear '
              'with natural proportions. Match the surrounding warm fine pixel lines, flat colors and lighting. '
              'Keep the camera, framing and every background detail stationary.')
    return [image(path)], prompt


def composite(base, tile, spec, out):
    x,y,size = spec['tile']
    mask = Image.new('L', (size,size))
    mask.paste(255, tuple(spec['mask']))
    soft = mask.filter(ImageFilter.GaussianBlur(3))
    soft.paste(0, mask=mask.point(lambda v: 255-v))
    with Image.open(base) as src, Image.open(tile) as patch:
        require(patch.width == patch.height, 'Expected square patch')
        result = src.convert('RGB')
        result.paste(patch.convert('RGB').resize((size,size), Image.Resampling.LANCZOS), (x,y), soft)
        result.save(out)


def scene_edit(folder, d, state, name):
    """One directed scene correction on a verified redesign, consuming its style slot."""
    require(state['mode']=='redesign' and verified_path(d, name).exists(),
            'Scene edits require a verified redesign')
    base = verify(folder, name, d/f'{name}.png')['image']
    edit = read(folder/'scene_calibration.json')
    require(edit['base_sha256']==base['sha256'] and edit['edit_boxes'] and edit['target'].strip(),
            'Bind the edit to the reviewed master and declare the change')
    for rect in edit['edit_boxes']:
        recipe.box(rect)
    if 'portrait' in edit:
        # A directed portrait correction shares the verified winner's single edit slot.
        require(set(edit)=={'base_sha256','portrait','target','edit_boxes'} and
                len(state['spec']['cast'])==1, 'Expected one matching portrait and scoped edit')
        portrait=(recipe.ROOT/'PortraitsHD'/edit['portrait']).resolve(strict=True)
        outfit=state['spec']['cast'][0]['outfit']
        require(portrait.parent==recipe.ROOT/'PortraitsHD' and
                re.fullmatch('er_expr_'+re.escape(outfit)+r'_[a-z0-9_]+\.png',portrait.name),
                'Use the installed HD expression for this outfit')
        prompt=('Edit Image 1 in place as a finished full-bleed 16:9 visual novel illustration. '
                'Image 2 is the exact character model for facial proportions and costume details only. '
                'Preserve the pose, emotion, camera, contact point, pixel linework, shading, light and background of Image 1. '
                'Keep all changes confined to the specified details. '+edit['target'].strip())
        require(80<=len(prompt.split())<=300, 'Portrait edit must contain 80–300 words')
        return edit,[base,image(portrait)],prompt
    l,t,r,b = edit['scene_box']
    require((r-l)*(b-t)<.5 and all(r<=x or l>=u or b<=y or t>=v
            for x,y,u,v in state['spec']['original_boxes']), 'Crop the setting only')
    scene = recipe.strip(d/'scene-swatch.png',[recipe.crop(state['original']['path'],edit['scene_box'])])
    refs = [base, state['refs'][1], scene, state['style']]
    prompt = ('Edit Image 1 in place. Preserve the exact framing, perspective, face, gaze, smile, '
              'hair silhouette, hand anatomy, finger positions, knees, clothing and accessories of Image 1. '
              'Image 2 confirms identity only. Image 3 supplies the setting only. Match Image 4 only for '
              'surface rendering, never its pose or outfit. Deliver one full-bleed 16:9 illustration. '
              + edit['target'].strip())
    require(80 <= len(prompt.split()) <= 300, 'Scene edit must contain 80–300 words')
    return edit,refs,prompt


def preview(folder, step='draft', *, openai_channel=''):
    state, d = checked(folder), folder/LEDGER
    require(state.get('policy')=='evidence-v1','Older production inputs are read-only. Start a reviewed shot')
    require(step in STEPS and not (d/f'{step}.request.json').exists(), 'Unknown or already reserved step')
    require(not (d/'stopped.json').exists(), 'Stopped round')
    require(state['mode']!='calibration' or step=='draft','One directed edit only')
    row = dict(step=step, lock=digest(state))
    if step == 'draft':
        require(state['mode']=='calibration' or state.get('composition'), 'Run ref-scout and re-lock in a fresh work directory')
        if state.get('hub_sources'):
            require(hub.validate(state['spec'],folder)==state['hub_sources'], 'Hub source no longer eligible')
        refs, prompt = state['refs'], state['prompt']
        jobs = dict(zip(DRAFTS, state['models']))
        if HUNYUAN in jobs.values():
            require(not _is_hunyuan_ledger_image(Path(refs[0]['path'])),
                    'HUNYUAN_RECURSION_BLOCKED: cannot chain a prior Hunyuan image as Image 1 into Hunyuan')
        if state.get('pose_b'):
            row['b_refs'] = recipe.branch(state,'b')['refs']
            recipe.preflight(state,row['b_refs'],prompt)
    else:
        name = winner(d, state)
        challenge = read(folder/f'{step}.review.json')
        axis = director.challenge(challenge)
        parent = name if step=='style' else read(folder/'repair.json')['parent']
        require(parent in (name,'style') and challenge['base_sha256']==output(d,state,parent)['sha256'],
                'Challenge must address the actual parent')
        pending=triage(d,state,parent).get('issues')
        if (d/f'{parent}.audit.json').is_file():
            pending=checked_audit(d,state,parent).get('pose_issues') or pending
        if pending:
            if verified_path(d,parent).exists():
                verify(folder,parent,d/f'{parent}.png')
            else:
                require(parent in DRAFTS and (d/f'{parent}.audit.json').is_file(),
                        'Resolve pose uncertainty with two reviews before editing')
                ballot = read(d/'judge.json')
                views = read(d/'tournament.json')['key']
                repairable_draft = not ballot['views'][next(k for k,v in views.items() if v==parent)]['usable']
                require(repairable_draft, 'Resolve pose uncertainty with two reviews before editing')
                p_audit = checked_audit(d, state, parent)
                p_issues = p_audit.get('pose_issues') or {}
                require(p_issues, 'Resolve pose uncertainty with two reviews before editing')
                p_reviewers, p_answers = [], []
                for role in ('producer', 'critic'):
                    fp = d/f'{parent}.{role}.json'
                    require(fp.is_file(), 'Resolve pose uncertainty with two reviews before editing')
                    fm = read(fp)
                    rv = fm.get('reviewer', '').strip().casefold()
                    require(fm.get('audit') == digest(p_audit) and rv and rv not in p_reviewers,
                            'Resolve pose uncertainty with two reviews before editing')
                    qa.evidence.check_review(p_issues, fm)
                    p_reviewers.append(rv)
                    p_answers.append(fm['pose_review'])
                qa.evidence.agree(*p_answers)
        if step=='repair':
            require(axis=='anatomy', 'A patch only corrects anatomy')
        elif not (folder/'scene_calibration.json').is_file():
            require(axis=='rendering','Style only corrects rendering')
        row['challenge']=challenge
        if step == 'style':
            require(not (d/'repair.request.json').exists(), 'Repair must be last')
            if (folder/'scene_calibration.json').is_file():
                edit, refs, prompt = scene_edit(folder,d,state,name)
                recipe.preflight(state, refs, prompt)
                options = dict(prompt=prompt, referenced_image_paths=[i['path'] for i in refs],
                               transparent_background=False)
                row.update(parent=name,base=refs[0],scene_edit=edit,jobs={'style':'imagegen'},
                           refs=refs,prompt=prompt,aspect='16:9',channel='codex_builtin_imagegen',
                           options={'style':options})
                return dict(token=digest(row), **row)
            refs = [output(d,state,name), state['style']]
            prompt, jobs = recipe.STYLE_PROMPT, {'style': GROK}
        else:
            spec = read(folder/'repair.json')
            require(spec['parent'] in (name, 'style'), 'Repair the winner or its calibration only')
            name = spec['parent']
            refs, prompt = repair_inputs(d, state, name, output(d,state,name), spec)
            row['repair'] = spec
            jobs = {'repair': OPENAI}
        row.update(parent=name, base=output(d,state,name))
        parent_rec = read(d/f'{parent}.result.json')
        if parent_rec.get('model') == HUNYUAN and HUNYUAN in jobs.values():
            raise ValueError('HUNYUAN_RECURSION_BLOCKED: cannot run Hunyuan edit on top of a Hunyuan draft')
    recipe.preflight(state, refs, prompt)
    if step == 'draft' and state['route'] == 'builtin_calibration':
        row.update(jobs=jobs, refs=refs, prompt=prompt, aspect='16:9', channel='codex_builtin_imagegen',
                   options={'a':dict(prompt=prompt, referenced_image_paths=[i['path'] for i in refs],
                                     transparent_background=False)})
        return dict(token=digest(row), **row)
    aspect = '1:1' if step == 'repair' else '16:9'
    oa_ch = _resolve_openai_channel(openai_channel)
    if oa_ch == 'ccodezh' and OPENAI in jobs.values():
        eff_jobs, eff_opts, job_channels = {}, {}, {}
        for k, m in jobs.items():
            if m == OPENAI:
                eff_jobs[k] = CCODEZH_OPENAI_MODEL
                job_channels[k] = 'ccodezh'
                eff_opts[k] = {'size': '1024x1024' if step == 'repair' else '1280x720', 'n': 1}
            else:
                eff_jobs[k] = m
                job_channels[k] = 'openrouter'
                eff_opts[k] = dict(aspect=aspect, retries=0, n=1, **OPTIONS[m])
        unique_ch = set(job_channels.values())
        channel = 'ccodezh' if unique_ch == {'ccodezh'} else 'hybrid'
        row.update(jobs=eff_jobs, refs=refs, prompt=prompt, aspect=aspect, channel=channel,
                   job_channels=job_channels, options=eff_opts)
    else:
        row.update(jobs=jobs, refs=refs, prompt=prompt, aspect=aspect, channel='openrouter',
                   options={k:dict(aspect=aspect, retries=0, n=1, **OPTIONS[m]) for k,m in jobs.items()})
    return dict(token=digest(row), **row)


def prompt_study(folder, other):
    """Compare two locked drafts before dispatch or from actual receipts, without reserving calls."""
    def arm(path):
        state=checked(path,historical=True)
        require(state['mode'] in ('new','redesign'),'Compare complete drafts only')
        d=path/LEDGER
        sent=(d/'draft.request.json').exists()
        row=request(d,state,'draft') if sent else preview(path)
        norm_models = [OPENAI if m == CCODEZH_OPENAI_MODEL else m for m in row['jobs'].values()]
        require(row['prompt']==state['prompt'] and norm_models==state['models'],
                'Draft request diverges from lock')
        controls=dict(shot=list(campaign.campaign(state)[:2]),mode=state['mode'],
                      jobs=row['jobs'],options=row['options'],channel=row['channel'],images={})
        for name in row['jobs']:
            refs=row.get('b_refs',row['refs']) if name=='b' else row['refs']
            require(refs==recipe.branch(state,name)['refs'],'Changed study references')
            controls['images'][name]=[ref['sha256'] for ref in refs]
        return controls,dict(sent=sent,words=len(row['prompt'].split()),prompt=row['prompt'])
    control,first=arm(folder)
    other_control,second=arm(other)
    require(control==other_control,'Keep shot, models, settings and ordered reference pixels identical')
    require(first['prompt']!=second['prompt'],'No prompt change to compare')
    return dict(controls=control,baseline=first,variant=second)


def command(row, name, prompt, dest):
    ch = (row.get('job_channels') or {}).get(name, row['channel'])
    refs = row.get('b_refs',row['refs']) if name=='b' else row['refs']
    if ch == 'ccodezh':
        opts = row['options'][name]
        prompt_text = Path(prompt).read_text(encoding='utf-8')
        cmd = ['node', str(CCODEZH_CLI), 'edit', '--model', row['jobs'][name],
               '--size', str(opts['size']), '--n', str(opts.get('n', 1)),
               '--prompt', prompt_text, '--out', str(dest)]
        for ref in refs:
            cmd += ['--image', ref['path']]
        return cmd
    cmd = ['node', str(ROUTER), 'edit', '--model', row['jobs'][name],
           '--prompt-file', str(prompt), '--out', str(dest)]
    for key, value in row['options'][name].items():
        cmd += ['--'+key, str(value)]
    for ref in refs:
        cmd += ['--ref', ref['path']]
    if os.environ.get('OPENROUTER_NO_PROXY') == '1':
        cmd.append('--no-proxy')
    return cmd


def generate(cmd, *, env=None):
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace', env=env)
    if result.returncode:
        code = re.search(r'\[([A-Z_]{3,})\]', result.stderr)
        if not code:
            code = re.search(r'"code"\s*:\s*"([a-zA-Z0-9_]{3,})"', result.stderr)
        raise ValueError(code.group(1) if code else 'Image CLI failed, exit '+str(result.returncode))


def send(d, row, name, *, ccodezh_env=None):
    model = row['jobs'][name]
    job_channel = (row.get('job_channels') or {}).get(name, row['channel'])
    refs = row.get('b_refs', row['refs']) if name == 'b' else row['refs']
    req_bytes = _estimate_request_bytes(refs, row['prompt'])
    t0 = time.monotonic()
    receipt = dict(request=digest(row), model=model, options=row['options'][name], channel=job_channel,
                   request_bytes=req_bytes, cost_usd=ESTIMATED_COST_USD.get(model))
    out = d/f'{name}.png'
    raw = d/'patch.png' if name == 'repair' else out
    err_code = None
    try:
        require(not raw.exists() and not out.exists(), 'Occupied output path')
        cmd = command(row, name, d/f"{row['step']}.txt", raw)
        if job_channel == 'ccodezh':
            generate(cmd, env=ccodezh_env)
        else:
            generate(cmd)
        receipt['raw'] = image(raw)
        require(receipt['raw']['sha256'] not in {r['sha256'] for r in row['refs']+row.get('b_refs',[])}, 'Input echoed')
        if name == 'repair':
            with Image.open(raw) as im:
                require(im.width==im.height, 'Expected square patch')
            zoom=d/'patch-zoom.png'
            recipe.run_script('build_tournament_strip.py','zoom-tile','--tile',raw,'--out',zoom)
            receipt.update(status='inspect',zoom=image(zoom), latency_ms=int((time.monotonic()-t0)*1000))
            write(d/'repair.pending.json',receipt)
            campaign.settle(d, row['step'], name, status='OUTPUT', latency_ms=receipt['latency_ms'],
                            request_bytes=req_bytes, cost_usd=receipt['cost_usd'])
            return receipt
        with Image.open(out) as im:
            receipt['size'] = list(im.size)
            expected = (
                {(1024,576), (1280,720), (1536,864)} if model == HUNYUAN
                else ({(1280,720)} if model == GROK
                      else ({(1672,941), (1671,941), (1536,864), (1280,720)} if model == CCODEZH_OPENAI_MODEL
                            else {(1536,864)}))
            )
            if name != 'repair':
                require(im.size in expected, f'Wrong native size {im.size}, expected {sorted(expected)}')
        receipt.update(status='output', image=image(out), latency_ms=int((time.monotonic()-t0)*1000))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        err_code = diagnostics.classify_error(str(exc))
        receipt.update(status='error', error=str(exc), error_code=err_code, latency_ms=int((time.monotonic()-t0)*1000))
    write(d/f'{name}.result.json', receipt)
    campaign.settle(d, row['step'], name,
                    status='OUTPUT' if receipt['status'] == 'output' else 'ERROR',
                    error_code=err_code, latency_ms=receipt.get('latency_ms'),
                    request_bytes=req_bytes, cost_usd=receipt.get('cost_usd'))
    return receipt


def finish_patch(folder, evidence):
    d, state = folder/LEDGER, checked(folder)
    row = request(d,state,'repair')
    require(not (d/'stopped.json').exists(), 'Stopped round')
    pending = read(d/'repair.pending.json')
    require(evidence.strip() and pending['request']==digest(row)
            and pending['raw']==image(d/'patch.png') and pending['zoom']==image(d/'patch-zoom.png')
            and row['base']==output(d,state,row['parent']), 'Inspect the unchanged 4x repair tile first')
    require(not (d/'repair.png').exists() and not (d/'repair.result.json').exists(),'Already merged')
    composite(row['base']['path'],d/'patch.png',row['repair'],d/'repair.png')
    pending.update(status='output',inspection=evidence,image=image(d/'repair.png'))
    write(d/'repair.result.json',pending)
    return triage(d,state,'repair')


def finish_builtin(folder, source, step='draft'):
    d, state = folder/LEDGER, checked(folder)
    row = request(d,state,step)
    name = 'style' if step=='style' else 'a'
    receipt = d/f'{name}.result.json'
    require(not receipt.exists() and not (d/'stopped.json').exists(), 'Closed calibration')
    require(row['channel']=='codex_builtin_imagegen', 'Not a built-in edit')
    if step=='style':
        state = scene_state(d,state,row)
    else:
        require(row['refs']==state['refs'] and row['prompt']==state['prompt'], 'Mismatched calibration request')
    info = dict(request=digest(row), model='imagegen', channel=row['channel'], options=row['options'][name])
    if source is None:
        write(receipt, dict(info,status='error'))
        campaign.settle(d, step, name, status='ERROR', error_code='BUILTIN_ERROR', cost_usd=ESTIMATED_COST_USD.get('imagegen'))
        return
    ref = image(source)
    require(ref['sha256'] not in {r['sha256'] for r in row['refs']}, 'Echoed input')
    with Image.open(source) as im:
        size = list(im.size)
    with (d/f'{name}.png').open('xb') as f:
        f.write(Path(source).read_bytes())
    master = image(d/f'{name}.png')
    write(receipt, dict(info,status='output',size=size,raw=ref,image=master))
    campaign.settle(d, step, name, status='OUTPUT', cost_usd=ESTIMATED_COST_USD.get('imagegen'))
    board = d/'scene' if step=='style' else d
    board.mkdir(exist_ok=True)
    campaign.tournament(board,state,{name:master})
    return triage(d,checked(folder),name)


def scene_state(d,state,row):
    # The installed comparison image is replaced before recording the outcome.
    # Bind to the selected, sealed master without reopening that old runtime.
    parent = row['parent']
    require(parent in DRAFTS and parent==campaign.active_branch(d) and
            row['base']==output(d,state,parent)==read(verified_path(d, parent))['image'] and
            row['scene_edit']==read(d.parent/'scene_calibration.json') and
            all(image(r['path'])==r for r in row['refs']), 'Scene edit input changed')
    return dict(state,mode='calibration',original=row['base'],spec=dict(state['spec'],**row['scene_edit']))


def dispatch(folder, step, token, *, openai_channel='', ccodezh_key_file=''):
    row, d = preview(folder, step, openai_channel=openai_channel), folder/LEDGER
    require(row.pop('token') == token, 'Preview changed')
    used_channels = set((row.get('job_channels') or {}).values()) if row.get('job_channels') else {row['channel']}
    if 'openrouter' in used_channels:
        require(ROUTER.is_file() and shutil.which('node'), 'Install openrouter-image-gen and Node')
    ccodezh_env = None
    if 'ccodezh' in used_channels:
        require(CCODEZH_CLI.is_file() and shutil.which('node'), 'Install codexzh-image and Node')
        ccodezh_env = _ccodezh_subprocess_env(ccodezh_key_file)
    for name in row['jobs']:
        require(not (d/f'{name}.png').exists() and not (d/f'{name}.result.json').exists(),
                'Occupied output or receipt path')
    campaign.reserve(d,checked(folder),row)
    write(d/f'{step}.request.json', row)
    (d/f'{step}.txt').write_text(row['prompt'], encoding='utf-8')
    if row['channel'] == 'codex_builtin_imagegen':
        return row['options'][next(iter(row['jobs']))]
    with ThreadPoolExecutor(max_workers=len(row['jobs'])) as pool:
        jobs = {
            name: (pool.submit(send, d, row, name, ccodezh_env=ccodezh_env)
                   if (row.get('job_channels') or {}).get(name, row['channel']) == 'ccodezh'
                   else pool.submit(send, d, row, name))
            for name in row['jobs']
        }
        results = {name:job.result() for name,job in jobs.items()}
    state = checked(folder)
    if step=='draft':
        campaign.tournament(d,state,{k:v['image'] for k,v in results.items() if v['status']=='output'})
    for name, receipt in results.items():
        if receipt['status'] == 'output':
            try:
                receipt['triage'] = triage(d, state, name)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                receipt['qa_error'] = str(exc)
    if any(r.get('status') != 'output' or r.get('qa_error') for r in results.values()):
        pg = prompt_gate.evaluate_spec_and_prompt(state['spec'], state['prompt'], route=state.get('route', ''))
        diagnostics.write_diagnosis(
            d,
            event=state['spec']['event'],
            slot=state['spec']['slot'],
            campaign=state['spec']['campaign'],
            step=step,
            results=results,
            prompt_gate=pg,
        )
    return results


def seal_cold(folder, scene=False):
    state, d=checked(folder),folder/LEDGER
    require(not (d/'stopped.json').exists(), 'Stopped round')
    if scene:
        state=scene_state(d,state,request(d,state,'style'))
        d=d/'scene'
    return campaign.seal_cold(d,state)


def audit_dir(d, name):
    # A closed round can be missing the original draft's final boards.
    # In that case only the separate review workspace receives new files.
    if (d/'stopped.json').exists() and not (d/f'{name}.audit.json').exists():
        return d.parent/'cg-reviews'/name/'boards'
    return d


def comparison_targets(d,state,name):
    if state['pipeline']!=VERSION:
        return {}
    if state['mode']=='calibration':
        spec=state['spec']
        axis=director.challenge(spec['director']['challenge'])
        return {'original':director.comparison(state['original'],axis,spec['target'])}
    if name in DRAFTS:
        return {}
    req=request(d,state,name)
    axis=director.challenge(req['challenge'])
    targets={req['parent']:director.comparison(req['base'],axis,req['challenge']['visible_issue'])}
    if req['parent']=='style':
        # A small patch cannot hide a regression from the preceding full-frame edit.
        targets.update(comparison_targets(d,state,'style'))
    return targets


def form_for(audit,metrics, *, role):
    form = qa.template(digest(audit), 'local_delta' in audit, metrics)
    if role == 'producer':
        form['self_check'] = adv_qa.producer_checklist()
    if audit.get('pose_issues'):
        form['pose_review']=qa.evidence.review_template(audit['pose_issues'])
    if audit.get('incumbent'):
        form['vs_original']=director.upgrade_form()
    if audit.get('comparisons'):
        form['comparisons']=director.review_form(audit)
    if audit.get('playback'):
        form['playback_note']=''
    if 'protection' in audit:
        form['protected_regions']={k:dict(status='UNCERTAIN',evidence='')
                                   for k in audit['protection']['regions']}
    return form


def assessment_context(d,state,name,metrics):
    if not state.get('policy'):
        return {}
    issues=qa.check_metrics(state,metrics,final=True)
    early=triage(d,state,name)
    combined={**{'initial/'+k:v for k,v in early.get('issues',{}).items() if issues.get(k)!=v},
              **{'final/'+k:v for k,v in issues.items()}}
    return dict(pose_issues=combined,triage=early,
                incumbent=state['original'] if state['mode']=='redesign' else None)


def compare(folder, name):
    d, state = folder/LEDGER, checked(folder,historical=True)
    require(state['pipeline']==VERSION or (state['pipeline']==recipe.PREVIOUS and (d/'stopped.json').exists()),
            'Historical comparison requires a closed v2.9.2 round')
    elected = winner(d, state, review_only=True)
    require(name in (elected, 'style','repair'), 'Compare the selected master only')
    ref = output(d,state,name)
    prev = request(d,state,name)['base']['path'] if name not in DRAFTS else None
    dest = audit_dir(d, name)
    dest.mkdir(parents=True, exist_ok=True)
    path = dest/f'{name}.audit.json'
    scene = request(d,state,name) if name=='style' else {}
    if 'scene_edit' in scene:
        edit = scene_state(d,state,scene)
        selected, ballot = campaign.judge(d/'scene',edit)
        require(selected==name, 'Scene edit did not improve the winner')
    if not path.exists():
        route = recipe.branch(state, elected)
        files = qa.board(route, ref, dest/'qa', f'final-{name}', final=True, prev=prev)
        audit = dict(lock=digest(state), image=ref, files=files, peer=state['peer'])
        if 'scene_edit' in scene:
            audit.update(local_delta=campaign.local_delta(edit,files[3]['path']),scene_ballot=ballot)
        elif state['mode']=='calibration':
            audit['local_delta']=campaign.local_delta(state,files[3]['path'])
        if 'local_delta' in audit and state.get('cold_read'):
            audit['protection']=campaign.cold.protected_regions(
                edit if 'scene_edit' in scene else state, files[3]['path'], dest/'qa'/f'{name}-protected.png')
        audit['continuity']=state['spec']['continuity']
        if state['pipeline']==VERSION:
            audit.update(comparisons=comparison_targets(d,state,name),playback=state['plan'].get('playback'),
                         director=state['spec']['director'])
            if (d/'promotion.json').exists():
                audit['promotion']=asset(d/'promotion.json')
        audit.update(assessment_context(d,state,name,read(Path(files[0]['path']))))
        write(path, audit)
    audit = checked_audit(d,state,name)
    signature = digest(audit)
    metrics = read(Path(audit['files'][0]['path']))
    qa.check_metrics(state, metrics, final=True)
    if not (d/'stopped.json').exists():
        for role in ('producer','critic'):
            form = d/f'{name}.{role}.json'
            if not form.exists():
                write(form, form_for(audit,metrics,role=role))
    diagnostics = qa.diagnostics(metrics)
    return dict(audit=signature, pose_issues=audit.get('pose_issues',{}),local_delta=audit.get('local_delta'), continuity=audit['continuity'],
                files=audit['files'], peer=state['peer'], diagnostics=diagnostics,
                comparisons=audit.get('comparisons'), playback=audit.get('playback'), protection=audit.get('protection'),
                hair=diagnostics.get('hair', {}).get('verdict'))


def checked_audit(d, state, name):
    audit = read(audit_dir(d, name)/f'{name}.audit.json')
    if name=='style' and 'scene_edit' in (row:=request(d,state,name)):
        require(campaign.judge(d/'scene',scene_state(d,state,row))==(name,audit['scene_ballot'])
                and audit['local_delta'], 'Changed scene judgment')
    if state['pipeline']==VERSION:
        if state.get('cold_read') and (state['mode']=='calibration' or 'scene_ballot' in audit):
            protection=audit['protection']
            require('peak' in protection['regions'] and
                    image(audit_dir(d,name)/'qa'/f'{name}-protected.png')==protection['board'],
                    'Missing or changed protected comparison')
        require(audit['comparisons']==comparison_targets(d,state,name)
                and audit['playback']==state['plan'].get('playback'), 'Changed baseline or playback')
        if 'promotion' in audit:
            require(audit['promotion']==asset(d/'promotion.json'), 'Changed backup selection')
    require(audit['lock'] == digest(state) and audit['image'] == output(d,state,name)
            and audit['peer'] == state['peer'], 'Stale audit')
    require(len(audit['files']) == (4 if state['pipeline']=='v2.6' else 5) and all(asset(f['path']) == f for f in audit['files']),
            'Missing or changed boards')
    if state.get('policy'):
        m=read(Path(audit['files'][0]['path']))
        require(m['sha256']==audit['image']['sha256'],'Metrics mismatch')
        expected=assessment_context(d,state,name,m)
        require(all(k in audit and audit[k]==v for k,v in expected.items()),'Changed review evidence')
    return audit


def verified_path(d, name):
    sidecar = d.parent/'cg-reviews'/name
    directory = sidecar if (sidecar/'request.json').exists() else d
    return directory/f'{name}.verified.json'


def review_context(d, name, audit, reason, *, stopped):
    require(reason.strip(), 'Explain why the earlier decision warrants reassessment')
    prior = [d/'selection.json', d/'judge.json', d/'promotion.json',
             d/f'{name}.producer.json', d/f'{name}.critic.json']
    if stopped:
        prior.append(d/'stopped.json')
    return dict(candidate=name, audit=digest(audit), reason=reason, stopped=stopped,
                previous=[asset(p) for p in prior if p.exists()])


def reassess(folder, name, reason):
    # This is a new pair of signatures, never a rewrite of the blind ballot.
    d = folder/LEDGER
    require(name in CANDIDATES and reason.strip(), 'Name the candidate and explain the reassessment')
    require(not (campaign.outcome_dir(d)/'outcome.json').exists() and not verified_path(d, name).exists(),
            'Already decided or verified')
    info = compare(folder, name)
    audit = checked_audit(d, checked(folder,historical=True), name)
    context = review_context(d, name, audit, reason, stopped=(d/'stopped.json').exists())
    dest = folder/'cg-reviews'/name
    dest.mkdir(parents=True, exist_ok=True)
    require(not (dest/'request.json').exists(), 'Use the existing review forms in '+str(dest))
    write(dest/'request.json', context)
    metrics = read(Path(audit['files'][0]['path']))
    for role in ('producer', 'critic'):
        form = form_for(audit,metrics,role=role)
        form.update(reassessment=digest(context), reconsideration='')
        write(dest/f'{name}.{role}.json', form)
    return dict(info, status='AWAITING_TWO_REVIEWS', forms=str(dest))


def preview_self_check(folder, name, signature):
    """Report open questions without turning an author preview into a verification."""
    revision = folder/'cg-reviews'/name
    location = revision if (revision/'request.json').is_file() else folder/LEDGER
    path = location/f'{name}.producer.json'
    form = read(path) if path.is_file() else {}
    answers = form.get('self_check') if isinstance(form,dict) and form.get('audit') == signature else None
    pending, issues = {}, {}
    for key, question in adv_qa.SELF_QUESTIONS.items():
        row = answers.get(key) if isinstance(answers,dict) else None
        if (not isinstance(row,dict) or row.get('question') != question
                or not isinstance(row.get('evidence'),str) or not row['evidence'].strip()
                or row.get('status') not in ('PASS','NA','FAIL','UNCERTAIN')):
            pending[key] = question
        elif row['status'] in ('FAIL','UNCERTAIN'):
            issues[key] = row
    return dict(form=str(path), pending=pending, issues=issues, resolved=not (pending or issues))


def author_preview(folder, name):
    # A read-only pointer to a measured 960 review copy. Never issue an export receipt.
    d, state = folder/LEDGER, checked(folder,historical=True)
    require(name in (winner(d, state, review_only=True), 'style', 'repair'), 'Not selected')
    require((audit_dir(d, name)/f'{name}.audit.json').is_file(), 'Run compare before author-preview')
    audit = checked_audit(d, state, name)
    metrics = read(Path(audit['files'][0]['path']))
    require(metrics['sha256'] == audit['image']['sha256'], 'Metrics mismatch')
    qa.check_metrics(state, metrics, final=True)
    return dict(status='AUTHOR_PREVIEW_ONLY',pose_issues=audit.get('pose_issues',{}), runtime=audit['files'][3],
                self_check=preview_self_check(folder, name, digest(audit)),
                diagnostics=qa.diagnostics(metrics), stopped=(d/'stopped.json').exists(),
                audit=digest(audit))


def review_location(d, state, name, audit):
    if state['pipeline']=='v2.6':
        return d, None
    dest = d.parent/'cg-reviews'/name
    path = dest/'request.json'
    if path.exists():
        context = read(path)
        require(context == review_context(d, name, audit, context['reason'], stopped=context['stopped']),
                'Reassessment history changed')
        return dest, digest(context)
    if name in DRAFTS:
        ballot = read(d/'judge.json')
        views=read(d/'tournament.json')['key']
        require(ballot['views'][next(k for k,v in views.items() if v==name)]['usable'], 'Repairable draft requires reassess')
    require(not (d/'stopped.json').exists() or (d/f'{name}.verified.json').is_file(),
            'Stopped round requires reassess')
    return d, None


def adversarial_qa(folder, name, *, model='', base_url='', api_key_file='', dry_run=False):
    """Run Layer-2 independent heterogeneous multimodal 6-red-flag QA on an audited candidate."""
    d, state = folder/LEDGER, checked(folder, historical=True)
    elected = winner(d, state, review_only=True)
    require(name in (elected, 'style', 'repair'), 'Run adversarial-qa on the selected/edited candidate only')
    audit = checked_audit(d, state, name)
    dest = audit_dir(d, name)
    cand_960 = Path(audit['files'][3]['path'])
    metrics = read(Path(audit['files'][0]['path']))
    chars = state['chars'].split(',')
    outfits = state['outfits'].split(',')
    peers = [Path(r['path']) for r in state['previous']]
    cast_spec = state['spec'].get('cast_b') if (elected == 'b' and state.get('pose_b') and state['spec'].get('cast_b')) else state['spec']['cast']
    face_boxes = [p['face_box'] for p in cast_spec]
    extra_lines = []
    if metrics.get('mechanical_alerts'):
        extra_lines.append('DWPose/机械告警: ' + '; '.join(metrics['mechanical_alerts']))
    if metrics.get('pixel_style'):
        ps = metrics['pixel_style']
        extra_lines.append(f"像素5项: all_5_in_range={ps.get('all_5_in_range')} outside={ps.get('outside_33cg_range')} values={ps.get('values')}")
    api_key = ''
    if api_key_file:
        fu, fk = adv_qa._load_key_file(Path(api_key_file))
        base_url = base_url or fu
        api_key = fk
    res = adv_qa.run_adversarial_qa(
        cand_960,
        chars,
        peer_paths=peers,
        outfit_keys=outfits,
        face_boxes_norm=face_boxes,
        pack_path=Path(state.get('wardrobe_pack', recipe.PACK)),
        model=model,
        base_url=base_url,
        api_key=api_key,
        extra_telemetry='\n'.join(extra_lines),
        out_dir=dest/'qa'/f'adversarial-{name}',
        dry_run=dry_run,
    )
    if not dry_run:
        receipt = dict(
            audit=digest(audit),
            image=audit['image'],
            runtime=audit['files'][3],
            **{k: v for k, v in res.items() if k != 'images'},
        )
        write(dest/f'{name}.adversarial_qa.json', receipt)
        if not res.get('ship_allowed'):
            diagnostics.write_diagnosis(
                d,
                event=state['spec']['event'],
                slot=state['spec']['slot'],
                campaign=state['spec']['campaign'],
                step=f'adversarial-qa:{name}',
                stop_info=dict(
                    cause='identity' if 'red1_face_hairstyle' in (res.get('hit_flags') or []) else ('rendering' if 'red2_color_drift' in (res.get('hit_flags') or []) else 'other'),
                    reason=f"Layer-2 异构红灯拦截 ({res.get('verdict')}): {res.get('hit_flags')} — {res.get('summary', '')}",
                ),
            )
    return res


def verify(folder, name, path, *, require_adversarial=False):
    d, state = folder/LEDGER, checked(folder,historical=True)
    require(name in (winner(d,state,review_only=True), 'style','repair'), 'Not selected')
    audit = checked_audit(d,state,name)
    reviews, revision = review_location(d, state, name, audit)
    require(image(folder/path) == audit['image'], 'Wrong master')
    metrics = read(Path(audit['files'][0]['path']))
    require(metrics['sha256'] == audit['image']['sha256'], 'Metrics mismatch')
    qa.check_metrics(state, metrics, final=True)
    # Layer-2 heterogeneous Fail-Closed adversarial QA enforcement
    adv_path = audit_dir(d, name)/f'{name}.adversarial_qa.json'
    need_adv = require_adversarial or bool(state['spec'].get('require_adversarial_qa'))
    if adv_path.is_file() or need_adv:
        require(adv_path.is_file(), f'Missing Layer-2 adversarial QA receipt: run `cg_gate.py {folder} adversarial-qa {name}` first')
        adv = read(adv_path)
        require(adv.get('audit') == digest(audit) and adv.get('image') == audit['image'],
                'Stale Layer-2 adversarial QA receipt')
        require(adv.get('ship_allowed') is True and adv.get('verdict') == 'PASS',
                f"Layer-2 adversarial QA blocked verification ({adv.get('verdict')}): flags={adv.get('hit_flags')} — {adv.get('summary', '')}")
    reviewers = []
    pose_answers=[]
    for role in ('producer','critic'):
        form = read(reviews/f'{name}.{role}.json')
        if revision:
            require(form.get('reassessment') == revision and form.get('reconsideration', '').strip(),
                    'Independently address the original reason for reassessment')
        reviewer = form['reviewer'].strip().casefold()
        require(form['audit'] == digest(audit) and reviewer and reviewer not in reviewers,
                'Require two independent reviews of this audit')
        qa.assessment(metrics, form['score'], form['checks'], form['hair_note'],
                      legacy=state['pipeline']=='v2.6', local=state.get('mode')=='calibration' or 'scene_ballot' in audit,
                      pixel_notes=form.get('pixel_notes'), benchmark_note=form.get('benchmark_note', ''),
                      soft_notes=form.get('soft_notes'))
        if state['pipeline']==VERSION:
            director.no_regression(audit,form)
            if audit.get('incumbent'):
                director.validate_upgrade(form.get('vs_original',{}))
            if audit.get('pose_issues'):
                qa.evidence.check_review(audit['pose_issues'],form)
                pose_answers.append(form['pose_review'])
        reviewers.append(reviewer)
    if pose_answers:
        qa.evidence.agree(*pose_answers)
    # A local tile never changes the provider or geometry of its full-size parent.
    full = request(d,state,'repair')['parent'] if name == 'repair' else name
    model = request(d,state,'draft' if full in DRAFTS else 'style')['jobs'][full]
    result = dict(pipeline=state['pipeline'], candidate=name, image=audit['image'], reviewers=reviewers,
                  provider={OPENAI:'openai', CCODEZH_OPENAI_MODEL:'openai', 'imagegen':'openai', SEED:'seedream', GROK:'grok', HUNYUAN:'hunyuan'}[model])
    if state['pipeline'] in (VERSION,recipe.PREVIOUS):
        # Runtime files may themselves be the calibration input. Seal the evidence
        # while they still match, so outcome recording never re-opens that input.
        receipt = reviews/f'{name}.verified.json'
        if revision:
            result['reassessment'] = revision
        result.update(audit=digest(audit), runtime=audit['files'][3],
                      reviews=[asset(reviews/f'{name}.{r}.json') for r in ('producer','critic')])
        if receipt.exists():
            require(read(receipt)==result,'Review changed after verification')
        elif state['pipeline']==VERSION or revision:
            write(receipt,result)
    return result


def record_outcome(folder,name,decision,evidence,installed=None):
    d=folder/LEDGER
    require(name in CANDIDATES and decision in ('installed','approved','rejected')
            and evidence.strip(),'Invalid decision')
    state=read(d/'lock.json')
    require(state['pipeline']==VERSION,'Historical ledger is read-only')
    audit=checked_audit(d,state,name)
    reviews, revision = review_location(d, state, name, audit)
    sealed=read(reviews/f'{name}.verified.json')
    require(sealed.get('reassessment') == revision, 'Changed reassessment')
    require(sealed['audit']==digest(audit) and sealed['image']==audit['image']
            and sealed['runtime']==audit['files'][3]
            and sealed['reviews']==[asset(reviews/f'{name}.{r}.json') for r in ('producer','critic')],
            'Verified material changed')
    result=dict(sealed,outcome=decision,evidence=evidence)
    decisions = campaign.outcome_dir(d)
    decisions.mkdir(exist_ok=True)
    path=decisions/'outcome.json'
    if decision=='installed':
        target = (Path(state['original']['path']) if state['original'] else
                  recipe.ROOT/(installed or ''))
        require(target.resolve().parent==recipe.ROOT/'Textures/Items' and target.name.startswith('er_event_')
                and image(target)['sha256']==sealed['runtime']['sha256'],
                'Expected verified 960 PNG at installed path')
        result['installed']=asset(target)
        if path.exists():
            previous=read(path)
            require(previous['outcome']=='approved' and previous['candidate']==name,
                    'Only the approved candidate may advance to installed')
            path=decisions/'installed.json'
    write(path,result)
    return result


def verify_export(image):
    path = Path(image).resolve()
    for folder in path.parents:
        if (folder/LEDGER).exists():
            if read(folder/LEDGER/'lock.json').get('pipeline') in (VERSION,recipe.PREVIOUS,'v2.6'):
                return verify(folder, path.stem, path)
            return legacy.verify_export(path)
        if folder == ROOT:
            break


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    ops = parser.add_subparsers(dest='op', required=True)
    ops.add_parser('lock')
    ops.add_parser('cold-seal').add_argument('--scene',action='store_true')
    stats=ops.add_parser('stats')
    stats.add_argument('--current',action='store_true')
    stats.add_argument('--policy',choices=['legacy','evidence-v1'])
    stats.add_argument('--reading',choices=['legacy',campaign.cold.SCHEMA])
    ops.add_parser('plan')
    ops.add_parser('prompt-study').add_argument('other',type=Path)
    ops.add_parser('sync-check')
    ops.add_parser('chapter-check')
    ai = ops.add_parser('asset-impact')
    ai.add_argument('target', nargs='?', default='')
    ops.add_parser('promote').add_argument('reason')
    ops.add_parser('ref-check')
    for action in ('ref-search','ref-scout'):
        p=ops.add_parser(action)
        for key in ('tags','layout','pose','angle'):
            p.add_argument('--'+key)
        p.add_argument('--limit',type=int,default=12 if action=='ref-scout' else 10)
        p.add_argument('--landscape',action='store_true')
        if action=='ref-scout':
            p.add_argument('--author',action='append',help='Explicit author choice, original path or hub:ID')
            p.add_argument('--offset',type=int,default=0)
            p.add_argument('--daily-only',action='store_true',help='Only Hub daily scenes across all search lanes')
    ops.add_parser('ref-info').add_argument('file_id',type=int)
    p=ops.add_parser('ref-feedback')
    p.add_argument('route',choices=DRAFTS)
    p.add_argument('decision',choices=['accepted','not_selected','shot_rejected'])
    p.add_argument('--reason',default='')
    p.add_argument('--apply',metavar='PREVIEW_TOKEN')
    p=ops.add_parser('challenge')
    p.add_argument('step',choices=['style','repair'])
    p.add_argument('--parent',choices=['a','b','style'])
    ops.add_parser('merge').add_argument('evidence')
    p=ops.add_parser('stop')
    p.add_argument('reason')
    p.add_argument('--cause',choices=['reference','identity','anatomy','rendering','continuity','regression',
                                      'no_upgrade','provider','other'],default='other')
    finish=ops.add_parser('finish')
    finish.add_argument('source')
    finish.add_argument('--style',action='store_true')
    p=ops.add_parser('outcome')
    p.add_argument('name')
    p.add_argument('outcome',choices=['installed','rejected','approved'])
    p.add_argument('evidence')
    p.add_argument('--installed',help='Project-relative new runtime path')
    ops.add_parser('elect').add_argument('score',type=float)
    for op in ('preview','dispatch'):
        p = ops.add_parser(op)
        p.add_argument('step', choices=STEPS)
        if op == 'dispatch':
            p.add_argument('token')
        p.add_argument('--openai-channel', choices=OPENAI_CHANNELS, default='',
                       help='Optional OpenAI image channel (default: openrouter, or CG_OPENAI_CHANNEL env)')
        if op == 'dispatch':
            p.add_argument('--ccodezh-key-file', default='',
                           help='Optional Url:/Key: credential file for ccodezh OpenAI channel (never logged)')
    p = ops.add_parser('select')
    p.add_argument('name', choices=DRAFTS)
    p.add_argument('score', type=float)
    p.add_argument('reason')
    ops.add_parser('compare').add_argument('name')
    p = ops.add_parser('author-preview', help='Inspect a measured candidate without approving it')
    p.add_argument('name', choices=CANDIDATES)
    p = ops.add_parser('reassess', help='Open a separate offline review of an elected candidate')
    p.add_argument('name', choices=CANDIDATES)
    p.add_argument('reason')
    p = ops.add_parser('adversarial-qa', help='Run Layer-2 independent heterogeneous multimodal 6-red-flag QA')
    p.add_argument('name', choices=CANDIDATES)
    p.add_argument('--model', default='')
    p.add_argument('--base-url', default='')
    p.add_argument('--api-key-file', default='')
    p.add_argument('--dry-run', action='store_true')
    p = ops.add_parser('verify')
    p.add_argument('name')
    p.add_argument('image')
    p.add_argument('--require-adversarial', action='store_true')
    args = parser.parse_args()
    folder = args.folder.resolve(strict=True)
    if args.op == 'plan':
        result = director.plan(folder)
    elif args.op=='prompt-study':
        result=prompt_study(folder,args.other.resolve(strict=True))
    elif args.op == 'chapter-check':
        result=director.chapter_check()
    elif args.op == 'asset-impact':
        result=director.asset_impact(args.target)
    elif args.op == 'sync-check':
        result = director.sync_check()
    elif args.op == 'promote':
        result = promote(folder,args.reason)
    elif args.op=='ref-scout':
        result=scout.scout(folder,**{k:v for k,v in vars(args).items() if k not in ('folder','op')})
    elif args.op=='ref-check':
        result=reference_check(folder)
    elif args.op in ('ref-search','ref-info'):
        spec=read(folder/'shot.json')
        if args.op=='ref-info':
            result=hub.query(spec,file_id=args.file_id,with_sha256=True)
        else:
            result=hub.search(spec,args.tags,args.layout,args.pose,args.angle,args.limit,args.landscape)
    elif args.op=='ref-feedback':
        d=folder/LEDGER
        state=read(d/'lock.json')
        require(state['pipeline']==VERSION and args.route in state['hub_sources'],'Not a bound v3 Hub reference')
        result=hub.feedback(d,state,args.route,args.decision,args.reason,args.apply)
    elif args.op=='challenge':
        d,state=folder/LEDGER,checked(folder)
        elected=winner(d,state)
        parent=args.parent or elected
        require(state['mode']!='calibration' and (parent==elected or (parent=='style' and args.step=='repair')),
                'Check the elected master or the style parent of a patch')
        result=dict(base_sha256=output(d,state,parent)['sha256'],decision='HOLD',
                    axis='rendering' if args.step=='style' else 'anatomy',
                    **dict.fromkeys(director.QUESTIONS,''))
        write(folder/f'{args.step}.review.json',result)
    elif args.op == 'lock':
        result = lock(folder)
    elif args.op == 'cold-seal':
        result = seal_cold(folder,args.scene)
    elif args.op == 'merge':
        result = finish_patch(folder,args.evidence)
    elif args.op == 'stats':
        result = campaign.stats(VERSION if args.current else None,args.policy,args.reading)
    elif args.op == 'finish':
        result = finish_builtin(folder,None if args.source=='error' else args.source,'style' if args.style else 'draft')
    elif args.op == 'stop':
        state=checked(folder)
        request(folder/LEDGER,state,'draft')
        require(not (folder/LEDGER/'outcome.json').exists(),'Outcome already recorded')
        require(args.reason.strip(), 'State why the round stopped')
        result=dict(lock=digest(state),reason=args.reason,cause=args.cause)
        write(folder/LEDGER/'stopped.json',result)
        diagnostics.write_diagnosis(
            folder/LEDGER,
            event=state['spec']['event'],
            slot=state['spec']['slot'],
            campaign=state['spec']['campaign'],
            step='stop',
            stop_info=result,
        )
    elif args.op == 'author-preview':
        result=author_preview(folder, args.name)
    elif args.op == 'reassess':
        result=reassess(folder, args.name, args.reason)
    elif args.op == 'outcome':
        result=record_outcome(folder,args.name,args.outcome,args.evidence,args.installed)
    elif args.op == 'elect':
        name,_=campaign.judge(folder/LEDGER,checked(folder))
        result=select(folder,name,args.score,read(folder/LEDGER/'judge.json')['reason'])
    elif args.op == 'preview':
        result = preview(folder, args.step, openai_channel=args.openai_channel)
    elif args.op == 'dispatch':
        result = dispatch(folder, args.step, args.token,
                          openai_channel=args.openai_channel,
                          ccodezh_key_file=args.ccodezh_key_file)
    elif args.op == 'select':
        result = select(folder, args.name, args.score, args.reason)
    elif read(folder/LEDGER/'lock.json').get('pipeline') == 'v2.6' and args.op=='compare':
        raise ValueError('Read-only v2.6 ledger')
    elif read(folder/LEDGER/'lock.json').get('pipeline') not in (VERSION,recipe.PREVIOUS,'v2.6'):
        result = (legacy.review(folder, int(args.name)) if args.op == 'compare'
                  else legacy.verify(folder, int(args.name), args.image))
    elif args.op == 'adversarial-qa':
        result = adversarial_qa(folder, args.name, model=args.model, base_url=args.base_url, api_key_file=args.api_key_file, dry_run=args.dry_run)
    elif args.op == 'compare':
        result = compare(folder, args.name)
    else:
        result = verify(folder, args.name, args.image, require_adversarial=getattr(args, 'require_adversarial', False))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if args.op=='sync-check' and not result['synced']:
        raise SystemExit(1)
    if args.op == 'dispatch' and 'referenced_image_paths' not in result and not any(r.get('triage') or r.get('status')=='inspect' for r in result.values()):
        raise SystemExit('No eligible candidate. Check receipts and revisit Stage 0.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, IndexError, sqlite3.Error, subprocess.SubprocessError) as exc:
        raise SystemExit(str(exc))
