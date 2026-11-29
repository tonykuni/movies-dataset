"""公開三指令及 v0302–v0310 治理保護回歸。"""
from __future__ import annotations
import argparse
import copy
import importlib.util
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
s=importlib.util.spec_from_file_location('via_guard_fixture',HERE/'test_v0311_workflow.py');w=importlib.util.module_from_spec(s);s.loader.exec_module(w)
s=importlib.util.spec_from_file_location('via_public_guarded',HERE/'VIA_PanoramaFusion_SuperEngine_v0311.py');e=importlib.util.module_from_spec(s);sys.modules[s.name]=e;s.loader.exec_module(e)

class PublicGuards(unittest.TestCase):
    setUpClass=classmethod(w.WorkflowTests.setUpClass.__func__)
    tearDownClass=classmethod(w.WorkflowTests.tearDownClass.__func__)
    write=w.base.Acceptance.write
    tool=w.base.Acceptance.tool
    persist=w.base.Acceptance.persist
    def setUp(self) -> None:
        w.WorkflowTests.setUp(self)
        e.save(self.root/'panorama.manifest.json',{'include_files':self.required,'items':[{'path':p,'system':'VCGC'} for p in self.required]})
    def test_v0302_foreign_owner_readonly(self) -> None:
        e.save(self.root/'panorama.manifest.json',{'include_files':self.required,'items':[{'path':p,'system':'VRN' if p=='ocr_b.py' else 'VCGC'} for p in self.required]})
        names,_,_=e.selected_paths(self.cfg,True);self.assertNotIn('ocr_b.py',names);self.assertIn('ocr_a.py',names)
    def test_v0302_own_engine_excluded(self) -> None:
        name='VIA_PanoramaFusion_SuperEngine_v0311.py';self.write(name,'x=1\n');self.required.append(name)
        e.save(self.root/'panorama.manifest.json',{'include_files':self.required,'items':[{'path':p,'system':'VCGC'} for p in self.required]})
        self.assertNotIn(name,e.selected_paths(self.cfg,True)[0])
    def test_v0302_all_apply_commands_leave_sources_unchanged(self) -> None:
        original={p:(self.root/p).read_bytes() for p in self.required}
        for action in ('1','2','both'):
            with self.subTest(action=action):
                r=e.run_workflow(self.cfg,action,apply=True);self.assertFalse(r['applied'],r);self.assertIn('IN_PLACE_OVERWRITE_DISABLED',r['apply_refused']);self.assertFalse(r['policy']['writes_in_place']);self.assertFalse(r['native_acceptance'])
        self.assertTrue(all((self.root/p).read_bytes()==v for p,v in original.items()));self.assertFalse((self.root/e.COMMAND_BINDINGS_FILE).exists())
    def test_v0302_environment_audit_never_installs(self) -> None:
        with patch.object(e,'_audit_envs_core',return_value={'status':'BLOCKED'}) as audit:r=e.audit_envs(self.cfg,True)
        audit.assert_called_once_with(self.cfg,repair=False);self.assertFalse(r['repair_plan']['auto_repair']);self.assertEqual(e.repair_environment(self.cfg,{})['status'],'BLOCKED')
    def test_v0303_deep_route_no_egress(self) -> None:
        with patch.object(e,'http_json',side_effect=AssertionError('source egress')):r=e.route_review(self.cfg,'deep',[{'source_windows':'private source'}],True)
        self.assertEqual(r['status'],'BLOCKED');self.assertIn('DATA_BOUNDARY',r['reason'])
    def test_v0303_deep_patch_no_egress(self) -> None:
        with patch.object(e,'route_review',side_effect=AssertionError('source egress')):r=e.deep_patches(self.cfg,{'x.py':b'def f():pass'},[])
        self.assertEqual(r['status'],'BLOCKED')
    def test_v0303_nested_bridge_finds_root(self) -> None:
        raw=b'def f() -> int:\n    return 1\n';out=e.inject_bridges(raw,False)
        self.assertIn(b'_via_dir',out);compile(out,'nested.py','exec')
    def test_v0304_mcp_structured_output_left_for_review(self) -> None:
        raw=b'def f() -> None:\n    print({"jsonrpc":"2.0"})\n';self.cfg['fusion']['mcp_modules']=['mcp.py']
        r=e.prepare_file_task(self.cfg,'mcp.py',raw,[]);self.assertEqual(r['data'],raw);self.assertEqual(r['changes'][0]['kind'],'MCP_PRINT_LEFT_FOR_REVIEW')
    def test_v0304_diagnostic_fstring_redirected(self) -> None:
        raw=b'def f(x: str) -> None:\n    print(f"debug {x}")\n';self.cfg['fusion']['mcp_modules']=['mcp.py']
        r=e.prepare_file_task(self.cfg,'mcp.py',raw,[]);self.assertIn(b'_via_mcp_log(f"debug {x}")',r['data']);compile(r['data'],'mcp.py','exec')
    def test_v0305_unreferenced_blob_reclaimed(self) -> None:
        self.cfg['backup_roots']=[{'label':'test','path':str(self.root),'patterns':['*.txt']}];self.write('note.txt','a');e.backup(self.cfg)
        orphan=self.work/'backups/blobs'/('f'*64);orphan.write_bytes(b'orphan');r=e.backup(self.cfg);self.assertFalse(orphan.exists());self.assertEqual(r['blob_reclaim']['reclaimed'],1)
    def test_v0305_corrupt_snapshot_prevents_reclaim(self) -> None:
        home=self.work/'backups';(home/'snapshots').mkdir(parents=True);(home/'blobs').mkdir();(home/'snapshots/x.backup.json').write_text('bad');blob=home/'blobs/x';blob.write_bytes(b'keep')
        r=e.reclaim_blobs(home);self.assertEqual(r['status'],'SKIPPED');self.assertTrue(blob.exists())
    def test_v0306_missing_root_no_snapshot_rotation(self) -> None:
        self.cfg['backup_roots']=[{'label':'missing','path':str(self.base/'absent'),'patterns':['*']}]
        with self.assertRaisesRegex(ValueError,'BACKUP_ROOT_UNAVAILABLE'):e.backup(self.cfg)
        self.assertEqual(list((self.work/'backups/snapshots').glob('*')),[])
    def test_v0307_v0308_facade_sibling_and_collision(self) -> None:
        root=self.base/'facade';root.mkdir();(root/e.BRIDGE_FILE).write_text('def accel_env():\n    return {}\n');(root/'VIA_FNC_LIB_v0311.py').write_text(e.FACADE_SOURCE)
        acts={}
        for d,v in (('one',1),('two',2)):
            (root/d).mkdir();(root/d/'helper.py').write_text(f'def val():\n    return {v}\n');(root/d/'action.py').write_text('import helper\ndef run():\n    return helper.val()\n');acts['act'+str(v)]={'path':d+'/action.py','symbol':'run'}
        (root/'VIA_FNC_REGISTRY_v0311.json').write_text(json.dumps({'actions':acts}));code=f'import sys;sys.path.insert(0,{str(root)!r});import {'VIA_FNC_LIB_v0311.py'[:-3]} as f;assert f.trigger("act1")==1\ntry:f.trigger("act2")\nexcept ImportError as x:assert "AMBIGUOUS_SIBLING_IMPORT" in str(x)\nelse:raise AssertionError("collision bypass")'
        p=subprocess.run([sys.executable,'-I','-c',code],capture_output=True,text=True,timeout=10);self.assertEqual(p.returncode,0,p.stderr)
    def test_v0309_effective_config_snapshot(self) -> None:
        other=self.base/'other';other.mkdir();args=argparse.Namespace(config=Path(self.cfg['config_path']),root=other,work=None)
        r=e.config(args);self.assertNotEqual(r['config_path'],self.cfg['config_path']);self.assertEqual(e.load(Path(r['config_path']))['root'],str(other));self.assertEqual(e.load(Path(self.cfg['config_path']))['root'],str(self.root))
    def test_v0310_bare_sibling_reference_prevents_retirement(self) -> None:
        pure=b'def f(x):\n    return x+1\n';files={'nested/CGC_a.py':pure,'nested/CGC_b.py':pure,'nested/caller.py':b'import CGC_b\n'};index={'exact_duplicates':[['nested/CGC_a.py','nested/CGC_b.py']],'actions':{'a':{'path':'nested/CGC_a.py'},'b':{'path':'nested/CGC_b.py'}}}
        r=e.retirement_plan({'fusion':{'closed_world':True,'quality':{}}},files,index,[{'action':'a'},{'action':'b'}]);self.assertNotIn('nested/CGC_b.py',[x['path'] for x in r['eligible']]);self.assertTrue(any(x['reason']=='BARE_SIBLING_IMPORT_NOT_PROVEN' for x in r['retained']))
    def test_v0311_one_public_def_each(self) -> None:
        tree=e.ast.parse(Path(e.__file__).read_text());names=[n.name for n in tree.body if isinstance(n,e.ast.FunctionDef)]
        self.assertEqual(len(names),len(set(names)));self.assertEqual(e.VERSION,'v0311')
    def test_v0311_cli_apply_refusal_machine_readable(self) -> None:
        r=subprocess.run([sys.executable,'-B',str(e.__file__),'both','--config',self.cfg['config_path'],'--apply','--offline'],capture_output=True,text=True,timeout=30)
        value=json.loads(r.stdout);self.assertIn('apply_refused',value);self.assertFalse(value['applied']);self.assertFalse(value['policy']['writes_in_place'])

if __name__=='__main__':
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream).run(unittest.defaultTestLoader.loadTestsFromTestCase(PublicGuards));sys.stderr.write(stream.getvalue());print(json.dumps({'passed':result.wasSuccessful(),'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'scope':'public commands and latest governance guards; Linux fixtures'}));sys.exit(0 if result.wasSuccessful() else 2)
