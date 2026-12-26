from pathlib import Path
from PIL import Image, ImageOps
import argparse, hashlib, json

RUNTIME = (960, 540)
BUILTIN_SIZES = ((1672, 941), (1671, 941))
MASTER_SIZES = {
    (1536, 864): 'openai',
    (1280, 720): 'grok',
    (1024, 576): 'hunyuan',
    **{size: 'openai' for size in BUILTIN_SIZES},
}
FILTERS={
    'lanczos': Image.Resampling.LANCZOS,
    'bicubic': Image.Resampling.BICUBIC,
    'box': Image.Resampling.BOX,
}

def sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()

def main():
    ap=argparse.ArgumentParser(description='Export a supported CG master to a 960x540 lossless PNG.')
    ap.add_argument('input'); ap.add_argument('output')
    ap.add_argument('--filter', choices=sorted(FILTERS), default='lanczos')
    ap.add_argument('--provider', choices=['auto','openai','seedream','grok','hunyuan'], default='auto',
                    help='Use the verified provider when available, otherwise infer from canvas dimensions.')
    a=ap.parse_args()
    if __package__:
        from .cg_gate import verify_export
    else:
        from cg_gate import verify_export
    try:
        approval = verify_export(a.input)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        ap.error(str(exc))
    outp = Path(a.output)
    if outp.exists() and outp.samefile(a.input):
        ap.error('keep the original master and use a separate output file')
    with Image.open(a.input) as src:
        size = src.size
        if size not in MASTER_SIZES:
            allowed = ' or '.join(f'{w}x{h}' for w, h in MASTER_SIZES)
            ap.error(f'input must be {allowed}, got {size}')
        provider = (approval or {}).get('provider', MASTER_SIZES[size])
        if not approval and size == (1536, 864) and a.provider == 'seedream':
            provider = 'seedream'
        if a.provider not in ('auto', provider):
            ap.error(f'{size} belongs to {provider}, not {a.provider}')
        has_alpha = 'A' in src.getbands() or 'transparency' in src.info
        im = src.convert('RGBA' if has_alpha else 'RGB')

    centered = size in BUILTIN_SIZES
    if centered:
        # Built-in ImageGen canvases are fractionally taller than 16:9.
        # Apply the fractional crop in the resampler to keep a single pass.
        if has_alpha and im.getchannel('A').getextrema()[0] < 255:
            ap.error('built-in CG masters must be opaque')
        im = im.convert('RGB')
        has_alpha = False
        out = ImageOps.fit(im, RUNTIME, method=FILTERS[a.filter], centering=(0.5, 0.5))
    else:
        out = im.resize(RUNTIME, FILTERS[a.filter])
    scale = max(RUNTIME[0] / size[0], RUNTIME[1] / size[1])
    outp.parent.mkdir(parents=True, exist_ok=True)
    out.save(outp, format='PNG', optimize=True)
    with Image.open(outp) as chk:
        if chk.size != RUNTIME: raise SystemExit(f'output size mismatch: {chk.size}')
    report={
        'input':str(Path(a.input)), 'input_size':list(size), 'input_sha256':sha256(a.input),
        'geometry':'centered_fit' if centered else 'uniform_resize',
        'output':str(outp), 'output_size':list(out.size), 'output_sha256':sha256(outp),
        'provider':provider, 'scale':scale, 'filter':a.filter, 'format':'png_lossless', 'alpha':has_alpha,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))

if __name__=='__main__': main()
