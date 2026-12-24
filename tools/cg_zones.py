"""Nonsemantic contour audit. Reference frame, visible crop, trace roles and coupled shifts are explicit."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import argparse,json
import numpy as np
import cv2 as cv
from PIL import Image,ImageOps
from cg_ref_contour import ROOT,edges,distmap,stats,sha,read,write
from cg_contour_residual import translate

CONFIG=ROOT/'Art/qa/contours'
MAID=ROOT/'Art/maid-steps-cg03-2026-12-17'
ARCH=ROOT/'Art/archive/maid-night-steps-2026-12-17'
CROP=read(ARCH/'manifest.json')['shots']['CG03']['cropXYWH']
THRESHOLD=.30


def frame(path,size,mode='center'):
    with Image.open(path) as src:
        im=src.convert('L')
    mask=Image.new('L',im.size,255)
    if mode=='crop':
        x,y,w,h=CROP
        if abs(im.width/im.height-w/h)>.002:
            raise ValueError('Expected archived landscape frame')
        canvas=Image.new('L',(1254,1254))
        canvas.paste(im.resize((w,h),Image.Resampling.LANCZOS),(x,y))
        im=canvas
        mask=Image.new('L',canvas.size)
        mask.paste(255,(x,y,x+w,y+h))
    elif mode=='offset':
        x,y=read(MAID/'067104-locked.json')['offset']
        im=im.crop((x,y,x+1024,y+1024))
        mask=Image.new('L',im.size,255)
    elif mode!='center':
        raise ValueError(mode)
    return (np.asarray(ImageOps.fit(im,size,Image.Resampling.LANCZOS)),
            np.asarray(ImageOps.fit(mask,size,Image.Resampling.NEAREST)))


def traces(im,cfg):
    m,b=edges(im)
    y,x=np.where(m)
    pts={}
    for k,(role,limit,group,lines) in cfg['zones'].items():
        if role not in ('strict','limited') or not group or limit<=0:
            raise ValueError(k)
        corridor=np.zeros_like(im)
        for line in lines:
            for u,v in zip(line,line[1:]):
                p=np.rint(np.linspace(u,v,max(2,int(np.linalg.norm(np.subtract(u,v)))),endpoint=False)).astype(int)
                if (p<0).any() or (p>=np.array(im.shape[::-1])).any():
                    raise ValueError(k+' outside frame')
                corridor[p[:,1],p[:,0]]=1
        region=cv.dilate(corridor,cv.getStructuringElement(cv.MORPH_ELLIPSE,(9,9)))
        sel=region[y,x]>0
        pts[k]=np.stack([x[sel],y[sel],b[y[sel],x[sel]]],axis=1)
        if len(pts[k])<20 and k in cfg['anchors']:
            raise ValueError(k+' insufficient reference edges')
    return pts


def register(im,mask,points,anchors):
    h,w=im.shape
    center=np.array([w/2,h/2])
    m,b=edges(im)
    field=distmap(m & (mask>0),b)
    p=np.concatenate([points[k][::5] for k in anchors])
    xy=p[:,:2]-center
    def choose(options):
        scores=[]
        for j in range(0,len(options),200):
            stack=np.array(options[j:j+200])
            q=np.rint(xy[None]*stack[:,0,None,None]+stack[:,None,1:]+center).astype(int)
            x,y=q.transpose(2,0,1)
            keep=(x>=0)&(x<w)&(y>=0)&(y<h)
            x,y=x.clip(0,w-1),y.clip(0,h-1)
            val=np.where(keep & (mask[y,x]>0),field[p[:,2],y,x],16)
            scores.extend(np.minimum(val,14).mean(axis=1)+.006*np.abs(stack[:,1:]).sum(axis=1)+2*np.abs(1-stack[:,0]))
        return options[int(np.argmin(scores))],round(float(min(scores)),3)
    (s,x,y),_=choose([(s,x,y) for s in (.92,.96,1.,1.04,1.08) for x in range(-40,41,5) for y in range(-50,51,5)])
    (s,x,y),cost=choose([(s+i*.01,x+j,y+k) for i in range(-3,4) for j in range(-4,5) for k in range(-4,5)])
    mat=np.array([[s,0,center[0]*(1-s)+x],[0,s,center[1]*(1-s)+y]])
    img=cv.warpAffine(im,mat,(w,h),flags=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP,borderMode=cv.BORDER_REPLICATE)
    valid=cv.warpAffine(mask,mat,(w,h),flags=cv.INTER_NEAREST|cv.WARP_INVERSE_MAP)
    valid=cv.erode(valid,np.ones((9,9),'uint8'))>0
    m,b=edges(img)
    return distmap(m & valid,b),valid,dict(scale=round(s,3),dx=x,dy=y,cost=cost)


class Audit:
    def __init__(self,profile):
        self.cfg=read(CONFIG/(profile+'.json'))
        src=ROOT/self.cfg['source']
        if sha(src)!=self.cfg['sha256']:
            raise ValueError('Reference changed '+str(src))
        self.size=tuple(self.cfg['size'])
        self.pts=traces(frame(src,self.size)[0],self.cfg)
        self.groups={}
        for k,(role,t,g,lines) in self.cfg['zones'].items():
            self.groups.setdefault(g,[]).append(k)

    def measure(self,path,mode='center'):
        field,valid,reg=register(*frame(path,self.size,mode),self.pts,self.cfg['anchors'])
        h,w=valid.shape
        out={}
        for group,keys in self.groups.items():
            allpts=np.concatenate([self.pts[k] for k in keys])
            visible=allpts[valid[allpts[:,1],allpts[:,0]]]
            shift=translate(field,visible) if len(visible)>=20 else np.zeros(2,dtype=int)
            for k in keys:
                role,t,_,_=self.cfg['zones'][k]
                p=self.pts[k]
                x,y,a=p.T
                u,v=x+shift[0],y+shift[1]
                ok=(u>=0)&(u<w)&(v>=0)&(v<h)&valid[y,x]&valid[v.clip(0,h-1),u.clip(0,w-1)]
                coverage=float(ok.mean()) if len(ok) else 0.0
                info=dict(role=role,source_points=len(p),group=group,shift=shift.tolist(),coverage=round(coverage,3))
                out[k]=info
                if coverage<.80 or ok.sum()<20:
                    info.update(state='unmeasured')
                    continue
                raw=stats(field[a[ok],y[ok],x[ok]],t)['missing']
                residual=stats(field[a[ok],v[ok],u[ok]],t)['missing']
                reason='shape' if residual>THRESHOLD else 'position' if raw>THRESHOLD or max(abs(shift))>=16 else 'within'
                info.update(raw=raw,residual=residual,state=reason)
        return dict(image=sha(path),framing=mode,registration=reg,zones=out,
                    strict_shape=[k for k,z in out.items() if z['role']=='strict' and z['state']=='shape'],
                    strict_position=[k for k,z in out.items() if z['role']=='strict' and z['state']=='position'],
                    limited=[k for k,z in out.items() if z['role']=='limited' and z['state'] in ('position','shape')],
                    unmeasured=[k for k,z in out.items() if z['state']=='unmeasured'],auto_accept=False)


def batch(out):
    out.mkdir(exist_ok=False,parents=True)
    profiles=['2028','2030','2030-v3','067104_1','067104-approved']
    write(out/'lock.json',dict(code={p.name:sha(p) for p in [Path(__file__),ROOT/'tools/cg_ref_contour.py',ROOT/'tools/cg_contour_residual.py']},
          profiles={k:sha(CONFIG/(k+'.json')) for k in profiles},crop=CROP,threshold=THRESHOLD))
    chain={f'V{i}':(MAID/('master'+(f'-v{i}' if i>1 else '')+'.png'),'center') for i in range(1,9)}
    chain['runtime']=(ARCH/'CG01-960.png','center')
    if sha(chain['V3'][0])!=sha(ARCH/'CG01-master.png'):
        raise ValueError('V3 archive mismatch')
    other={k:(MAID/('067104-'+k+'.png'),'offset' if k=='locked-shop' else 'center')
           for k in 'identity head portrait-v2 hunyuan costume shop final grip retry locked locked-shop scene wide'.split()}
    archived={'master':(ARCH/'CG03-master.png','crop'),'runtime':(ARCH/'CG03-960.png','crop')}
    for file in read(ARCH/'manifest.json')['files']:
        if file['file'].startswith(('CG01','CG03')) and sha(ARCH/file['file'])!=file['sha256'].lower():
            raise ValueError(file['file'])
    old=ROOT/'Art/qa/ref02'
    packet={v['name']:(old/'public'/k/'image.png','center') for k,v in read(old/'key.json').items()}
    for profile,items in [('2028',packet),('2030',chain),('2030-v3',chain),
                          ('067104_1',{**other,**archived}),('067104-approved',{k:(p,'center') for k,(p,_) in archived.items()})]:
        engine=Audit(profile)
        results={k:engine.measure(p,mode) for k,(p,mode) in items.items()}
        write(out/(profile+'.json'),results)
        print(profile,len(items),flush=True)
    write(out/'seal.json',{p.name:sha(p) for p in out.glob('*.json')})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile',help='profile stem, or batch for regression')
    parser.add_argument('path',type=Path)
    parser.add_argument('--mode',choices=['center','offset','crop'],default='center')
    a=parser.parse_args()
    if a.profile=='batch':
        batch(a.path)
    else:
        print(json.dumps(Audit(a.profile).measure(a.path,a.mode),indent=2))

