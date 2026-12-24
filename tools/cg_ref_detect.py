"""Offline single-subject reference review. Reads only anonymous pixels and frozen rules."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import cv2
import numpy as np
from PIL import Image,ImageOps
import torch
from transformers import CLIPModel, CLIPTokenizer
from cg_blind import sha,write
from cg_geometry import models,locate

MODEL='openai/clip-vit-large-patch14'
REV='8d052a0f05efbaefbc9e8786ba291cfdf93e5bff'
# Coordinates in a centred 960 x 540 view of the horizontal composition.
BOX={'hands':(0,105,196,316),'face':(178,124,452,398),'neck':(260,160,492,392),
     'cut':(604,134,852,382),'waist':(470,151,707,388),'stockings':(805,138,960,402),
     'scene':(0,0,960,540),'surface':(360,58,830,528)}
# Positive description first. A matched defect requires at least 2:1 paired CLIP odds.
RULES={
'profile':('face','a side profile of a reclining woman, only one eye visible','front view of a woman looking at us with both eyes visible'),
'neck':('neck','a natural jaw and neck resting comfortably','a distorted neck and chin awkwardly tucked into the collar'),
'hands':('hands','two separate relaxed hands with lightly overlapping wrists','a tangled knot of malformed hands and fused fingers'),
'extra_digit':('hands','a normal hand with five fingers','a deformed hand with an extra thumb or six fingers'),
'cut':('cut','a black high cut leotard with curved leg openings','black boy shorts with straight hems across the thighs'),
'waist':('waist','a waist fully covered in a plain solid black bodysuit','a black outfit with large side cutouts showing bare waist skin'),
'stockings':('stockings','sheer translucent dark nylon stockings with darker bands','thick opaque black knitted socks'),
'perspective':('scene','an oblique view from beside the bed showing the front face of the mattress','a flat overhead view of the entire bed seen directly from above'),
'style':('scene','clean cel shaded pixel art with fine crisp lines','a soft oil painting with painterly brushwork'),
'texture':('surface','clean plain smooth unpatterned fabric','a noisy repeating floral diamond pattern on the fabric')}
MARGIN=float(np.log(2))
REGIONS=['hands','face','neck','cut','waist','stockings','scene','surface']
DEFAULTS={'hands':.17,'face':.16,'neck':.18,'cut':.2,'waist':.2,'stockings':.21,'scene':.14,'surface':.18}


def normalize(path):
    with Image.open(path) as im:
        return ImageOps.fit(im.convert('RGB'),(960,540),Image.Resampling.LANCZOS)


def crops(im):
    out={}
    for k,b in BOX.items():
        crop=im.crop(b)
        if k in ('face','neck','cut','waist','stockings'):
            crop=crop.transpose(Image.Transpose.ROTATE_270)
        out[k]=crop
    return out


def pose(im,net):
    upright=im.transpose(Image.Transpose.ROTATE_270)
    pts=locate(upright,net,(np.zeros(2),np.array(upright.size)))
    return {i:[y,539-x,err] for i,(x,y,err) in pts.items()}


def distances(a,b):
    # No anisotropic fit. Scale/translate using the two arm and trunk centroids.
    common=set(a)&set(b)
    groups=[sorted(common & ids) for ids in ({5,6,7,8,9,10},{11,12})]
    if not all(groups):
        return {}
    def anchors(d):
        return np.array([np.mean([d[j][:2] for j in ids],axis=0) for ids in groups])
    u,v=anchors(a),anchors(b)
    left,right=np.linalg.norm(u[1]-u[0]),np.linalg.norm(v[1]-v[0])
    if min(left,right)<90:
        return {}
    return {i:round(float(np.linalg.norm((a[i][:2]-u[0])*right/left+v[0]-b[i][:2])),1)
            for i in sorted(common)}


def embedding(model,pics):
    arr=np.stack([np.asarray(ImageOps.pad(i,(224,224),Image.Resampling.BICUBIC,
                                          color=(123,117,104))) for i in pics])
    t=torch.tensor(arr,dtype=torch.float32).permute(0,3,1,2)/255
    t=(t-torch.tensor([.48145466,.4578275,.40821073])[None,:,None,None])/torch.tensor(
        [.26862954,.26130258,.27577711])[None,:,None,None]
    return torch.nn.functional.normalize(model.get_image_features(pixel_values=t.to(model.device))).cpu()


def compare_edges(a,b):
    # Bidirectional contour distance after local translation, measured on the original crop scale.
    def edge(im):
        x=cv2.cvtColor(np.asarray(im),cv2.COLOR_RGB2GRAY)
        return cv2.Canny(cv2.GaussianBlur(x,(5,5),1),45,100)
    x,y=edge(a),edge(b)
    if min(np.count_nonzero(x),np.count_nonzero(y))<20:
        return None
    pad=24
    _,_,_,(dx,dy)=cv2.minMaxLoc(cv2.matchTemplate(cv2.copyMakeBorder(y,pad,pad,pad,pad,
                  cv2.BORDER_CONSTANT),x,cv2.TM_CCORR_NORMED))
    y=cv2.copyMakeBorder(y,pad,pad,pad,pad,cv2.BORDER_CONSTANT)[dy:dy+x.shape[0],dx:dx+x.shape[1]]
    def dist(q,r):
        return cv2.distanceTransform(255-r,cv2.DIST_L2,3)[q>0]
    d=np.concatenate([dist(x,y),dist(y,x)])
    return dict(shift=[dx-pad,dy-pad],p90=round(float(np.percentile(d,90)),2))


@torch.inference_mode()
def run(folder):
    public=folder/'public'
    if (folder/'votes.json').exists():
        raise ValueError('Use a fresh packet')
    torch.set_num_threads(6)
    cv2.setNumThreads(1)
    _,net=models()
    kw=dict(local_files_only=True,revision=REV)
    model=CLIPModel.from_pretrained(MODEL,**kw).eval().to("cuda" if torch.cuda.is_available() else "cpu")
    tok=CLIPTokenizer.from_pretrained(MODEL,**kw)
    text=tok(['an anime illustration of '+t for _,a,b in RULES.values() for t in (a,b)],
             padding=True,return_tensors='pt')
    features=torch.nn.functional.normalize(model.get_text_features(**text.to(model.device))).cpu()
    def measure(p):
        im=normalize(p)
        views=crops(im)
        vec=embedding(model,list(views.values()))
        return dict(points=pose(im,net),views=views,vec=dict(zip(REGIONS,vec)))
    ref=measure(public/'reference.png')
    # Use the real style master, outfit CG and portrait as independent similarity diagnostics.
    assets=embedding(model,[Image.open(public/(k+'.png')).convert('RGB') for k in ('style','outfit','portrait')])
    def margins(z):
        return {axis:float((z['vec'][region]@(features[2*i+1]-features[2*i]))*model.logit_scale.exp().cpu())
                for i,(axis,(region,*_)) in enumerate(RULES.items())}
    base=margins(ref)
    cache={}
    def get(p):
        h=sha(p)
        if h not in cache:
            cache[h]=measure(p)
        return cache[h]
    votes={}
    for f in sorted(p for p in public.iterdir() if p.is_dir()):
        file=f/'image.png'
        z=get(file)
        prior=get(f/'prior.png') if (f/'prior.png').exists() else None
        flags=[]
        alerts=[]
        raw=margins(z)
        for k,v in raw.items():
            # Pose-linked calls require deterioration relative to the original as well.
            if v>MARGIN and (k not in ('profile','neck','hands','extra_digit','perspective') or v-base[k]>MARGIN):
                flags.append(k)
        comparisons={}
        for name,t in [('original',ref),('previous',prior)]:
            if not t:
                continue
            d=distances(z['points'],t['points'])
            diff={k:round(float(1-z['vec'][k]@t['vec'][k]),4) for k in REGIONS}
            edges={k:compare_edges(z['views'][k],t['views'][k]) for k in ('hands','face','cut','scene')}
            comparisons[name]=dict(landmark_px=d,cosine_distance=diff,edges=edges)
            if not d:
                alerts.append(name+':missing_alignment')
            if any(v>36 for i,v in d.items() if i<13):
                alerts.append(name+':joint_drift')
            for k in (REGIONS if name=='previous' else ('hands','face')):
                if diff[k]>DEFAULTS[k]:
                    alerts.append(name+':'+k)
            if name=='previous' and edges['hands'] and edges['hands']['p90']>10:
                alerts.append('previous:hand_contour')
        if sum(i>=17 for i in z['points'])<34:
            alerts.append('finger_coverage')
        scores={k:round(float(z['vec'][r]@assets[i]),4)
                for i,(k,r) in enumerate([('style','scene'),('outfit','surface'),('portrait','face')])}
        votes[f.name]=dict(sha256=sha(file),points=z['points'],comparisons=comparisons,
                margins={k:round(v,4) for k,v in raw.items()},reference_similarity=scores,
                alerts=alerts,flags=flags,action='hold' if flags else 'review' if alerts else 'candidate')
        print(f.name,len(z['points']),flush=True)
    write(folder/'votes.json',votes)
    write(folder/'seal.json',dict(votes=sha(folder/'votes.json'),model=MODEL,revision=REV,
            reference_margins=base,reference_points=ref['points'],threshold=MARGIN,device=str(model.device),torch=torch.__version__))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    run(parser.parse_args().run)

