"""Local ComfyUI API smoke test for SDXL Union. Explicit opt-in per test set."""
import argparse, json, time, requests, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
URL='http://127.0.0.1:8188'
UNION='xinsir-union-sdxl-promax.safetensors'
BASE={'ill':'Illustrious-XL-v2.0.safetensors','ani':'animagine-xl-4.0-opt.safetensors'}
TYPES={'pose':'openpose','depth':'depth','line':'canny/lineart/anime_lineart/mlsd'}
PRE={'pose':('DWPreprocessor',dict(pose_estimator='dw-ll_ucoco_384.onnx',bbox_detector='yolox_l.onnx',detect_face='disable',detect_hand='enable',detect_body='enable',scale_stick_for_xinsr_cn='enable')),
     'depth':('DepthAnythingV2Preprocessor',dict(ckpt_name='depth_anything_v2_vits.pth')),
     'line':('LineartStandardPreprocessor',{})}

def node(t,**kw):
    return dict(class_type=t,inputs=kw)

def graph(image,mode,base):
    g={}
    if mode!='base':
        pre,kw=PRE[mode]
        g['1']=node('LoadImage',image=image)
        g['2']=node(pre,image=['1',0],resolution=576,**kw)
        g['3']=node('PreviewImage',images=['2',0])
    if base=='maps':
        return g
    g['4']=node('CheckpointLoaderSimple',ckpt_name=BASE[base])
    g['5']=node('CLIPTextEncode',clip=['4',1],text='masterpiece, best quality, anime illustration, 1woman, solo, adult maid, long wavy orange hair, green eyes, purple dress, white apron, maid headdress, golden choker, smiling, looking at viewer, waist up, beside metal shelving, boxes, warm wall lamp, dim industrial interior')
    g['6']=node('CLIPTextEncode',clip=['4',1],text='low quality, worst quality, text, watermark, multiple people, extra arms, bad hands, photo')
    pos,neg=['5',0],['6',0]
    if mode!='base':
        g['7']=node('ControlNetLoader',control_net_name=UNION)
        g['8']=node('SetUnionControlNetType',control_net=['7',0],type=TYPES[mode])
        g['9']=node('ControlNetApplyAdvanced',positive=pos,negative=neg,control_net=['8',0],image=['2',0],vae=['4',2],strength=0.85,start_percent=0.0,end_percent=0.85)
        pos,neg=['9',0],['9',1]
    g['10']=node('EmptyLatentImage',width=1024,height=576,batch_size=1)
    g['11']=node('KSampler',model=['4',0],positive=pos,negative=neg,latent_image=['10',0],seed=205071,steps=18,cfg=5.5,sampler_name='euler',scheduler='normal',denoise=1.0)
    g['12']=node('VAEDecode',samples=['11',0],vae=['4',2])
    g['13']=node('PreviewImage',images=['12',0])
    return g

def run(g,out,tag):
    (out/(tag+'.json')).write_text(json.dumps(g,indent=2),encoding='utf8')
    r=requests.post(URL+'/prompt',json={'prompt':g},timeout=30)
    if not r.ok: raise RuntimeError(r.text[:1200])
    pid=r.json()['prompt_id']
    print(tag,pid,flush=True)
    for _ in range(600):
        time.sleep(1)
        h=requests.get(URL+'/history/'+pid,timeout=20).json().get(pid)
        if not h:continue
        if not h['status']['completed']:
            raise RuntimeError([(k,x.get('exception_message','')[:500]) for k,x in h['status']['messages']])
        for k,entry in h['outputs'].items():
            if k not in ('3','13','24'):continue
            data=requests.get(URL+'/view',params=entry['images'][0],timeout=20)
            data.raise_for_status()
            name='map-'+g['2']['class_type'] if k=='3' else tag
            if k=='24':name=tag+'-first'
            if k=='3' and tag.split('-')[-1] in PRE:
                name='map-'+tag.split('-')[-1]
            (out/(name+'.png')).write_bytes(data.content)
        return
    raise TimeoutError(pid)

def upload(path):
    data=path.read_bytes()
    name='cgtest_'+hashlib.sha256(data).hexdigest()[:16]+'.png'
    r=requests.post(URL+'/upload/image',files={'image':(name,data,'image/png')},timeout=30)
    r.raise_for_status()
    return r.json()['name']

def adapter(g,portrait,weight):
    g['14']=node('LoadImage',image=portrait)
    g['15']=node('IPAdapterModelLoader',ipadapter_file='ip-adapter-plus_sdxl_vit-h.safetensors')
    g['16']=node('CLIPVisionLoader',clip_name='CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors')
    g['17']=node('IPAdapterAdvanced',model=['4',0],ipadapter=['15',0],clip_vision=['16',0],
                 image=['14',0],weight=weight,weight_type='linear',combine_embeds='concat',
                 start_at=0.0,end_at=1.0,embeds_scaling='V only')
    g['11']['inputs']['model']=['17',0]

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('base',choices=['maps',*BASE])
    p.add_argument('modes',nargs='+',choices=['base',*TYPES])
    p.add_argument('--strength',type=float,default=0.85)
    p.add_argument('--portrait',type=Path)
    p.add_argument('--ip-weight',type=float,default=0.65)
    p.add_argument('--image',type=Path,default=ROOT/'Textures/Items/er_event_maid_shutters_cg.png')
    p.add_argument('--out',type=Path,default=ROOT/'Art/qa/controlnet01')
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    image=upload(a.image)
    portrait=upload(a.portrait) if a.portrait else None
    for mode in a.modes:
        if mode=='base' and a.base=='maps':p.error('base needs a checkpoint')
        g=graph(image,mode,a.base)
        tag=a.base+'-'+mode
        if portrait and a.base!='maps':
            adapter(g,portrait,a.ip_weight)
            tag=a.base+'-ip'+str(a.ip_weight)+'-'+mode
        if '9' in g and a.strength!=0.85:
            g['9']['inputs']['strength']=a.strength
            tag=tag.rsplit('-',1)[0]+'-'+str(a.strength)+'-'+mode
        run(g,a.out,tag)
