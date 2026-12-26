"""Run the local v2.9.2 boards. A successful CLI exit does not certify an image."""
import json
from pathlib import Path
import shutil
import tempfile

if __package__:
    from .cg_recipe import PACK, VERSION, asset, box, image, read, require, run_script
else:
    from cg_recipe import PACK, VERSION, asset, box, image, read, require, run_script

LEGACY = 'H0 Q1 Q2 Q3 Q4 Q5 H1 H2 H3 H4 H5 H6b H7'.split()


CHECKS = 'G1 G2 G3 G4 G5 identity expression costume props space light performance'.split()


def board(state, candidate, dest, tag, *, initial=False, final=False, prev=None):
    spec = state['spec']
    args = ['--pack', PACK, '--chars', state['chars'], '--outfit', state['outfits'],
            '--out-dir', dest, '--tag', tag, '--face-boxes', state['face_boxes'],
            '--shot-type', state['shot_type'], '--expr', state['expr']]
    if not initial:
        args.extend(['--pose-truth', state['refs'][0]['path']])
    if state.get('original') and final:
        args.extend(['--orig-cg',state['original']['path']])
    if prev:
        args.extend(['--prev', prev])
    if final:
        if spec.get('lower_box'):
            args.extend(['--lower-box', box(spec['lower_box'])])
        if spec.get('detail_boxes'):
            args.extend(['--detail-boxes', ';'.join(map(box, spec['detail_boxes']))])
        if state['previous']:
            args.extend(['--chapter-prev', ','.join(r['path'] for r in state['previous'])])
    # The skill invokes the shipping exporter to scale its private 960 preview. A
    # byte-identical temporary input keeps this separate from verified master export.
    with tempfile.TemporaryDirectory() as tmp:
        src = candidate['path']
        if final:
            src = shutil.copyfile(src, Path(tmp)/'preview.png')
            require(asset(src)['sha256'] == candidate['sha256'], 'Candidate changed before QA')
        run_script('build_qa_board.py', '--candidate', src, *args, '--final' if final else '--triage')
    path = dest/f'{tag}_metrics.json'
    metrics = read(path)
    require(metrics['pipeline_version'] == VERSION and metrics['shot_type'] == state['shot_type'],
            'Wrong QA version or framing')
    metrics.update(candidate=candidate['path'], sha256=candidate['sha256'])
    path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding='utf-8')
    files = [asset(path)]
    if final:
        files += [image(dest/f'{tag}{suffix}.png') for suffix in ('_audit_A','_audit_B','-960','_faces_4way')]
    return files


def check_metrics(state, metrics, *, initial=False, final=False):
    require(not metrics['mechanical_alerts'] and not metrics['mechanical_uncertain'],
            'Pose alert or uncertainty: '+str(metrics['mechanical_alerts']+metrics['mechanical_uncertain']))
    chars = state['chars'].split(',')
    legacy = state.get('pipeline') == 'v2.6'
    if not legacy:
        poses = [metrics['pose_diff'][char] for char in chars]
        require(all(p.get('people') == len(chars) for p in poses), 'Person count mismatch')
        if len(chars) > 1:
            require(all(p.get('nose') for p in poses) and len({tuple(p['nose']) for p in poses}) == len(chars),
                    'Two characters assigned to same face')
    for char in chars:
        pose = metrics['pose_diff'][char]
        require(pose.get('available') is True and pose.get('status') == ('SINGLE_ONLY' if initial else 'CLEAN'),
                'Missing DWPose detection or pose mismatch')
        require(pose.get('cand_metrics') and (initial or pose.get('fig1_metrics')), 'Missing skeleton')
        shot = state['shot_type']
        if shot != 'pov_headless' and not (legacy and shot == 'wide'):
            minimum = {'intimate':.14 if legacy else .13,'dual':.095,'fullbody':.095,'wide':0}[shot]
            height = metrics['intimacy_scale'].get(char, {}).get('face_h_over_img_h') or 0
            require(0 < height <= 1 and height >= minimum, f'{char} face missing or below {minimum}')
    if final:
        require(metrics['pixel_style']['all_5_in_range'] is True, 'Pixel style must pass 5/5')
        if 'eleanor' in state['chars']:
            require(metrics.get('hair_color', {}).get('verdict') in ('PASS','WARN','FAIL','NO_HAIR_MASK'),
                    'Missing hair report')


def assessment(metrics, score, checks, hair_note, legacy=False, local=False):
    require(type(score) in (int, float) and (8 if legacy else 7.8) <= score <= 10, "Below final score threshold")
    require(set(checks) == set(LEGACY if legacy else review_keys(local)), 'Incomplete review')
    for key, check in checks.items():
        require(check['status'] == 'PASS' and check['evidence'].strip(), 'Unresolved: '+key)
    # The project's hair tool compares to a single neutral-light sample. Require
    # explicit visual adjudication against the actual scene lighting on a flag.
    if (metrics.get('hair_color') or {}).get('verdict', 'PASS') != 'PASS':
        require(hair_note.strip(), 'Document hair color under the scene lighting')


def review_keys(local):
    return CHECKS + (['target','protected'] if local else [])


def template(signature, local=False):
    return dict(audit=signature, reviewer='', score=None, hair_note='',
                checks={k:dict(status='UNCERTAIN', evidence='') for k in review_keys(local)})
