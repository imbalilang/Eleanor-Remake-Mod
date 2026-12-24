"""Reproducible local shelf-scene controls. Uses a running ComfyUI instance."""
import argparse
from cg_comfy_union import ROOT,graph,node,run,upload,adapter

POS=('masterpiece, best quality, very aesthetic, anime illustration, solo, adult woman, '
     'orange hair, long wavy hair, side braid, green eyes, detailed eyes, gentle smile, looking back, '
     'white maid headdress, gold choker, dark plum maid dress, matching long purple sleeves, gold trim, '
     'white bib apron, white bow, side view, one arm raised, wiping a high shelf with a cloth, '
     'other hand resting against shelf, dim industrial storeroom, metal shelves, small boxes, '
     'single warm wall lantern, subtle rim light, crisp fine outlines, cel shading')
NEG=('low quality, worst quality, blurry, extra arms, bad hands, missing fingers, mismatched sleeves, '
     'text, watermark, earrings, overexposure, glowing eyes, neon, 3d render')
SEEDS=[205071,205072,205073]

def build(src,portrait,kind,seed):
    old=kind=='sd15'
    g=graph(src,'depth' if old else 'line','ani')
    g['5']['inputs']['text']=POS
    g['6']['inputs']['text']=NEG
    s=g['11']['inputs']
    s.update(seed=seed,steps=26,cfg=7 if old else 5.5,sampler_name='dpmpp_2m',scheduler='karras')
    if old:
        g['4']['inputs']['ckpt_name']='perfectWorld_v6Baked.safetensors'
        g['7']['inputs']['control_net_name']='control_v11f1p_sd15_depth_fp16.safetensors'
        del g['8']
        g['9']['inputs']['control_net']=['7',0]
        g['10']['inputs'].update(width=768,height=432)
        g['14']=node('LoraLoader',model=['4',0],clip=['4',1],lora_name='more_details.safetensors',strength_model=0.4,strength_clip=0.4)
        g['15']=node('CLIPSetLastLayer',clip=['14',1],stop_at_clip_layer=-2)
        for k in ['5','6']:g[k]['inputs']['clip']=['15',0]
        s['model']=['14',0]
        g['6']['inputs']['text']+=', embedding:badhandv4, embedding:EasyNegativeV2, embedding:ng_deepnegative_v1_75t'
        g['20']=node('LatentUpscaleBy',samples=['11',0],upscale_method='bicubic',scale_by=2.0)
    else:
        adapter(g,portrait,0.28)
        g['18']=node('ImageScale',image=['23',0],upscale_method='lanczos',width=1536,height=864,crop='disabled')
        g['20']=node('VAEEncode',pixels=['18',0],vae=['4',2])
    g['23']=node('VAEDecode',samples=['11',0],vae=['4',2])
    g['24']=node('PreviewImage',images=['23',0])
    second=dict(s,latent_image=['20',0],denoise=0.58 if old else 0.28,steps=24 if old else 14)
    g['21']=node('KSampler',**second)
    g['12']['inputs']['samples']=['21',0]
    return g

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('kind',choices=['sd15','xl'])
    p.add_argument('--count',type=int,choices=[1,2,3],default=3)
    a=p.parse_args()
    out=ROOT/'Art/qa/controlnet03'
    out.mkdir(exist_ok=True)
    src=upload(ROOT/'Textures/Items/er_event_maid_shutters_cg.png')
    portrait=upload(ROOT/'PortraitsHD/er_portrait_eleanor_maid_female_beauty.png') if a.kind=='xl' else None
    for seed in SEEDS[:a.count]:
        tag=f'{a.kind}-{seed}'
        if not (out/(tag+'.png')).exists():
            run(build(src,portrait,a.kind,seed),out,tag)
