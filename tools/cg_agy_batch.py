"""Blind AGY regression against the frozen 26-image router set."""
from concurrent.futures import ThreadPoolExecutor
import time
import argparse
from cg_router_review import OUT as BASE, SOURCE, sha, read, write, prompt
from cg_agy_review import review

OUT = BASE.parent/'agy01'
MODELS = ['gemini-4-neon-medium','gemini-4-hydrogen-low']


def run(retry=False):
    plan = read(BASE/'plan.json')
    files = plan['files']
    assert len(set(files.values())) == len(files) == 26
    assert plan['prompt'] == prompt() and plan['key_hash'] == sha(SOURCE/'key.json')
    assert all(sha(SOURCE/'upper'/n) == h for n,h in files.items())
    OUT.mkdir(exist_ok=True)
    config = dict(files=files, models=MODELS, rubric=prompt(), key_hash=plan['key_hash'],
                  timeout=240, attempts='one per model/image, one extra for invalid calls only')
    if (OUT/'plan.json').exists():
        assert config == read(OUT/'plan.json')
    else:
        write(OUT/'plan.json',config)

    def check(job):
        model,name = job
        dest = OUT/model/(name[:-4]+'.json')
        dest.parent.mkdir(exist_ok=True)
        errors = [dest.with_suffix('.error%d.json'%i) for i in (1,2)]
        if dest.exists() or errors[1].exists() or errors[0].exists()!=retry:
            return
        start = time.monotonic()
        try:
            row = review(SOURCE/'upper'/name,model,240)
            assert row['sha256']==files[name]
        except Exception as exc:
            row = dict(error=type(exc).__name__, reason=str(exc)[:240], model=model, sha256=files[name])
            dest = errors[int(retry)]
        write(dest,row)
        print(model,name,round(time.monotonic()-start),row.get('error','OK'),flush=True)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(check,[(m,n) for n in files for m in MODELS]))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--retry-invalid',action='store_true')
    opts=parser.parse_args()
    if opts.run:
        run(opts.retry_invalid)
