import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import cg_legacy_gate as g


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
                g.simulate(self.f,dict(spec,tasks={task:'angle both forearms inward to press the tag'}))
        with self.assertRaises(ValueError):
            g.simulate(self.f,dict(self.draft,scene='move wrists'))
        self.cfg.unlink()
        with self.assertRaisesRegex(ValueError,'Register'):
            g.simulate(self.f,self.draft)

    def test_drift_cannot_be_carried_forward(self):
        self.start()
        self.measure.return_value['zones']['a']['state']='shape'
        for task in ['style','outfit','scene']:
            with self.assertRaisesRegex(ValueError,'Contour drift'):
                g.simulate(self.f,self.edit(task))
        with self.assertRaises(ValueError):
            g.simulate(self.f,self.edit('pose'))
        del self.measure.return_value['zones']['a']
        with self.assertRaisesRegex(ValueError,'Incomplete'):
            g.simulate(self.f,self.edit('scene'))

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
        preview = g.simulate(self.f, spec)
        return g.simulate(self.f, spec, preview['token'])

    def test_roles(self):
        self.start()
        self.assertEqual(len(g.simulate(self.f, self.draft)['packet']['images']), 5)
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
        prompt=g.simulate(self.f,self.draft)['packet']['args']['prompt']
        self.assertIn('Replace only the face and hair',prompt)
        self.assertEqual(prompt.count('inactive for this pass'),3)
        self.assertNotIn('16:9',prompt)
        for key in ['scene','outfit']:
            with self.assertRaises(ValueError):
                g.simulate(self.f,dict(self.draft,**{key:'reference'}))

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
        token = g.simulate(self.f, self.draft)['token']
        self.paint(self.refs[4], 99)
        with self.assertRaisesRegex(ValueError, 'Locked'):
            g.simulate(self.f, self.draft, token)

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
                g.simulate(self.f, spec)

    def test_dispatch_receipt(self):
        self.start()
        token = g.simulate(self.f, self.draft)['token']
        with self.assertRaises(ValueError):
            g.simulate(self.f, self.edit('style'), token)
        self.send(self.draft)
        with self.assertRaises(ValueError):
            g.simulate(self.f, self.draft, token)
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
            g.simulate(self.f, self.draft, token)

    def test_retry(self):
        self.start()
        self.send(self.draft)
        g.finish(self.f, 1, 'blocked', 'test')
        with self.assertRaisesRegex(ValueError, 'Retry'):
            self.send(self.edit('outfit'))

    def test_grok(self):
        self.start()
        spec = dict(self.draft, provider='Grok')
        with self.assertRaises(ValueError):
            self.send(spec)
        paths = self.send(self.draft)['args']['referenced_image_paths']
        g.finish(self.f, 1, 'blocked', 'test')
        self.assertEqual(self.send(spec)['args']['referenced_image_paths'], paths)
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
                g.simulate(self.f,spec)
            self.sign(n)
            if n==1:
                for invalid in [dict(self.draft,outfit='departure'),self.edit('outfit'),
                                dict(self.edit('scene'),base=path),dict(self.edit('outfit','scene'),base=path)]:
                    with self.assertRaises(ValueError):
                        g.simulate(self.f,invalid)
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
    def test_expansion_keeps_entire_portrait(self):
        with tempfile.TemporaryDirectory() as tmp:
            before,after = Path(tmp)/'portrait.png',Path(tmp)/'wide.png'
            portrait = Image.new('RGB',(864,1152),'navy')
            portrait.save(before)
            wide = Image.new('RGB',(2048,1152))
            wide.paste(portrait,(592,0))
            wide.save(after)
            packet = dict(images=dict(base=dict(path=before)))
            g.check_portrait_center(packet,after)
            wide.putpixel((1455,1151),(0,1,128))
            wide.save(after)
            with self.assertRaisesRegex(ValueError,'Center portrait'):
                g.check_portrait_center(packet,after)

    def test_center_repair_reserves_only_one_style_call(self):
        rows = [dict(number=i,packet=dict(stage=s,provider='Grok')) for i,s in
                enumerate(['outfit','outfit','outfit','scene','expand','expand'],33)]
        for i,key in [(2,'departure_waist_hand'),(5,'departure_center')]:
            rows[i]['packet'].update(provider='LocalMask',repair=key)
        grant = dict(instruction='追加 5 次，换装最多 2 次，换景、扩图、画风校准各 1 次')
        packet = dict(provider='Grok',profile={'name':'departure-232602'},stage='style')
        spec = dict(provider='Grok',tasks={'style':'departure_pixels'},base='cg-gate/0038.png')
        g.departure_rolled_pass(rows,39,grant,spec,packet)
        with self.assertRaises(ValueError):
            g.departure_rolled_pass(rows,39,grant,dict(spec,base='cg-gate/0037.png'),packet)
        with self.assertRaises(ValueError):
            g.departure_rolled_pass(rows,39,grant,spec,dict(packet,stage='expand'))
        rows.append(dict(number=39,packet=packet))
        with self.assertRaises(ValueError):
            g.departure_rolled_pass(rows,40,grant,dict(spec,base='cg-gate/0039.png'),packet)

    def test_wrist_mask_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            before,after = Path(tmp)/'mask.png',Path(tmp)/'repair.png'
            im = Image.new('RGB',(9,9))
            im.save(before)
            packet = dict(images=dict(masked=dict(path=before)),boxes=[[3,3,6,6],[0,7,3,9]])
            im.putpixel((1,8),(3,5,6))
            im.save(after)
            with self.assertRaisesRegex(ValueError,'Missing wrist'):
                g.check_wrist_pixels(packet,after)
            im.putpixel((5,4),(1,2,3))
            im.save(after)
            g.check_wrist_pixels(packet,after)
            im.putpixel((6,4),(1,0,0))
            im.save(after)
            with self.assertRaisesRegex(ValueError,'outside wrist'):
                g.check_wrist_pixels(packet,after)

    def test_wrist_does_not_unlock_extra_outfit_or_scene(self):
        grant = {'instruction':'追加 5 次，换装最多 2 次，换景、扩图、画风校准各 1 次'}
        rows = [dict(number=i,packet=dict(stage='outfit')) for i in (33,34)]
        rows.append(dict(number=35,packet=dict(stage='outfit',provider='LocalMask',
                                               repair='departure_waist_hand')))
        packet = dict(provider='Grok',profile={'name':'departure-232602'},stage='scene')
        spec = dict(provider='Grok',tasks={'scene':'replace'},scene='departure_portrait_mat',
                    base='cg-gate/0035.png')
        g.departure_rolled_pass(rows,36,grant,spec,packet)
        with self.assertRaises(ValueError):
            g.departure_rolled_pass(rows,36,grant,spec,dict(packet,stage='outfit'))
        rows.append(dict(number=36,packet=packet))
        with self.assertRaises(ValueError):
            g.departure_rolled_pass(rows,37,grant,dict(spec,base='cg-gate/0036.png'),packet)

    def test_departure_restart_limits(self):
        grant = {'instruction': '追加 5 次，换装最多 2 次，换景、扩图、画风校准各 1 次'}
        def attempt(sequence, stage, base, **extra):
            rows = [dict(number=i, packet=dict(stage=s), result=dict(status='blocked'))
                    for i,s in enumerate(sequence, 33)]
            tasks = {stage: {'outfit':'match', 'scene':'replace', 'expand':'portrait_sides',
                             'style':'master'}[stage]}
            spec = dict(provider='Grok', tasks=tasks, base=f'cg-gate/{base:04}.png', **extra)
            packet = dict(stage=stage, provider='Grok', profile={'name':'departure-232602'})
            g.departure_rolled_pass(rows, 33+len(rows), grant, spec, packet)
        for n in (0, 1):
            attempt(['outfit']*n, 'outfit', 23, outfit='departure_rolled')
        for n in (1, 2):
            attempt(['outfit']*n, 'scene', 32+n, scene='departure_portrait_mat')
            attempt(['outfit']*n+['scene','expand'], 'style', 34+n)
        with self.assertRaises(ValueError):
            attempt(['outfit']*2, 'outfit', 23, outfit='departure_rolled')
        with self.assertRaises(ValueError):
            attempt(['outfit','scene'], 'scene', 34, scene='departure_portrait_mat')
        with self.assertRaises(ValueError):
            attempt([], 'outfit', 32, outfit='departure_rolled')
        with self.assertRaises(ValueError):
            attempt(['outfit'], 'style', 33)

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
            with self.assertRaisesRegex(ValueError, 'read-only'):
                g.simulate(folder, spec)
            with self.assertRaisesRegex(ValueError, 'Strict contour failure.*left_hand.*right_hand'):
                g.verify(folder,n,f'{n:02}.png')


if __name__ == '__main__':
    unittest.main()
