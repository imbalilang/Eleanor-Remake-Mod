"""Offline tests. No provider, credentials, production workspace or ONNX models needed."""
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from PIL import Image, ImageChops

import cg_gate as g


class Gate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root/'shot'
        self.folder.mkdir()
        self.d = self.folder/g.LEDGER
        self.spec = dict(event='fixture', slot='03', inspected=True, campaign='test',
                         continuity=dict(costume='apron',props='mat',space='shop',light='warm',performance='smile'), scene='room',
                         pose='pose.png', cast=[dict(char='eleanor', outfit='eleanor_maid',
                         face_box=[.35,.1,.68,.48], outfit_box=[.05,.25,.95,.98])],
                         direction='Warm lamplight falls across the narrow room as she turns and smiles at the viewer.')
        self.pack = dict(schema='game-art-pipeline-project-pack/v2.9.2',project_root=str(self.root), provider_policy=g.read(g.recipe.PACK)['provider_policy'],
                         world_contract={'scene_refs':dict(room='room.png')},
                         characters={}, outfit_masters={},
                         style_master=dict(master_image='style.png', peer_tier_benchmarks={'cg02_intimacy':'peer.png'}))
        for char in ['eleanor','lydia']:
            self.pack['characters'][char] = dict(hd_face_master=char+'.png', master_face_crop_norm=[0,0,1,.3])
        for key in ['eleanor_maid','lydia_date','eleanor_bunny_bodysuit']:
            self.pack['outfit_masters'][key] = dict(character=key.split('_')[0], design_master=key+'.png')
        for i, name in enumerate(['room','style','peer',*self.pack['characters'],*self.pack['outfit_masters']]):
            Image.new('RGB',(160,90),(20+i,40,30)).save(self.root/(name+'.png'))
        Image.new('RGB',(160,90),'blue').save(self.folder/'pose.png')
        g.write(self.root/'pack.json',self.pack)
        self.calls = []
        self.patches = [
            patch.object(g.recipe,'ROOT',self.root), patch.object(g.recipe,'PACK',self.root/'pack.json'),
            patch.object(g,'ROUTER',self.root/'pack.json'), patch.object(g.shutil,'which',return_value='node'),
            patch.object(g.recipe,'run_script',side_effect=self.mock_script), patch.object(g.qa,'board',side_effect=self.board),
            patch.object(g,'generate',side_effect=self.fake_generate)]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def mock_script(self,script,*args):
        if 'zoom-tile' in args:
            Image.new('RGB',(64,64)).save(args[-1])
        if 'tournament' in args:
            out=Path(args[args.index('--out')+1])
            Image.new('RGB',(64,36)).save(out)
            g.write(out.with_suffix('.private.json'),list(args[2:args.index('--boxes')]))

    def mark(self,winner='b',verdict='USABLE'):
        card=g.read(self.d/'tournament.json')
        path=self.d/'judge.json'
        judge=g.read(path)
        judge.update(reviewer='tester',best=next(i for i,k in card['key'].items() if k==winner),
                     verdict=verdict,reason='fixture')
        for k,v in judge['views'].items():
            v.update(face='matched',composition='compared',usable=(k==judge['best']))
        path.write_text(json.dumps(judge))

    def board(self,state,ref,d,tag,initial=False,final=False,prev=None):
        d.mkdir(exist_ok=True)
        report = dict(sha256=ref['sha256'], pose_diff={}, intimacy_scale={}, mechanical_alerts=[],
                      mechanical_uncertain=[], hair_color={'verdict':'PASS'},
                      pixel_style=dict(all_5_in_range=True, outside_33cg_range=[],
                                       values=dict.fromkeys(g.qa.METRICS, .1) | {'palette_5bit':1800}))
        for c in state['chars'].split(','):
            report['pose_diff'][c] = dict(available=True, people=len(state['spec']['cast']),nose=[len(report['pose_diff']),0], status='SINGLE_ONLY' if initial else 'CLEAN',
                                           fig1_metrics={'x':1}, cand_metrics={'x':1})
            report['intimacy_scale'][c] = dict(face_h_over_img_h=.15)
        path = d/f'{tag}_metrics.json'
        g.write(path,report)
        files = [g.asset(path)]
        if final:
            for suffix in ['_audit_A','_audit_B','-960','_faces_4way']:
                p = d/f'{tag}{suffix}.png'
                Image.new('RGB',(16,9)).save(p)
                files.append(g.image(p))
        return files

    def fake_generate(self,cmd):
        self.calls.append(cmd)
        model = cmd[cmd.index('--model')+1]
        size = (1280,720) if model==g.GROK else (1536,864)
        path = Path(cmd[cmd.index('--out')+1])
        if path.stem=='patch':
            size = (256,256)
        Image.new('RGB',size,{'a':'pink','b':'orange','style':'green','patch':'blue'}[path.stem]).save(path)

    def start(self):
        (self.folder/'shot.json').write_text(json.dumps(self.spec))
        return g.lock(self.folder)

    def send(self,step='draft'):
        row = g.preview(self.folder,step)
        return g.dispatch(self.folder,step,row['token'])

    def choose(self):
        self.start()
        self.send()
        self.mark()
        g.select(self.folder,'b',9,'fixture')

    def fill(self,name,role,reviewer):
        path = self.d/f'{name}.{role}.json'
        report = g.read(path)
        report.update(reviewer=reviewer,score=9)
        for c in report['checks'].values():
            c.update(status='PASS',evidence='test fixture')
        path.write_text(json.dumps(report))

    def test_concurrent_identical_inputs_and_replay_protection(self):
        self.start()
        row = g.preview(self.folder)
        self.assertEqual(list(row['jobs'].values()), [g.OPENAI,g.GROK])
        self.assertEqual(len(row['refs']),3)
        self.assertFalse(self.calls)
        barrier = threading.Barrier(2, timeout=5)
        def run(cmd):
            barrier.wait()
            self.fake_generate(cmd)
        g.generate.side_effect = run
        result = g.dispatch(self.folder,'draft',row['token'])
        self.assertTrue(all('triage' in receipt for receipt in result.values()))
        self.assertEqual(len(self.calls),2)
        for cmd in self.calls:
            self.assertEqual([cmd[i+1] for i,a in enumerate(cmd) if a=='--ref'], [r['path'] for r in row['refs']])
            self.assertEqual(Path(cmd[cmd.index('--prompt-file')+1]).read_text(),row['prompt'])
            self.assertEqual(cmd[cmd.index('--retries')+1],'0')
            if g.OPENAI in cmd:
                self.assertNotIn('--resolution',cmd)
            else:
                self.assertIn('1K',cmd)
        with self.assertRaises(ValueError):
            g.dispatch(self.folder,'draft',row['token'])
        self.assertEqual(len(self.calls),2)

    def test_alternate_two_people_with_light(self):
        self.spec['cast'][0]['outfit']='eleanor_bunny_bodysuit'
        self.spec['cast'].append(dict(char='lydia',outfit='lydia_date',face_box=[0,0,.3,.6],outfit_box=[0,.2,1,1]))
        self.spec['light_box']=[0,0,.3,.4]
        state = self.start()
        self.assertEqual(state['models'],[g.SEED,g.GROK])
        self.assertEqual(len(state['refs']),4)
        self.assertEqual(state['chars'],'eleanor,lydia')
        self.send()
        self.assertIn('1.5K',next(cmd for cmd in self.calls if g.SEED in cmd))

    def test_export_records_seedream_at_shared_1536_size(self):
        from contextlib import redirect_stdout
        from io import StringIO
        import export_cg_runtime_960 as exporter
        self.spec['alternate'] = True
        self.start()
        self.send()
        self.mark('a')
        g.select(self.folder,'a',9,'fixture')
        g.compare(self.folder,'a')
        self.fill('a','critic','second')
        self.fill('a','producer','first')
        target = self.folder/'out.png'
        log = StringIO()
        with patch('sys.argv',['export',str(self.d/'a.png'),str(target)]), redirect_stdout(log):
            exporter.main()
        self.assertEqual(json.loads(log.getvalue())['provider'],'seedream')
        with Image.open(target) as result:
            self.assertEqual(result.size,(960,540))

    def test_one_provider_error_isolated(self):
        self.start()
        def run(cmd):
            if g.OPENAI in cmd:
                raise ValueError('provider error')
            self.fake_generate(cmd)
        g.generate.side_effect=run
        result=self.send()
        self.assertEqual(result['a']['status'],'error')
        self.assertEqual(result['b']['status'],'output')
        self.mark()
        g.select(self.folder,'b',8,'surviving draft')

    def test_winner_can_finish_directly_and_needs_both_reviews(self):
        self.choose()
        g.compare(self.folder,'b')
        self.fill('b','producer','first')
        self.fill('b','critic','FIRST')
        with self.assertRaises(ValueError):
            g.verify_export(self.d/'b.png')
        self.fill('b','critic','second')
        g.verify_export(self.d/'b.png')
        self.assertEqual(len(self.calls),2)
        (self.d/'qa/final-b_audit_B.png').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            g.verify_export(self.d/'b.png')

    def test_optional_calibration_and_mask_bound(self):
        self.choose()
        self.send('style')
        row=g.read(self.d/'style.request.json')
        self.assertEqual(row['jobs'],{'style':g.GROK})
        self.assertEqual(row['refs'],[g.image(self.d/'b.png'),g.image(self.root/'style.png')])
        audit=g.compare(self.folder,'style')
        spec=dict(audit=audit['audit'],parent='style',area='hand',sfw=True,defects=1,
                  evidence='isolated',tile=[50,100,300],mask=[0,0,300,300])
        def prepare():
            (self.folder/'repair.json').write_text(json.dumps(spec))
            return g.preview(self.folder,'repair')
        with self.assertRaises(ValueError):
            prepare()
        spec.update(mask=[10,20,90,90],defects=2)
        with self.assertRaises(ValueError):
            prepare()
        spec.update(defects=1)
        row=prepare()
        self.assertEqual(row['jobs'],{'repair':g.OPENAI})
        self.assertEqual(row['aspect'],'1:1')
        self.assertEqual(len(row['refs']),1)
        self.send('repair')
        self.assertFalse((self.d/'repair.png').exists())
        with self.assertRaises(ValueError):
            g.finish_patch(self.folder,'')
        g.finish_patch(self.folder,'edges intact')
        with Image.open(self.d/'style.png') as before, Image.open(self.d/'repair.png') as after:
            self.assertEqual(ImageChops.difference(before,after).getbbox(), (60,120,140,190))
        self.assertEqual(len(self.calls),4)
        with self.assertRaises(ValueError):
            self.send('repair')
        g.compare(self.folder,'repair')
        self.fill('repair','critic','second')
        self.fill('repair','producer','first')
        g.verify_export(self.d/'repair.png')

    def test_reference_and_token_tampering(self):
        self.start()
        row=g.preview(self.folder)
        with self.assertRaises(ValueError):
            g.dispatch(self.folder,'draft','bad token')
        Image.new('RGB',(32,32)).save(self.d/'identity.png')
        with self.assertRaises(ValueError):
            g.dispatch(self.folder,'draft',row['token'])
        self.assertFalse(self.calls)

    def test_no_legacy_or_unreviewed_input(self):
        self.spec['cast'][0]['outfit']='lydia_date'
        with self.assertRaises(ValueError):
            self.start()
        self.spec['cast'][0]['outfit']='eleanor_maid'
        self.spec['inspected']=False
        with self.assertRaises(ValueError):
            self.start()
        self.spec['inspected']=True
        self.spec['direction']='word '*131
        with self.assertRaises(ValueError):
            self.start()
        self.d.mkdir()
        g.write(self.d/'lock.json',{'refs':[]})
        with self.assertRaisesRegex(ValueError,'read-only'):
            g.preview(self.folder)
        self.assertFalse(self.calls)

    def test_fail_closed_on_pose_and_pixel_metrics(self):
        state=self.start()
        metrics=g.read(self.d/'pose_metrics.json')
        p=metrics['pose_diff']['eleanor']
        p['status']='CLEAN'
        for bad in [{'available':False},{'status':'UNCERTAIN'},{'fig1_metrics':{}}]:
            with self.assertRaises(ValueError):
                g.qa.check_metrics(state,dict(metrics,pose_diff={'eleanor':dict(p,**bad)}))
        with self.assertRaises(ValueError):
            g.qa.check_metrics(state,dict(metrics,pixel_style={'all_5_in_range':False}),final=True)
        metrics['intimacy_scale']['eleanor']['face_h_over_img_h']=.125
        with self.assertRaises(ValueError):
            g.qa.check_metrics(state,metrics)
        g.qa.check_metrics(dict(state,shot_type='wide'),metrics)

    def test_h0_stop_and_legacy_stage_rejection(self):
        self.start()
        for step in ('outfit','scene','expand','identity'):
            with self.assertRaises(ValueError):
                g.preview(self.folder,step)
        self.send()
        with self.assertRaises(ValueError):
            g.select(self.folder,'a',7.9,'under threshold')
        with self.assertRaises(OSError):
            g.preview(self.folder,'style')


    def existing(self,mode):
        target=self.root/'Textures/Items/er_event_test.png'
        target.parent.mkdir(parents=True)
        Image.new('RGB',(160,90),'purple').save(target)
        self.spec.update(mode=mode,original=str(target),chapter_prev=['peer.png'])
        if mode=='calibration':
            self.spec.update(pose=str(target),target='Adjust just the cloth on the folding cot in this scene.',edit_boxes=[[0,0,.5,.5]])
        else:
            self.spec.update(original_boxes=[[.1,.1,.4,.5]])

    def test_compare_is_binding_and_face_veto(self):
        self.start()
        self.send()
        with self.assertRaises(ValueError):
            g.select(self.folder,'a',9,'no ballot')
        self.mark('a')
        with self.assertRaises(ValueError):
            g.select(self.folder,'b',9,'wrong ballot')
        g.select(self.folder,'a',9,'fixture')
        g.compare(self.folder,'a')
        self.fill('a','producer','P')
        self.fill('a','critic','C')
        path=self.d/'a.critic.json'
        form=g.read(path)
        form['checks']['identity']['status']='FAIL'
        path.write_text(json.dumps(form))
        with self.assertRaisesRegex(ValueError,'identity'):
            g.verify_export(self.d/'a.png')

    def test_different_pose_per_route(self):
        Image.new('RGB',(160,90),'red').save(self.folder/'alt.png')
        self.spec.update(pose_b='alt.png',cast_b=[[0,.2,.3,.6]])
        state=self.start()
        self.send()
        self.assertEqual(g.recipe.branch(state,'b')['face_boxes'],'0,0.2,0.3,0.6')
        for cmd in self.calls:
            name='alt.png' if g.GROK in cmd else 'pose.png'
            self.assertEqual(Path(cmd[cmd.index('--ref')+1]).name,name)

    def test_redesign_and_no_sidegrade(self):
        self.existing('redesign')
        self.start()
        self.send()
        for verdict in ('USABLE','SIDEGRADE_REMASTER'):
            self.mark('b',verdict)
            with self.assertRaises(ValueError):
                g.select(self.folder,'b',9,'no upgrade')
        self.mark('b','GENUINE_UPGRADE')
        g.select(self.folder,'b',9,'upgrade')

    def test_verified_scene_edit_shares_style_slot(self):
        self.existing('redesign')
        self.start()
        self.send()
        self.mark('b','GENUINE_UPGRADE')
        g.select(self.folder,'b',9,'fixture')
        base = self.d/'b.png'
        g.write(self.folder/'scene_calibration.json',dict(
            base_sha256=g.image(base)['sha256'],scene_box=[.55,.05,.95,.6],
            edit_boxes=[[.55,0,1,1]],target='Replace the sunlit arcade with a sealed metal corridor. '
            'Keep the lights along the left wall and use warm brown outlines, subtle shading and fine highlights.'))
        with self.assertRaisesRegex(ValueError,'verified redesign'):
            g.preview(self.folder,'style')
        g.compare(self.folder,'b')
        self.fill('b','producer','P')
        self.fill('b','critic','C')
        g.verify_export(base)
        args=self.send('style')
        self.assertEqual(args['referenced_image_paths'], [f.as_posix() for f in
            (base,self.d/'identity.png',self.d/'scene-swatch.png',self.root/'style.png')])
        self.assertEqual(len(self.calls),2)
        with self.assertRaises(ValueError):
            self.send('style')
        source=self.folder/'edit.png'
        Image.new('RGB',(1536,864),'green').save(source)
        g.finish_builtin(self.folder,source,'style')
        with patch.object(self,'d',self.d/'scene'):
            self.mark('style','TARGET_FIXED')
        self.assertIn('protected_mae',g.compare(self.folder,'style')['local_delta'])
        self.assertIn('protected',g.read(self.d/'style.critic.json')['checks'])
        self.fill('style','producer','P')
        self.fill('style','critic','C2')
        self.assertEqual(g.verify_export(self.d/'style.png')['provider'],'openai')
        g.verify_export(base)
        runtime = Path(g.read(self.d/'style.verified.json')['runtime']['path'])
        Path(self.spec['original']).write_bytes(runtime.read_bytes())
        installed = g.record_outcome(self.folder,'style','installed','scene calibration')
        self.assertEqual(installed['installed']['sha256'],g.image(runtime)['sha256'])

    def test_calibration(self):
        self.existing('calibration')
        self.start()
        args=self.send()
        self.assertIn('referenced_image_paths',args)
        self.assertEqual(self.calls,[])
        source=self.folder/'edit.png'
        Image.new('RGB',(1536,864),'orange').save(source)
        g.finish_builtin(self.folder,source)
        self.mark('a','TARGET_FIXED')
        g.select(self.folder,'a',9,'repair')
        with self.assertRaises(ValueError):
            self.send('style')
        result=g.compare(self.folder,'a')
        self.assertIn('protected_mae',result['local_delta'])
        self.assertIn('protected',g.read(self.d/'a.critic.json')['checks'])

    def test_record_after_replacing_original(self):
        self.existing('calibration')
        self.start()
        self.send()
        source=self.folder/'edit.png'
        Image.new('RGB',(1536,864),'orange').save(source)
        g.finish_builtin(self.folder,source)
        self.mark('a','TARGET_FIXED')
        g.select(self.folder,'a',9,'repair')
        g.compare(self.folder,'a')
        self.fill('a','critic','second')
        self.fill('a','producer','first')
        approval=g.verify_export(self.d/'a.png')
        g.record_outcome(self.folder,'a','approved','author approval')
        with self.assertRaisesRegex(ValueError,'Expected verified'):
            g.record_outcome(self.folder,'a','installed','wrong runtime')
        Path(self.spec['original']).write_bytes(Path(approval['runtime']['path']).read_bytes())
        g.record_outcome(self.folder,'a','installed','verified runtime')
        self.assertEqual(g.campaign.stats()['requests_per_install'],1)

    def test_round_limit_cross_folder(self):
        self.start()
        self.send()
        prev=self.d
        for i in range(2):
            self.folder=self.root/f'shot{i}'
            self.folder.mkdir()
            self.d=self.folder/g.LEDGER
            Image.new('RGB',(160,90),(10+i,0,0)).save(self.folder/'pose.png')
            self.start()
            with self.assertRaises((ValueError, OSError)):
                self.send()
            g.write(prev/'stopped.json',dict(lock=g.digest(g.read(prev/'lock.json')),reason='stop'))
            if i==0:
                self.send()
                prev=self.d
            else:
                with self.assertRaises(ValueError):
                    self.send()
        self.assertEqual(len(self.calls),4)
        self.assertEqual(g.campaign.stats()['requests'],4)

    def test_six_requests_across_rounds(self):
        self.choose()
        self.send('style')
        audit=g.compare(self.folder,'style')
        g.write(self.folder/'repair.json',dict(audit=audit['audit'], parent='style',area='hand',
            sfw=True,defects=1,evidence='test',tile=[10,10,300],mask=[10,30,50,90]))
        self.send('repair')
        g.write(self.d/'stopped.json',dict(lock=g.digest(g.read(self.d/'lock.json')),reason='stop'))
        self.folder=self.root/'new-angle'
        self.folder.mkdir()
        self.d=self.folder/g.LEDGER
        Image.new('RGB',(160,90),'red').save(self.folder/'pose.png')
        self.choose()
        with self.assertRaisesRegex(ValueError,'six requests'):
            self.send('style')
        self.assertEqual(len(self.calls),6)
        self.assertEqual(g.campaign.stats()['requests'],6)
        self.assertEqual(g.campaign.stats()['draft_yield'],.5)

    def test_pixel_review_and_hair_triage(self):
        metrics = dict(pixel_style=dict(all_5_in_range=True, outside_33cg_range=[],
                                        values=dict.fromkeys(g.qa.METRICS, .3) | {'palette_5bit':1800}))
        style = metrics['pixel_style']
        self.assertEqual(g.qa.pixel_review(style)['tier'], 'AUTO')
        for bad in [dict(values={}), dict(all_5_in_range=False), dict(outside_33cg_range=['fake']),
                    dict(values=dict(style['values'], flat_ratio=float('nan'))),
                    dict(all_5_in_range=False, outside_33cg_range=['flat_ratio']*2)]:
            with self.assertRaises(ValueError):
                g.qa.pixel_review(dict(style, **bad))
        checks = {k: dict(status='PASS', evidence='evidence') for k in g.qa.CHECKS}
        style.update(all_5_in_range=False, outside_33cg_range=['flat_ratio','palette_5bit'])
        self.assertEqual(g.qa.pixel_review(style)['tier'], 'DEEP_REVIEW')
        notes = {'flat_ratio':'texture', 'palette_5bit':'limited palette'}
        with self.assertRaisesRegex(ValueError, 'style master'):
            g.qa.assessment(metrics, 9, checks, '', pixel_notes=notes)
        g.qa.assessment(metrics, 9, checks, '', pixel_notes=notes, benchmark_note='master and peer')
        metrics['hair_color'] = dict(verdict='FAIL', hue_delta_deg=.92, sat_delta=.15,
                                     val_delta=-11.37, delta_e_reference=22.24)
        hair = g.qa.diagnostics(metrics)['hair']
        self.assertEqual((hair['verdict'], hair['reason']), ('WARN','check_lighting'))
        with self.assertRaisesRegex(ValueError, 'hair'):
            g.qa.assessment(metrics, 9, checks, '', pixel_notes=notes, benchmark_note='evidence')
        metrics['hair_color']['hue_delta_deg'] = 10
        self.assertEqual(g.qa.diagnostics(metrics)['hair']['verdict'], 'FAIL')

    def test_four_of_five_needs_both_explanations_and_no_veto(self):
        self.choose()
        def outside(*args, **kwargs):
            files = self.board(*args, **kwargs)
            path = Path(files[0]['path'])
            report = g.read(path)
            report['pixel_style'].update(all_5_in_range=False, outside_33cg_range=['flat_ratio'])
            path.write_text(json.dumps(report))
            files[0] = g.asset(path)
            return files
        g.qa.board.side_effect = outside
        result = g.compare(self.folder, 'b')
        self.assertEqual(result['diagnostics']['pixel']['tier'], 'REVIEW')
        self.assertEqual(g.author_preview(self.folder,'b')['status'], 'AUTHOR_PREVIEW_ONLY')
        self.assertFalse((self.d/'b.verified.json').exists())
        self.fill('b','producer','P')
        self.fill('b','critic','C')
        for role in ('producer','critic'):
            with self.assertRaisesRegex(ValueError, 'flat_ratio'):
                g.verify_export(self.d/'b.png')
            path = self.d/f'b.{role}.json'
            form = g.read(path)
            self.assertEqual(form['pixel_notes'], {'flat_ratio':''})
            form['pixel_notes']['flat_ratio'] = 'cloth compared at 960'
            path.write_text(json.dumps(form))
        for key in ('G2','G5','costume','performance','identity'):
            form['checks'][key]['status'] = 'FAIL'
            path.write_text(json.dumps(form))
            with self.assertRaisesRegex(ValueError, key):
                g.verify_export(self.d/'b.png')
            form['checks'][key]['status'] = 'PASS'
        path.write_text(json.dumps(form))
        g.verify_export(self.d/'b.png')

    def test_stopped_repairable_draft_reassessed_without_reopening(self):
        state = self.start()
        self.send()
        self.mark()
        ballot = g.read(self.d/'judge.json')
        ballot['views'][str(ballot['best'])].update(usable=False, repairable='review the lighting')
        (self.d/'judge.json').write_text(json.dumps(ballot))
        g.select(self.folder,'b',8.4,'candidate')
        g.compare(self.folder,'b')
        self.send('style')
        g.compare(self.folder,'style')
        g.write(self.d/'stopped.json', dict(lock=g.digest(state),reason='style drift'))
        before = {p:g.asset(p) for p in self.d.rglob('*') if p.is_file()}
        g.author_preview(self.folder,'b')
        with self.assertRaisesRegex(ValueError,'reassess'):
            g.verify_export(self.d/'b.png')
        with self.assertRaises(ValueError):
            g.reassess(self.folder, 'a', 'not elected')
        data = g.reassess(self.folder, 'b', 'compare the original against the calibration')
        forms = Path(data['forms'])
        with patch.object(self,'d',forms):
            self.fill('b','producer','P')
            self.fill('b','critic','C')
        for role in ('producer','critic'):
            with self.assertRaisesRegex(ValueError, 'Independently'):
                g.verify_export(self.d/'b.png')
            path = forms/f'b.{role}.json'
            form = g.read(path)
            form['reconsideration'] = 'checked hair under the warm rim light'
            path.write_text(json.dumps(form))
        receipt = g.verify_export(self.d/'b.png')
        self.assertEqual(receipt['reassessment'],g.digest(g.read(forms/'request.json')))
        self.assertEqual(before,{p:g.asset(p) for p in self.d.rglob('*') if p.is_file()})
        with self.assertRaisesRegex(ValueError, 'Stopped'):
            g.preview(self.folder,'repair')
        self.assertEqual(len(self.calls),3)
        self.assertEqual(g.campaign.stats()['draft_yield'],0)
        g.record_outcome(self.folder,'b','approved','approval')
        self.assertEqual(before,{p:g.asset(p) for p in self.d.rglob('*') if p.is_file()})
        self.assertEqual(g.campaign.stats()['author_rejection'],0)
        (forms/'request.json').write_text(json.dumps(dict(g.read(forms/'request.json'),reason='changed')))
        with self.assertRaises(ValueError):
            g.verify_export(self.d/'b.png')

    def test_reassessment_seal_survives_stop_and_rejects_changed_reviews(self):
        self.choose()
        info = g.reassess(self.folder, 'b', 'revisit the light')
        dest = Path(info['forms'])
        with self.assertRaisesRegex(ValueError, 'existing review'):
            g.reassess(self.folder, 'b', 'overwrite')
        with patch.object(self,'d',dest):
            for role in ('producer','critic'):
                self.fill('b',role,role)
                path = dest/f'b.{role}.json'
                form = dict(g.read(path), reconsideration='lighting in the dark hair')
                path.write_text(json.dumps(form))
        sealed = g.verify_export(self.d/'b.png')
        g.write(self.d/'stopped.json', dict(lock=g.digest(g.checked(self.folder)), reason='later closed'))
        self.assertEqual(g.verify_export(self.d/'b.png'), sealed)
        path.write_text(json.dumps(dict(form,score=8)))
        with self.assertRaisesRegex(ValueError, 'Review changed'):
            g.verify_export(self.d/'b.png')
        with self.assertRaisesRegex(ValueError, 'material changed'):
            g.record_outcome(self.folder,'b','approved','changed review')

    def test_closed_round_without_prior_boards(self):
        self.choose()
        state = g.checked(self.folder)
        g.write(self.d/'stopped.json', dict(lock=g.digest(state),reason='stopped'))
        result = g.compare(self.folder,'b')
        self.assertTrue(Path(result['files'][3]['path']).is_relative_to(self.folder/'cg-reviews'))
        self.assertFalse((self.d/'b.audit.json').exists())
        self.assertEqual(g.author_preview(self.folder,'b')['audit'], result['audit'])
        with self.assertRaisesRegex(ValueError, 'reassess'):
            g.verify_export(self.d/'b.png')
        self.assertEqual(len(self.calls), 2)

    def test_geometry_regressions(self):
        import sys
        sys.path.insert(0,str(g.recipe.SKILL/'scripts'))
        self.addCleanup(sys.path.remove,str(g.recipe.SKILL/'scripts'))
        from shot_guard import check_people,same_frame
        original=self.folder/'pose.png'
        copy=self.folder/'alias.png'
        with Image.open(original) as im:
            im.save(copy,compress_level=0)
        self.assertNotEqual(g.image(original)['sha256'],g.image(copy)['sha256'])
        self.assertTrue(same_frame(original,copy))
        self.assertTrue(check_people('dual',1,[.15],2))
        self.assertTrue(check_people('dual',2,[.16,.07],2))
        self.assertTrue(check_people('intimate',1,[None],1))
        self.assertTrue(check_people('wide',0,[],1))
        self.assertFalse(check_people('fullbody',1,[.124],1))
        self.assertFalse(check_people('dual',2,[.115,.107],2))
        self.assertFalse(check_people('pov_headless',1,[None],1))


if __name__=='__main__':
    unittest.main()
