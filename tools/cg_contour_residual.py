"""Post-run diagnostics for 2028. Keep the absolute drift and the residual after rigid translation separate."""
from cg_ref_contour import BASE, ORIGIN, load, edges, register, distmap, source_points, read, write, sha, stats, LIMIT
from pathlib import Path
import sys
from PIL import Image, ImageOps
import cv2 as cv
import numpy as np


def translate(field,points,radius=16):
    # One shared shift per connected area. No scaling, rotation, or per-finger matching.
    y,x=np.mgrid[-radius:radius+1,-radius:radius+1]
    offsets=np.column_stack([x.ravel(),y.ravel()])
    p=points[::2]
    x,y=(p[None,:,:2]+offsets[:,None,:]).transpose(2,0,1)
    valid=(x>=0)&(x<field.shape[2])&(y>=0)&(y<field.shape[1])
    d=field[p[:,2],np.clip(y,0,field.shape[1]-1),np.clip(x,0,field.shape[2]-1)]
    loss=np.minimum(np.where(valid,d,12),12).mean(1)+.018*np.abs(offsets).sum(1)
    return offsets[loss.argmin()]


def bed(path,reg):
    # Only valid for the pawnshop red mat. Find sustained chroma onset, not the strongest wall seam.
    with Image.open(path) as im:
        rgb=np.array(ImageOps.fit(im.convert('RGB'),(1024,576),Image.Resampling.LANCZOS),dtype=float)
    r,g,b=rgb.transpose(2,0,1)
    red=((r>1.65*g)&(r>1.5*b)&(r>65)).astype('float32')
    mask=cv.blur(red,(5,13))>.78
    def span(x0,x1):
        stripe=mask[42:212,x0:x1]
        top=stripe.argmax(0)
        usable=top[(top>0)&(top<158)]
        if len(usable)<.45*(x1-x0):
            return None
        y=42+np.median(usable)-4
        return round(float(512+(y-288-reg['dy'])/reg['scale']),1)
    return [span(145,368),span(630,915)]


def diagnose(frame,pts):
    field=distmap(*edges(frame))
    result={}
    for keys in [('far_hand','near_hand'),('profile','neck'),('leg_split',),('hips',),('torso',)]:
        shift=translate(field,np.concatenate([pts[k] for k in keys]))
        for k in keys:
            x,y,angle=pts[k].T
            x=x+shift[0]
            y=y+shift[1]
            valid=(x>=0)&(x<1024)&(y>=0)&(y<576)
            d=field[angle[valid],y[valid],x[valid]]
            result[k]=dict(shift=shift.tolist(),coverage=round(float(valid.mean()),3),**stats(d,LIMIT[k]))
    return result


def run(folder):
    pub=BASE/'public'
    src=pub/'reference.png'
    lock=read(folder/'lock.json')
    if lock['ref']!=ORIGIN or lock['inputs']!=sha(BASE/'lock.json') or sha(folder/'votes.json')!=read(folder/'seal.json')['votes']:
        raise ValueError('Unexpected test set')
    pts=source_points(load(src))
    data=read(folder/'votes.json')
    result={}
    for token,v in data.items():
        p=pub/token/'image.png'
        if sha(p)!=v['sha256']:
            raise ValueError('Wrong sample')
        im,reg=register(load(p),pts)
        if reg!=v['registration']:
            raise ValueError('Registration not reproducible')
        result[token]=dict(zones=diagnose(im,pts),red_top=bed(p,reg))
    write(folder/'diagnostic.json',dict(code=sha(Path(__file__)),posthoc=True,samples=result))
    for name,row in read(folder/'result.json')['rows'].items():
        a=result[row['token']]
        print(name,a['red_top'],[round(z['missing']*100) for z in a['zones'].values()],a['zones']['far_hand']['shift'],a['zones']['profile']['shift'])


if __name__=='__main__':
    run(Path(sys.argv[1]))
