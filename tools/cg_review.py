"""Run the local v3.0.0 boards. A successful CLI exit does not certify an image."""
import json
import math
from pathlib import Path
import shutil
import tempfile

if __package__:
    from . import cg_evidence as evidence
    from .check_hair_color import lighting_diagnosis
    from .check_pixel_style import METRICS
    from .cg_recipe import PACK, VERSION, asset, box, image, read, require, run_script
else:
    import cg_evidence as evidence
    from check_hair_color import lighting_diagnosis
    from check_pixel_style import METRICS
    from cg_recipe import PACK, VERSION, asset, box, image, read, require, run_script

LEGACY = 'H0 Q1 Q2 Q3 Q4 Q5 H1 H2 H3 H4 H5 H6b H7'.split()


CHECKS = 'G1 G2 G3 G4 G5 identity expression costume props space light performance'.split()

# Embedded canonical G1-G5 definitions so blind reviewers never mix up gate indices or invent false hard blocks.
RUBRIC_GUIDE = {
    'G1': '商业美感、活人抓拍感与场景情绪：对照同级标尺 CG，检查构图、光影氛围、神态张力与承托融景（豁免：大近景/半身裁切出画）。',
    'G2': '可见解剖、多人体型与 4x 逐指硬伤：查断颈/缩颈、双人比例倒置、腰臀拉长与 4x 完全露出手的缺指/多指/反拇指/断腕（豁免：发丝/衣领/被褥/画框自然遮裁）。',
    'G3': '空间 3D 透视与物理承重自洽：结合顶栏 BG_HORIZON/BG_VERT 核对建筑直线倾角与重力主轴及封闭空间站世界观（豁免：人物背景同步俯拍/斜拍或纯枕被无建筑直线）。',
    'G4': '服装真源大类、核心结构件与角色骨相：核对立绘真源版型大类、必有/禁戴饰品与角色骨相辨识（画外或自然遮挡不计错）。',
    'G5': '960x540 运行态画风统一：对照 PEER_BENCHMARK_960 与 cg_style_master，查暖棕像素/赛璐璐画风是否一致（判 FAIL：糊斑/脏噪点/粗黑锯齿团块/3D油光；豁免：960正常下采样柔化、暖灯柔光与光泽面料高光）。',
    'hard_vs_soft': '【硬伤/软观察严格分层】只有具备肉眼可举证冲突的显性缺陷才写入 checks 判 FAIL/UNCERTAIN；主观构图偏好、紧景收束少露边缘背景等非阻断体感一律写入 soft_notes（最多 2 条），绝不阻断 PASS。',
}


def board(state, candidate, dest, tag, *, initial=False, final=False, prev=None):
    spec = state['spec']
    args = ['--pack', state.get('wardrobe_pack',PACK), '--chars', state['chars'], '--outfit', state['outfits'],
            '--out-dir', dest, '--tag', tag, '--face-boxes', state['face_boxes'],
            '--shot-type', state['shot_type'], '--expr', state['expr']]
    if state.get('policy') and spec.get('framing')=='head_shoulders':
        args.append('--head-shoulders')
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


def pixel_review(style):
    """Route complete observations to reviewers. Missing data is never an outlier."""
    values = style.get('values')
    outside = style.get('outside_33cg_range')
    require(isinstance(values, dict) and set(values) == set(METRICS)
            and all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in values.values()),
            'Incomplete pixel measurements')
    require(all(v <= 1 for k, v in values.items() if k != 'palette_5bit')
            and 1 <= values['palette_5bit'] <= 32**3 and int(values['palette_5bit']) == values['palette_5bit'],
            'Invalid pixel measurements')
    require(isinstance(outside, list) and all(k in METRICS for k in outside)
            and len(set(outside)) == len(outside) and style.get('all_5_in_range') is (not outside),
            'Inconsistent pixel diagnostics')
    if 'ranges' in style:
        ranges = style['ranges']
        require(isinstance(ranges, dict) and set(ranges) == set(METRICS) and style['reference_count'] > 0
                and all(math.isfinite(r['min']) and math.isfinite(r['max']) and r['min'] <= r['max']
                        for r in ranges.values())
                and set(outside) == {k for k, v in values.items()
                                     if not ranges[k]['min'] <= v <= ranges[k]['max']},
                'Pixel values disagree with recorded reference ranges')
    tier = 'AUTO' if not outside else 'REVIEW' if len(outside) == 1 else 'DEEP_REVIEW'
    return dict(tier=tier, passed=len(METRICS)-len(outside), outside=outside, values=values)


def diagnostics(metrics):
    hair = metrics.get('hair_color')
    result = dict(pixel=pixel_review(metrics['pixel_style']))
    if hair:
        verdict, reason = lighting_diagnosis(hair)
        result['hair'] = dict(verdict=verdict, reason=reason, neutral=hair.get('neutral_verdict', hair['verdict']),
                              hue_delta_deg=hair.get('hue_delta_deg'), val_delta=hair.get('val_delta'))
    return result


def check_metrics(state, metrics, *, initial=False, final=False):
    if initial or not state.get('policy'):
        strict_pose(state,metrics,initial)
        issues={}
    else:
        issues=evidence.classify(state,metrics)
    if final:
        check_final(state,metrics)
    return issues


def strict_pose(state,metrics,initial):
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



def check_final(state,metrics):
    legacy=state['pipeline']=='v2.6'
    chars=state['chars'].split(',')
    if legacy:
        require(metrics['pixel_style']['all_5_in_range'] is True, 'Legacy pixel style must pass 5/5')
    else:
        pixel_review(metrics['pixel_style'])
    if 'eleanor' in chars or (not legacy and 'sophia' in chars):
        require(metrics.get('hair_color', {}).get('verdict') in ('PASS','WARN','FAIL','NO_HAIR_MASK'),
                'Missing hair report')


def assessment(metrics, score, checks, hair_note, legacy=False, local=False, *, pixel_notes=None, benchmark_note='', soft_notes=None):
    require(type(score) in (int, float) and (8 if legacy else 7.8) <= score <= 10, "Below final score threshold")
    require(set(checks) == set(LEGACY if legacy else review_keys(local)), 'Incomplete review')
    for key, check in checks.items():
        require(check['status'] == 'PASS' and check['evidence'].strip(), 'Unresolved: '+key)
    if soft_notes is not None:
        require(isinstance(soft_notes, list) and len(soft_notes) <= 2 and all(isinstance(x, str) for x in soft_notes),
                'soft_notes must be a list of at most 2 non-blocking notes')
    hair = metrics.get('hair_color')
    if hair and (hair['verdict'] != 'PASS' or (not legacy and lighting_diagnosis(hair)[0] != 'PASS')):
        require(hair_note.strip(), 'Document hair color under the scene lighting')
    if not legacy:
        pixel = pixel_review(metrics['pixel_style'])
        for key in pixel['outside']:
            require(isinstance(pixel_notes, dict) and pixel_notes.get(key, '').strip(),
                    'Document pixel exception: '+key)
        if pixel['tier'] == 'DEEP_REVIEW':
            require(benchmark_note.strip(), 'Compare both style master and peer at runtime size')


def review_keys(local):
    return CHECKS + (['target','protected'] if local else [])


def template(signature, local=False, metrics=None):
    outside = pixel_review(metrics['pixel_style'])['outside'] if metrics else []
    return dict(audit=signature, reviewer='', score=None, hair_note='',
                pixel_notes={key: '' for key in outside}, benchmark_note='',
                rubric_guide=RUBRIC_GUIDE,
                soft_notes=[],
                checks={k:dict(status='UNCERTAIN', evidence='') for k in review_keys(local)})
