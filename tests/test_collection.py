"""Exercise curation on disposable projects without using the browser write channel."""
from unittest.mock import patch
from rh import collection, ledger, notes, records, status, timeline, datachecks, outline
from rh.dashboard.server import Views
from rh.util import RHError, write_json
from tests._util import ProjectCase


class CollectionTest(ProjectCase):
    def setUp(self):
        super().setUp()
        self.view = Views(self.project)
        self.exp = self.new()
        self.path = self.project / self.exp['_dir']

    def new(self):
        return ledger.new(self.project, '实验标题', 'diagnosis', '实验目的应该足够具体，适合展示', command='true',
                          why_human='原先问题',how_brief='方法')

    def test_round_trip(self):
        p = self.project
        eid = self.exp['id']
        notes.add(p,'实验专属批注',about=[eid])
        notes.add(p,'独立笔记')
        files = {x:x.read_bytes() for x in self.path.glob('*') if x.is_file()}
        collection.change_experiments(p,[eid],'archive')
        self.assertFalse(self.path.exists())
        self.assertEqual([eid],[r['id'] for r in collection.recycled_experiments(p)])
        self.assertEqual(0,status.compute(p,refresh=False)['counts']['exp'])
        for result in (self.view.experiments(),self.view.notes(),self.view.dispatches(),
                       self.view.summary(),timeline.events(p),timeline.milestones(p),notes.md_path(p).read_text()):
            self.assertNotIn('实验标题',str(result))
            self.assertNotIn('实验专属批注',str(result))
        self.assertIn('独立笔记',notes.md_path(p).read_text())
        with self.assertRaises(RHError):
            self.view.experiment(eid)
        with self.assertRaises(PermissionError):
            self.view.file('.research/recycle/'+self.exp['_dir']+'/meta.json')
        self.assertEqual(self.new()['id'],'EXP-002')
        collection.change_experiments(p,[eid],'restore',source='bin')
        self.assertEqual(files,{x:x.read_bytes() for x in files})
        self.assertIn('实验专属批注',notes.md_path(p).read_text())

    def test_atomic_preflight(self):
        p=self.project
        e=self.new()
        for ids in ([],['../xxx'],['EXP-001','EXP-999'], ['EXP-001']*2, ['EXP-001','../EXP-002']):
            with self.assertRaises(RHError):
                collection.change_experiments(p,ids,'archive')
        e['status']='running'
        ledger.save_meta(p,e)
        with self.assertRaises(RHError):
            collection.change_experiments(p,['EXP-001',e['id']],'archive')
        self.assertTrue(self.path.exists())
        self.assertEqual(len(ledger.list_exps(p)),2)

    def test_purge_requires_fresh_single_id(self):
        p=self.project
        for confirm in ('', '永久删除 EXP-002'):
            with self.assertRaises(RHError):
                collection.change_experiments(p,['EXP-001'],'purge',confirm=confirm)
        external = p/'scratch'/'keep.txt'
        external.write_text('独立原件')
        self.exp['artifacts']['tables']=['scratch/keep.txt']
        ledger.save_meta(p,self.exp)
        collection.change_experiments(p,['EXP-001'],'archive')
        with self.assertRaises(RHError):
            collection.change_experiments(p,['EXP-001'],'purge',confirm='永久删除 EXP-001')
        collection.change_experiments(p,['EXP-001'],'purge',source='bin',confirm='永久删除 EXP-001')
        self.assertFalse(collection.recycled_experiments(p))
        self.assertEqual(external.read_text(),'独立原件')
        self.assertEqual(self.new()['id'],'EXP-002')

    def test_protected(self):
        link=self.path/'link'
        link.symlink_to(self.project/'research')
        with self.assertRaises(RHError):
            collection.change_experiments(self.project,['EXP-001'],'purge',confirm='永久删除 EXP-001')
        link.unlink()
        (self.path/'weights.pt').write_text('dummy')
        with self.assertRaises(RHError):
            collection.change_experiments(self.project,['EXP-001'],'archive')
        self.assertTrue(self.path.exists())

    def test_mixed_recycle_preserves_assets_hides_evidence_and_restores(self):
        p = self.project
        tid = records.create_dispatch(p, '保留最早的问题')['task_id']
        records.update(p, tid, fields={'status':'review', 'delivery':'旧的交付内容'}, log='旧的交付内容')
        eid, other = self.exp['id'], self.new()['id']
        ledger.set_digest(p, eid, task=tid, takeaway='已撤回的实验')
        asset = self.path / 'model.pt'
        asset.write_text('weights')
        notes.add(p, '旧批注', about=[eid])
        fid, fp = records.create(p, 'finding', '原实验归纳', {'exps':[eid]})
        table = self.path / 'evidence.csv'
        table.write_text('x')
        write_json(p/'scratch/checks.json', {'checks':[dict(id='example', name='release', version='v1',
                   scope='scope', group='same', facts='fact', limit='limit', sources=[str(table.relative_to(p))])]})
        datachecks.record(p, 'scratch/checks.json')
        ids = [eid, other]
        before = notes.journal_path(p).read_bytes()
        result = collection.change_experiments(p, ids, 'archive', keep_protected=True)
        self.assertEqual(result['kept'], [eid])
        self.assertEqual(asset.read_text(), 'weights')
        self.assertEqual([r['kept'] for r in collection.recycled_experiments(p)], [False, True])
        self.assertEqual(ledger.list_exps(p), [])
        self.assertEqual(datachecks.find(p)['checks'], [])
        self.assertEqual(self.view.trail(fid)['nodes'][0]['kind'], 'deleted')
        self.assertNotIn('旧批注', notes.md_path(p).read_text())
        self.assertNotIn('原实验归纳', str(self.view.findings_view()))
        self.assertIn('保留最早的问题', outline.render(outline.trees(p)))
        for data in [self.view.dispatches(), self.view.summary(), self.view.research(), self.view.milestones(),
                     self.view.experiments(), self.view.notes(), status.compute(p, refresh=False), outline.trees(p)]:
            self.assertNotIn('旧的交付内容', str(data))
            self.assertNotIn('已撤回的实验', str(data))
        for path in (table, fp, records.find_record(p, tid)):
            with self.assertRaises(PermissionError):
                self.view.file(str(path.relative_to(p)))
        for name in (eid, eid.lower(), self.path.name):
            with self.assertRaises(RHError):
                ledger.load_meta(p, name)
        with self.assertRaises(RHError):
            collection.edit_summary(p, eid, {'title':'已移除'})
        for source in ('active','bin'):
            with self.assertRaises(RHError):
                collection.change_experiments(p, [eid], 'purge', source=source, confirm='永久删除 '+eid, keep_protected=True)
        self.assertEqual(self.new()['id'], 'EXP-003')
        collection.change_experiments(p, ids, 'restore', source='bin')
        self.assertEqual(asset.read_text(), 'weights')
        self.assertEqual(notes.journal_path(p).read_bytes(), before)
        self.assertIn('旧批注', notes.md_path(p).read_text())
        self.assertIn('原实验归纳', str(self.view.findings_view()))
        self.assertEqual(len(datachecks.find(p)['checks']), 1)
        self.assertIn('旧的交付内容', str(self.view.summary()))
        self.assertEqual(len(ledger.list_exps(p)), 3)

    def test_keep_protected_does_not_override_running_or_break_rollback(self):
        p = self.project
        (self.path / 'weights.npy').write_text('array')
        other = self.new()
        ids = [self.exp['id'], other['id']]
        other['status'] = 'running'
        ledger.save_meta(p, other)
        with self.assertRaises(RHError):
            collection.change_experiments(p, ids, 'archive', keep_protected=True)
        self.assertEqual(len(ledger.list_exps(p)), 2)
        other['status'] = 'failed'
        ledger.save_meta(p, other)
        collection.sequence(p, 2)
        with patch('rh.collection.write_json', side_effect=OSError('full')), self.assertRaises(RHError):
            collection.change_experiments(p, ids, 'archive', keep_protected=True)
        self.assertEqual(len(ledger.list_exps(p)), 2)
        self.assertEqual(collection.recycled_experiments(p), [])

    def test_cleanup_and_edits_are_sticky(self):
        p=self.project
        ledger.set_digest(p,'EXP-001',takeaway='原来写的',display={'title':'比较','columns':['外测'],'rows':[['通用',80]]})
        collection.edit_summary(p,'EXP-001',{'takeaway':'','how_brief':'我的说明','no_chart':True})
        ledger.set_digest(p,'EXP-001',takeaway='又写了一遍')
        self.assertEqual(self.view.experiments()['rows'][0]['human']['takeaway'],'')
        self.assertEqual(self.view.experiment('EXP-001')['human']['how_brief'],'我的说明')
        self.assertNotIn('rows',self.view.experiment('EXP-001')['human']['display'])
        self.assertFalse(self.view.milestones()['milestones'][0]['learned'])
        self.assertEqual(self.view.story('EXP-001')['learned'],'')
        collection.edit_summary(p,'EXP-001',{})
        self.assertEqual(self.view.experiment('EXP-001')['human']['takeaway'],'又写了一遍')
        for f in ({'why_human':[]}, {'command':'no'}, {'guardrails':['a']*5}):
            with self.assertRaises(RHError):
                collection.edit_summary(p,'EXP-001',f)

    def test_reader_title_and_unfeature(self):
        p=self.project
        ledger.set_digest(p,'EXP-001',takeaway='比较结果',display={'title':'旧标题','priority':'main'})
        collection.edit_summary(p,'EXP-001',{'title':'我的标题'})
        self.assertEqual(self.view.summary()['featured']['human']['display']['title'],'我的标题')
        self.assertEqual(self.view.milestones()['milestones'][0]['title'],'我的标题')
        self.assertEqual(self.view.story('EXP-001')['title'],'我的标题')
        self.assertEqual(self.view.trail('EXP-001')['nodes'][0]['title'],'我的标题')
        collection.edit_summary(p,'EXP-001',{'off_home':True})
        self.assertIsNone(self.view.summary()['featured'])
        self.assertEqual(self.view.summary()['counts']['exp_research'],1)
        self.assertEqual(len(self.view.experiments()['rows']),1)

    def test_dispatch_notes_follow_parent(self):
        p=self.project
        tid = records.create_dispatch(p,'这里有一个想比较的实验问题',about=['EXP-001'])['task_id']
        notes.add(p,'与两个记录有关的独立笔记',about=[tid, 'EXP-001'])
        records.feedback_task(p,tid,'修改这个方案')
        before = notes.journal_path(p).read_bytes()
        collection.file_items(p,[tid],'archive')
        self.assertNotIn('想比较的实验', str(self.view.notes()))
        self.assertNotIn('修改这个方案', notes.md_path(p).read_text())
        self.assertIn('独立笔记', notes.md_path(p).read_text())
        self.assertFalse(self.view.dispatches()['dispatches'])
        collection.file_items(p,[tid],'restore')
        self.assertIn('想比较的实验', str(self.view.notes()))
        self.assertEqual(before, notes.journal_path(p).read_bytes())

    def test_no_advice_ambient(self):
        with patch('rh.inquiry.suggest',side_effect=AssertionError('不应主动生成建议')):
            self.assertEqual(self.view.summary()['advice'],[])
        for d in ({'report':'../bad.html'}, {'rows':[['model',2]],'columns':[]},
                  {'columns':['x'],'rows':[['model',float('nan')]]}):
            with self.assertRaises(RHError):
                collection.validate_display(d)

    def test_filed_handoff_is_excluded(self):
        p = self.project
        d = p/'.research/handoffs/sample'
        d.mkdir(parents=True)
        write_json(d/'meta.json', {'purpose':'归档测试', 'status':'done'})
        collection.file_items(p,['sample'],'archive')
        self.assertEqual(status.recent_handoffs(p),[])
        self.assertEqual(self.view.handoffs(),[])

    def test_direction_recycle_updates_project(self):
        from rh.util import read_doc
        p = self.project
        nid = notes.add(p, "实验方向示例", "direction")["id"]
        with self.assertRaises(RHError):
            notes.change(p,nid,"delete",via="dashboard")
        notes.change(p,nid,"delete",via="dashboard",direction_confirmed=True)
        self.assertIn(nid,[r["id"] for r in self.view.thoughts() if r["deleted_at"]])
        self.assertFalse(read_doc(p/"research/project.md")[0]["current_direction"])
        notes.change(p,nid,"restore",via="dashboard",direction_confirmed=True)
        self.assertEqual(read_doc(p/"research/project.md")[0]["current_direction"],"实验方向示例")

    def test_other_content(self):
        p = self.project
        obs=records.create(p,'obs','空泛归纳')[0]
        dec=records.create(p,'decision','待人决策')[0]
        with self.assertRaises(RHError):
            collection.file_items(p,[obs,dec],'archive')
        collection.file_items(p,[obs],'archive')
        self.assertFalse(self.view.research()['obs'])
        self.assertNotIn('空泛归纳',str(self.view.milestones()))
        self.assertEqual(self.view.trail(obs)['nodes'][0]['kind'],'deleted')
        collection.file_items(p,[obs],'restore')
        self.assertEqual(self.view.research()['obs'][0]['title'],'空泛归纳')
