"""單檔 HTML、SSOT、NodeTransformer、棘輪與不傷害來源的故障測試。"""
from __future__ import annotations
import contextlib
import copy
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch
HERE=Path(__file__).resolve().parent;SOURCE=HERE/'VIA_PanoramaFusion_SuperEngine_v0312.py'
s=importlib.util.spec_from_file_location('via_desktop_test',SOURCE);e=importlib.util.module_from_spec(s);sys.modules[s.name]=e;s.loader.exec_module(e)

class DesktopTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp=tempfile.TemporaryDirectory(prefix='via-ui-test-');self.addCleanup(self.tmp.cleanup);self.home=Path(self.tmp.name);self.root=self.home/'source';self.root.mkdir();self.work=self.home/'work';self.work.mkdir();self.write('CGC_engine.py','import json\nimport json\ndef f(x: int) -> int:\n    return x\n');self.manifest({'CGC_engine.py':'VCGC'})
    def write(self,name: str,text: str) -> Path:
        p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text);return p
    def manifest(self,items: dict) -> None:
        e.save(self.root/'panorama.manifest.json',{'items':[{'path':k,'system':v} for k,v in items.items()]})
    def run_ui(self, **extra: object) -> dict:
        return e.ui_run({'target':str(self.root),'action':'2',**extra},self.work)
    @contextlib.contextmanager
    def server(self):
        c=e.UIController(self.work);server=e.ui_server(c);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:yield c,server,'http://127.0.0.1:'+str(server.server_port)
        finally:
            c.cancel.set();server.shutdown();server.server_close();thread.join(3)
            if c.active:c.active.join(3)
    def http(self,c: object,url: str,path: str,value: object = None,**headers: str) -> tuple[int,dict]:
        req=urllib.request.Request(url+path,data=None if value is None else json.dumps(value).encode(),headers={'X-VIA-Key':c.key,'Origin':url,'Content-Type':'application/json',**headers})
        try:
            with urllib.request.urlopen(req,timeout=5) as r:return r.status,json.loads(r.read())
        except urllib.error.HTTPError as x:return x.code,json.loads(x.read())
    def test_three_rounds_dual_track_and_no_source_write(self) -> None:
        before={p.name:p.read_bytes() for p in self.root.iterdir()};r=self.run_ui();self.assertEqual([x['name'] for x in r['rounds']],['panorama_A','panorama_B','final']);self.assertTrue(r['source_stable']);self.assertEqual(r['source_changes'],0);self.assertFalse(r['native_acceptance']);self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir()})
    def test_target_top_level_code_never_runs(self) -> None:
        marker=self.home/'executed';self.write('CGC_side.py',f'from pathlib import Path\nPath({str(marker)!r}).write_text("bad")\nraise RuntimeError("do not run")\n')
        r=self.run_ui();self.assertFalse(marker.exists());self.assertEqual(r['tests'],'STATIC_COMPILE_ONLY_TARGET_NOT_EXECUTED')
    def test_single_file_scope(self) -> None:
        r=self.run_ui(target=str(self.root/'CGC_engine.py'));self.assertEqual(len(r['rows']),1);self.assertEqual(r['target_kind'],'file')
    def test_system_scope_from_manifest(self) -> None:
        self.write('VRN_other.py','x=1\n');self.manifest({'CGC_engine.py':'VCGC','VRN_other.py':'VRN'});r=self.run_ui(system='VRN');self.assertEqual([x['path'] for x in r['rows']],['VRN_other.py'])
    def test_custom_system_slot(self) -> None:
        self.write('CUSTOM.py','x=1\n');self.manifest({'CGC_engine.py':'VCGC','CUSTOM.py':'CUSTOM_TEAM'});r=self.run_ui(system='CUSTOM_TEAM');self.assertEqual(r['rows'][0]['owner'],'CUSTOM_TEAM')
    def test_four_matrix_sections(self) -> None:
        for name in ('VIA_engine.py','CGC_module.py','FNC_lib.py','note.pdf'):self.write(name,'x=1\n')
        r=self.run_ui();self.assertEqual({x['section'] for x in r['rows']},set(e.UI_SECTIONS))
    def test_nonpython_is_metadata_only(self) -> None:
        self.write('data.pdf','not a real pdf');r=self.run_ui();row=next(x for x in r['rows'] if x['path']=='data.pdf');self.assertEqual(row['status'],'METADATA_ONLY');self.assertIsNone(row['card'])
    def test_secret_file_not_parsed(self) -> None:
        self.write('.env','SECRET=do-not-render');r=self.run_ui();self.assertNotIn('do-not-render',e.ui_report(r));self.assertTrue(next(x for x in r['rows'] if x['path']=='.env')['secret'])
    def test_output_inside_target_refused(self) -> None:
        with self.assertRaisesRegex(ValueError,'OUTPUT_MUST'):e.ui_run({'target':str(self.root)},self.root/'output')
    def test_file_limit_fail_closed(self) -> None:
        before=(self.root/'CGC_engine.py').read_bytes()
        with patch.object(e,'UI_MAX_FILES',1):
            with self.assertRaisesRegex(ValueError,'FILE_COUNT_LIMIT'):self.run_ui()
        self.assertEqual((self.root/'CGC_engine.py').read_bytes(),before)
    def test_oversized_python_is_explicit_metadata_only(self) -> None:
        with patch.object(e,'UI_MAX_SOURCE_BYTES',10):r=self.run_ui()
        self.assertTrue(any(p['rule']=='PYTHON_FILE_TOO_LARGE_METADATA_ONLY' for p in r['problems']));self.assertEqual(r['status'],'REVIEW_REQUIRED')
    def test_empty_system_not_reported_green(self) -> None:
        r=self.run_ui(system='MISSING');self.assertEqual(r['status'],'REVIEW_REQUIRED');self.assertIn('EMPTY_SCOPE',[p['rule'] for p in r['problems']])
    def test_registered_missing_counted(self) -> None:
        self.manifest({'CGC_engine.py':'VCGC','missing.py':'VCGC'});r=self.run_ui();self.assertTrue(any(x['rule']=='REGISTERED_MISSING' for x in r['problems']));self.assertGreater(r['rounds'][0]['expected'],r['rounds'][0]['scanned'])
    @unittest.skipUnless(hasattr(os,'symlink'),'symlink unavailable')
    def test_symlink_not_followed(self) -> None:
        other=self.home/'outside.py';other.write_text('raise RuntimeError()');os.symlink(other,self.root/'linked.py');r=self.run_ui();self.assertNotIn('linked.py',[x['path'] for x in r['rows']]);self.assertTrue(any('LINK' in p['rule'] for p in r['problems']))
    @unittest.skipUnless(hasattr(os,'mkfifo'),'FIFO unavailable')
    def test_special_file_not_opened(self) -> None:
        os.mkfifo(self.root/'pipe.py');r=self.run_ui();self.assertTrue(any(p['rule']=='SPECIAL_FILE_SKIPPED' for p in r['problems']))
    def test_malicious_accelerator_pin_not_imported(self) -> None:
        marker=self.home/'accelerator_executed';tool=self.write('accel.py',f'from pathlib import Path\nPath({str(marker)!r}).touch()\n');e.save(self.root/e.LOCK_REL,{'accelerator':{'path':'accel.py','version':'v1141','sha256':e.sha(tool.read_bytes())}})
        r=self.run_ui();self.assertFalse(marker.exists());self.assertFalse(r['accelerator']['locked'])
    def test_adapter_not_called(self) -> None:
        with patch.object(e,'adapter',side_effect=AssertionError('native target execution')):r=e.ui_run({'target':str(self.root)},self.work,base_cfg={'adapters':{'test_matrix':{'command':['bad']}}})
        self.assertEqual(r['external_requests'],0)
    def test_graph_snapshot_before_ast(self) -> None:
        self.write('CGC_second.py','x=1\n');g=self.home/'graph.json';e.save(g,{'nodes':[{'id':'a','path':'CGC_engine.py'},{'id':'b','path':'CGC_second.py'}],'links':[{'source':'a','target':'b'}]});r=e.ui_run({'target':str(self.root)},self.work,base_cfg={'graph_file':str(g)})
        self.assertEqual(r['graphify']['method'],'GRAPHIFY_SNAPSHOT_THEN_AST');self.assertFalse(r['graphify']['live_verified'])
    def test_cycle_and_downstream_held(self) -> None:
        self.write('CGC_a.py','import CGC_b\n');self.write('CGC_b.py','import CGC_a\n');self.manifest({'CGC_a.py':'VCGC','CGC_b.py':'VCGC','CGC_engine.py':'VCGC'});r=self.run_ui(action='both');self.assertIn('CGC_a.py',r['hydra']['dependency_cycle_or_downstream'])
    def test_cross_system_not_rewritten(self) -> None:
        self.write('VRN_b.py','x=1\n');self.write('CGC_engine.py','import VRN_b\nimport VRN_b\n');self.manifest({'CGC_engine.py':'VCGC','VRN_b.py':'VRN'});r=self.run_ui(action='both');self.assertTrue(r['hydra']['cross_system_edges']);self.assertFalse(any(x['written'] for x in r['candidates']))
    def test_high_fanin_held(self) -> None:
        for n in range(e.UI_FANIN_LIMIT):self.write('CGC_'+str(n)+'.py','import CGC_engine\n')
        r=self.run_ui();self.assertIn('CGC_engine.py',r['hydra']['high_fanin'])
    def test_unregistered_owner_held(self) -> None:
        self.write('unknown.py','import json\nimport json\n');r=self.run_ui(action='both');self.assertIn('unknown.py',r['hydra']['held']);self.assertFalse(any(x['written'] for x in r['candidates'] if x['path']=='unknown.py'))
    def test_drift_between_tracks_blocks_candidates(self) -> None:
        def changed(progress: int,message: str) -> None:
            if progress==23:self.write('CGC_engine.py','x=2\n')
        r=e.ui_run({'target':str(self.root),'action':'both'},self.work,changed);self.assertEqual(r['status'],'BLOCKED_SOURCE_DRIFT');self.assertEqual(r['candidates'],[])
    def test_manifest_drift_stops(self) -> None:
        def changed(progress: int,message: str) -> None:
            if progress==23:self.manifest({'CGC_engine.py':'VRN'})
        with self.assertRaisesRegex(ValueError,'MANIFEST_DRIFT'):e.ui_run({'target':str(self.root)},self.work,changed)
    def test_node_transformer_candidate_and_compile(self) -> None:
        original=(self.root/'CGC_engine.py').read_bytes();r=self.run_ui(action='both');c=next(c for c in r['candidates'] if c['path']=='CGC_engine.py');self.assertTrue(c['written']);p=Path(r['outputs']['report']).parent/'candidates/CGC_engine.py';self.assertEqual(p.read_text().count('import json'),1);compile(p.read_bytes(),'candidate.py','exec');self.assertEqual((self.root/'CGC_engine.py').read_bytes(),original)
    def test_comments_and_anchors_held(self) -> None:
        self.write('CGC_engine.py','# [AST-ANCHOR: KEEP]\nimport json\nimport json\n');r=self.run_ui(action='both');c=r['candidates'][0];self.assertFalse(c['written']);self.assertIn('PRESERVATION',c['reason'])
    def test_mcp_diagnostic_node_replacement(self) -> None:
        self.write('CGC_engine.py','def f() -> None:\n    print("diagnostic")\n');e.save(self.root/'panorama.manifest.json',{'items':[{'path':'CGC_engine.py','system':'VCGC','mcp_stdio':True}]});r=self.run_ui(action='both');c=r['candidates'][0];self.assertTrue(c['written']);self.assertLess(c['after_red'],c['before_red'])
    def test_mcp_protocol_dict_retained(self) -> None:
        self.write('CGC_engine.py','def f() -> None:\n    print({"jsonrpc":"2.0"})\n');e.save(self.root/'panorama.manifest.json',{'items':[{'path':'CGC_engine.py','system':'VCGC','mcp_stdio':True}]});r=self.run_ui(action='both');self.assertFalse(any(x['written'] for x in r['candidates']))
    def test_ratchet_rejects_new_red(self) -> None:
        original=e.UIConservativeTransformer.visit_Module
        def bad(transform: object,node: object) -> object:
            tree=original(transform,node);tree.body.append(e.ast.parse('eval("1")').body[0]);return tree
        with patch.object(e.UIConservativeTransformer,'visit_Module',bad):r=self.run_ui(action='both')
        self.assertEqual(r['ratchet']['status'],'FAIL_STOP');self.assertFalse(any(x['written'] for x in r['candidates']))
    def test_existing_ledger_readonly_and_metric_separation(self) -> None:
        p=self.root/'universal_ledger.jsonl';p.write_text('{"red":0,"metric":"NATIVE_TESTS"}\n');old=p.read_bytes();r=self.run_ui();self.assertEqual(r['owner_ledger']['status'],'NO_COMPATIBLE_STATIC_METRIC');self.assertEqual(p.read_bytes(),old)
    def test_static_owner_ledger_ratchet(self) -> None:
        self.write('CGC_engine.py','def f(x):\n    return x\n');scope=e.sha(e.encode(['CGC_engine.py']));e.save(self.root/'universal_ledger.jsonl',{'metric':e.UI_LEDGER_METRIC,'scope_source_sha256':scope,'red':0});r=self.run_ui();self.assertEqual(r['status'],'FAIL_STOP');self.assertEqual(r['ratchet']['comparison_baseline'],0)
    def test_cancel_at_round_boundary(self) -> None:
        cancel=threading.Event()
        def update(progress: int,message: str) -> None:
            if progress==23:cancel.set()
        with self.assertRaises(InterruptedError):e.ui_run({'target':str(self.root)},self.work,update,cancel)
    def test_skeleton_defaults_redacted(self) -> None:
        self.write('CGC_engine.py','def f(secret: str="private_password") -> str:\n    """secret docstring"""\n    return secret\n');report=e.ui_report(self.run_ui());self.assertNotIn('private_password',report);self.assertNotIn('secret docstring',report)
    def test_html_payload_escaped(self) -> None:
        r=self.run_ui();r['target']='</script><img src=x onerror=alert(1)>';report=e.ui_report(r);self.assertNotIn('</script><img',report);self.assertIn('\\u003c',report)
    def test_git_head_sha16_without_process(self) -> None:
        (self.root/'.git').mkdir();(self.root/'.git/HEAD').write_text('a'*40+'\n');self.assertEqual(e.ui_git_sha(self.root),'a'*16)
    def test_http_auth_origin_host_and_routes(self) -> None:
        with self.server() as (c,s,url):
            self.assertEqual(self.http(c,url,'/api/state',**{'X-VIA-Key':''})[0],403);self.assertEqual(self.http(c,url,'/api/run',{'target':str(self.root)},Origin='https://evil.invalid')[0],403);self.assertEqual(self.http(c,url,'/api/state',Host='evil.invalid')[0],403);self.assertEqual(self.http(c,url,'/../../etc/passwd')[0],404)
    def test_http_run_and_download(self) -> None:
        with self.server() as (c,s,url):
            self.assertEqual(self.http(c,url,'/api/run',{'target':str(self.root)})[0],202)
            if c.active:c.active.join(5)
            self.assertEqual(self.http(c,url,'/api/state')[1]['state'],'DONE');code,r=self.http(c,url,'/api/report.json');self.assertEqual(code,200);self.assertEqual(r['source_changes'],0)
    def test_http_duplicate_job_rejected(self) -> None:
        wait=threading.Event()
        def slow(*args: object,**kwargs: object) -> dict:
            wait.wait(2);raise InterruptedError('CANCELLED')
        with self.server() as (c,s,url),patch.object(e,'ui_run',slow):
            self.http(c,url,'/api/run',{'target':str(self.root)});self.assertEqual(self.http(c,url,'/api/run',{'target':str(self.root)})[0],409);wait.set();c.active.join(3)
    def test_http_systems_and_close(self) -> None:
        self.manifest({'CGC_engine.py':'CUSTOM_TEAM'})
        with self.server() as (c,s,url):
            self.assertIn('CUSTOM_TEAM',self.http(c,url,'/api/systems',{'target':str(self.root)})[1]['systems']);self.http(c,url,'/api/close',{});self.assertTrue(c.stop.is_set())
    def test_native_picker_main_thread_queue(self) -> None:
        c=e.UIController(self.work);result=[];thread=threading.Thread(target=lambda:result.append(c.pick('folder')));thread.start()
        deadline=time.time()+3
        while c.picks.empty() and time.time()<deadline:time.sleep(.01)
        with patch('tkinter.Tk') as window,patch('tkinter.filedialog.askdirectory',return_value=str(self.root)):c.service_picker()
        thread.join(3);self.assertEqual(result,[str(self.root)])
    def test_default_main_opens_ui_and_legacy_passthrough(self) -> None:
        with patch.object(e,'ui_main',return_value=0) as ui:self.assertEqual(e.main([]),0);ui.assert_called_once_with([])
        with patch.object(e,'_legacy_main',return_value=0) as legacy:e.main(['token','status','ui']);legacy.assert_called_once_with(['token','status','ui'])
    def test_single_file_runs_without_companions(self) -> None:
        standalone=self.home/'standalone';standalone.mkdir();copy=standalone/SOURCE.name;copy.write_bytes(SOURCE.read_bytes());p=subprocess.run([sys.executable,'-B',str(copy),'ui','--no-browser','--work',str(self.work),'--idle-seconds','1'],capture_output=True,text=True,timeout=8);self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(json.loads(p.stdout)['status'],'UI_READY')
    def test_ui_start_calls_default_browser(self) -> None:
        with patch.object(e.webbrowser,'open',return_value=True) as opened,patch.object(e,'emit'):
            self.assertEqual(e.ui_main(['--work',str(self.work),'--idle-seconds','1']),0)
        self.assertTrue(opened.call_args.args[0].startswith('http://127.0.0.1:'));self.assertIn('#key=',opened.call_args.args[0])
    def test_startup_overlap_refused_before_cache_write(self) -> None:
        work=self.root/'forbidden-cache'
        with self.assertRaisesRegex(ValueError,'OUTPUT_MUST'):e.ui_main(['--target',str(self.root),'--work',str(work),'--no-browser'])
        self.assertFalse(work.exists())
    def test_late_source_drift_invalidates_candidate(self) -> None:
        original=e.ui_candidate
        def changed(*args: object,**kwargs: object) -> dict:
            out=original(*args,**kwargs);self.write('CGC_engine.py','x=999\n');return out
        with patch.object(e,'ui_candidate',changed):r=self.run_ui(action='both')
        self.assertEqual(r['status'],'BLOCKED_SOURCE_DRIFT');self.assertEqual(r['catalog']['actions'],0);self.assertTrue(any(c['status']=='INVALID_SOURCE_DRIFT' for c in r['candidates']))


    def test_catalog_covers_all_known_token_tools(self) -> None:
        c=e.ui_toolkit_catalog();self.assertEqual({t['id'] for t in c['token_saving']},{'TS'+str(n).zfill(2) for n in range(1,33)});self.assertEqual(len(c['modules']),7);self.assertTrue(all(t['contract'] for t in c['token_saving']));self.assertEqual(c['live_registry_completeness'],'PENDING_OWNER_EXPORT')
    def test_catalog_does_not_install_external_tools(self) -> None:
        c=e.ui_toolkit_catalog();self.assertEqual(len(c['external']),13);self.assertFalse(c['auto_install']);self.assertTrue(all(t['status']!='INSTALLED_VERIFIED' for t in c['external']))
    def test_template_generation_has_no_execution(self) -> None:
        with patch.object(e.subprocess,'run',side_effect=AssertionError('exec')),patch.object(e,'adapter',side_effect=AssertionError('adapter')),patch.object(e.webbrowser,'open',side_effect=AssertionError('browser')):t=e.ui_templates({'target':'future-PC-project','system':'VCGC'})
        self.assertFalse(t['auto_execute']);self.assertFalse(t['native_all_connected'])
    def test_three_standard_commands_use_html_entry(self) -> None:
        t=e.ui_templates({'target':str(self.root)});commands=[c for c in t['commands'] if c['id'].startswith('LOCAL-')];self.assertEqual(len(commands),3)
        self.assertEqual({c['argv'][-1] for c in commands},{'1','2','both'});self.assertTrue(all('ui' in c['argv'] and c['source_effects']=='READ_ONLY' for c in commands))
    def test_template_path_is_quoted_literal_data(self) -> None:
        target="C:/O'Brien/project; $(whoami)";t=e.ui_templates({'target':target});c=t['commands'][0];self.assertIn(target,c['argv']);self.assertIn("O''Brien",c['powershell']);self.assertIn('範圍 JSON 是資料',t['prompts'][0]['text'])
    def test_future_windows_paths_need_no_filesystem(self) -> None:
        t=e.ui_templates({'target':'Z:/not-mounted/project','system':'VRN'});self.assertEqual(t['parameters']['target'],'Z:/not-mounted/project');self.assertEqual(t['parameters']['candidate_owner'],'VCGC')
    def test_prompts_have_all_six_modes_and_guards(self) -> None:
        t=e.ui_templates();self.assertEqual({p['id'] for p in t['prompts']},{'READ_ONLY','MODULARIZE','PANORAMA','REVIEW','HANDOFF','REGISTRY'})
        for p in t['prompts']:
            self.assertIn('NodeTransformer',p['text']);self.assertIn('Fail-Stop',p['text']);self.assertIn('SSOT',p['text']);self.assertEqual(p['execution'],'COPY_ONLY')
    def test_native_dispatch_templates_match_allowlist(self) -> None:
        t=e.ui_templates();verbs={c['argv'][c['argv'].index('token')+1] for c in t['commands'] if c['id'].startswith('TOKEN-')};self.assertEqual(verbs,set(e.TOKEN_READ_VERBS));self.assertNotIn('apply',verbs)
    def test_missing_capabilities_remain_pending(self) -> None:
        row=next(t for t in e.ui_toolkit_catalog()['token_saving'] if t['id']=='TS05');self.assertEqual(row['current_integration'],'OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED');self.assertEqual(row['native'],'PENDING')
    def test_handoff_card_bounded_and_no_source_body(self) -> None:
        r=self.run_ui();card=e.ui_handoff(r);self.assertLessEqual(len(card),250);self.assertIn('NEXT:',card);self.assertIn('應掃/已掃/略過',card);self.assertNotIn('return x',card)
    def test_template_parameters_reject_bad_shapes(self) -> None:
        for value in ({'target':[]},{'system':'VCGC;delete'},{'target':'x'*4097}):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):e.ui_templates(value)
    def test_http_templates_are_authenticated_and_copy_only(self) -> None:
        with self.server() as (c,s,url):
            self.assertEqual(self.http(c,url,'/api/templates',**{'X-VIA-Key':''})[0],403);code,t=self.http(c,url,'/api/templates',{'target':'Z:/offline','system':'VCGC'});self.assertEqual(code,200);self.assertEqual(t['parameters']['target'],'Z:/offline');self.assertFalse(t['auto_execute']);self.assertEqual(c.snapshot()['state'],'IDLE')
    def test_module_contract_preserves_filename_and_owner(self) -> None:
        t=e.ui_templates();self.assertTrue(t['module_contract']['filename_is_ssot']);self.assertFalse(t['module_contract']['duplicate_ast_means_equivalent']);self.assertIn('public_api',t['module_contract']['required']);self.assertIn('owner',t['module_contract']['required'])

if __name__=='__main__':
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream).run(unittest.defaultTestLoader.loadTestsFromTestCase(DesktopTests));sys.stderr.write(stream.getvalue());print(json.dumps({'passed':result.wasSuccessful(),'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped),'scope':'Linux desktop HTTP/static fixtures; native Windows dialogs pending'}));sys.exit(0 if result.wasSuccessful() else 2)
