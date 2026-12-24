"""Secondary displacement probe. Never used to override a shared-shift alert."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from cg_zones import Audit,frame,register,stats,MAID,ARCH,ROOT,write,read,sha


def probe(field,valid,p,t):
    h,w=valid.shape
    def test(offsets):
        values=[]
        for i in range(0,len(offsets),128):
            batch=offsets[i:i+128]
            x,y=(batch[:,None]+p[None,:,:2]).transpose(2,0,1)
            keep=(x>=0)&(x<w)&(y>=0)&(y<h)
            x,y=x.clip(0,w-1),y.clip(0,h-1)
            cost=np.where(keep & valid[y,x],field[p[:,2],y,x],12)
            values.extend(np.minimum(cost,12).mean(1)+.01*np.abs(batch).sum(1))
        return offsets[int(np.argmin(values))]
    def grid(radius,step):
        return np.mgrid[-radius:radius+1:step,-radius:radius+1:step].reshape(2,-1).T
    shift=test(grid(4,1)+test(grid(80,4)))
    x,y=(p[:,:2]+shift).T
    ok=(x>=0)&(x<w)&(y>=0)&(y<h)
    x,y=x.clip(0,w-1),y.clip(0,h-1)
    ok &= valid[y,x]
    if ok.mean()<.8:
        return None
    return dict(offset=shift.tolist(),**stats(field[p[ok,2],y[ok],x[ok]],t))


if __name__=='__main__':
    d=ROOT/'Art/qa/ref05-run'
    result={}
    for name,path,mode in [('2030',MAID/'master-v3.png','center'),('067104_1',ARCH/'CG03-master.png','crop')]:
        a=Audit(name)
        f,v,r=register(*frame(path,a.size,mode),a.pts,a.cfg['anchors'])
        result[name]={k:probe(f,v,a.pts[k],a.cfg['zones'][k][1]) for k in ['grip','palm']}
    print(result)
    write(d/'displacement.json',dict(code=sha(Path(__file__)),diagnostic_only=True,results=result))
