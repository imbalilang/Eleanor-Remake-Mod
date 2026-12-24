"""Prepare a label-free image packet and score sealed per-defect predictions separately."""
import argparse
import secrets
from pathlib import Path
from cg_blind import ROOT, clean, read, sha, write

QA = ROOT/'Art/qa'
BASE = ROOT/'Art/revolution-night-2026-12-17/barracks_cg02_2028/v3'
SOURCE = ROOT/'Art/archive/revolution-barracks-2026-12-20/APPROVED.json'
ENGINE = ROOT/'tools/cg_ref_detect.py'


def history():
    ref = read(SOURCE)['shots']['CG02']['composition_reference']
    if sha(Path(ref['path'])) != ref['sha256']:
        raise ValueError('Reference changed')
    ten = Path(read(BASE/'12-aligned.json')['steps'][0]['output'])
    if sha(ten) != '7e326622cca919c449cade53757b28d1095f41d9309041846896aa981553edc5':
        raise ValueError('V10 mismatch')
    names = ['01-face','02-outfit-solid-waist','03-pawnshop','04-pawnshop-aligned',
             '05-cel2','06-neck','07-perspective','08-profile','09-pillow',None,
             '11-hands','12-aligned','13-style']
    files = {f'V{i}': BASE/(n+'.png') if n else ten for i,n in enumerate(names,1)}
    files.update({n:BASE/(n+'.png') for n in ['02-outfit-contour','02-outfit-highcut','02-outfit-stockings']})
    # Each label denotes one documented observation, not a complete list of possible issues.
    labels = {
        '02-outfit-contour':['cut'], '02-outfit-highcut':['stockings'],
        '02-outfit-stockings':['waist'], 'V4':['style'], 'V5':['neck'],
        'V6':['perspective','profile'], 'V7':['hands','profile'], 'V8':['hands'],
        'V9':['hands'], 'V10':['extra_digit'], 'V11':['texture'], 'V13':[]}
    origins = {
        '02-outfit-contour':'作者反馈及 02-outfit-highcut.json',
        '02-outfit-highcut':'作者反馈及 02-outfit-stockings.json',
        '02-outfit-stockings':'作者统一设定及 02-outfit-solid-waist.json',
        'V4':'作者油画反馈及 05-cel.json','V5':'作者脸颈反馈及 06-neck.json',
        'V6':'作者透视反馈、06-neck.json 与 07-perspective.json',
        'V7':'07-perspective.json 与 08-profile.json','V8':'08-profile.json',
        'V9':'09-pillow.json 及 12-aligned.json','V10':'12-aligned.json 多指',
        'V11':'12-aligned.json 第三步纹理清理','V13':'作者确认 APPROVED.json'}
    order = ['V1','02-outfit-contour','02-outfit-highcut','02-outfit-stockings']+list(files)[1:13]
    # Previous is the actual input even for rejected historical intermediate images.
    return dict(reference=ref['path'], style=str(ROOT/'Art/cg_style_master.png'),
                portrait=str(ROOT/'PortraitsHD/er_portrait_eleanor_revolution_undersuit_female_beauty.png'),
                outfit=str(ROOT/'Textures/Items/er_event_revolution_barracks_cg.png'),
                rows=[dict(name=k,path=str(files[k]),prior=str(files[order[i-1]]) if i else None,
                           group='main' if k.startswith('V') else 'outfit',
                           issues=labels.get(k),source=origins.get(k),severe=['extra_digit'] if k=='V10' else [])
                      for i,k in enumerate(order)])


def prepare(run, catalog):
    pub=run/'public'
    pub.mkdir(parents=True,exist_ok=False)
    key={}
    for k in ('reference','portrait','outfit','style'):
        clean(Path(catalog[k]),pub/(k+'.png'))
    rows=catalog['rows'][:]
    secrets.SystemRandom().shuffle(rows)
    seen=set()
    for row in rows:
        token=secrets.token_hex(8)
        folder=pub/token
        folder.mkdir()
        clean(Path(row['path']),folder/'image.png')
        h=sha(folder/'image.png')
        if h in seen:
            raise ValueError('Duplicate image')
        seen.add(h)
        if row.get('prior'):
            clean(Path(row['prior']),folder/'prior.png')
        key[token]={k:v for k,v in row.items() if k not in ('path','prior')}
        key[token]['image_sha256']=h
    write(run/'key.json',key)
    write(run/'lock.json',dict(key=sha(run/'key.json'),engine=sha(ENGINE),scorer=sha(Path(__file__)),
          geometry=sha(ROOT/'tools/cg_geometry.py'),
          images={p.relative_to(pub).as_posix():sha(p) for p in pub.rglob('*.png')}))


def metrics(rows):
    predicted=sum(len(r['hits']) for r in rows)
    n=sum(len(r['expected'] or []) for r in rows)
    misses=[r['name'] for r in rows if r['severe_missed']]
    good=[r for r in rows if r['expected']==[]]
    bad=[r for r in rows if r['expected']]
    fp=sum(bool(r['flags']) for r in good)
    s=sum(len(r['severe']) for r in rows)
    return dict(hits=predicted,known=n,defect_recall=predicted/n if n else None,
                severe=s,severe_missed=misses,selected=len(good),false_blocks=fp,
                false_block_rate=fp/len(good) if good else None,defective=len(bad),
                intercepted=sum(bool(r['flags']) for r in bad),
                same_issue=sum(bool(r['hits']) for r in bad),
                meets_observed_targets=bool(n and predicted/n>=.9 and s and not misses
                                             and good and fp/len(good)<=.2))


def score(run):
    lock=read(run/'lock.json')
    pub=run/'public'
    if lock!=dict(key=sha(run/'key.json'),engine=sha(ENGINE),scorer=sha(Path(__file__)),
                  geometry=sha(ROOT/'tools/cg_geometry.py'),
                  images={p.relative_to(pub).as_posix():sha(p) for p in pub.rglob('*.png')}):
        raise ValueError('Inputs or code changed')
    key=read(run/'key.json')
    votes=read(run/'votes.json')
    if set(votes)!=set(key) or sha(run/'votes.json')!=read(run/'seal.json')['votes']:
        raise ValueError('Missing or changed predictions')
    rows=[]
    for t,k in key.items():
        v=votes[t]
        if k['image_sha256']!=v['sha256']:
            raise ValueError('Mismatched input')
        flags=set(v['flags'])
        issues=k.get('issues')
        severe=k.get('severe',[])
        rows.append(dict(name=k['name'],token=t,group=k.get('group','live'),expected=issues,
                         source=k.get('source'),flags=sorted(flags),hits=sorted(flags.intersection(issues or [])),
                         severe=severe,severe_missed=sorted(set(severe)-flags),action=v['action']))
    rows.sort(key=lambda r:r['name'].zfill(4))
    report={g:metrics([r for r in rows if r['group']==g]) for g in sorted(set(r['group'] for r in rows))}
    report['total']=metrics(rows)
    write(run/'result.json',dict(summary=report,rows=rows))
    print(report)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['prepare','score'])
    p.add_argument('run',type=Path)
    p.add_argument('--catalog',type=Path)
    a=p.parse_args()
    if a.action=='prepare':
        prepare(a.run,read(a.catalog) if a.catalog else history())
    else:
        score(a.run)
