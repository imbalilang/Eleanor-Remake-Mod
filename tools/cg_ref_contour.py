"""Reference 2028 contour test. No semantic inference. Coordinates are 1024-wide source pixels."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import argparse
import cv2 as cv
import numpy as np
from PIL import Image, ImageOps
from cg_blind import ROOT, read, write, sha

BASE=ROOT/'Art/qa/ref02'
ORIGIN='dacad4ceade16cdd526b30baa636932f11a6673dab3b76788e133d74e52ff32e'
# Only lines belonging to the source drawing. Deliberately omit clothing, hair, pillow and props.
LINES={
 'far_hand':[
 [(104,445),(83,445),(63,442),(45,448),(42,456),(46,463),(40,477),(42,485),(39,497),(44,504),(67,504),(79,497),(92,484),(106,475)],
 [(47,461),(59,458),(72,450)],[(44,479),(57,473),(66,463)],[(43,489),(57,486),(65,478)],[(48,500),(58,498),(71,482)]],
 'near_hand':[
 [(107,474),(105,461),(114,451),(111,444),(117,439),(116,430),(125,426),(127,415),(134,414),(142,428),(145,418),(151,423),(166,451),(170,479)],
 [(117,429),(127,432),(139,448)],[(113,441),(123,443),(134,457)],[(110,452),(119,453),(128,463)],[(144,428),(147,443),(141,454)]],
 'far_arm':[
 [(155,432),(198,418),(237,407),(267,402),(320,412),(370,425),(424,439)],
 [(171,461),(209,458),(252,456)]],
 'near_arm':[
 [(113,479),(143,505),(180,559),(210,611),(229,636),(250,642),(312,642),(390,637),(450,630),(522,611)],
 [(171,484),(202,525),(238,570),(260,593),(327,591),(389,582)]],
 'profile':[
 [(356,469),(377,479),(398,501),(394,511),(380,513),(374,524),(365,540),(355,547)],
 [(320,515),(325,497),(330,491)]],
 'neck':[
 [(359,550),(375,562),(396,562),(410,571)],[(394,506),(405,516),(423,520),(439,516)]],
 'torso':[
 [(494,429),(519,410),(541,402),(565,397),(574,399),(588,411),(610,438),(624,449),(650,453),(674,451),(708,439)],
 [(535,606),(562,604),(594,593),(623,586),(646,590),(688,606),(718,617)]],
 'hips':[
 [(709,439),(750,430),(803,420),(833,417),(867,418),(904,427),(949,444),(991,462),(1017,467)],
 [(713,618),(781,635),(814,639),(860,640),(907,634),(965,620),(1018,598)]],
 'leg_split':[[(802,516),(838,511),(878,512),(924,517),(983,527),(1019,529)]]}
# Frozen before scoring. Distances in original reference pixels. Local bends cannot be registered away.
LIMIT={'far_hand':4,'near_hand':4,'profile':5,'neck':6,'near_arm':7,'far_arm':7,'torso':10,'hips':10,'leg_split':8}
ANCHORS=('near_arm','far_arm','hips')
# Orientation is undirected. Only the closest three of twelve bins count as matches.
BINS=12
CENTER=np.array([512,512])
cv.setNumThreads(1)


def load(path):
    with Image.open(path) as im:
        return np.asarray(ImageOps.fit(im.convert('L'),(1024,576),Image.Resampling.LANCZOS))


def edges(img):
    smooth=cv.GaussianBlur(img,(5,5),1)
    dx=cv.Sobel(smooth,cv.CV_32F,1,0)
    dy=cv.Sobel(smooth,cv.CV_32F,0,1)
    mask=cv.Canny(smooth,22,56,L2gradient=True)>0
    bins=(np.rint(np.arctan2(dy,dx)*BINS/np.pi).astype(int)%BINS).astype(np.uint8)
    return mask,bins


def distmap(mask,bins):
    return np.stack([cv.distanceTransform((~(mask & ((bins.astype(int)-i+1)%BINS<=2))).astype('uint8'),
                                          cv.DIST_L2,5) for i in range(BINS)])


def guides():
    result={}
    for k,polys in LINES.items():
        xy=[]
        for line in polys:
            for a,b in zip(line,line[1:]):
                xy.extend(np.linspace(a,b,max(2,int(np.linalg.norm(np.subtract(a,b)))),endpoint=False))
        result[k]=np.rint(xy).astype(int)-[0,224]
    return result


def source_points(im):
    # Intersect narrow guide corridors with real edges to suppress annotation error.
    mask,bins=edges(im)
    y,x=np.where(mask)
    pts={}
    for k,p in guides().items():
        line=np.zeros_like(im)
        line[p[:,1],p[:,0]]=1
        region=cv.dilate(line,cv.getStructuringElement(cv.MORPH_ELLIPSE,(9,9)))>0
        sel=region[y,x]
        pts[k]=np.stack([x[sel],y[sel],bins[y[sel],x[sel]]],axis=1)
        if len(pts[k])<20:
            raise ValueError('Insufficient reference: '+k)
    return pts


def register(img,pts):
    # Search a single global isotropic scale and translation. Do not rotate or locally deform.
    mask,bins=edges(img)
    field=distmap(mask,bins)
    p=np.concatenate([pts[k][::5] for k in ANCHORS])
    xy=p[:,:2]-[512,288]
    def evaluate(transforms):
        stack=np.array(transforms)
        q=np.rint(xy[None]*stack[:,0,None,None]+stack[:,None,1:]+[512,288]).astype(int)
        x,y=q.transpose(2,0,1)
        inside=(x>=0)&(x<1024)&(y>=0)&(y<576)
        cost=np.where(inside,field[p[:,2],np.clip(y,0,575),np.clip(x,0,1023)],16)
        value=np.minimum(cost,14).mean(axis=1)+.006*np.abs(stack[:,1:]).sum(axis=1)+2*np.abs(1-stack[:,0])
        return transforms[int(value.argmin())],round(float(value.min()),3)
    best,_=evaluate([(s,x,y) for s in (.92,.96,1.,1.04,1.08) for x in range(-40,41,5) for y in range(-50,51,5)])
    s,x,y=best
    best,cost=evaluate([(s+i*.01,x+j,y+k) for i in range(-3,4) for j in range(-4,5) for k in range(-4,5)])
    s,x,y=best
    mat=np.array([[s,0,512*(1-s)+x],[0,s,288*(1-s)+y]])
    out=cv.warpAffine(img,mat,(1024,576),flags=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REPLICATE)
    return out,dict(scale=round(s,3),dx=x,dy=y,cost=cost)


def sample(field,p):
    return field[p[:,2],p[:,1],p[:,0]]


def stats(d,t):
    return dict(p80=round(float(np.percentile(d,80)),2),missing=round(float((d>t).mean()),3))


def far_edge(im):
    # Estimate the long rear bed edge on unobstructed spans. No inference about camera angle.
    grad=np.abs(cv.Sobel(cv.GaussianBlur(im,(5,5),1),cv.CV_32F,0,1))
    votes=cv.dilate((grad>45).astype('uint8'),np.ones((5,1),'uint8'))
    def span(a,b):
        ratio=votes[22:169,a:b].mean(axis=1)
        y=int(np.argmax(ratio))+22
        return y+224,round(float(ratio.max()),3)
    return [span(100,425),span(615,930)]


def scene(ref,im):
    a,b=far_edge(ref),far_edge(im)
    usable=all(c>=.48 for _,c in a+b)
    delta=[v[0]-u[0] for u,v in zip(a,b)]
    if abs(b[0][0]-b[1][0])>18:
        usable=False
    return dict(lines=b,dy=delta,usable=usable,flag=usable and abs(sum(delta)/2)>32)


def compare(ref,im,prior,pts):
    field=distmap(*edges(im))
    zones={}
    for k,p in pts.items():
        a=stats(sample(field,p),LIMIT[k])
        zones[k]=dict(original=a,flag=a['missing']>.3)
    # Compare actual strokes in corresponding corridors against the preceding version.
    if prior is not None:
        pm,pb=edges(prior)
        oldfield=distmap(pm,pb)
        cm,cb=edges(im)
        for k,p in pts.items():
            line=np.zeros_like(im)
            line[p[:,1],p[:,0]]=1
            region=cv.distanceTransform(1-line,cv.DIST_L2,5)<=max(12,LIMIT[k]*2)
            d=[]
            for mask,bins,f in [(pm,pb,field),(cm,cb,oldfield)]:
                y,x=np.where(region & mask)
                d.extend(f[bins[y,x],y,x])
            if len(d)<20:
                zones[k]['previous']=None
                continue
            b=stats(np.asarray(d),LIMIT[k])
            zones[k].update(previous=b,changed=b['missing']>.3)
    return dict(zones=zones,scene=scene(ref,im))


def detect(base,out):
    pub=base/'public'
    lock=read(base/'lock.json')
    if {p.relative_to(pub).as_posix():sha(p) for p in pub.rglob('*.png')}!=lock['images']:
        raise ValueError('Packet changed')
    source=Path(read(ROOT/'Art/archive/revolution-barracks-2026-12-20/APPROVED.json')['shots']['CG02']['composition_reference']['path'])
    if sha(source)!=ORIGIN or not np.array_equal(load(source),load(pub/'reference.png')):
        raise ValueError('Expected 2028')
    ref=load(source)
    pts=source_points(ref)
    cache={}
    out.mkdir(exist_ok=False,parents=True)
    write(out/'lock.json',dict(code=sha(Path(__file__)),inputs=sha(base/'lock.json'),key=lock['key'],
          ref=ORIGIN,limits=LIMIT,min_missing=.30,points={k:len(v) for k,v in pts.items()},bed=far_edge(ref)))
    def get(path):
        h=sha(path)
        if h not in cache:
            cache[h]=register(load(path),pts)
        return cache[h]
    results={}
    for folder in sorted(i for i in pub.iterdir() if i.is_dir()):
        im,registration=get(folder/'image.png')
        prior=get(folder/'prior.png')[0] if (folder/'prior.png').exists() else None
        results[folder.name]=dict(sha256=sha(folder/'image.png'),registration=registration,**compare(ref,im,prior,pts))
    write(out/'votes.json',results)
    write(out/'seal.json',dict(lock=sha(out/'lock.json'),votes=sha(out/'votes.json')))


def score(base,out):
    seal=read(out/'seal.json')
    lock=read(out/'lock.json')
    if seal!=dict(lock=sha(out/'lock.json'),votes=sha(out/'votes.json')) or lock['code']!=sha(Path(__file__)) or lock['key']!=sha(base/'key.json'):
        raise ValueError('Changed votes, engine or labels')
    votes=read(out/'votes.json')
    labels=read(base/'key.json')
    if set(votes)!=set(labels):
        raise ValueError('Incomplete')
    rows={}
    mapping={'extra_digit':'far_hand','hands':'far_hand','neck':'neck','profile':'profile','perspective':'scene'}
    for t,v in votes.items():
        l=labels[t]
        if v['sha256']!=l['image_sha256']:
            raise ValueError('Wrong sample')
        flags=[k for k,z in v['zones'].items() if z['flag']]
        changes=[k for k,z in v['zones'].items() if z.get('changed')]
        if v['scene']['flag']:
            flags.append('scene')
        wanted=[mapping[x] for x in l['issues'] or [] if x in mapping]
        rows[l['name']]=dict(token=t,original=flags,previous=changes,expected=wanted,
                             hit=[k for k in wanted if k in flags],bed_measurable=v['scene']['usable'])
    total=sum(len(r['expected']) for r in rows.values())
    hits=sum(len(r['hit']) for r in rows.values())
    write(out/'result.json',dict(region_hits=hits,known=total,rows=rows))
    print(hits,total)
    for k,r in rows.items():
        print(k,' '.join(r['original']),'|',' '.join(r['previous']))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action',choices=['detect','score'])
    cli.add_argument('folder',type=Path)
    args=cli.parse_args()
    (detect if args.action=='detect' else score)(BASE,args.folder)
