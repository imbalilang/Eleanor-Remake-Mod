"""Run one anonymous CG anatomy check through the signed-in Antigravity CLI."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from cg_router_review import parse, prompt


def review(path, model, timeout=120):
    exe = shutil.which('agy') or str(Path(os.environ['LOCALAPPDATA']) / 'agy/bin/agy.exe')
    data = path.read_bytes()
    if not data.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('Expected a PNG')
    task = ('Use read_file once to inspect sample.png in the current folder. '
            'Do not use any other tools or change files. '
            'If unable to see the picture return IMAGE_UNREADABLE. ' + prompt())
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / 'sample.png').write_bytes(data)
        run = subprocess.run(
            [exe, '--model', model, '--disable-slash-commands',
             '--print-timeout', f'{timeout}s', '--output-format', 'stream-json', '--print', task],
            cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, encoding='utf8', timeout=timeout+25)
    if run.returncode:
        raise RuntimeError(run.stderr[:500] or 'agy failed')
    events = [json.loads(line) for line in run.stdout.splitlines() if line.strip()]
    steps = [event['step_update'] for event in events if event.get('step_update')]
    init = next(event['init'] for event in events if 'init' in event)
    if init.get('model') and init['model'] != model:
        raise RuntimeError('Unexpected model ' + init['model'])
    if not any(step.get('tool_name') in ('read_file', 'view_file') and
               step.get('state') == 'DONE' for step in steps):
        raise RuntimeError('Missing image read step')
    result = events[-1]['result']
    if result.get('status') != 'SUCCESS' or 'IMAGE_UNREADABLE' in result['response']:
        raise RuntimeError('Gemini did not complete the image review')
    return dict(model=model, provider='agy', sha256=hashlib.sha256(data).hexdigest(),
                votes=parse(result['response']), usage=result.get('usage'),
                session=result.get('conversation_id'), reported_model=init.get('model'),
                seconds=result.get('duration_seconds'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    parser.add_argument('--model', default='gemini-4-hydrogen-low')
    args = parser.parse_args()
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    print(json.dumps(review(args.image, args.model), ensure_ascii=False, indent=2))

