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
        self.challenge=dict(decision='FIX',axis='rendering',visible_issue='different mat',source_check='source',
                            benefit='same mat',risk='protect hands')
        self.spec = dict(event='fixture',standalone_reason='fixture',
                         director=dict(action='NEW',reason='fixture',preserve='contact'), slot='03', inspected=True, campaign='test',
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

    def mark(self,winner='b',verdict='USABLE',score=9):
        card=g.read(self.d/'tournament.json')
        if 'cold' in card and not (self.d/'cold.sealed.json').exists():
            self.cold_fixture()
            g.seal_cold(self.folder,scene=self.d.name=='scene')
        path=self.d/'judge.json'
        judge=g.read(path)
        judge.update(reviewer='tester',best=next(i for i,k in card['key'].items() if k==winner),
                     verdict=verdict,reason='fixture')
        for k,v in judge['views'].items():
            for axis,cell in v.get('vs_original',{}).items():
                cell.update(change='BETTER' if axis=='expression' else 'SAME',evidence='fixture')
            v.update(face='matched',composition='compared',usable=(k==judge['best']),score=score,
                     defects=0,verdict=verdict if k==judge['best'] else 'REJECT')
            if card['key'][k]=='original' and 'vs_original' in v:
                v['verdict']='ORIGINAL'
        path.write_text(json.dumps(judge))

    def cold_fixture(self, alert=None):
        path=self.d/'cold/observations.json'
        form=g.read(path)
        form['reviewer']='blind fixture'
        for row in form['views'].values():
            for axis,cell in row.items():
                cell.update(status=(alert or {}).get(axis,'CLEAR'), evidence='observation '+axis)
        path.write_text(json.dumps(form))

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
        size = (1024,576) if model==g.HUNYUAN else ((1280,720) if model==g.GROK else (1536,864))
        path = Path(cmd[cmd.index('--out')+1])
        if path.stem=='patch':
            size = (256,256)
        Image.new('RGB',size,{'a':'pink','b':'orange','style':'green','patch':'blue'}[path.stem]).save(path)

    def review_fixture(self, packet):
        path=Path(packet['review'])
        form=g.read(path)
        form.update(reviewer='test fixture',sources=dict.fromkeys(g.scout.SOURCES,'test inventory'))
        for route in form['routes'].values():
            route.update(checks=dict.fromkeys(g.scout.GATES,'PASS'),
                         evidence=dict.fromkeys(g.scout.EVIDENCE,'fixture'))
        path.write_text(json.dumps(form))
        return path,form

    def inspect_sheets(self):
        packet=g.reference_check(self.folder)
        path=Path(packet['inspection'])
        card=g.read(path)
        card.update(reviewer='test fixture')
        for c in card['checks'].values():
            c.update(keep='fixture',exclude='fixture',status='PASS')
        path.write_text(json.dumps(card))
        return path

    def start(self):
        (self.folder/'shot.json').write_text(json.dumps(self.spec))
        if self.spec['director']['action'] in ('NEW','REDESIGN') and not (self.folder/g.scout.DIR).exists():
            refs=self.spec.get('hub_refs',{})
            sources=['hub:'+str(refs[k]['file_id']) if k in refs else self.spec[p]
                     for k,p in [('a','pose'),('b','pose_b')] if p in self.spec]
            self.review_fixture(g.scout.scout(self.folder,author=sources))
        if self.spec['director']['action'] in ('NEW','REDESIGN'):
            self.inspect_sheets()
        return g.lock(self.folder)

    def prepare_edit(self,step):
        name = g.campaign.active_branch(self.d) if step=='style' else g.read(self.folder/'repair.json')['parent']
        form=dict(self.challenge,base_sha256=g.image(self.d/(name+'.png'))['sha256'],
                  axis='rendering' if step=='style' else 'anatomy')
        (self.folder/(step+'.review.json')).write_text(json.dumps(form))

    def send(self,step='draft'):
        if step!='draft' and (self.d/'selection.json').exists() and not (self.folder/(step+'.review.json')).exists():
            self.prepare_edit(step)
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
        for k,c in report.get('protected_regions',{}).items():
            c.update(status='PASS',evidence='test '+k)
        for k,c in report.get('vs_original',{}).items():
            c.update(change='BETTER' if k=='expression' else 'SAME',evidence='fixture')
        if report.get('comparisons'):
            for baseline,axes in report['comparisons'].items():
                for key,result in axes.items():
                    result.update(change='BETTER' if key in ('anatomy','rendering') else 'SAME',evidence='fixture')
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
        self.mark(score=8)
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
            self.prepare_edit('repair')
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
        self.spec['direction']='word '*301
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
        self.spec['director'].update(action='CALIBRATE' if mode=='calibration' else 'REDESIGN',challenge=self.challenge)
        self.spec.update(mode=mode,original=str(target),chapter_prev=['peer.png'])
        if mode=='calibration':
            self.spec.update(pose=str(target),target='Adjust just the cloth on the folding cot in this scene.',edit_boxes=[[0,0,.5,.5]])
        else:
            self.spec.update(original_boxes=[[.1,.1,.4,.5]])

    def test_cold_evidence_before_score(self):
        self.start()
        self.send()
        path=self.d/'cold/observations.json'
        self.assertFalse((self.d/'judge.json').exists())
        self.assertEqual(g.campaign.stats()['pending_ballots'],1)
        self.assertEqual(g.campaign.stats(reading='cold-v1')['requests'],2)
        self.assertEqual(g.campaign.stats(reading='legacy')['requests'],0)
        facts=g.read(path.parent/'facts.json')
        self.assertNotIn(self.spec['direction'],json.dumps(facts))
        self.assertNotIn('director',facts)
        self.assertNotIn('score',path.read_text())
        self.assertEqual(set(g.read(path)['views']),{'1','2'})
        with self.assertRaises(ValueError):
            g.seal_cold(self.folder)
        self.cold_fixture({'surface':'UNCERTAIN'})
        self.assertEqual(set(g.seal_cold(self.folder)['decisions'].values()),{'HOLD'})
        self.mark(score=10)
        with self.assertRaisesRegex(ValueError,'Cold alert'):
            g.select(self.folder,'b',10,'high score')
        self.cold_fixture()
        with self.assertRaisesRegex(ValueError,'changed after sealing'):
            g.select(self.folder,'b',10,'edited evidence')

    def test_cold_uses_per_character_not_overall_face(self):
        self.spec['cast'].append(dict(char='lydia',outfit='lydia_date',
                                    face_box=[.7,.1,.88,.45],outfit_box=[.5,.5,.95,.98]))
        self.start()
        self.send()
        self.cold_fixture()
        path=self.d/'cold/observations.json'
        form=g.read(path)
        del form['views']['1']['identity/lydia']
        path.write_text(json.dumps(form))
        with self.assertRaisesRegex(ValueError,'Missing cold'):
            g.seal_cold(self.folder)

    def test_cold_visual_integrity(self):
        self.choose()
        path=self.d/'cold/view-1.png'
        with Image.open(path) as im:
            self.assertEqual(im.size,(960,540))
        path.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'Changed cold reference'):
            g.winner(self.d,g.checked(self.folder))

    def test_cold_limited_defect_is_not_a_direct_pass(self):
        self.start()
        self.send()
        self.cold_fixture({'surface':'LOCAL'})
        result=g.seal_cold(self.folder)
        self.assertEqual(set(result['decisions'].values()),{'LOCAL'})
        self.mark()
        with self.assertRaisesRegex(ValueError,'Cold alert'):
            g.select(self.folder,'b',9,'fixture')
        path=self.d/'judge.json'
        ballot=g.read(path)
        ballot['views'][ballot['best']].update(usable=False,repairable='Surface correction')
        path.write_text(json.dumps(ballot))
        g.select(self.folder,'b',9,'fixture')
        g.compare(self.folder,'b')
        with self.assertRaisesRegex(ValueError,'reassess'):
            g.verify_export(self.d/'b.png')

    def test_same_builtin_payload_different_folder_no_second_reservation(self):
        self.existing('calibration')
        state=self.start()
        self.send()
        source=self.folder/'edit.png'
        Image.new('RGB',(160,90),'orange').save(source)
        g.finish_builtin(self.folder,source)
        g.write(self.d/'stopped.json',dict(lock=g.digest(state),reason='failed quality'))
        self.folder=self.root/'different'
        self.folder.mkdir()
        self.d=self.folder/g.LEDGER
        self.spec['director']['reason']='Different notes, same request'
        self.start()
        with self.assertRaisesRegex(ValueError,'DUPLICATE_PAYLOAD'):
            self.send()
        self.assertFalse((self.d/'draft.request.json').exists())
        self.assertEqual(g.campaign.stats()['requests'],1)

    def test_changed_target_and_error_are_not_replay(self):
        self.existing('calibration')
        self.start()
        self.send()
        g.finish_builtin(self.folder,None)
        row=g.read(self.d/'draft.request.json')
        g.campaign.check_repeat(self.d,row)
        new=json.loads(json.dumps(row))
        new['prompt']+=' Warm light.'
        with self.assertRaisesRegex(ValueError,'payload mismatch'):
            g.campaign.payload(new,'a')
        new['options']['a']['prompt']=new['prompt']
        self.assertNotEqual(g.campaign.payload(row,'a'),g.campaign.payload(new,'a'))

    def test_protected_hotspot_and_face(self):
        self.existing('calibration')
        state=self.start()
        edit=self.folder/'edit.png'
        after=Image.new('RGB',(960,540),'purple')
        after.paste('yellow',(770,363,792,397))
        after.paste('blue',(0,0,350,200))
        after.save(edit)
        result=g.campaign.cold.protected_regions(state,edit,self.folder/'regions.png')
        self.assertEqual(result['regions']['peak']['box'],[768,360,864,450])
        face=result['regions']['face/eleanor']
        self.assertGreater(face['mae'],0)  # 14 columns inside the editable region
        self.assertEqual(face['protected_mae'],0)
        audit={'protection':result}
        form={'protected_regions':{}}
        with self.assertRaisesRegex(ValueError,'Missing protected'):
            g.director.no_regression(audit,form)
        state['spec'].update(edit_boxes=[[0,0,.8,.8]],detail_boxes=[[0,.5,.1,.8]])
        regions=g.campaign.cold.protected_regions(state,edit,self.folder/'zoom.png')['regions']
        self.assertEqual(regions['face/eleanor']['protected_pixels'],0)
        self.assertIsNone(regions['face/eleanor']['protected_mae'])
        self.assertEqual(regions['face/eleanor']['scope'],'full')
        self.assertIn('detail/1',regions)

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

    def test_portrait_edit_uses_outfit_and_verified_base(self):
        self.existing('redesign')
        self.start()
        self.send()
        self.mark('b','GENUINE_UPGRADE')
        g.select(self.folder,'b',9,'fixture')
        base=self.d/'b.png'
        g.compare(self.folder,'b')
        self.fill('b','producer','P')
        self.fill('b','critic','C')
        g.verify_export(base)
        self.prepare_edit('style')
        hd=self.root/'PortraitsHD'
        hd.mkdir()
        for outfit in ('lydia_date','eleanor_maid'):
            portrait=hd/f'er_expr_{outfit}_hurt.png'
            Image.new('RGB',(64,64),'navy').save(portrait)
            spec=dict(base_sha256=g.image(base)['sha256'],portrait=portrait.name,
                      edit_boxes=[[.35,.1,.68,.48]],target='Match the eye shape and the forehead fringe of the reference. '
                      'Preserve the expression, the direction of the light and all existing fabric folds on the shoulder. '
                      'Keep the shop window and the wall lamp in their original positions.')
            (self.folder/'scene_calibration.json').write_text(json.dumps(spec))
            if outfit=='lydia_date':
                with self.assertRaisesRegex(ValueError,'installed HD'):
                    g.preview(self.folder,'style')
        args=self.send('style')
        self.assertEqual(args['referenced_image_paths'],[base.as_posix(),portrait.as_posix()])
        self.assertEqual(len(self.calls),2)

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
        self.prepare_edit('style')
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
        self.assertEqual(g.campaign.stats()['verified_campaigns'],1)
        self.assertEqual(g.campaign.stats()['final_acceptance'],1)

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
        self.assertEqual(g.campaign.stats()['campaigns'],1)
        self.assertEqual(g.campaign.stats()['requests_per_campaign'],4)
        self.assertIsNone(g.campaign.stats()['final_acceptance'])
        self.assertEqual(g.campaign.stats(g.VERSION,'legacy')['requests'],0)
        self.assertEqual(g.campaign.stats(g.VERSION,'evidence-v1')['requests'],4)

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

    def test_producer_self_check_is_private_and_bound_to_current_preview(self):
        self.choose()
        result = g.compare(self.folder, 'b')
        path = self.d/'b.producer.json'
        form = g.read(path)
        self.assertNotIn('self_check', g.read(self.d/'b.critic.json'))
        def preview():
            return g.author_preview(self.folder, 'b')['self_check']
        self.assertEqual(len(preview()['pending']), 16)
        for row in form['self_check'].values():
            row.update(status='PASS', evidence='fixture')
        form['self_check']['08_palms'].update(status='NA', evidence=' ')
        form['self_check']['14_surface'].update(status='FAIL', evidence='different hands')
        path.write_text(json.dumps(form), encoding='utf-8')
        check = preview()
        self.assertFalse(check['resolved'])
        self.assertEqual(list(check['pending']), ['08_palms'])
        self.assertEqual(list(check['issues']), ['14_surface'])
        form['self_check']['08_palms']['evidence'] = 'hands cropped out'
        form['self_check']['14_surface'].update(status='PASS', evidence='face and neck match')
        path.write_text(json.dumps(form), encoding='utf-8')
        self.assertTrue(preview()['resolved'])
        self.assertEqual(len(g.preview_self_check(self.folder, 'b', 'other')['pending']), 16)
        revision = self.folder/'cg-reviews'/'b'
        revision.mkdir(parents=True, exist_ok=True)
        g.write(revision/'request.json', {})
        self.assertFalse(g.preview_self_check(self.folder, 'b', result['audit'])['resolved'])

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
        self.mark(score=8.4)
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

    def test_plan_routes_and_branch_isolation(self):
        for action in ('KEEP','RESELECT'):
            self.spec['director']['action']=action
            with self.assertRaisesRegex(ValueError,'No production'):
                self.start()
        self.spec['director']['action']='NEW'
        shared=self.spec.pop('continuity')
        self.spec['chapter']='chapter.json'
        chapter=dict(event='fixture',kind='exclusive',continuity=shared,
                     paths=[['CG01','CG02'],['CG01','CG03']],
                     shots={'CG01':dict(image='peer.png',beat='shared'),
                            'CG02':dict(image='room.png',beat='other branch'),
                            'CG03':dict(beat='solo',cast=['eleanor'],changes=dict(props='water'))})
        file=self.folder/'chapter.json'
        g.write(file,chapter)
        state=self.start()
        self.assertEqual(state['previous'],[g.image(self.root/'peer.png')])
        self.assertEqual(state['spec']['continuity']['props'],'water')
        self.assertNotIn('CG02',state['plan']['playback']['beats'])
        self.assertNotIn('other branch',state['prompt'])
        self.send()
        facts=g.read(self.d/'cold/facts.json')
        self.assertNotIn('CG02',str(facts))
        self.assertEqual(facts['shots']['CG01']['facts']['props'],'mat')
        self.assertEqual(facts['shots']['CG03']['facts']['props'],'water')
        self.assertTrue((self.d/'cold/peer-CG01.png').exists())
        self.mark()
        g.select(self.folder,'b',9,'fixture')
        g.compare(self.folder,'b')
        for role in ('producer','critic'):
            self.fill('b',role,role)
        with self.assertRaisesRegex(ValueError,'playback'):
            g.verify_export(self.d/'b.png')
        for role in ('producer','critic'):
            path=self.d/f'b.{role}.json'
            path.write_text(json.dumps(dict(g.read(path),playback_note='waterline matches first shot')))
        g.verify_export(self.d/'b.png')
        chapter['paths'].reverse()
        file.write_text(json.dumps(chapter))
        with self.assertRaisesRegex(ValueError,'chapter changed'):
            g.checked(self.folder)

    def test_cannot_waive_two_structural_defects(self):
        self.start()
        self.send()
        self.mark()
        ballot=g.read(self.d/'judge.json')
        for k,v in ballot['views'].items():
            v.update(defects=1,usable=False,repairable='hand')
        (self.d/'judge.json').write_text(json.dumps(ballot))
        with self.assertRaisesRegex(ValueError,'Two structural'):
            g.select(self.folder,'b',9,'fixture')

    def test_promote_only_prequalified_draft_no_paid_rerun(self):
        self.start()
        self.send()
        self.mark()
        path=self.d/'judge.json'
        ballot=g.read(path)
        for v in ballot['views'].values():
            v.update(usable=True,verdict='USABLE')
        path.write_text(json.dumps(ballot))
        g.select(self.folder,'b',9,'fixture')
        original=g.asset(self.d/'selection.json')
        g.compare(self.folder,'b')
        with self.assertRaisesRegex(ValueError,'substantiated'):
            g.promote(self.folder,'no evidence')
        self.fill('b','critic','reviewer')
        f=self.d/'b.critic.json'
        report=g.read(f)
        report['checks']['identity'].update(status='FAIL',evidence='wrong character')
        f.write_text(json.dumps(report))
        choice=g.promote(self.folder,'confirmed identity failure')
        self.assertEqual(choice['winner'],'a')
        self.assertEqual(original,g.asset(self.d/'selection.json'))
        with self.assertRaises(ValueError):
            g.promote(self.folder,'again')
        with self.assertRaisesRegex(ValueError,'selected master'):
            g.compare(self.folder,'b')
        g.compare(self.folder,'a')
        for role in ('producer','critic'):
            self.fill('a',role,role)
        self.assertEqual(g.verify_export(self.d/'a.png')['candidate'],'a')
        self.assertEqual(len(self.calls),2)
        self.assertEqual(g.campaign.stats()['promotions'],1)
        f.write_text(json.dumps(dict(report,score=7)))
        with self.assertRaisesRegex(ValueError,'Promotion evidence'):
            g.verify_export(self.d/'a.png')

    def test_ineligible_runner_and_challenge_hold(self):
        self.choose()
        with self.assertRaisesRegex(ValueError,'independently qualify'):
            g.promote(self.folder,'cannot promote')
        self.prepare_edit('style')
        file=self.folder/'style.review.json'
        data=g.read(file)
        for val in [dict(decision='KEEP'),dict(decision='HOLD'),dict(benefit=''),dict(base_sha256='stale')]:
            file.write_text(json.dumps(dict(data,**val)))
            with self.assertRaises(ValueError):
                g.preview(self.folder,'style')
        self.assertEqual(len(self.calls),2)

    def test_seven_axis_non_regression(self):
        self.choose()
        self.send('style')
        g.compare(self.folder,'style')
        for role in ('producer','critic'):
            self.fill('style',role,role)
        path=self.d/'style.critic.json'
        good=g.read(path)
        for key,change in [('rendering','SAME'),('identity','WORSE'),('anatomy','UNCERTAIN')]:
            trial=g.read(path)
            trial['comparisons']['b'][key]['change']=change
            path.write_text(json.dumps(trial))
            with self.assertRaises(ValueError):
                g.verify_export(self.d/'style.png')
            path.write_text(json.dumps(good))
        self.assertEqual(g.verify_export(self.d/'style.png')['candidate'],'style')

    def test_offline_prompt_controls(self):
        self.start()
        self.send()
        baseline=self.folder
        self.spec['direction']+=' The lamplight is reflected in her eyes.'
        for i,colour in enumerate(['blue','red']):
            self.folder=self.root/f'study-{i}'
            self.folder.mkdir()
            self.d=self.folder/g.LEDGER
            Image.new('RGB',(160,90),colour).save(self.folder/'pose.png')
            self.start()
            if i:
                with self.assertRaisesRegex(ValueError,'Keep shot'):
                    g.prompt_study(baseline,self.folder)
            else:
                plan=g.prompt_study(baseline,self.folder)
                self.assertTrue(plan['baseline']['sent'])
                self.assertFalse(plan['variant']['sent'])
        self.assertEqual(len(self.calls),2)

    def test_frozen_generation_examples(self):
        # Change only after inspecting the actual final prompts. Not a visual quality score.
        a,b=dict(char='eleanor'),dict(char='lydia')
        single=g.recipe.contract(dict(cast=[a],direction='She glances up from her book.'))
        pair=g.recipe.contract(dict(cast=[a,b],light_box=[0,0,.2,.2],
            direction=dict(composition='Close two shot.',performance='They exchange a glance.',
                           wardrobe='Everyday dresses.',setting='Inside the shop.')))
        edit=g.recipe.edit_prompt(dict(target='Correct the book binding.',director=dict(author_selection=True)))
        self.assertEqual([g.digest(p) for p in (single,pair,edit)],[
            '359d1ebfdcd1dbbb86089235555c178422337c8e5dbb1d326f7ab090ebf8beda',
            'bfeb76b150ead4b68dc3595ae18d7877c92828782fdc696b961552b6992e7bd6',
            '66820f4fce1ca1d0eb6f74ca0cf7ef32869e629a58c547e947d0813be86bd4a2'])

    def test_input_review_binding_and_prompt(self):
        self.spec.update(direction={k:' '.join(['dusk']*20) for k in
                         ('composition','performance','wardrobe','setting')},light_box=[0,0,.2,.2])
        self.spec['cast'][0].update(accessories=[dict(source='design',name='star',box=[.1,.2,.3,.4])])
        g.write(self.folder/'shot.json',self.spec)
        self.review_fixture(g.scout.scout(self.folder,author=['pose.png']))
        packet=g.reference_check(self.folder)
        self.assertGreater(packet['words'],130)
        self.assertEqual(len(packet['sheets']),3)
        with self.assertRaisesRegex(ValueError,'incomplete'):
            g.lock(self.folder)
        path=self.inspect_sheets()
        self.assertEqual(g.reference_check(self.folder)['inspection'],str(path))
        Image.new('RGB',(10,10)).save(path.parent/'identity.png')
        with self.assertRaisesRegex(ValueError,'contamination'):
            g.lock(self.folder)

    def test_review_weak_match_but_block_reliable_drift(self):
        state=self.start()
        m=g.read(self.d/'pose_metrics.json')
        m['pose_diff']['eleanor']['status']='ALERT'
        m['mechanical_alerts']=['[eleanor] HARD_STOP_LOSS_POSE_DRIFT (upper)']
        m['edge_shift']={'eleanor':dict(shift_mag_norm=.3,peak_edge_corr=.09)}
        self.assertTrue(g.qa.check_metrics(state,m))
        with self.assertRaises(ValueError):
            g.qa.check_metrics(state,m,initial=True)
        old=dict(state)
        del old['policy']
        with self.assertRaises(ValueError):
            g.qa.check_metrics(old,m)
        m['edge_shift']['eleanor']['peak_edge_corr']=.6
        with self.assertRaisesRegex(ValueError,'High-confidence'):
            g.qa.check_metrics(state,m)
        m['mechanical_alerts']=['[eleanor] UNKNOWN_DRIFT']
        with self.assertRaisesRegex(ValueError,'Pose alert'):
            g.qa.check_metrics(state,m)

    def test_close_requires_two_agreeing_measurements(self):
        self.spec.update(framing='head_shoulders',support='One visible shoulder at left.')
        def uncertain(*args,**kwargs):
            files=self.board(*args,**kwargs)
            if not kwargs.get('initial'):
                path=Path(files[0]['path'])
                m=g.read(path)
                m.update(mechanical_alerts=['[eleanor] FACE_MISSING','[eleanor] MISSING_SHOULDER: left'],
                         intimacy_scale={})
                m['pose_diff']['eleanor'].update(status='ALERT',people=2)
                path.write_text(json.dumps(m))
                files[0]=g.asset(path)
            return files
        g.qa.board.side_effect=uncertain
        self.choose()
        report=g.compare(self.folder,'b')
        self.assertEqual(len(report['pose_issues']),3)
        with self.assertRaisesRegex(ValueError,'Resolve pose uncertainty'):
            self.send('style')
        for role in ['producer','critic']:
            self.fill('b',role,role)
        with self.assertRaisesRegex(ValueError,'Unresolved measurement'):
            g.verify_export(self.d/'b.png')
        for role in ['producer','critic','critic']:
            path=self.d/('b.'+role+'.json')
            form=g.read(path)
            for k,row in form['pose_review'].items():
                if k.endswith('FACE_MISSING'):
                    y=.5 if role=='critic' and not row['eyes_chin'] else .4
                    row['eyes_chin']=[[.4,.2],[.55,.2],[.46,y]]
                row.update(status='PASS',evidence='fixture')
            path.write_text(json.dumps(form))
            if role=='critic' and y==.5:
                with self.assertRaisesRegex(ValueError,'disagree'):
                    g.verify_export(self.d/'b.png')
        g.verify_export(self.d/'b.png')

    def test_redesign_veto_in_ballot_and_final(self):
        self.existing('redesign')
        self.start()
        self.send()
        self.mark('b','GENUINE_UPGRADE')
        path=self.d/'judge.json'
        form=g.read(path)
        view=form['views'][form['best']]['vs_original']
        for value,error in [('WORSE','Regression'),('SAME','No improvement')]:
            view['expression']['change']=value
            path.write_text(json.dumps(form))
            with self.assertRaisesRegex(ValueError,error):
                g.select(self.folder,'b',9,'fixture')
        self.mark('b','GENUINE_UPGRADE')
        g.select(self.folder,'b',9,'fixture')
        g.compare(self.folder,'b')
        for role in ['producer','critic']:
            self.fill('b',role,role)
        path=self.d/'b.critic.json'
        form=g.read(path)
        form['vs_original']['costume']['change']='WORSE'
        path.write_text(json.dumps(form))
        with self.assertRaisesRegex(ValueError,'costume'):
            g.verify_export(self.d/'b.png')

    def test_scout_joint_search_and_review(self):
        g.write(self.folder/'shot.json',self.spec)
        with self.assertRaisesRegex(ValueError,'ref-scout'):
            g.lock(self.folder)
        src=g.image(self.folder/'pose.png')
        rows=[dict(file_id=i,work_uid='one',abs_path=src['path'],width=160,height=100,
                   sha256=src['sha256']) for i in range(7,10)]
        with patch.object(g.hub,'query',return_value=rows) as query:
            p=g.scout.scout(self.folder,tags='bed',pose='lying_back',daily_only=True)
            self.assertTrue(all(c.kwargs.get('scene')=='daily' for c in query.call_args_list))
            self.assertEqual(query.call_count,3)
            self.assertEqual(p['hub']['joint_shortlist'],2)
            hit=p['hub']['candidates'][0]
            self.assertEqual(hit['matched'],['joint','tags','structure'])
            self.assertEqual(hit['crop_hint']['height_retained'],.9)
            path,form=self.review_fixture(p)
            route=form['routes']['a']
            route['source']='hub:7'
            path.write_text(json.dumps(form))
            with self.assertRaisesRegex(ValueError,'Compare alternatives'):
                g.lock(self.folder)
            form['alternatives']=[dict(source='hub:8',decision='REJECT',reason='wrong angle')]
            route['checks']['contact_valid']='UNCERTAIN'
            path.write_text(json.dumps(form))
            with self.assertRaisesRegex(ValueError,'Unresolved'):
                g.lock(self.folder)
            route['checks']['contact_valid']='PASS'
            path.write_text(json.dumps(form))
            g.scout.scout(self.folder,tags='pillow',angle='from_above',offset=3)
            self.assertEqual(g.read(path),form)
            self.spec['hub_refs']={'a':dict(file_id=9,work_uid='one',reason='support',
                                      sha256=src['sha256'],crop=[0,0,160,90])}
            with self.assertRaisesRegex(ValueError,'ID must match'):
                self.start()
            self.spec['hub_refs']['a']['file_id']=7
            query.return_value=rows[:1]
            self.assertEqual(len(self.start()['composition']['pools']),2)
            g.preview(self.folder)
            path.write_text('{}')
            with self.assertRaisesRegex(ValueError,'decision changed'):
                g.checked(self.folder)

    def test_scout_project_index_offline_and_local_crop(self):
        g.write(self.folder/'shot.json',self.spec)
        original=self.root/'external.png'
        Image.new('RGB',(160,110),'blue').save(original)
        index=self.root/'Art/BD2_CG_INDEX.md'
        index.parent.mkdir()
        link=f'[003802_2]({original.as_uri()})'
        index.write_text(f'|`fixture` CG03|scene|{link}|||\n|{link}|A|pose|detail|fit|note|')
        with patch.object(g.hub,'query',side_effect=FileNotFoundError):
            p=g.scout.scout(self.folder,tags='bath',angle='from_above')
        self.assertIn('unavailable',p['hub'])
        self.assertTrue(p['bd2']['bd2:003802_2']['available'])
        path,form=self.review_fixture(p)
        route=form['routes']['a']
        form['only_one_reason']='Only one suitable pose'
        route.update(source='bd2:003802_2',crop=[0,0,159,90])
        path.write_text(json.dumps(form))
        with self.assertRaisesRegex(ValueError,'crop'):
            g.lock(self.folder)
        route['crop'][2]=160
        path.write_text(json.dumps(form))
        index.write_text(index.read_text().replace('|A|','|X|'))
        with self.assertRaisesRegex(ValueError,'A/B'):
            g.lock(self.folder)
        index.write_text(index.read_text().replace('|X|','|A|'))
        self.inspect_sheets()
        g.lock(self.folder)
        original.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'source or decision'):
            g.preview(self.folder)

    def test_scout_author_and_stale_intent(self):
        g.write(self.folder/'shot.json',self.spec)
        p=g.scout.scout(self.folder,author=['pose.png'])
        path,form=self.review_fixture(p)
        form['routes']['a']['source']='different.png'
        path.write_text(json.dumps(form))
        with self.assertRaisesRegex(ValueError,'Author source'):
            g.lock(self.folder)
        self.spec['director']['preserve']='another composition'
        with self.assertRaisesRegex(ValueError,'stale reference'):
            self.start()

    def test_hub_binding_and_opt_in_feedback(self):
        src=g.image(self.folder/'pose.png')
        entry=dict(file_id=7,work_uid='id',reason='same stance',crop=[0,0,160,90],sha256=src['sha256'])
        self.spec.update(hub_refs={'a':entry},constraints={'scene':'room'})
        row=dict(entry,abs_path=src['path'])
        with patch.object(g.hub,'query',return_value=[row]):
            entry['crop'][2]=150
            with self.assertRaisesRegex(ValueError,'crop'):
                self.start()
            entry['crop'][2]=160
            state=self.start()
            self.send()
        self.mark()
        g.select(self.folder,'b',9,'fixture')
        g.compare(self.folder,'b')
        for role in ('producer','critic'):
            self.fill('b',role,role)
        g.verify_export(self.d/'b.png')
        with patch.object(g.hub,'call',return_value={'preview':True}) as cli:
            with self.assertRaisesRegex(ValueError,'approved'):
                g.hub.feedback(self.d,state,'a','accepted','')
            g.record_outcome(self.folder,'b','approved','author')
            result=g.hub.feedback(self.d,state,'a','accepted','')
            self.assertNotIn('--apply',cli.call_args.args)
            self.assertEqual(result['event']['request_count'],2)
            self.assertNotIn('first_draft_usable',result['event'])
            with self.assertRaises(ValueError):
                g.hub.feedback(self.d,state,'a','accepted','','wrong token')
            g.hub.feedback(self.d,state,'a','accepted','',result['token'])
            self.assertIn('--apply',cli.call_args.args)

    def test_hub_merge_and_slot_budget_alias(self):
        self.assertEqual(g.campaign.campaign(dict(spec=self.spec)),
                         g.campaign.campaign(dict(spec=dict(self.spec,slot='CG03'))))
        def row(i):
            return dict(file_id=i,work_uid=str(i),abs_path=str(self.folder/'pose.png'))
        with patch.object(g.hub,'query',side_effect=[[row(1),row(2)],[row(3),row(1)]]):
            data=g.hub.search(self.spec,'bed','solo_1girl',None,'from_above',5,True)
            self.assertEqual([x['file_id'] for x in data['candidates']],[1,3,2])
            self.assertEqual(data['candidates'][0]['matched'],['tags','structure'])
            self.assertEqual(data['shot_key'],'fixture/CG03')

    def test_hunyuan_route_dispatch_and_verify(self):
        self.spec['hunyuan'] = True
        state = self.start()
        self.assertEqual(state['route'], 'hunyuan')
        self.assertEqual(state['models'], [g.HUNYUAN, g.GROK])
        self.send()
        self.mark('a')
        g.select(self.folder, 'a', 9, 'fixture hunyuan')
        g.compare(self.folder, 'a')
        self.fill('a', 'producer', 'P')
        self.fill('a', 'critic', 'C')
        receipt = g.verify_export(self.d/'a.png')
        self.assertEqual(receipt['provider'], 'hunyuan')

    def test_prompt_gate_blocks_aging_and_warns_advisories(self):
        self.spec['direction'] = 'A mature statuesque woman stands in warm cabin lamp light smiling gently.'
        (self.folder/'shot.json').write_text(json.dumps(self.spec))
        self.review_fixture(g.scout.scout(self.folder, author=['pose.png']))
        with self.assertRaisesRegex(ValueError, 'FACE_AGING_POLLUTION'):
            g.reference_check(self.folder)
        self.spec['direction'] = 'Warm cabin lamp light falls across her shoulders with half-lidded gentle eyes.'
        self.spec['hunyuan'] = True
        (self.folder/'shot.json').write_text(json.dumps(self.spec))
        packet = g.reference_check(self.folder)
        adv_codes = {a['code'] for a in packet['prompt_gate']['advisories']}
        self.assertIn('SWATCH_ARM_MAGNET_WARN', adv_codes)
        self.assertIn('EYE_SHRINK_ADVISORY', adv_codes)
        self.assertIn('QUALITY_ADVISORY', adv_codes)

    def test_hunyuan_recursion_blocked(self):
        self.spec['hunyuan'] = True
        self.start()
        self.send()
        # Simulate trying to chain the Hunyuan output a.png as Image 1 into a new Hunyuan round
        child = self.root/'shot_recurse'
        child.mkdir()
        hy_img = self.d/'a.png'
        spec2 = dict(self.spec, campaign='test_recurse', pose=str(hy_img))
        (child/'shot.json').write_text(json.dumps(spec2))
        self.review_fixture(g.scout.scout(child, author=[str(hy_img)]))
        p2 = g.reference_check(child)
        card = g.read(Path(p2['inspection']))
        card['reviewer'] = 'test fixture'
        for c in card['checks'].values():
            c.update(keep='ok', exclude='ok', status='PASS')
        Path(p2['inspection']).write_text(json.dumps(card))
        g.lock(child)
        with self.assertRaisesRegex(ValueError, 'HUNYUAN_RECURSION_BLOCKED'):
            g.preview(child)

    def test_corrupt_ledger_refuses_reset_and_diagnosis_written(self):
        self.start()
        def fail_a(cmd):
            if Path(cmd[cmd.index('--out')+1]).stem == 'a':
                raise ValueError('CONTENT_BLOCK_INPUT')
            self.fake_generate(cmd)
        g.generate.side_effect = fail_a
        res = self.send()
        self.assertEqual(res['a']['error_code'], 'CONTENT_BLOCK_INPUT')
        self.assertIn('latency_ms', res['a'])
        self.assertIn('request_bytes', res['a'])
        self.assertTrue((self.d/'FAILURE_DIAGNOSIS.md').is_file())
        diag_txt = (self.d/'FAILURE_DIAGNOSIS.md').read_text(encoding='utf-8')
        self.assertIn('CONTENT_BLOCK_INPUT', diag_txt)
        # Corrupt ledger must fail-closed, never silently reset
        db_p = self.root/'Art/.cg-campaigns/requests.sqlite3'
        db_p.write_bytes(b'NOT A VALID SQLITE DATABASE HEADER!!!')
        with self.assertRaisesRegex(ValueError, 'CORRUPT_LEDGER'):
            g.campaign.connect()

    def test_rubric_guide_and_soft_notes_non_blocking(self):
        self.start()
        self.send()
        obs_p = self.d/'cold/observations.json'
        self.cold_fixture()
        obs = g.read(obs_p)
        obs['soft_notes'] = ['Tighter framing shows less background wall (non-blocking).']
        obs_p.write_text(json.dumps(obs))
        g.seal_cold(self.folder)
        self.mark()
        g.select(self.folder, 'b', 9, 'fixture')
        g.compare(self.folder, 'b')
        p_form = g.read(self.d/'b.producer.json')
        self.assertIn('rubric_guide', p_form)
        self.assertIn('G5', p_form['rubric_guide'])
        self.assertEqual(p_form['soft_notes'], [])
        for role in ('producer', 'critic'):
            self.fill('b', role, role)
            fp = self.d/f'b.{role}.json'
            data = g.read(fp)
            data['soft_notes'] = ['Minor softness on pillow edge (non-blocking).']
            fp.write_text(json.dumps(data))
        g.verify_export(self.d/'b.png')
        # Exceeding 2 soft_notes is rejected
        fp = self.d/'b.critic.json'
        data = g.read(fp)
        data['soft_notes'] = ['n1', 'n2', 'n3']
        fp.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'soft_notes'):
            g.verify_export(self.d/'b.png')

    def test_garment_state_body_anchor_and_location_master(self):
        # Configure optional body_master & scene_contracts in temp pack
        Image.new('RGB', (160, 240), 'tan').save(self.root/'eleanor_body.png')
        self.pack['characters']['eleanor']['body_master'] = 'eleanor_body.png'
        self.pack['characters']['eleanor']['body_anchor'] = 'slender waist with balanced curves'
        self.pack['world_contract']['scene_contracts'] = {'room': 'narrow wood cabin with warm wall lamp'}
        (self.root/'pack.json').write_text(json.dumps(self.pack))
        self.spec.update(garment_state='pulled_down_covered', scene_mode='replace_bg')
        state = self.start()
        self.assertEqual(len(state['refs']), 4)
        self.assertTrue(state['refs'][3]['path'].endswith('location.png'))
        self.assertIn('Body proportions:', state['prompt'])
        self.assertIn('Room anchors:', state['prompt'])
        with Image.open(state['refs'][1]['path']) as dual_id:
            self.assertGreater(dual_id.width, 160)

    def test_frame_letterbox_blocked_by_evidence(self):
        state = self.start()
        m = g.read(self.d/'pose_metrics.json')
        m['pose_diff']['eleanor']['status'] = 'CLEAN'
        m['mechanical_alerts'] = ['[frame] FRAME_LETTERBOX_BARS: top=4.0% bot=4.0%']
        with self.assertRaisesRegex(ValueError, 'Frame border defect'):
            g.qa.check_metrics(state, m)

    def test_prompt_gate_blocks_character_color_contradiction_and_crown_trim(self):
        pack = dict(self.pack)
        pack['characters']['lydia']['color_anchors'] = {
            'hair_required_any': ['ash-taupe', 'pale taupe'],
            'hair_forbidden': ['warm honey', 'honey-taupe', 'chestnut'],
            'skin_forbidden': ['tanned'],
            'skin_recommended_any': ['porcelain', 'fair'],
            'hairstyle_recommended_any': ['center-parted'],
        }
        bad_spec = {
            'mode': 'redesign',
            'cast': [{'char': 'lydia', 'outfit': 'lydia_white_bunny', 'identity_trim': [0.06, 0.19, 0.74, 0.81]}],
            'direction': 'Warm amber cabin light with chunky warm honey-taupe hair locks across pillows.',
        }
        res = g.prompt_gate.evaluate_spec_and_prompt(bad_spec, ' '.join(['word'] * 120), pack=pack)
        codes = {x['code'] for x in res['hard_redlines']}
        self.assertFalse(res['passed'])
        self.assertIn('IDENTITY_TRIM_CHOPS_CROWN', codes)
        self.assertIn('CHAR_COLOR_CONTRADICTION', codes)
        self.assertIn('CHAR_HAIR_ANCHOR_MISSING', codes)
        good_spec = {
            'mode': 'redesign',
            'cast': [{'char': 'lydia', 'outfit': 'lydia_white_bunny', 'identity_trim': [0.05, 0.02, 0.75, 0.85]}],
            'direction': 'Cool light ash-taupe hair with center-parted arched bangs and fair porcelain skin.',
        }
        res_ok = g.prompt_gate.evaluate_spec_and_prompt(good_spec, ' '.join(['word'] * 120), pack=pack)
        self.assertTrue(res_ok['passed'], res_ok)

    def test_adversarial_qa_fail_closed_blocks_verify_and_passes_on_clean_receipt(self):
        self.spec['require_adversarial_qa'] = True
        self.start()
        self.send()
        self.cold_fixture()
        g.seal_cold(self.folder)
        self.mark()
        g.select(self.folder, 'b', 9, 'fixture')
        info = g.compare(self.folder, 'b')
        for role in ('producer', 'critic'):
            self.fill('b', role, role)
        # Missing required adversarial QA receipt must fail verify
        with self.assertRaisesRegex(ValueError, 'Missing Layer-2 adversarial QA receipt'):
            g.verify_export(self.d/'b.png')
        # A REJECT adversarial QA receipt MUST block verify even though producer+critic both signed PASS!
        audit = g.read(self.d/'b.audit.json')
        reject_receipt = {
            'audit': info['audit'],
            'image': audit['image'],
            'verdict': 'REJECT',
            'ship_allowed': False,
            'hit_flags': ['red1_face_hairstyle', 'red2_color_drift'],
            'summary': 'Hair darkened and skin yellowed.',
        }
        g.write(self.d/'b.adversarial_qa.json', reject_receipt)
        with self.assertRaisesRegex(ValueError, 'Layer-2 adversarial QA blocked verification'):
            g.verify_export(self.d/'b.png')
        # Replacing with a clean bound PASS receipt unblocks verify
        (self.d/'b.adversarial_qa.json').unlink()
        pass_receipt = dict(reject_receipt, verdict='PASS', ship_allowed=True, hit_flags=[], summary='0/6 red flags.')
        g.write(self.d/'b.adversarial_qa.json', pass_receipt)
        verified = g.verify_export(self.d/'b.png')
        self.assertEqual(verified['candidate'], 'b')

    def test_adversarial_qa_never_silently_falls_back_to_openrouter(self):
        import os
        import cg_adversarial_qa as aqa
        saved = {k: os.environ.get(k) for k in ('ART_QA_API_KEY', 'ART_QA_BASE_URL', 'MACRO_QA_API_KEY', 'MACRO_QA_BASE_URL', 'OPENROUTER_API_KEY')}
        try:
            for k in ('ART_QA_API_KEY', 'ART_QA_BASE_URL', 'MACRO_QA_API_KEY', 'MACRO_QA_BASE_URL'):
                os.environ.pop(k, None)
            os.environ['OPENROUTER_API_KEY'] = 'sk-or-dummy-unauthorized'
            self.assertEqual(aqa._resolve_endpoints(), [])
            self.assertEqual(aqa._detect_api_style('https://api.ccodezh.com', 'claude-sonnet-5-6'), 'anthropic')
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_adversarial_qa_prosecutor_only_and_anti_self_deception(self):
        import cg_adversarial_qa as aqa
        # Put a misleading prose description in the temp pack and verify external QA card NEVER leaks it
        self.pack['characters']['eleanor']['hair'] = 'MISLEADING_PROSE_TOKEN_BALD_FOREHEAD'
        self.pack['characters']['eleanor']['face'] = 'MISLEADING_PROSE_TOKEN_MATURE_FACE'
        pack_p = self.root / 'pack_debiased.json'
        pack_p.write_text(json.dumps(self.pack), encoding='utf-8')
        cand_p = self.folder / 'pose.png'
        out_p = self.folder / 'prosecutor_out'
        pkt = aqa.build_blind_packet(cand_p, ['eleanor'], pack_path=pack_p, out_dir=out_p, swatch_mode='never')
        self.assertNotIn('MISLEADING_PROSE_TOKEN_BALD_FOREHEAD', pkt['user_text'])
        self.assertNotIn('MISLEADING_PROSE_TOKEN_MATURE_FACE', pkt['user_text'])
        self.assertIn('唯一真源', pkt['user_text'])
        # prosecutor_only runs at $0 with zero endpoints and writes 5-count indictment scaffold
        res = aqa.run_adversarial_qa(cand_p, ['eleanor'], pack_path=pack_p, out_dir=out_p, prosecutor_only=True)
        self.assertTrue(res['prosecutor_only'])
        scaf_p = Path(res['prosecutor_indictment'])
        self.assertTrue(scaf_p.is_file())
        scaf = json.loads(scaf_p.read_text(encoding='utf-8'))
        self.assertEqual(scaf['mode'], 'MAIN_AGENT_HOSTILE_PROSECUTOR_V1')
        self.assertIn('5_compound_drift_veto', scaf['counts'])
        self.assertEqual(scaf['producer_questions'], aqa.SELF_QUESTIONS)
        self.assertNotIn(aqa.SELF_QUESTIONS['08_palms'], pkt['user_text'])

    def test_fig1_occluded_shoulders_routes_to_dual_pose_review(self):
        import cg_evidence as ev
        state = {'chars': 'eleanor', 'shot_type': 'fullbody', 'spec': {}}
        base_metrics = {
            'mechanical_alerts': [],
            'mechanical_uncertain': ["[eleanor] FIG1_POSE_UNVERIFIED: Fig 1 DWPose missed ['L_shoulder', 'R_shoulder']"],
            'intimacy_scale': {'eleanor': {'face_h_over_img_h': 0.145}},
            'pose_diff': {
                'eleanor': {
                    'available': True,
                    'people': 1,
                    'status': 'UNCERTAIN',
                    'fig1_metrics': {'missing_shoulder': ['L_shoulder', 'R_shoulder']},
                    'cand_metrics': {'face_h_over_img_h': 0.145, 'shoulder_width': 82.0},
                }
            },
        }
        # Clean candidate shoulders -> routed to mandatory dual pose_review (UNMEASURABLE)
        issues = ev.classify(state, base_metrics)
        self.assertIn('eleanor/FIG1_POSE_UNVERIFIED', issues)
        self.assertEqual(issues['eleanor/FIG1_POSE_UNVERIFIED']['kind'], 'UNMEASURABLE')
        # Single far shoulder occluded in BOTH Fig 1 and candidate -> routes to mandatory dual pose_review
        single_occ = json.loads(json.dumps(base_metrics))
        single_occ['mechanical_alerts'] = ["[eleanor] MISSING_SHOULDER: Candidate DWPose could not verify ['L_shoulder']"]
        single_occ['pose_diff']['eleanor']['cand_metrics']['missing_shoulder'] = ['L_shoulder']
        issues2 = ev.classify(state, single_occ)
        self.assertIn('eleanor/MISSING_SHOULDER', issues2)
        self.assertIn('eleanor/FIG1_POSE_UNVERIFIED', issues2)
        # Missing shoulder NOT occluded in Fig 1, OR both shoulders missing -> still hard-blocks!
        bad_metrics = json.loads(json.dumps(single_occ))
        bad_metrics['pose_diff']['eleanor']['fig1_metrics']['missing_shoulder'] = []
        with self.assertRaisesRegex(ValueError, 'MISSING_SHOULDER'):
            ev.classify(state, bad_metrics)
        both_miss = json.loads(json.dumps(single_occ))
        both_miss['pose_diff']['eleanor']['cand_metrics']['missing_shoulder'] = ['L_shoulder', 'R_shoulder']
        with self.assertRaisesRegex(ValueError, 'MISSING_SHOULDER'):
            ev.classify(state, both_miss)

    def test_optional_ccodezh_openai_channel_hybrid_draft_and_verify(self):
        import os
        self.start()
        # Default preview remains pure openrouter with no job_channels
        default_pv = g.preview(self.folder, 'draft')
        self.assertEqual(default_pv['channel'], 'openrouter')
        self.assertNotIn('job_channels', default_pv)
        self.assertEqual(default_pv['jobs']['a'], g.OPENAI)

        # Optional ccodezh preview switches only OpenAI branch (a) to gpt-image-2.6-1k; b stays Grok on openrouter
        pv = g.preview(self.folder, 'draft', openai_channel='ccodezh')
        self.assertEqual(pv['channel'], 'hybrid')
        self.assertEqual(pv['job_channels'], {'a': 'ccodezh', 'b': 'openrouter'})
        self.assertEqual(pv['jobs']['a'], g.CCODEZH_OPENAI_MODEL)
        self.assertEqual(pv['jobs']['b'], g.GROK)
        self.assertEqual(pv['options']['a'], {'size': '1280x720', 'n': 1})

        # Missing ccodezh credentials fails closed BEFORE reserving SQLite budget
        saved = {k: os.environ.get(k) for k in ('CCODEZH_IMAGE_KEY_FILE', 'CCODEZH_API_KEY', 'CODEXZH_API_KEY', 'CCODEZH_API_BASE_URL', 'CODEXZH_API_BASE_URL')}
        try:
            for k in saved:
                os.environ.pop(k, None)
            with patch.object(g, 'CCODEZH_CLI', g.ROUTER):
                with self.assertRaisesRegex(ValueError, 'Missing ccodezh image API key'):
                    g.dispatch(self.folder, 'draft', pv['token'], openai_channel='ccodezh')
            from contextlib import closing
            with closing(g.campaign.connect()) as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM calls').fetchone()[0], 0)

            # With valid Url:/Key: file, hybrid dispatch invokes ccodezh CLI for a (accepting 1672x941) & openrouter for b
            secret = 'sk-TESTSECRETKEY9999999999'
            kf = self.root / 'ccodezh_test_key.txt'
            kf.write_text(f'Url:https://api.ccodezh.com\nKey:{secret}\n', encoding='utf-8')
            seen_cmds = {}

            def hybrid_generate(cmd, *, env=None):
                out = Path(cmd[cmd.index('--out') + 1])
                seen_cmds[out.stem] = (list(cmd), env)
                if out.stem == 'a':
                    Image.new('RGB', (1672, 941), 'plum').save(out)
                else:
                    Image.new('RGB', (1280, 720), 'navy').save(out)

            g.generate.side_effect = hybrid_generate
            with patch.object(g, 'CCODEZH_CLI', g.ROUTER):
                res = g.dispatch(self.folder, 'draft', pv['token'], openai_channel='ccodezh', ccodezh_key_file=str(kf))
            self.assertEqual(res['a']['status'], 'output')
            self.assertEqual(res['a']['channel'], 'ccodezh')
            self.assertEqual(res['a']['size'], [1672, 941])
            self.assertEqual(res['b']['status'], 'output')
            self.assertEqual(res['b']['channel'], 'openrouter')
            self.assertIn('--image', seen_cmds['a'][0])
            self.assertNotIn('--ref', seen_cmds['a'][0])
            self.assertEqual(seen_cmds['a'][1]['CODEXZH_API_BASE_URL'], 'https://api.ccodezh.com/v1')
            self.assertEqual(seen_cmds['a'][1]['CODEXZH_API_KEY'], secret)
            self.assertIn('--ref', seen_cmds['b'][0])
            self.assertIsNone(seen_cmds['b'][1])
            # Secret must NEVER leak into ledger request or receipt files
            self.assertNotIn(secret, (self.d/'draft.request.json').read_text(encoding='utf-8'))
            self.assertNotIn(secret, (self.d/'a.result.json').read_text(encoding='utf-8'))
            # End-to-end verification resolves provider='openai' for gpt-image-2.6-1k
            self.cold_fixture()
            g.seal_cold(self.folder)
            self.mark(winner='a')
            g.select(self.folder, 'a', 9, 'fixture')
            g.compare(self.folder, 'a')
            self.fill('a', 'producer', 'p1')
            self.fill('a', 'critic', 'c1')
            verified = g.verify(self.folder, 'a', self.d/'a.png')
            self.assertEqual(verified['provider'], 'openai')
            # Repair preview with ccodezh channel targets 1024x1024 square patch
            g.write(self.folder/'repair.review.json', dict(
                base_sha256=res['a']['image']['sha256'], decision='FIX', axis='anatomy',
                visible_issue='hand', source_check='ref', benefit='fix', risk='low'))
            g.write(self.folder/'repair.json', dict(
                parent='a', audit=g.read(self.d/'a.producer.json')['audit'],
                defects=1, area='hand', evidence='finger', sfw=True, tile=[10, 10, 128], mask=[20, 20, 60, 60]))
            rpv = g.preview(self.folder, 'repair', openai_channel='ccodezh')
            self.assertEqual(rpv['channel'], 'ccodezh')
            self.assertEqual(rpv['jobs']['repair'], g.CCODEZH_OPENAI_MODEL)
            self.assertEqual(rpv['options']['repair'], {'size': '1024x1024', 'n': 1})
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


if __name__=='__main__':
    unittest.main()
