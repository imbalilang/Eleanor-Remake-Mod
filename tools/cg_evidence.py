"""Route uncertain pose measurements to evidence-based review, never to automatic approval."""
import math
if __package__:
    from .cg_recipe import require
else:
    from cg_recipe import require


def finite(n):
    return type(n) in (float,int) and math.isfinite(n)


def classify(state, metrics):
    """Whitelist measurement limitations only. All unrecognised alerts fail closed."""
    spec=state['spec']
    close=spec.get('framing')=='head_shoulders'
    contact=close and bool(spec.get('support'))
    poses=metrics['pose_diff']
    require(set(poses)==set(state['chars'].split(',')),'Unexpected pose subjects')
    for msg in metrics['mechanical_alerts']+metrics['mechanical_uncertain']:
        if msg.startswith('[frame] '):
            raise ValueError('Frame border defect: ' + msg)
    issues={}
    def add(person, code, message, kind='REVIEW'):
        issues[f'{person}/{code}']=dict(kind=kind,message=message)
    for person in state['chars'].split(','):
        pose=poses[person]
        require(pose.get('available') is True and pose.get('fig1_metrics') and pose.get('cand_metrics'),
                'Missing skeleton or model')
        count=pose.get('people')
        if contact and count==2:
            add(person,'partial_support','Confirm a single visible face and trace the supporting figure to the frame edge')
        else:
            require(count==len(state['chars'].split(',')), 'Person count mismatch')
        for msg in metrics['mechanical_alerts']+metrics['mechanical_uncertain']:
            if not msg.startswith('['+person+'] '):
                continue
            label=msg.split('] ',1)[1].split(':',1)[0].split(' ',1)[0]
            cand_miss = set(pose['cand_metrics'].get('missing_shoulder') or [])
            fig1_miss = set(pose['fig1_metrics'].get('missing_shoulder') or [])
            fig1_single_occlusion = bool(cand_miss) and cand_miss <= fig1_miss and len(cand_miss) == 1
            if label in ('MISSING_SHOULDER', 'FIG1_POSE_UNVERIFIED') and (close or not cand_miss or fig1_single_occlusion):
                add(person,label,msg,'UNMEASURABLE')
            elif label=='FACE_MISSING' and close:
                add(person,label,msg,'UNMEASURABLE')
            elif label in ('EDGE_PATCH_SHIFT','HARD_STOP_LOSS_POSE_DRIFT','HARD_STOP_LOSS_LOWER_DRIFT'):
                lower=label.endswith('LOWER_DRIFT')
                e=metrics['edge_shift'][person+('_lower' if lower else '')]
                shift,peak=e.get('shift_mag_norm'),e.get('peak_edge_corr')
                require(finite(shift) and 0<shift<=1 and finite(peak) and -1<=peak<=1,
                        'Invalid correlation evidence')
                # A poor patch match cannot establish displacement. Preserve the raw reading.
                require(shift<=.15 or peak<.20,'High-confidence pose drift')
                add(person,label,f'{msg} (correlation {peak:.4f})')
            else:
                raise ValueError('Pose alert or uncertainty: '+msg)
        status=pose.get('status')
        if status!='CLEAN':
            require(status in ('UNCERTAIN','ALERT') and
                    any(k.startswith(person+'/') and not k.endswith('/partial_support') for k in issues),
                    'Unexplained pose failure')
        height=metrics['intimacy_scale'].get(person,{}).get('face_h_over_img_h')
        if height is None and close:
            require(person+'/FACE_MISSING' in issues,'Face measurement missing without alert')
        else:
            if state['shot_type']!='pov_headless':
                floor={'intimate':.13,'dual':.095,'fullbody':.095,'wide':0}[state['shot_type']]
                require(finite(height) and 0<height<=1 and height>=floor,'Face below required framing')
    require(all(msg.startswith('[frame] ') or any(msg.startswith('['+c+'] ') for c in state['chars'].split(','))
                for msg in metrics['mechanical_alerts']+metrics['mechanical_uncertain']),
            'Unassigned pose alert')
    if len(poses)>1:
        noses=[p.get('nose') for p in poses.values()]
        require(all(noses) and len(set(map(tuple,noses)))==len(noses),'Unresolved face assignment')
    return issues


def review_template(issues):
    return {k:dict(status='UNCERTAIN',evidence='',**({'eyes_chin':[]} if k.endswith('/FACE_MISSING') else {}))
            for k in issues}


def check_review(issues,form):
    answers=form.get('pose_review',{})
    require(set(issues)==set(answers),'Missing pose review')
    for key,row in answers.items():
        require(row['status']=='PASS' and row['evidence'].strip(),'Unresolved measurement: '+key)
        if key.endswith('/FACE_MISSING'):
            pts=row.get('eyes_chin',[])
            require(len(pts)==3 and all(len(p)==2 and all(finite(n) and 0<=n<=1 for n in p) for p in pts),
                    'Mark both eyes and chin on the normalized 16:9 candidate')
            left,right,chin=pts
            mid=[(a+b)/2 for a,b in zip(left,right)]
            def distance(a,b):
                return math.hypot((a[0]-b[0])*16/9,a[1]-b[1])
            require(left[0]<right[0] and distance(left,right)>.03 and .13<=distance(mid,chin)<=1,
                    'Manual face measurement below threshold')


def agree(one,two):
    for key,item in one.items():
        if key.endswith('/FACE_MISSING'):
            require(all(math.dist(p,q)<=.05 for p,q in zip(item['eyes_chin'],two[key]['eyes_chin'])),
                    'Reviewers disagree on face landmarks')
