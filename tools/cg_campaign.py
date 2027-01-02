"""Shot-level spending and blind comparison. No calls to image providers."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from PIL import Image, ImageDraw, ImageChops, ImageStat

if __package__:
    from . import cg_recipe as r, cg_direction as director, cg_cold as cold
else:
    import cg_recipe as r, cg_direction as director, cg_cold as cold

EXTRA_COLUMNS = (
    ('status', "TEXT DEFAULT 'IN_FLIGHT'"),
    ('started_at', 'TEXT'),
    ('finished_at', 'TEXT'),
    ('error_code', 'TEXT'),
    ('latency_ms', 'INTEGER'),
    ('request_bytes', 'INTEGER'),
    ('cost_usd', 'REAL'),
)


def _utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def campaign(state):
    event,slot,task = (state['spec'][k].strip().casefold() for k in ('event','slot','campaign'))
    if slot.startswith('cg'):
        slot=slot[2:]
    return event,slot.zfill(2),task


def connect():
    root = r.ROOT/'Art/.cg-campaigns'
    root.mkdir(parents=True, exist_ok=True)
    db_path = root/'requests.sqlite3'
    existed = db_path.exists() and db_path.stat().st_size > 0
    db = None
    try:
        db = sqlite3.connect(db_path, timeout=15)
        if existed:
            chk = db.execute('PRAGMA quick_check').fetchone()
            if not chk or chk[0] != 'ok':
                db.close()
                raise ValueError(f'CORRUPT_LEDGER: {db_path} failed PRAGMA quick_check ({chk}). '
                                 'Refusing to silently reset budget; inspect or archive manually.')
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if 'calls' not in tables:
                db.close()
                raise ValueError(f'CORRUPT_LEDGER: {db_path} missing required calls table. '
                                 'Refusing to silently reset budget; inspect or archive manually.')
        db.execute("""CREATE TABLE IF NOT EXISTS calls(
          event TEXT, slot TEXT, campaign TEXT, folder TEXT, step TEXT, branch TEXT, route TEXT,
          request TEXT, PRIMARY KEY(folder,step,branch))""")
        cols = {row[1] for row in db.execute('PRAGMA table_info(calls)').fetchall()}
        required_base = {'event', 'slot', 'campaign', 'folder', 'step', 'branch', 'route', 'request'}
        if not required_base <= cols:
            db.close()
            raise ValueError(f'CORRUPT_LEDGER: {db_path} calls table schema invalid ({sorted(cols)}).')
        for col, col_def in EXTRA_COLUMNS:
            if col not in cols:
                db.execute(f'ALTER TABLE calls ADD COLUMN {col} {col_def}')
        return db
    except sqlite3.DatabaseError as exc:
        if db is not None:
            db.close()
        raise ValueError(f'CORRUPT_LEDGER: {db_path} cannot be opened ({exc}). '
                         'Refusing to silently reset budget; inspect or archive manually.') from exc


def settle(d, step, branch, *, status, error_code=None, latency_ms=None, request_bytes=None, cost_usd=None):
    """Transition a reserved IN_FLIGHT call row to OUTPUT/ERROR with structured telemetry."""
    from contextlib import closing
    with closing(connect()) as db, db:
        db.execute(
            """UPDATE calls SET status=?, finished_at=?, error_code=?, latency_ms=?, request_bytes=?, cost_usd=?
               WHERE folder=? AND step=? AND branch=?""",
            (status, _utc_now(), error_code, latency_ms, request_bytes, cost_usd, str(d), step, branch),
        )


def active_branch(d):
    return r.read(d/('promotion.json' if (d/'promotion.json').exists() else 'selection.json'))['winner']


def payload(row, name):
    """Hash what the provider receives, ignoring workspace paths and QA notes."""
    refs = row.get('b_refs',row['refs']) if name=='b' else row['refs']
    opts = dict(row['options'][name])
    if row['channel']=='codex_builtin_imagegen':
        r.require(opts.pop('referenced_image_paths')==[p['path'] for p in refs]
                  and opts.pop('prompt')==row['prompt'], 'Builtin payload mismatch')
    return r.digest(dict(model=row['jobs'][name], channel=row['channel'], options=opts,
                         prompt=' '.join(row['prompt'].split()), refs=[p['sha256'] for p in refs]))


def check_repeat(prev, row):
    # Transport failure without a delivered image may be retried in an authorized next round.
    old = r.read(prev/'draft.request.json')
    seen = set()
    for branch in old['jobs']:
        receipt = r.read(prev/f'{branch}.result.json')
        r.require(receipt['request']==r.digest(old) and receipt['status'] in ('error','output'),
                  'Incomplete previous draft receipt')
        if receipt['status']=='output':
            seen.add(payload(old,branch))
    for branch in row['jobs']:
        r.require(payload(row,branch) not in seen, 'DUPLICATE_PAYLOAD: same draft already produced an image')


def reserve(d, state, row):
    """Series of at most two paired rounds. Both drafts count, also on failure."""
    from contextlib import closing
    key = campaign(state)
    with closing(connect()) as db, db:
        db.execute('BEGIN IMMEDIATE')
        rows = db.execute("SELECT DISTINCT folder FROM calls WHERE event=? AND printf('%02d',cast(replace(lower(slot),'cg','') as integer))=? AND campaign=?",key).fetchall()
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
            if row['step']=='draft':
                check_repeat(prev,row)
            if state['mode'] != 'calibration':
                prior = {p['sha256'] for p in [old['refs'][0],old['pose_b']] if p}
                r.require(not prior.intersection(p['sha256'] for p in [state['refs'][0],state['pose_b']] if p),
                          'Use a different pose after stopping')
        now = _utc_now()
        for name in row['jobs']:
            route = name if row['step']=='draft' else active_branch(d)
            db.execute(
                'INSERT INTO calls(event,slot,campaign,folder,step,branch,route,request,status,started_at) VALUES(?,?,?,?,?,?,?,?,?,?)',
                (*key,str(d),row['step'],name,route,r.digest(row),'IN_FLIGHT',now),
            )
            n = db.execute('SELECT COUNT(*) FROM calls WHERE folder=? AND route=?',(str(d),route)).fetchone()[0]
            r.require(n<=3,'Maximum three requests per route')
        total = db.execute("SELECT COUNT(*) FROM calls WHERE event=? AND printf('%02d',cast(replace(lower(slot),'cg','') as integer))=? AND campaign=?",key).fetchone()[0]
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
    if state.get('cold_read'):
        card['cold']=cold.prepare(d,state,card)
    r.write(d/'tournament.json',card)
    if not state.get('cold_read'):
        open_ballot(d,state,card)


def open_ballot(d,state,card):
    upgrade=state.get('policy') and state['mode']=='redesign'
    r.write(d/'judge.json',dict(card=r.digest(card),reviewer='',best='',verdict='',reason='',
                                views={k:dict(face='',composition='',usable=None,repairable='',score=None,
                                              defects=None,verdict='',**({'vs_original':director.upgrade_form()} if upgrade else {})) for k in card['key']}))


def seal_cold(d,state):
    card=r.read(d/'tournament.json')
    r.require(state.get('cold_read')==cold.SCHEMA and card['lock']==r.digest(state)
              and not (d/'stopped.json').exists(), 'Not an active cold read')
    result=cold.evaluate(d,state,card)
    seal=d/'cold.sealed.json'
    if not seal.exists():
        r.require(not (d/'judge.json').exists(),'Score sheet must follow the cold read')
        r.write(seal,result)
    r.require(result==r.read(seal),'Changed cold read')
    if not (d/'judge.json').exists():
        open_ballot(d,state,card)
    return result


def judge(d,state):
    card = r.read(d/'tournament.json')
    if state.get('cold_read'):
        r.require((d/'cold.sealed.json').is_file() and (d/'judge.json').is_file(),
                  'Complete cold/observations.json and run cold-seal before judging')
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
    if state['pipeline']==r.VERSION:
        for view in form['views'].values():
            r.require(type(view.get('defects')) is int and view['defects']>=0 and
                      type(view.get('score')) in (int,float) and 0<=view['score']<=10 and
                      view.get('verdict') in (expected,'REJECT','ORIGINAL','SIDEGRADE'),
                      'Each view needs an independent score, verdict and structural defect count')
            r.require(not view['usable'] or (view['score']>=8 and view['defects']==0),
                      'A usable view cannot be below 8 or contain a structural defect')
        r.require(sum(form['views'][k]['defects'] for k,n in card['key'].items() if n!='original')<2,
                  'Two structural defects: stop this round')
        r.require(form['views'][best]['score']>=8 and form['views'][best]['verdict']==expected,
                  'Winner must qualify on its own')
    if state.get('policy') and state['mode']=='redesign':
        for k,view in form['views'].items():
            if card['key'][k]=='original':
                r.require(view['verdict']=='ORIGINAL','Identify the shipped comparison')
                continue
            director.validate_upgrade(view.get('vs_original',{}),eligible=view['usable'] or k==best)
    if state.get('cold_read'):
        sealed=cold.check(d,state,card,form)
        return card['key'][best], r.digest(dict(form=form,cold=sealed))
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


def stats(version=None, policy=None, reading=None):
    from contextlib import closing
    with closing(connect()) as db:
        calls=db.execute('SELECT folder,branch,event,slot,campaign,status FROM calls').fetchall()
    rows=[(d,b) for d,b,*_ in calls]
    in_flight=sum(1 for d,b,e,s,c,st in calls if st=='IN_FLIGHT' and not (Path(d)/f'{b}.result.json').exists())
    keys={d:(e.strip().casefold(),s.strip().casefold().removeprefix('cg').zfill(2),c.strip().casefold())
          for d,_,e,s,c,_ in calls}
    if version or policy or reading:
        allowed=set()
        for folder in {d for d,_ in rows}:
            state=r.read(Path(folder)/'lock.json')
            if ((not version or state['pipeline']==version) and
                    (not reading or state.get('cold_read','legacy')==reading) and
                    (not policy or state.get('policy','legacy')==policy)):
                allowed.add(folder)
        rows = [(d,n) for d,n in rows if d in allowed]
    valid=usable=judged=pairs=hits=approved=rejected=outcomes=0
    stopped=promotions=unjudged=0
    causes={}
    tasks={keys[d] for d,_ in rows}
    verified,accepted,decided=set(),set(),set()
    for folder in {d for d,_ in rows}:
        d=Path(folder)
        if (d/'stopped.json').is_file():
            stopped+=1
            cause=r.read(d/'stopped.json').get('cause','unclassified')
            causes[cause]=causes.get(cause,0)+1
        promotions+=int((d/'promotion.json').exists())
        branches=[name for path,name in rows if path==folder]
        valid+=sum((d/f'{k}.result.json').exists() and r.read(d/f'{k}.result.json')['status']=='output' for k in branches)
        if 'b' in branches and not (d/'judge.json').exists():
            if all((d/f'{k}.result.json').exists() and r.read(d/f'{k}.result.json')['status']=='error'
                   for k in ('a','b')):
                pairs+=1
            else:
                unjudged+=1
        if (d/'judge.json').exists() and 'b' in branches:
            form=r.read(d/'judge.json')
            key=r.read(d/'tournament.json')['key']
            flags=[form['views'][k]['usable'] for k,v in key.items() if v!='original']
            if flags and all(type(v) is bool for v in flags):
                judged+=len(flags)
                usable+=sum(flags)
                pairs+=1
                hits+=int(any(flags))
            else:
                unjudged+=1
        key=keys[folder]
        if any(d.glob('*.verified.json')) or any((d.parent/'cg-reviews').glob('*/*.verified.json')):
            verified.add(key)
        d = outcome_dir(d)
        if (d/'outcome.json').exists():
            outcome=r.read(d/('installed.json' if (d/'installed.json').exists() else 'outcome.json'))['outcome']
            decided.add(key)
            if outcome in ('approved','installed'):
                accepted.add(key)
            approved+=outcome=='installed'
            rejected+=outcome=='rejected'
            outcomes+=1
    draft_yield = usable/judged if judged else None
    pair_yield = hits/pairs if pairs else None
    req_per_campaign = len(rows)/len(tasks) if tasks else None
    author_rej = rejected/outcomes if outcomes else None
    anomalies = []
    if in_flight > 0:
        anomalies.append(dict(code='UNFINISHED_IN_FLIGHT', detail=f'{in_flight} reserved call(s) remain IN_FLIGHT without receipt'))
    if judged >= 6 and draft_yield is not None and draft_yield < 0.25:
        anomalies.append(dict(code='LOW_DRAFT_YIELD', detail=f'draft_yield={draft_yield:.2f} (<0.25 over {judged} drafts); inspect reference quality & prompt overconstraint'))
    if len(tasks) >= 3 and req_per_campaign is not None and req_per_campaign > 4.5:
        anomalies.append(dict(code='HIGH_REQUESTS_PER_CAMPAIGN', detail=f'requests_per_campaign={req_per_campaign:.2f} (>4.5); audit Stage-0 reference selection'))
    if outcomes >= 4 and author_rej is not None and author_rej > 0.35:
        anomalies.append(dict(code='HIGH_AUTHOR_REJECTION', detail=f'author_rejection={author_rej:.2f} (>0.35 over {outcomes} decisions); blind rubric may miss user preferences'))
    if len(tasks) >= 10 and stopped == 0 and author_rej is not None and author_rej > 0.20:
        anomalies.append(dict(code='ZERO_STOP_SUSPECT_LENIENCY', detail=f'0 stopped rounds across {len(tasks)} campaigns despite author_rejection={author_rej:.2f}'))
    return dict(pipeline=version or 'all',policy=policy or 'all',reading=reading or 'all',
                stopped_rounds=stopped,stop_causes=causes,promotions=promotions,
                campaigns=len(tasks),verified_campaigns=len(verified),approved_campaigns=len(accepted),
                decided_campaigns=len(decided),undecided_campaigns=len(tasks-decided),
                final_acceptance=len(accepted)/len(decided) if decided else None,
                requests_per_campaign=req_per_campaign,
                pending_ballots=unjudged,decisions=outcomes,installed=approved,usable_drafts=usable,
                requests=len(rows), outputs=valid, judged_drafts=judged, judged_pairs=pairs,
                draft_yield=draft_yield, pair_yield=pair_yield,
                requests_per_install=len(rows)/approved if approved else None,
                author_rejection=author_rej,
                in_flight_calls=in_flight,
                anomalies=anomalies)
