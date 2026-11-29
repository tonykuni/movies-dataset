"""v0311 的 20 類指令故障注入；不代表 PC 原生驗收。"""
from __future__ import annotations
import copy
import importlib.util
import io
import json
import os
import sqlite3
import subprocess
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
SPEC=importlib.util.spec_from_file_location('via_resilience_workflow',HERE/'test_v0311_workflow.py')
w=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(w)
b=w.base;e=w.engine

class ResilienceTests(unittest.TestCase):
    setUpClass=classmethod(w.WorkflowTests.setUpClass.__func__)
    tearDownClass=classmethod(w.WorkflowTests.tearDownClass.__func__)
    setUp=w.WorkflowTests.setUp
    write=b.Acceptance.write
    tool=b.Acceptance.tool
    persist=b.Acceptance.persist
    patch_file=w.WorkflowTests.patch_file
    patch_for=w.WorkflowTests.patch_for
    review=w.WorkflowTests.review
    def test_F01_global_options_after_command(self) -> None:
        a=['both','--root','/path with space/中文','--work','/elsewhere','--check-only']
        self.assertEqual(e.normalize_cli(a),['--root','/path with space/中文','--work','/elsewhere','both','--check-only'])
    def test_F01_token_passthrough(self) -> None:
        a=['token','status','--root','opaque'];self.assertEqual(e.normalize_cli(a),a)
    def test_F01_old_runtime_structured_block(self) -> None:
        with patch.object(e.sys,'version_info',(3,10)),patch.object(e,'emit') as emit:
            self.assertEqual(e.main(['both']),2)
        self.assertEqual(emit.call_args.args[0]['failure'],'F01')
    def test_F02_apply_check_only_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError,'CLI_USAGE'):e.main(['both','--apply','--check-only'])
    def test_F02_sweep_retirement_rejected(self) -> None:
        r=e.run_workflow(self.cfg,'2',retire=True);self.assertEqual((r['failure'],r['reason']),('F02','SWEEP_RETIRE_NOT_ALLOWED'))
    def test_F02_api_requires_boolean(self) -> None:
        self.assertEqual(e.run_workflow(self.cfg,'both',apply='false')['failure'],'F02')
    def test_F03_config_bool_not_string(self) -> None:
        self.cfg['native_required']='false'
        with self.assertRaisesRegex(ValueError,'CONFIG_BOOL'):e.validate_config(self.cfg)
    def test_F03_nested_work_is_refused(self) -> None:
        self.cfg['work']=str(self.root/'cache')
        with self.assertRaisesRegex(ValueError,'WORK_MUST'):e.validate_config(self.cfg)
    def test_F03_partial_config_deep_merge(self) -> None:
        v=e.validate_config({'schema':e.SCHEMA,'root':str(self.root),'work':str(self.work),'router':{'url':self.url}})
        self.assertIn('key_env',v['router']);self.assertIn('max_parallel',v['workflow'])
    def test_F04_named_blocker_without_fusion(self) -> None:
        self.cfg['adapters'].pop('graphify')
        with patch.object(e,'fusion',side_effect=AssertionError('executed')):r=e.run_workflow(self.cfg,'1',offline=True)
        self.assertEqual(r['status'],'BLOCKED');self.assertIn('graph',[x['check'] for x in r['preflight_blockers']]);self.assertTrue(r['diagnostics'])
    def test_F05_control_change_prevents_fusion(self) -> None:
        real=e.batch_prepare
        def drift(cfg: dict,review: dict) -> dict:
            out=real(cfg,review);Path(cfg['config_path']).write_text('{}');return out
        original=(self.root/'ocr_a.py').read_bytes()
        with patch.object(e,'batch_prepare',side_effect=drift),patch.object(e,'fusion',side_effect=AssertionError('executed')):r=e.run_workflow(self.cfg,'1',apply=True)
        self.assertEqual(r['code'],'CONTROL_PLANE_DRIFT');self.assertEqual((self.root/'ocr_a.py').read_bytes(),original)
    def test_F06_exact_environment_pin_required(self) -> None:
        self.cfg['environments']=[{'path':str(self.base/'env'),'required':[{'name':'x','version':'>=1.2'}]}]
        with self.assertRaisesRegex(ValueError,'EXACT_PIN'):e.validate_config(self.cfg)
        self.cfg['environments'][0]['required'][0]['version']='1.2';self.assertTrue(e.validate_config(self.cfg))
    def test_F07_accelerator_coverage(self) -> None:
        fake=SimpleNamespace(parallel_map=lambda fn,values,**kw:[])
        with patch.object(e,'load_tool',return_value=(fake,{'version':'test','sha256':'0'*64})):
            with self.assertRaisesRegex(ValueError,'RESULT_COVERAGE'):e.accelerated_map(self.cfg,lambda x:x,['a'],2)
    def test_F07_accelerator_threads_capped(self) -> None:
        seen={}
        def parallel(fn: object,values: list,**kw: object) -> list:
            seen.update(kw);return list(map(fn,values))
        fake=SimpleNamespace(parallel_map=parallel,thread_budget=lambda mode:1)
        with patch.object(e,'load_tool',return_value=(fake,{'version':'test','sha256':'0'*64})):r,meta=e.accelerated_map(self.cfg,lambda x:x,['a'],999)
        self.assertEqual(seen['max_workers'],1);self.assertTrue(meta['executed'])
    def test_F08_same_root_different_work_contends(self) -> None:
        cfg=copy.deepcopy(self.cfg);cfg['work']=str(self.base/'work2')
        self.assertEqual(e.workflow_lock_path(cfg),e.workflow_lock_path(self.cfg))
        with e.lock(e.workflow_lock_path(self.cfg)):r=e.run_workflow(cfg,'both',repair=False,offline=True)
        self.assertEqual(r['status'],'BUSY')
    def test_F09_corrupt_cache_refresh(self) -> None:
        p=self.root/'ocr_a.py';e.cached_bytes(self.cfg,p)
        with sqlite3.connect(self.work/'cache.sqlite') as db:db.execute('UPDATE objects SET value=? WHERE key=?',('broken-json','file:'+str(p)))
        raw,digest,hit=e.cached_bytes(self.cfg,p);self.assertFalse(hit);self.assertEqual(raw,p.read_bytes());self.assertEqual(digest,e.sha(raw))
    def test_F09_future_cache_timestamp_refresh(self) -> None:
        p=self.root/'ocr_a.py';e.cached_bytes(self.cfg,p)
        with sqlite3.connect(self.work/'cache.sqlite') as db:
            key='file:'+str(p);value=json.loads(db.execute('SELECT value FROM objects WHERE key=?',(key,)).fetchone()[0]);value['checked']=time.time()+10000;db.execute('UPDATE objects SET value=? WHERE key=?',(json.dumps(value),key))
        self.assertFalse(e.cached_bytes(self.cfg,p)[2])
    def test_F10_cycle_reported(self) -> None:
        r=e.task_batches([{'path':'a.py'},{'path':'b.py'}],[('a.py','b.py'),('b.py','a.py')]);self.assertEqual(r['blocked_cycle'],['a.py','b.py'])
        d=e.workflow_diagnostics({'preflight_pass':True,'batch':{'schedule':r}});self.assertEqual(d[0]['failure'],'F10')
    def test_F10_syntax_not_silent_skip(self) -> None:
        self.assertEqual(e.skeleton(b'def broken(:\n','bad.py')['issues'][0]['rule'],'SYNTAX')
    def test_F11_encoding_crlf_and_cookie_preserved(self) -> None:
        raw=b'#!/usr/bin/env python\r\n# coding: latin-1\r\ndef debug(x: str) -> str:\r\n    print("caf\xe9",x)\r\n    return x\r\n'
        self.cfg['fusion']['mcp_modules']=['mcp.py'];r=e.prepare_file_task(self.cfg,'mcp.py',raw,[])
        compile(r['data'],'mcp.py','exec');self.assertTrue(r['data'].startswith(b'#!/usr/bin/env python\r\n# coding: latin-1\r\n'));self.assertNotIn(b'\n',r['data'].replace(b'\r\n',b''))
    def test_F11_trailing_comment_preserved(self) -> None:
        raw='def f(x: int) -> int:\n    return x # 留下\n';self.write('f.py',raw)
        p=self.patch_for('f.py','f','def f(x: int) -> int:\n    return x + 0')
        r=e.prepare_file_task(self.cfg,'f.py',raw.encode(),[p]);self.assertIn('# 留下',r['data'].decode())
    def test_F12_shadowed_print_refused(self) -> None:
        raw=b'def f(print: object) -> None:\n    print("x")\n';self.cfg['fusion']['mcp_modules']=['mcp.py']
        with self.assertRaisesRegex(ValueError,'PRINT_BINDING'):e.prepare_file_task(self.cfg,'mcp.py',raw,[])
    def test_F13_external_store_value_change_blocked(self) -> None:
        old=e.ast.parse('def f() -> None:\n    import os\n    os.environ["A"]="old"\n').body[0]
        new=e.ast.parse('def f() -> None:\n    import os\n    os.environ["A"]="new"\n').body[0]
        with self.assertRaisesRegex(ValueError,'EXTERNAL_STORE'):e.validate_patch_effects(self.cfg,old,new)
    def test_F14_stderr_json_cannot_supply_pass(self) -> None:
        self.cfg['adapters']['bad']={'command':[sys.executable,'-c','import sys;sys.stderr.write(\'{"status":"PASS"}\')']}
        self.assertEqual(e.adapter(self.cfg,'bad')['status'],'BLOCKED')
    def test_F14_clean_stdout_stderr_separate(self) -> None:
        self.cfg['adapters']['ok']={'command':[sys.executable,'-c','import sys;sys.stderr.write("diagnostic");sys.stdout.write(\'{"status":"PASS"}\')']}
        self.assertEqual(e.adapter(self.cfg,'ok')['status'],'PASS')
    def test_F14_noisy_stdout_rejected(self) -> None:
        self.cfg['adapters']['bad']={'command':[sys.executable,'-c','print("noise");print(\'{"status":"PASS"}\')']}
        self.assertEqual(e.adapter(self.cfg,'bad')['status'],'BLOCKED')
    def test_F15_model_bad_shapes_and_denial(self) -> None:
        for value in ('[]','{"status":"DENY"}','not-json'):
            response={'choices':[{'message':{'content':value}}]}
            with self.subTest(value=value),patch.object(e,'http_json',return_value=response):self.assertEqual(e.route_review(self.cfg,'test',[])['status'],'BLOCKED')
    def test_F15_large_deep_window_no_network(self) -> None:
        with patch.dict(os.environ,{'VIA_DEEP_MODEL':'fixture'}),patch.object(e,'http_json',side_effect=AssertionError('network')):
            r=e.route_review(self.cfg,'test',[{'path':'x.py','source_windows':'x'*(e.MODEL_BUDGET_BYTES+100)}],deep=True)
        self.assertEqual(r['reason'],'DEEP_WINDOW_EXCEEDS_BUDGET')
    def contract(self,source: str,args: list,error: str) -> dict:
        self.write('risk_contract.py',source);reg=self.base/'r.json';cases=self.base/'c.json';out=self.base/'o.json'
        e.save(reg,{'actions':{'x':{'path':'risk_contract.py','symbol':'f'}}});e.save(cases,[{'action':'x','args':args,'expected_error':error}])
        p=subprocess.run([sys.executable,'-B',str(b.SOURCE),'_contracts',str(self.root),str(reg),str(cases),str(out)],capture_output=True,timeout=10)
        self.assertIn(p.returncode,(0,1));return e.load(out)['results'][0]
    def test_F16_import_error_not_expected_call_success(self) -> None:
        r=self.contract('raise ImportError("broken")\ndef f() -> None:\n    return None\n',[],'ImportError');self.assertFalse(r['ok']);self.assertEqual(r['phase'],'IMPORT')
    def test_F16_binding_error_not_expected_call_success(self) -> None:
        r=self.contract('def f(x: int) -> int:\n    return x\n',[],'TypeError');self.assertFalse(r['ok']);self.assertEqual(r['phase'],'BIND')
    def test_F16_real_call_expected_exception_pass(self) -> None:
        r=self.contract('def f() -> None:\n    raise ValueError("expected")\n',[],'ValueError');self.assertTrue(r['ok']);self.assertEqual(r['phase'],'INVOKE')
    def test_F17_strict_zero_and_owner(self) -> None:
        data={'owner':'VCGC','numbering_audit':{'lost':0,'identity_changed':0,'duplicate':0},'registered_files':['a.py'],'staged_files':['registry.json'],'registered_aliases':['via-fuse'],'commands_checked':True,'alias_collisions':0}
        bindings={'aliases':['via-fuse']};self.assertEqual(e.registry_evidence(data,['a.py'],bindings),(True,True))
        for bad in (False,'0',None):
            changed=copy.deepcopy(data);changed['numbering_audit']['lost']=bad;self.assertFalse(e.registry_evidence(changed,['a.py'],bindings)[0])
        data['owner']='other';self.assertEqual(e.registry_evidence(data,['a.py'],bindings),(False,False))
    def test_F18_all_check_only_commands_skip_authoritative_writes(self) -> None:
        with patch.object(e,'context_store',side_effect=AssertionError('write')),patch.dict(self.cfg['adapters'],{'agent_mem_write':{'command':[sys.executable,'-c','raise RuntimeError("write")']}}):
            for action in ('1','2','both'):
                with self.subTest(action=action):r=e.run_workflow(self.cfg,action,repair=False,offline=True);self.assertFalse(r['applied']);self.assertNotEqual(r['status'],'ROLLED_BACK_EXCEPTION')
    def test_F19_completed_request_replay_no_execution(self) -> None:
        self.cfg['workflow']['request_id']='fixture-repeat';first=e.run_workflow(self.cfg,'both',repair=False,offline=True)
        with patch.object(e,'_run_workflow_core',side_effect=AssertionError('replay')):again=e.run_workflow(self.cfg,'both',repair=False,offline=True)
        self.assertTrue(again.get('replayed'),again);self.assertFalse(again['applied_this_run']);self.assertEqual(again['receipt'],first['receipt'])
    def test_F19_same_id_changed_source_refused(self) -> None:
        self.cfg['workflow']['request_id']='fixture-change';e.run_workflow(self.cfg,'both',repair=False,offline=True);self.write('ocr_a.py',b.PURE+'# drift\n')
        r=e.run_workflow(self.cfg,'both',repair=False,offline=True);self.assertEqual(r['reason'],'REQUEST_COMPLETED_SOURCE_CHANGED')
    def test_F19_same_id_changed_operation_refused(self) -> None:
        self.cfg['workflow']['request_id']='fixture-action';e.run_workflow(self.cfg,'both',repair=False,offline=True)
        self.assertEqual(e.run_workflow(self.cfg,'1',repair=False,offline=True)['reason'],'REQUEST_INPUT_CHANGED')
    def test_F20_unfinished_request_not_replayed(self) -> None:
        self.cfg['workflow']['request_id']='fixture-running';cfg=e.validate_config(self.cfg);p=e.workflow_lock_path(cfg).parent/'requests'/(e.sha(b'fixture-running')+'.json')
        e.save(p,{'state':'RUNNING','identity':e.request_identity(cfg,'both',False,False,True,False),'checkpoint':'prior'})
        r=e.run_workflow(cfg,'both',offline=True,repair=False);self.assertEqual((r['status'],r['reason']),('RECOVERY_REQUIRED','REQUEST_NOT_COMPLETED'))
    def test_F20_exception_after_live_commit_rolls_back(self) -> None:
        original={n:(self.root/n).read_bytes() for n in self.required}
        with patch.object(e,'final_review',side_effect=RuntimeError('fixture final crash')):r=e.run_workflow(self.cfg,'1',apply=True)
        self.assertEqual(r['status'],'ROLLED_BACK_EXCEPTION',r);self.assertTrue(r['recovery']);self.assertTrue(all((self.root/n).read_bytes()==v for n,v in original.items()));self.assertFalse((self.root/e.COMMAND_BINDINGS_FILE).exists())
    def test_F20_context_timeout_queries_once_without_rewrite(self) -> None:
        p=self.base/'context.json';e.save(p,{'status':'test'});self.cfg['adapters']['context_status']={'command':[]};seen=[]
        def owner(cfg: dict,name: str,**kw: str) -> dict:
            seen.append(name)
            if name=='context_store':return {'status':'BLOCKED','timeout':True}
            return {'status':'PASS','data':{'state':'STORED','owner':'VCGC','duckdb_verified':True,'parquet_verified':True,'receipt_sha256':e.sha(p.read_bytes())}}
        with patch.object(e,'context_storage_gate',return_value={'status':'PASS'}),patch.object(e,'adapter',side_effect=owner):r=e.context_store(self.cfg,p)
        self.assertEqual(r['status'],'PASS');self.assertEqual(seen,['context_store','context_status'])
    def test_F20_unknown_context_commit_never_retried(self) -> None:
        p=self.base/'context.json';e.save(p,{});seen=[]
        def owner(cfg: dict,name: str,**kw: str) -> dict:
            seen.append(name);return {'status':'BLOCKED','timeout':True}
        with patch.object(e,'context_storage_gate',return_value={'status':'PASS'}),patch.object(e,'adapter',side_effect=owner):r=e.context_store(self.cfg,p)
        self.assertEqual(r['status'],'UNCERTAIN');self.assertEqual(seen,['context_store'])

if __name__=='__main__':
    stream=io.StringIO();runner=unittest.TextTestRunner(stream=stream,verbosity=1);result=runner.run(unittest.defaultTestLoader.loadTestsFromTestCase(ResilienceTests));sys.stderr.write(stream.getvalue())
    print(json.dumps({'passed':result.wasSuccessful(),'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'scope':'isolated fixture failure injection'}));sys.exit(0 if result.wasSuccessful() else 2)
