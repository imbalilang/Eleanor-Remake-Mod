"""Offline two-dimensional landmarks for anonymous CG packets. No image uploads."""
import argparse
from pathlib import Path
import hashlib
import numpy as np
from PIL import Image
from cg_blind import sha, read, write, ROOT

CACHE = Path.home()/'.cache/cg_geometry'
REV = '1a7144101628d69ee7a3768d1ee3a094070dc388'
WEIGHTS = {'yolox_l.onnx':'7860ae79de6c89a3c1eb72ae9a2756c0ccfbe04b7791bb5880afabd97855a411',
           'dw-ll_ucoco_384.onnx':'724f4ff2439ed61afb86fb8a1951ec39c6220682803b4a8bd4f598cd913b1843'}


def models(fetch=False):
    import onnxruntime as ort
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=4
    for name,digest in WEIGHTS.items():
        path=CACHE/name
        if fetch and not path.exists():
            import requests
            CACHE.mkdir(exist_ok=True,parents=True)
            r=requests.get(f'https://huggingface.co/yzd-v/DWPose/resolve/{REV}/{name}',timeout=120)
            r.raise_for_status()
            if hashlib.sha256(r.content).hexdigest()!=digest:
                raise ValueError(name)
            path.write_bytes(r.content)
        if sha(path)!=digest:
            raise ValueError('Model checksum '+name)
        yield ort.InferenceSession(str(path),opts,providers=['CPUExecutionProvider'])


def detect(im,net):
    w,h=im.size
    k=640/max(w,h)
    batch=np.full((640,640,3),114,dtype=np.float32)
    sample=np.asarray(im.resize((int(w*k),int(h*k)),Image.Resampling.BILINEAR))
    batch[:len(sample),:sample.shape[1]]=sample[:,:,::-1]
    pred=net.run(None,{'images':batch.transpose(2,0,1)[None]})[0][0]
    grids=[]; steps=[]
    for step in (8,16,32):
        n=640//step
        grids.append(np.indices((n,n))[::-1].reshape(2,-1).T)
        steps.extend([step]*(n*n))
    scale=np.array(steps)[:,None]/k
    center=(pred[:,:2]+np.vstack(grids))*scale
    radius=np.exp(pred[:,2:4])*scale/2
    scores=pred[:,4]*pred[:,5]
    boxes=[]
    for i in scores.argsort()[::-1]:
        if scores[i]<.28 or len(boxes)>=3:
            break
        lo=np.maximum(center[i]-radius[i],0)
        hi=np.minimum(center[i]+radius[i],[w,h])
        if min(hi-lo)<80:
            continue
        for x,y in boxes:
            overlap=np.prod(np.maximum(np.minimum(hi,y)-np.maximum(lo,x),0))
            if overlap/(np.prod(hi-lo)+np.prod(y-x)-overlap)>.45:
                break
        else:
            boxes.append((lo,hi))
    return boxes or [(np.zeros(2),np.array([w,h]))]


def locate(im,net,box):
    lo,hi=box
    mid=(lo+hi)/2
    unit=np.max((hi-lo)/[288,384])
    batch=[]; transforms=[]
    for factor,flip in [(1.08,False),(1.25,False),(1.08,True)]:
        s=unit*factor
        origin=mid-s*np.array([144,192])
        a=im.transform((288,384),Image.Transform.AFFINE,
                       (s,0,origin[0],0,s,origin[1]),Image.Resampling.BILINEAR)
        x=np.asarray(a,dtype=np.float32)
        batch.append(x[:,::-1] if flip else x)
        transforms.append((s,origin))
    data=(np.stack(batch)-[123.675,116.28,103.53])/[58.395,57.12,57.375]
    x,y=net.run(None,{'input':data.transpose(0,3,1,2).astype('float32')})
    pts=np.stack([x.argmax(2)/2,y.argmax(2)/2],axis=-1)
    conf=np.minimum(x.max(2),y.max(2))
    swap=[0,2,1,4,3,6,5,8,7,10,9,12,11,14,13,16,15,*range(112,133),*range(91,112)]
    pts[2,:,0]=287-pts[2,:,0]
    for i,(s,origin) in enumerate(transforms):
        pts[i]=pts[i]*s+origin
    idx=list(range(17))+list(range(91,133))
    return consensus(np.stack([pts[0,idx],pts[1,idx],pts[2,swap]]),
                     np.stack([conf[0,idx],conf[1,idx],conf[2,swap]]),im.size,max(hi-lo))


def consensus(pts,conf,size,span):
    result={}
    for i in range(pts.shape[1]):
        p=pts[:,i]
        tolerance=max(4,span*(.035 if i<17 else .016))
        good=(conf[:,i]>=.38)&(p>2).all(1)&(p<np.array(size)-2).all(1)
        if good.sum()<2:
            continue
        xy=np.median(p[good],axis=0)
        err=np.linalg.norm(p[good]-xy,axis=1).max()
        if err>tolerance:
            continue
        result[i]=[int(round(z)) for z in xy]+[round(float(err),1)]
    return result


def width(rgb,a,b):
    # Search for a pair of gradient boundaries on five parallel cross sections.
    length=np.linalg.norm(b-a)
    if length<42:
        return None
    tangent=(b-a)/length
    normal=np.array([-tangent[1],tangent[0]])
    radii=np.arange(0,min(100,length*.72))
    measurements=[]
    for f in np.linspace(.36,.64,5):
        sides=[]
        for sign in (-1,1):
            xy=np.rint(a+f*(b-a)+normal*sign*radii[:,None]).astype(int)
            xy=xy[((xy>=0)&(xy<rgb.shape[1::-1])).all(1)]
            if len(xy)<12:
                break
            strip=rgb[xy[:,1],xy[:,0]]
            strength=np.linalg.norm(strip[3:]-strip[:-3],axis=1)
            strength[:max(4,int(.07*length))]=0
            if max(strength)<58:
                break
            sides.append(int(strength.argmax())+1)
        if len(sides)==2 and max(sides)<2.2*min(sides):
            measurements.append(sum(sides))
    if len(measurements)<4:
        return None
    m=np.median(measurements)
    return round(float(m)) if np.ptp(measurements)<.38*m else None


def measure(points,rgb):
    p={k:np.array(v[:2],float) for k,v in points.items()}
    result={}
    def dist(a,b):
        return int(round(np.linalg.norm(a-b)))
    for side,label in enumerate(('L','R')):
        for name,start in [('arm',5),('leg',11)]:
            ids=[start+side+j for j in (0,2,4)]
            if all(i in p for i in ids):
                a,b,c=[p[i] for i in ids]
                u,v=dist(a,b),dist(b,c)
                if min(u,v)>10:
                    result[label+name]=dict(length=[u,v],width=[width(rgb,a,b),width(rgb,b,c)])
        hand=17+side*21
        if all(hand+i in p for i in (0,4,5,9,17)):
            wrist,thumb,index,middle,pinky=[p[hand+i] for i in (0,4,5,9,17)]
            result[label+'hand']=dict(thumb_to_index_pinky=[dist(thumb,index),dist(thumb,pinky)],
                                       palm=dist(wrist,middle))
    if all(i in p for i in (5,6,11,12)):
        shoulder=(p[5]+p[6])/2
        hip=(p[11]+p[12])/2
        result['axis']=dict(shoulders=dist(p[5],p[6]),hips=dist(p[11],p[12]),
                            delta=(hip-shoulder).tolist())
    return result


def coverage(data,hashes):
    stats=dict(arm=0,hand=0,axis=0,leg=0,paired_width=0,any=0)
    files={}
    for h in hashes:
        p=data/(h+'.json')
        files[h]=sha(p)
        measurements=[person['measurements'] for person in read(p)]
        for kind in ('arm','hand','axis','leg'):
            stats[kind]+=int(any(k.endswith(kind) for m in measurements for k in m))
        stats['any']+=int(any(measurements))
        stats['paired_width']+=int(any(all(v.get('width',[None])) for m in measurements
                                       for v in m.values()))
    return dict(config=read(data/'config.json'),samples=len(files),coverage=stats,files=files)


def infer(src,out,fetch=False):
    detector,pose=models(fetch)
    out.mkdir(parents=True,exist_ok=False)
    write(out/'config.json',dict(weights=WEIGHTS,code=sha(Path(__file__))))
    for path in sorted(src.glob('*.png')):
        im=Image.open(path).convert('RGB')
        rgb=np.asarray(im,dtype=np.float32)
        people=[]
        for box in detect(im,detector):
            points=locate(im,pose,box)
            people.append(dict(points=points,measurements=measure(points,rgb)))
        write(out/(sha(path)+'.json'),people)
        print(path.name,[len(p['points']) for p in people],flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('src',type=Path)
    cli.add_argument('out',type=Path)
    cli.add_argument('--fetch',action='store_true')
    args=cli.parse_args()
    infer(args.src,args.out,args.fetch)
