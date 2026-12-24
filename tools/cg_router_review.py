"""Blind per-image vision benchmark. Only anonymous PNGs and the rubric leave the machine."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import requests
from cg_blind import ROOT, read, write, sha

MODELS = ['google/gemini-4-hydrogen','qwen/qwen4-max','x-ai/grok-4.7']
ZONES = ['arms','hands','torso','legs','support']
URL = 'https://openrouter.ai/api/v1/chat/completions'
SOURCE = ROOT/'Art/qa/regions01'
OUT = ROOT/'Art/qa/router02'


def credential():
    if os.getenv('OPENROUTER_API_KEY'):
        return os.environ['OPENROUTER_API_KEY']
    import yaml
    config = yaml.safe_load((Path.home()/'.dsh/.credentials.yaml').read_text(encoding='utf8'))
    return config['refs']['DSH_IMAGE_GEN_OPENAI_COMPAT_KEY_OPENROUTER'].strip()


def prompt():
    text = (ROOT/'Art/qa/regions.md').read_text(encoding='utf8')
    checks = '\n'.join(s for s in text.splitlines() if s.startswith('- '))
    return ('独立审核这一张游戏插画的人体结构。忽略脸、风格、服装美观和题材。逐人逆推关节和受力。'
            '以第一眼能否读出自然动作判断。轮廓明显不自然、受力断裂、比例突变或关节消失即退修。'
            '合理画外截断、遮挡、透视缩短不单独退修。\n'+checks+
            '\n只输出一个JSON对象，恰好包含arms,hands,torso,legs,support五键。'
            '每个值为[布尔值,"中文部位证据，限25字"]，true表示需退修，false表示可接受。'
            '不可见填[false,"不可见"]。不输出其他文字。')


def parse(text):
    row = json.loads(text.strip().removeprefix('```json').removesuffix('```'))
    if isinstance(row,list) and len(row)==5:
        row = dict(zip(ZONES,row))
    if set(row) != set(ZONES):
        raise ValueError('zones')
    for item in row.values():
        if not (isinstance(item,list) and len(item)==2 and type(item[0]) is bool
                and isinstance(item[1],str) and item[1].strip()):
            raise ValueError('format')
    return row


def prepare():
    files = {p.name:sha(p) for p in sorted((SOURCE/'upper').glob('*.png'))}
    if len(set(files.values()))!=26 or set(files.values())!=set(read(SOURCE/'key.json')['answers']):
        raise ValueError('Unexpected images')
    OUT.mkdir(exist_ok=False)
    write(OUT/'plan.json',dict(models=MODELS, files=files, prompt=prompt(),
          key_hash=sha(SOURCE/'key.json'), params=dict(temperature=0,max_tokens=1600,
          reasoning={'effort':'low'},response_format={'type':'json_object'})))


def call(task):
    model,name,plan,secret = task
    dest=OUT/model.split('/')[1]/Path(name).with_suffix('.json')
    dest.parent.mkdir(exist_ok=True)
    if dest.exists():
        return read(dest)
    p=SOURCE/'upper'/name
    if sha(p)!=plan['files'][name]:
        raise ValueError('Changed PNG')
    content=[dict(type='text',text=plan['prompt']),dict(type='image_url',image_url={
        'url':'data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode()})]
    payload=dict(model=model,messages=[dict(role='user',content=content)],**plan['params'])
    result=dict(model=model,sha256=sha(p),cost=None)
    try:
        r=requests.post(URL,headers={'Authorization':'Bearer '+secret},json=payload,
                        timeout=(15,100),allow_redirects=False)
        data=r.json()
        result.update(status=r.status_code,provider=data.get('provider'),actual=data.get('model'),
                      generation=data.get('id'),cost=(data.get('usage') or {}).get('cost'))
        if 'error' in data:
            result['error']=str(data['error'].get('message','error'))[:160].replace(secret,'[redacted]')
        else:
            choice=data['choices'][0]
            result['finish']=choice.get('finish_reason')
            result['raw']=choice['message'].get('content') or ''
            result['votes']=parse(result['raw'])
            del result['raw']
    except (requests.RequestException,KeyError,ValueError,TypeError,IndexError) as exc:
        result['error']=type(exc).__name__
    write(dest,result)
    print(model,name,result.get('status'),result.get('error','ok'),result['cost'],flush=True)
    return result


def run(limit):
    plan=read(OUT/'plan.json')
    secret=credential()
    if plan['models']!=MODELS or plan['key_hash']!=sha(SOURCE/'key.json'):
        raise ValueError('Changed plan')
    jobs=[(m,n,plan,secret) for n in list(plan['files'])[:limit] for m in MODELS]
    total=0
    with ThreadPoolExecutor(max_workers=12) as pool:
        for k in range(0,len(jobs),12):
            for result in pool.map(call,jobs[k:k+12]):
                total+=float(result['cost'] or 0)
            if total>=1:
                break
    print('reported USD',round(total,6))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--prepare',action='store_true')
    ap.add_argument('--limit',type=int,default=0)
    args=ap.parse_args()
    if args.prepare:
        prepare()
    if args.limit:
        run(args.limit)
