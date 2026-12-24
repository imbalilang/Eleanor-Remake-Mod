"""Compare the fixed shelf test with its source. No image files are modified."""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from cg_geometry import models,detect,locate,ROOT

def edges(im):
    y,x=np.gradient(np.asarray(im.convert('L'),dtype=float))
    mag=np.hypot(y,x)
    return mag>np.percentile(mag,92)

def near(mask):
    return np.asarray(Image.fromarray(mask.astype('uint8')).filter(ImageFilter.MaxFilter(9)))>0

def main(folder):
    detector,pose=models()
    ref=Image.open(ROOT/'Textures/Items/er_event_maid_shutters_cg.png').convert('RGB').resize((1024,576))
    def points(im):
        boxes=detect(im,detector)
        return locate(im,pose,max(boxes,key=lambda b:np.prod(b[1]-b[0])))
    anchor=points(ref)
    target=edges(ref)
    records={}
    for path in sorted(folder.glob('*.png')):
        if path.stem.startswith('map-'):continue
        im=Image.open(path).convert('RGB')
        if im.size!=ref.size:
            assert im.width*9==im.height*16
            im=im.resize(ref.size)
        pts=points(im)
        errors={i:round(float(np.linalg.norm(np.subtract(anchor[i][:2],pts[i][:2]))),1)
                for i in range(5,11) if i in pts and i in anchor}
        mask=edges(im)
        overlap=(near(mask)[target].mean()+near(target)[mask].mean())/2
        row=dict(edge_overlap=round(float(overlap),3),joint_errors=errors,
                 mean_pixels=round(float(np.mean(list(errors.values()))),1) if errors else None)
        records[path.stem]=row
        print(path.stem,row)
    (folder/'measurements.json').write_text(json.dumps(dict(reference=anchor,measurements=records),indent=2))

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--folder',type=Path,default=ROOT/'Art/qa/controlnet01')
    main(parser.parse_args().folder)
