import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import cg_gate as g


class Gate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        root = patch.object(g, 'ROOT', self.root)
        root.start()
        self.addCleanup(root.stop)
        self.f = self.root/'shot'
        self.f.mkdir()
        self.refs = ['pose.png', 'PortraitsHD/a.png', 'Art/outfit.png',
                     'Art/scene.png', 'Art/cg_style_master.png']
        for i, path in enumerate(self.refs + ['PortraitsHD/b.png', 'shot/base.png', 'shot/out.png']):
            self.paint(path, i)
        self.draft = dict(tasks={'draft': 'transfer'})
        self.cfg = self.root/'Art/qa/contours/test.json'
        self.cfg.parent.mkdir(parents=True)
        g.write(self.cfg, dict(source=self.refs[0], sha256=g.asset(self.refs[0])['sha256'],
                               anchors=['a','b'], zones={k:['strict',4,'hands',[]] for k in 'ab'}))
        mock = patch.object(g, 'measure', return_value={'zones':{
            k:dict(role='strict',state='within') for k in 'ab'}})
        self.measure = mock.start()
        self.addCleanup(mock.stop)

    def sign(self,n=1):
        r = g.review(self.f, n)
        g.write(self.f/g.LEDGER/f'{n:04}.review.json',dict(token=r['token'],decision='pass',
                checks={k:'comparison evidence for '+k for k in r['required_checks']}))

    def test_reject_directives(self):
        self.start()
        for task in g.TASKS:
            spec = {} if task == 'draft' else {'base':'base.png'}
            with self.assertRaisesRegex(ValueError, 'free text'):
                g.prepare(self.f,dict(spec,tasks={task:'angle both forearms inward to press the tag'}))
        with self.assertRaises(ValueError):
            g.prepare(self.f,dict(self.draft,scene='move wrists'))
        self.cfg.unlink()
        with self.assertRaisesRegex(ValueError,'Register'):
            g.prepare(self.f,self.draft)

    def test_drift_cannot_be_carried_forward(self):
        self.start()
        self.measure.return_value['zones']['a']['state']='shape'
        for task in ['style','outfit','scene']:
            with self.assertRaisesRegex(ValueError,'Contour drift'):
                g.prepare(self.f,self.edit(task))
        with self.assertRaises(ValueError):
            g.prepare(self.f,self.edit('pose'))
        del self.measure.return_value['zones']['a']
        with self.assertRaisesRegex(ValueError,'Incomplete'):
            g.prepare(self.f,self.edit('scene'))

    def test_strict(self):
        self.start()
        self.send(self.draft)
        g.finish(self.f,1,'output','out.png')
        self.sign()
        for state in ['shape','position','unmeasured']:
            self.measure.return_value['zones']['a']['state']=state
            with self.assertRaisesRegex(ValueError,'Strict'):
                g.verify_export(self.f/'out.png')
        self.measure.return_value['zones']['a']['state']='within'
        self.measure.return_value['zones']['a']['score']=1
        with self.assertRaisesRegex(ValueError,'no longer'):
            g.verify_export(self.f/'out.png')


    def paint(self, path, i):
        p = self.root/path
        p.parent.mkdir(exist_ok=True)
        Image.new('RGB', (5, 5), (i, 20, 50)).save(p)

    def start(self, **kw):
        g.write(self.f/'shot.json', dict(event='A', slot='03', refs=self.refs, **kw))
        self.state = g.lock(self.f)

    def edit(self, *tasks):
        return dict(base='base.png', tasks={k:next(iter(g.TASKS[k])) for k in tasks})

    def send(self, spec):
        preview = g.prepare(self.f, spec)
        return g.prepare(self.f, spec, preview['token'])

    def test_roles(self):
        self.start()
        self.assertEqual(len(g.prepare(self.f, self.draft)['packet']['images']), 5)
        for tasks, expected in [
            (['style'], ['base', 'style']),
            (['identity', 'style'], ['base', 'pose', 'identity', 'style']),
            (['outfit'], ['base', 'pose', 'outfit']),
            (['scene'], ['base', 'pose', 'scene']),
            (['detail'], ['base', 'pose']),
        ]:
            packet = g.build(self.f,self.state,self.edit(*tasks))
            self.assertEqual(list(packet['images']), expected)
            self.assertEqual(packet['args']['referenced_image_paths'],
                             [a['path'] for a in packet['images'].values()])
        self.assertFalse(g.history(self.f, self.state))

    def test_identity_only(self):
        self.start()
        prompt=g.prepare(self.f,self.draft)['packet']['args']['prompt']
        self.assertIn('Replace only the face and hair',prompt)
        self.assertEqual(prompt.count('inactive for this pass'),3)
        self.assertNotIn('16:9',prompt)
        for key in ['scene','outfit']:
            with self.assertRaises(ValueError):
                g.prepare(self.f,dict(self.draft,**{key:'reference'}))

    def test_dual(self):
        self.refs[2] = 'PortraitsHD/b.png'
        self.start(dual=True)
        packet = g.build(self.f,self.state,self.edit('outfit'))
        self.assertEqual(list(packet['images']), ['base','pose','identity','second','scene'])

    def test_wrong_portrait(self):
        self.refs[1], self.refs[2] = self.refs[2], self.refs[1]
        with self.assertRaisesRegex(ValueError, 'portrait'):
            self.start()

    def test_wrong_master(self):
        self.refs[3], self.refs[4] = self.refs[4], self.refs[3]
        with self.assertRaisesRegex(ValueError, 'master'):
            self.start()

    def test_drift(self):
        self.start()
        token = g.prepare(self.f, self.draft)['token']
        self.paint(self.refs[4], 99)
        with self.assertRaisesRegex(ValueError, 'Locked'):
            g.prepare(self.f, self.draft, token)

    def test_lydia_v04(self):
        self.start()
        saved = dict(refs=[self.f/'base.png', self.refs[2]])
        with self.assertRaisesRegex(ValueError, 'pose, identity, style'):
            g.audit(self.state, ['identity', 'style', 'outfit'], saved)
        with self.assertRaisesRegex(ValueError, 'style'):
            g.audit(self.state, ['style'], saved)

    def test_manual_override(self):
        self.start()
        for spec in [dict(self.draft, refs=[]), dict(tasks={'draft':'图 2'}),
                     dict(tasks={'draft':'Image 4'}), dict(base='base.png',tasks={'detail':'改画风'})]:
            with self.assertRaises(ValueError):
                g.prepare(self.f, spec)

    def test_dispatch_receipt(self):
        self.start()
        token = g.prepare(self.f, self.draft)['token']
        with self.assertRaises(ValueError):
            g.prepare(self.f, self.edit('style'), token)
        self.send(self.draft)
        with self.assertRaises(ValueError):
            g.prepare(self.f, self.draft, token)
        with self.assertRaises(ValueError):
            g.verify_export(self.f/'out.png')
        g.finish(self.f, 1, 'output', 'out.png')
        with self.assertRaisesRegex(ValueError,'Missing visual'):
            g.verify_export(self.f/'out.png')
        self.sign()
        with self.assertRaisesRegex(ValueError,'Incomplete staged'):
            g.verify_export(self.f/'out.png')
        self.assertEqual(g.verify(self.f, 1, 'out.png',intermediate=True)['tasks'], ['draft'])
        self.paint('shot/out.png', 19)
        with self.assertRaises(ValueError):
            g.verify_export(self.f/'out.png')
        with self.assertRaises(ValueError):
            g.prepare(self.f, self.draft, token)

    def test_retry(self):
        self.start()
        self.send(self.draft)
        g.finish(self.f, 1, 'blocked', 'test')
        with self.assertRaisesRegex(ValueError, 'Retry'):
            self.send(self.edit('outfit'))

    @patch('cg_gate.subprocess.run')
    def test_grok(self, run):
        self.start()
        spec = dict(self.draft, provider='Grok')
        with self.assertRaises(ValueError):
            self.send(spec)
        run.assert_not_called()
        paths = self.send(self.draft)['args']['referenced_image_paths']
        g.finish(self.f, 1, 'blocked', 'test')
        self.send(spec)
        cmd = run.call_args.args[0]
        self.assertEqual([cmd[i+1] for i, v in enumerate(cmd) if v=='--ref'], paths)
        g.finish(self.f, 2, 'error', 'test')
        with self.assertRaisesRegex(ValueError, 'Stage'):
            self.send(self.draft)

    def test_budget(self):
        self.start(calls=1, used={'draft':1}, limit=2)
        self.send(self.draft)
        g.finish(self.f, 2, 'blocked', 'no image')
        self.assertEqual(self.send(self.draft)['number'], 3)

    def test_full_budget(self):
        self.start(calls=4, used={'draft':2,'render':2}, limit=4)
        with self.assertRaisesRegex(ValueError, 'budget'):
            self.send(self.edit('outfit'))

    def test_runtime_export(self):
        self.start()
        self.send(self.draft)
        for n,task in enumerate(['outfit','scene','expand','style'],1):
            path=f'{n}.png'
            self.paint('shot/'+path,20+n)
            if n==4:
                Image.new('RGB',(160,90),'red').save(self.f/path)
            g.finish(self.f,n,'output',path)
            spec=dict(self.edit(task),base=path)
            with self.assertRaisesRegex(ValueError,'Missing visual'):
                g.prepare(self.f,spec)
            self.sign(n)
            if n==1:
                for invalid in [dict(self.draft,outfit='departure'),self.edit('outfit'),
                                dict(self.edit('scene'),base=path),dict(self.edit('outfit','scene'),base=path)]:
                    with self.assertRaises(ValueError):
                        g.prepare(self.f,invalid)
            self.send(spec)
        master = self.f/'out.png'
        Image.new('RGB', (1536, 864), 'white').save(master)
        target = self.f/'runtime.png'
        import export_cg_runtime_960 as export
        from contextlib import redirect_stdout
        from io import StringIO
        with patch.object(sys, 'argv', ['export', str(master), str(target)]), redirect_stdout(StringIO()):
            g.finish(self.f, 5, 'output', 'out.png')
            self.sign(5)
            export.main()
        with Image.open(target) as result:
            self.assertEqual(result.size, (960, 540))


class DepartureRegression(unittest.TestCase):
    def test_2022_original_and_rejected_outputs(self):
        folder = g.ROOT/'Art/revolution-departure-repaint/departure-cg02'
        cfg = g.read(g.ROOT/'Art/qa/contours/2022.json')
        if not (folder/'04.png').exists() or not Path(cfg['source']).exists():
            self.skipTest('Local production fixtures unavailable')
        state = g.shot_inputs(folder, g.checked(folder), 4)
        packet = g.production_packet(folder, state, dict(tasks={'draft':'transfer'}))
        self.assertEqual(packet['profile']['name'], '2022')
        self.assertEqual(len(packet['images']), 5)
        self.assertFalse(g.failures(packet['profile'], g.measure(packet['profile'], cfg['source'])))
        for n in (3,4):
            spec = g.read(folder/g.LEDGER/f'{n:04}.request.json')['spec']
            with self.assertRaisesRegex(ValueError, 'free text'):
                g.prepare(folder, spec)
            with self.assertRaisesRegex(ValueError, 'Strict contour failure.*left_hand.*right_hand'):
                g.verify(folder,n,f'{n:02}.png')


if __name__ == '__main__':
    unittest.main()
