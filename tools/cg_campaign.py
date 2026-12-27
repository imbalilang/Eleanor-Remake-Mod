"""Shot-level spending and blind comparison. No calls to image providers."""
import json
from pathlib import Path
import sqlite3
from PIL import Image, ImageDraw, ImageChops, ImageStat

if __package__:
    from . import cg_recipe as r
else:
    import cg_recipe as r


def campaign(state):
    return tuple(state['spec'][k].strip().casefold() for k in ('event','slot','campaign'))


def connect():
    root = r.ROOT/'Art/.cg-campaigns'
    root.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(root/'requests.sqlite3', timeout=15)
    db.execute("""CREATE TABLE IF NOT EXISTS calls(
      event TEXT, slot TEXT, campaign TEXT, folder TEXT, step TEXT, branch TEXT, route TEXT,
      request TEXT, PRIMARY KEY(folder,step,branch))""")
    return db


def reserve(d, state, row):
    """Series of at most two paired rounds. Both drafts count, also on failure."""
    from contextlib import closing
    key = campaign(state)
    with closing(connect()) as db, db:
        db.execute('BEGIN IMMEDIATE')
        rows = db.execute('SELECT DISTINCT folder FROM calls WHERE event=? AND slot=? AND campaign=?',key).fetchall()
        other = [Path(folder) for folder, in rows if folder != str(d)]
        if row['step']!='draft':
            r.require((str(d),) in rows,'Missing campaign reservation')
        r.require(len(other) <= 1, 'Campaign already has two rounds')
        r.require(not (d/'stopped.json').exists(), 'Stopped round')
        for prev in other:
            stop = r.read(prev/'stopped.json')
            old = r.read(prev/'lock.json')
            r.require(stop['lock']==r.digest(old) and old['mode']==state['mode'] and
                      campaign(old)==key, 'Previous round must be closed before switching')
            if state['mode'] != 'calibration':
                prior = {p['sha256'] for p in [old['refs'][0],old['pose_b']] if p}
                r.require(not prior.intersection(p['sha256'] for p in [state['refs'][0],state['pose_b']] if p),
                          'Use a different pose after stopping')
        for name in row['jobs']:
            route = name if row['step']=='draft' else r.read(d/'selection.json')['winner']
            db.execute('INSERT INTO calls VALUES(?,?,?,?,?,?,?,?)',
                       (*key,str(d),row['step'],name,route,r.digest(row)))
            n = db.execute('SELECT COUNT(*) FROM calls WHERE folder=? AND route=?',(str(d),route)).fetchone()[0]
            r.require(n<=3,'Maximum three requests per route')
        total = db.execute('SELECT COUNT(*) FROM calls WHERE event=? AND slot=? AND campaign=?',key).fetchone()[0]
        r.require(total<=6,'Maximum six requests per campaign')


def tournament(d, state, outputs):
    if not outputs:
        return
    items = dict(outputs)
    if state['original']:
        items['original'] = state['original']
    order = list(items)
    boxes = []
    for name in order:
        if name=='original' and state['mode']=='redesign':
            boxes.append(state['spec']['original_boxes'])
        else:
            boxes.append([list(map(float,x.split(','))) for x in r.branch(state,name)['face_boxes'].split(';')])
    # The CLI shuffles, so resolve its private key before recording the anonymous IDs.
    board = d/'views.png'
    r.run_script('build_tournament_strip.py','tournament','--candidates',*[items[k]['path'] for k in order],
                 '--boxes', json.dumps(boxes),'--out',board)
    paths = r.read(board.with_suffix('.private.json'))
    bypath = {v['path']:k for k,v in items.items()}
    key = {str(i):bypath[path] for i,path in enumerate(paths,1)}
    r.require(set(key.values())==set(items),'Incomplete anonymization')
    card = dict(lock=r.digest(state),board=r.image(board),key=key,images=items)
    r.write(d/'tournament.json',card)
    r.write(d/'judge.json',dict(card=r.digest(card),reviewer='',best='',verdict='',reason='',
                                views={k:dict(face='',composition='',usable=None,repairable='') for k in key}))


def judge(d,state):
    card = r.read(d/'tournament.json')
    form = r.read(d/'judge.json')
    r.require(card['lock']==r.digest(state) and r.image(d/'views.png')==card['board']
              and form['card']==r.digest(card),'Comparison changed')
    for ref in card['images'].values():
        r.require(r.image(ref['path'])==ref,'Compared input changed')
    r.require(form['reviewer'].strip() and form['reason'].strip() and set(form['views'])==set(card['key']),
              'Incomplete judge')
    for view in form['views'].values():
        r.require(view['face'].strip() and view['composition'].strip() and type(view['usable']) is bool,
                  'Review each face and composition separately')
    best = str(form['best'])
    expected = {'new':'USABLE','redesign':'GENUINE_UPGRADE','calibration':'TARGET_FIXED'}[state['mode']]
    r.require(form['verdict']==expected and best in card['key'] and card['key'][best]!='original'
              and (form['views'][best]['usable'] or (state['mode']!='calibration' and form['views'][best].get('repairable','').strip())), 'No eligible winner. Stop or reconsider the comparative evidence.')
    return card['key'][best], r.digest(form)


def local_delta(state, candidate):
    """Compare the actual runtime preview outside the declared edit, at original scale."""
    with Image.open(state['original']['path']) as im:
        base=im.convert('RGB')
    with Image.open(candidate) as im:
        result=im.convert('RGB').resize(base.size, Image.Resampling.LANCZOS)
    mask=Image.new('L',base.size,0)
    draw=ImageDraw.Draw(mask)
    for rect in state['spec']['edit_boxes']:
        draw.rectangle(tuple(round(v*n) for v,n in zip(rect,base.size*2)),fill=255)
    diff=ImageChops.difference(base,result)
    def mean(region):
        return sum(ImageStat.Stat(diff,region).mean)/3
    r.require(mask.getextrema()==(0,255),'Declare editable and protected pixels')
    inside, outside=mean(mask),mean(ImageChops.invert(mask))
    r.require(inside>0,'Target unchanged')
    return dict(edit_mae=inside,protected_mae=outside,review_drift=outside>=inside)


def outcome_dir(d):
    # Closed ledgers stay immutable, even when a review is completed later.
    return d.parent/'cg-reviews' if (d/'stopped.json').exists() else d


def stats():
    from contextlib import closing
    with closing(connect()) as db:
        rows=db.execute('SELECT folder,branch FROM calls').fetchall()
    valid=usable=judged=pairs=hits=approved=rejected=outcomes=0
    for folder in {d for d,_ in rows}:
        d=Path(folder)
        branches=[name for path,name in rows if path==folder]
        valid+=sum((d/f'{k}.result.json').exists() and r.read(d/f'{k}.result.json')['status']=='output' for k in branches)
        if 'b' in branches and not (d/'judge.json').exists():
            if all((d/f'{k}.result.json').exists() and r.read(d/f'{k}.result.json')['status']=='error'
                   for k in ('a','b')):
                pairs+=1
        if (d/'judge.json').exists() and 'b' in branches:
            form=r.read(d/'judge.json')
            key=r.read(d/'tournament.json')['key']
            flags=[form['views'][k]['usable'] for k,v in key.items() if v!='original']
            if flags and all(type(v) is bool for v in flags):
                judged+=len(flags)
                usable+=sum(flags)
                pairs+=1
                hits+=int(any(flags))
        d = outcome_dir(d)
        if (d/'outcome.json').exists():
            outcome=r.read(d/('installed.json' if (d/'installed.json').exists() else 'outcome.json'))['outcome']
            approved+=outcome=='installed'
            rejected+=outcome=='rejected'
            outcomes+=1
    return dict(requests=len(rows), outputs=valid, judged_drafts=judged, judged_pairs=pairs,
                draft_yield=usable/judged if judged else None, pair_yield=hits/pairs if pairs else None,
                requests_per_install=len(rows)/approved if approved else None,
                author_rejection=rejected/outcomes if outcomes else None)
