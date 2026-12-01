"""遙測不改業務結果、採樣／持久化／調參／獨立程序／掛載的隔離測試。"""
from __future__ import annotations
import asyncio,contextlib,copy,importlib.util,inspect,io,json,os,subprocess,sys,tempfile,threading,time,unittest,uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
HERE=Path(__file__).resolve().parent;SOURCE=HERE/'VIA_Telemetry_AutoTuner_Engine_v0100.py'
s=importlib.util.spec_from_file_location('via_telem_test',SOURCE);e=importlib.util.module_from_spec(s);sys.modules[s.name]=e;s.loader.exec_module(e)
HOST={'status':'MEASURED','cpu_pct':10.,'available_mb':16384.,'physical_cpus':16}

class Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp=tempfile.TemporaryDirectory(prefix='via-telemetry-');self.addCleanup(self.tmp.cleanup);self.home=Path(self.tmp.name);self.root=self.home/'state';self.cfg=e.validate_config({'state_root':str(self.root),'sample_seconds':.01,'batch_rows':8});self.engine=e.TelemetryEngine(self.cfg);self.addCleanup(self.engine.close)
    def row(self,action: str='A',**changes: object) -> dict:
        r={'schema':e.SCHEMA,'event_id':uuid.uuid4().hex,'action':action,'system':'VCGC','started_utc':e.utc_now(),'duration_ms':100.,'work_units':10,'batch_size':8,'status':'SUCCESS','observed_peak_rss_mb':128.,'overlapped':False,'sensor':'psutil','mode':'subprocess','concurrency':1};r.update(changes);return r
    def rows(self,n: int=25,action: str='A',**changes: object) -> list[dict]:return [self.row(action,**changes) for _ in range(n)]
    def job(self,name: str='A',code: str='import time;time.sleep(.04)',**extra: object) -> dict:
        return {'id':name,'system':'VCGC','argv':[sys.executable,'-c',code],'cwd':str(self.home),'approved':True,**extra}
    def test_import_and_decorator_declaration_are_lazy(self) -> None:
        t=e.TelemetryEngine({'state_root':str(self.home/'lazy')})
        @e.track_action('LAZY')
        def f() -> int:return 1
        self.assertFalse((self.home/'lazy').exists());self.assertIsNone(t.sampler);self.assertTrue(callable(f))
    def test_success_return_and_signature_preserved(self) -> None:
        def f(x: int,*,n: int=2) -> int:return x+n
        wrapped=self.engine.instrument('ADD')(f);self.assertEqual(wrapped(3,n=4),7);self.assertEqual(inspect.signature(wrapped),inspect.signature(f));self.engine.flush();self.assertEqual(e.history(self.root)[0]['status'],'SUCCESS')
    def test_original_exception_not_replaced_by_logging_failure(self) -> None:
        error=ValueError('private-secret')
        def f() -> None:raise error
        with patch.object(self.engine,'_end',side_effect=OSError('disk')):
            with self.assertRaises(ValueError) as r:self.engine.instrument('FAIL')(f)()
        self.assertIs(r.exception,error)
    def test_success_preserved_when_sensor_or_store_fails(self) -> None:
        with patch.object(self.engine,'_start',side_effect=RuntimeError('sensor')):self.assertEqual(self.engine.instrument('A')(lambda:42)(),42)
        with patch.object(self.engine,'_end',side_effect=SystemExit(8)):self.assertEqual(self.engine.instrument('B')(lambda:42)(),42)
    def test_exception_message_not_persisted(self) -> None:
        def f() -> None:raise ValueError('private-secret')
        with self.assertRaises(ValueError):self.engine.instrument('A')(f)()
        self.engine.flush();self.assertNotIn('private-secret',json.dumps(e.history(self.root)));self.assertEqual(e.history(self.root)[0]['error_type'],'ValueError')
    def test_double_hook_is_idempotent(self) -> None:
        f=self.engine.instrument('A')(lambda:7);g=self.engine.instrument('A')(f);self.assertIs(f,g);g();self.engine.flush();self.assertEqual(len(e.history(self.root)),1)
    def test_async_result_is_awaited(self) -> None:
        async def f(x: int) -> int:await asyncio.sleep(.01);return x+1
        wrapped=self.engine.instrument('ASYNC')(f);self.assertTrue(inspect.iscoroutinefunction(wrapped));self.assertEqual(asyncio.run(wrapped(4)),5);self.engine.flush();r=e.history(self.root)[0];self.assertEqual(r['status'],'SUCCESS');self.assertEqual(r['thread_scope'],'ASYNC_THREAD_SHARED')
    def test_async_cancellation_propagates(self) -> None:
        async def f() -> None:raise asyncio.CancelledError()
        with self.assertRaises(asyncio.CancelledError):asyncio.run(self.engine.instrument('CANCEL')(f)())
        self.engine.flush();self.assertEqual(e.history(self.root)[0]['status'],'CANCELLED')
    def test_generator_send_and_return_contract(self) -> None:
        def f() -> object:
            x=yield 1
            return x+2
        g=self.engine.instrument('GEN')(f)();self.assertEqual(next(g),1)
        with self.assertRaises(StopIteration) as value:g.send(40)
        self.assertEqual(value.exception.value,42);self.engine.flush();self.assertEqual(e.history(self.root)[0]['status'],'SUCCESS')
    def test_generator_close_is_cancelled(self) -> None:
        def f() -> object:yield 1;yield 2
        g=self.engine.instrument('GEN')(f)();next(g);g.close();self.engine.flush();self.assertEqual(e.history(self.root)[0]['status'],'CANCELLED')
    def test_async_generator_is_left_unchanged(self) -> None:
        async def f() -> object:yield 1
        self.assertIs(self.engine.instrument('ASYNCGEN')(f),f)
    def test_observed_peak_has_samples_and_valid_label(self) -> None:
        def f() -> int:
            payload=bytearray(8*1024*1024);time.sleep(.055);return len(payload)
        self.assertEqual(self.engine.instrument('RAM')(f)(),8*1024*1024);self.engine.flush();r=e.history(self.root)[0];self.assertGreater(r['sampling_points'],0);self.assertGreaterEqual(r['observed_peak_rss_mb'],r['rss_start_mb']);self.assertIn('NOT_OS_ABSOLUTE_PEAK',r['peak_scope'])
    def test_overlap_is_not_exclusive_memory(self) -> None:
        gate=threading.Barrier(2)
        def f() -> None:gate.wait(2);time.sleep(.02)
        wrapped=self.engine.instrument('OVERLAP')(f);threads=[threading.Thread(target=wrapped) for _ in range(2)]
        for t in threads:t.start()
        for t in threads:t.join(3)
        self.engine.flush();rows=e.history(self.root);self.assertEqual(len(rows),2);self.assertTrue(all(r['overlapped'] and r['metric_scope']=='PROCESS_SHARED' for r in rows));self.assertEqual(e.recommend(self.cfg,rows,HOST)['exclusive_success_rows'],0)
    def test_cpu_percent_reset_api_not_used(self) -> None:
        sampler=e.ProcessSampler(interval=.01)
        if sampler.proc is None:self.skipTest('psutil unavailable')
        with patch.object(sampler.proc,'cpu_percent',side_effect=AssertionError('shared reset')):
            sampler.begin('x');time.sleep(.02);row=sampler.end('x');sampler.close()
        self.assertIsNotNone(row['process_cpu_s'])
    def test_multithread_records_and_microbatch(self) -> None:
        threads=[threading.Thread(target=lambda:[self.engine.record(self.row()) for _ in range(25)]) for _ in range(4)]
        for t in threads:t.start()
        for t in threads:t.join(5)
        self.engine.flush();self.assertEqual(len(e.history(self.root)),100);self.assertLess(len(list((self.root/'spool').glob('*.jsonl'))),100)
    def test_state_root_not_business_folder(self) -> None:
        folder=self.home/'source';folder.mkdir();(folder/'engine.py').write_text('x=1');before=list(folder.iterdir())
        t=e.TelemetryEngine({'state_root':str(folder)});t.record(self.row(),True);self.assertEqual(t.buffer[0]['status'],'SUCCESS');self.assertEqual(list(folder.iterdir()),before)
    def test_buffer_storage_failure_keeps_original_events(self) -> None:
        with patch.object(e,'atomic',side_effect=OSError('disk')):self.engine.record(self.row(),True)
        self.assertEqual(len(self.engine.buffer),1);self.assertEqual(self.engine.flush()['status'],'SPOOLED_JSONL');self.assertEqual(len(e.history(self.root)),1)
    def test_storage_capacity_pauses_without_deleting(self) -> None:
        self.engine.record(self.row(),True);before=list((self.root/'spool').glob('*.jsonl'))
        with patch.object(e,'MAX_SPOOL_BYTES',1):self.engine.record(self.row(),True)
        self.assertEqual(len(self.engine.buffer),1);self.assertTrue(all(p.exists() for p in before))
    def test_history_ignores_torn_json_and_deduplicates(self) -> None:
        e.ensure_root(self.root);p=self.root/'spool';p.mkdir();row=self.row();(p/'x.jsonl').write_bytes(b'bad\n'+e.encoded(row)+b'\n'+e.encoded(row)+b'\n{"torn"');self.assertEqual(len(e.history(self.root)),1)
    def test_history_reads_sealed_segments_and_bounds_rows(self) -> None:
        e.ensure_root(self.root);p=self.root/'sealed';p.mkdir();(p/'x.jsonl').write_bytes(b'\n'.join(e.encoded(r) for r in self.rows(20))+b'\n');self.assertEqual(len(e.history(self.root,5)),5)
    def test_private_fields_and_nan_rejected(self) -> None:
        for row in (self.row(arguments=['secret']),self.row(duration_ms=float('nan')),self.row(observed_peak_rss_mb=-1),self.row(started_utc='yesterday')):
            with self.subTest(row=row):
                with self.assertRaises(ValueError):e.validate_event(row)
    def test_cold_start_one_slot(self) -> None:
        self.assertEqual(e.recommend(self.cfg,[],HOST)['parallel_slots'],1)
    def test_high_load_depressures(self) -> None:
        cfg={**self.cfg,'allow_scale_up':True};p=e.recommend(cfg,self.rows(),{**HOST,'cpu_pct':90});self.assertEqual(p['parallel_slots'],1);self.assertIn('HIGH_LOAD_DE_PRESSURE',p['reasons'])
    def test_ram_exhaustion_defers_dispatch(self) -> None:
        cfg={**self.cfg,'jobs':[self.job()]}
        with patch.object(e,'resources',return_value={**HOST,'available_mb':100}):r=e.dispatch_jobs(cfg,quiet=True)
        self.assertEqual(r['status'],'HELD_RESOURCE');self.assertEqual(r['peak_children'],0)
    def test_missing_probe_does_not_scale_up(self) -> None:
        p=e.recommend({**self.cfg,'allow_scale_up':True},self.rows(),{'status':'UNAVAILABLE','physical_cpus':99});self.assertEqual(p['parallel_slots'],1)
    def test_warm_profile_bounded_by_physical_cpu(self) -> None:
        p=e.recommend({**self.cfg,'allow_scale_up':True},self.rows(),{**HOST,'physical_cpus':4});self.assertEqual(p['parallel_slots'],2);self.assertFalse(p['native_acceptance'])
    def test_scale_up_requires_each_action_history(self) -> None:
        jobs=[self.job('A'),self.job('B')];cfg={**self.cfg,'jobs':jobs,'allow_scale_up':True};rows=self.rows(25,'A',command_sha256=e.validate_job(jobs[0])['command_sha256']);self.assertEqual(e.recommend(cfg,rows,HOST)['parallel_slots'],1)
    def test_changed_code_epoch_resets_warmup(self) -> None:
        rows=self.rows(25,code_sha256='old')+[self.row(code_sha256='new')];p=e.recommend({**self.cfg,'allow_scale_up':True},rows,HOST);self.assertEqual(p['exclusive_success_rows'],1);self.assertEqual(p['parallel_slots'],1)
    def test_changed_command_not_reused(self) -> None:
        job=self.job();cfg={**self.cfg,'jobs':[job],'allow_scale_up':True};rows=self.rows(25,command_sha256='stale');self.assertEqual(e.recommend(cfg,rows,HOST)['exclusive_success_rows'],0)
    def test_rare_heavy_action_not_hidden_by_global_p95(self) -> None:
        rows=self.rows(100,'LIGHT',observed_peak_rss_mb=64)+self.rows(2,'HEAVY',observed_peak_rss_mb=3000);p=e.recommend(self.cfg,rows,HOST);self.assertEqual(p['p95_peak_rss_mb'],3000)
    def test_profile_cooldown_limits_upward_step(self) -> None:
        self.engine.record(self.row(),True)
        with patch.object(e,'resources',return_value=HOST):first=e.tune(self.cfg)
        with patch.object(e,'recommend',return_value={**first,'parallel_slots':6}),patch.object(e,'model_advice',return_value={}):second=e.tune(self.cfg)
        self.assertEqual(second['parallel_slots'],first['parallel_slots']);self.assertTrue((self.root/'profile_backups').exists())
    def test_missing_models_are_explicit(self) -> None:
        with patch.object(e,'optional',return_value=None):r=e.model_advice(self.rows(90))
        self.assertEqual(r['river']['status'],'MISSING_OPTIONAL_LIBRARY');self.assertEqual(r['lightgbm']['status'],'MISSING_OPTIONAL_LIBRARY')
    def test_river_adapter_learns_per_event(self) -> None:
        learned=[]
        class Model:
            def predict_one(self,x: dict) -> float:return 1.
            def learn_one(self,x: dict,y: float) -> None:learned.append((x,y))
        def module(name: str) -> object:return SimpleNamespace(LinearRegression=Model) if name=='river.linear_model' else None
        with patch.object(e,'optional',side_effect=module):r=e.model_advice(self.rows(25))
        self.assertEqual(len(learned),25);self.assertEqual(r['river']['status'],'ONLINE_REPLAY_CANDIDATE')
    def test_lightgbm_adapter_is_cpu_limited_and_chronological(self) -> None:
        used={}
        class Model:
            def __init__(self,**kwargs: object) -> None:used.update(kwargs)
            def fit(self,x: list,y: list) -> None:used['train']=len(y)
            def predict(self,x: list) -> list:return [100.]*len(x)
        with patch.object(e,'optional',side_effect=lambda n:SimpleNamespace(LGBMRegressor=Model) if n=='lightgbm' else None):r=e.model_advice(self.rows(100))
        self.assertEqual(used['device_type'],'cpu');self.assertEqual(used['n_jobs'],2);self.assertEqual(r['lightgbm']['train_rows'],80);self.assertEqual(r['lightgbm']['test_rows'],20);self.assertEqual(r['lightgbm']['status'],'REJECTED_NOT_BETTER')
    def test_prediction_coverage_mismatch_rejected(self) -> None:
        class Model:
            def __init__(self,**kwargs: object) -> None:pass
            def fit(self,*args: object) -> None:pass
            def predict(self,x: list) -> list:return [1.]
        with patch.object(e,'optional',side_effect=lambda n:SimpleNamespace(LGBMRegressor=Model) if n=='lightgbm' else None):r=e.model_advice(self.rows(100))
        self.assertEqual(r['lightgbm']['status'],'ADAPTER_ERROR')
    def test_models_separate_action_and_code_epoch(self) -> None:
        with patch.object(e,'optional',return_value=None):r=e.model_advice(self.rows(25,'A')+self.rows(25,'B'))
        self.assertEqual(r['scope'],'PER_ACTION_AND_CODE_EPOCH');self.assertEqual(len(r['actions']),2)
    def test_missing_warehouse_libraries_preserve_spool(self) -> None:
        self.engine.record(self.row(),True);before=list((self.root/'spool').glob('*.jsonl'))
        with patch.object(e,'optional',return_value=None):r=e.export_parquet(self.cfg)
        self.assertEqual(r['status'],'PENDING_LIBRARIES');self.assertTrue(all(p.exists() for p in before))
    def fake_warehouse(self,fail_index: bool=False) -> tuple[object,object,list]:
        calls=[]
        class Series:
            def __init__(self,values: list) -> None:self.values=values
            def to_list(self) -> list:return self.values
        class Frame:
            def __init__(self,rows: list,schema_overrides: dict | None=None) -> None:self.rows=rows;self.height=len(rows)
            def write_parquet(self,path: Path,compression: str) -> None:
                calls.append(('write_contract',compression));path.write_bytes(e.encoded(self.rows))
            def __getitem__(self,key: str) -> object:return Series([r[key] for r in self.rows])
        class Connection:
            def __enter__(self) -> object:return self
            def __exit__(self,*args: object) -> None:pass
            def execute(self,query: str,params: list | None=None) -> object:
                calls.append(('sql',query,params))
                if fail_index and query.startswith('INSERT'):raise OSError('index fault')
                return self
        pl=SimpleNamespace(DataFrame=Frame,read_parquet=lambda p:Frame(json.loads(p.read_bytes())),Float64='F64',Int64='I64');duck=SimpleNamespace(connect=lambda p:Connection());return pl,duck,calls
    def test_warehouse_adapter_contract_zstd_and_parameter_sql(self) -> None:
        self.engine.record(self.row(),True);pl,duck,calls=self.fake_warehouse()
        with patch.object(e,'optional',side_effect=lambda n:pl if n=='polars' else duck):r=e.export_parquet(self.cfg)
        self.assertEqual(r['status'],'EXPORTED');self.assertIn(('write_contract','zstd'),calls);self.assertTrue(any(c[0]=='sql' and c[2] is not None for c in calls));self.assertEqual(len(e.history(self.root)),1)
    def test_export_crash_after_parquet_can_resume_without_duplicate(self) -> None:
        self.engine.record(self.row(),True);pl,duck,_=self.fake_warehouse(True)
        with patch.object(e,'optional',side_effect=lambda n:pl if n=='polars' else duck):self.assertEqual(e.export_parquet(self.cfg)['status'],'DEGRADED')
        pl,duck,_=self.fake_warehouse(False)
        with patch.object(e,'optional',side_effect=lambda n:pl if n=='polars' else duck):self.assertEqual(e.export_parquet(self.cfg)['status'],'EXPORTED')
        self.assertEqual(len(list((self.root/'parquet').rglob('*.parquet'))),1);self.assertEqual(len(e.history(self.root)),1)
    def test_child_rc_preserved(self) -> None:
        r=e.run_job(self.cfg,self.job(code='raise SystemExit(7)'),quiet=True);self.assertEqual(r['exit_code'],7);self.assertEqual(r['status'],'FAILED')
    def test_child_stdout_is_not_polluted(self) -> None:
        p=subprocess.run([sys.executable,str(SOURCE),'--state',str(self.root),'run','--',sys.executable,'-c','print(\'{"answer":42}\')'],capture_output=True,text=True,timeout=10);self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(json.loads(p.stdout),{'answer':42})
    def test_run_storage_failure_preserves_child_return_code(self) -> None:
        source=self.home/'business';source.mkdir();(source/'keep.txt').write_text('keep');cfg={**self.cfg,'state_root':str(source)};r=e.run_job(cfg,self.job(code='pass'),quiet=True);self.assertEqual(r['exit_code'],0);self.assertEqual(r['telemetry_storage'],'UNAVAILABLE_FAIL_OPEN');self.assertEqual([p.name for p in source.iterdir()],['keep.txt'])
    def test_timeout_only_terminates_owned_child(self) -> None:
        r=e.run_job(self.cfg,self.job(code='import time;time.sleep(3)'),timeout=.05,quiet=True);self.assertTrue(r['timeout']);self.assertEqual(r['status'],'TIMEOUT')
    def test_invalid_timeout_refused_before_launch(self) -> None:
        with patch.object(e.subprocess,'Popen',side_effect=AssertionError('started')):
            with self.assertRaises(ValueError):e.run_job(self.cfg,self.job(),timeout=-1)
    def test_command_and_source_sha_drift_refused(self) -> None:
        job=self.job(command_sha256='wrong')
        with self.assertRaisesRegex(ValueError,'COMMAND_DRIFT'):e.validate_job(job)
        p=self.home/'source.py';p.write_text('pass');job=self.job(source_file=str(p),source_sha256='wrong')
        with self.assertRaisesRegex(ValueError,'SOURCE_DRIFT'):e.validate_job(job)
    def test_raw_braced_arguments_are_not_changed(self) -> None:
        target=self.home/'value.txt';code=f'from pathlib import Path;Path({str(target)!r}).write_text("{{batch_size}}")';r=e.run_job(self.cfg,self.job(code=code),batch=64,quiet=True);self.assertFalse(r['batch_applied']);self.assertEqual(target.read_text(),'{batch_size}')
    def test_explicit_batch_placeholder_is_applied(self) -> None:
        target=self.home/'batch.txt';code=f'import sys;from pathlib import Path;Path({str(target)!r}).write_text(sys.argv[1])';job=self.job(code=code,batch_parameter_enabled=True);job['argv'].append('{batch_size}');r=e.run_job(self.cfg,job,batch=64,quiet=True);self.assertTrue(r['batch_applied']);self.assertEqual(target.read_text(),'64')
    def test_three_flows_have_distinct_process_ids(self) -> None:
        jobs=[self.job('A'),self.job('B'),self.job('C')];cfg={**self.cfg,'jobs':jobs,'allow_scale_up':True};e.ensure_root(self.root)
        rows=[]
        for job in jobs:rows+=self.rows(25,job['id'],command_sha256=e.validate_job(job)['command_sha256'])
        e.atomic(self.root/'profile.json',e.encoded({'schema':e.SCHEMA,'parallel_slots':3,'batch_size':8,'created_epoch':time.time()}))
        with patch.object(e,'history',return_value=rows),patch.object(e,'resources',return_value=HOST):r=e.run_three_independent_flows(cfg,['A','B','C'],True)
        self.assertEqual(r['status'],'PASS',r);self.assertEqual(len(set(r['independent_pids'])),3);self.assertEqual(r['peak_children'],3)
    def test_failed_flow_does_not_block_independent_flow(self) -> None:
        jobs=[self.job('A',code='raise SystemExit(1)'),self.job('B'),self.job('C',depends_on=['A'])]
        with patch.object(e,'resources',return_value=HOST):r=e.dispatch_jobs({**self.cfg,'jobs':jobs},quiet=True)
        self.assertEqual(r['jobs']['B']['status'],'SUCCESS');self.assertEqual(r['jobs']['C']['status'],'SKIPPED_DEPENDENCY')
    def test_dependency_cycle_does_not_execute(self) -> None:
        jobs=[self.job('A',depends_on=['B']),self.job('B',depends_on=['A'])]
        with patch.object(e,'resources',return_value=HOST),patch.object(e,'run_job',side_effect=AssertionError('cycle executed')):r=e.dispatch_jobs({**self.cfg,'jobs':jobs},quiet=True)
        self.assertTrue(all(v['status']=='BLOCKED_CYCLE' for v in r['jobs'].values()))
    def test_exclusive_resource_lock_blocks_collision(self) -> None:
        e.ensure_root(self.root);path=self.root/'leases'/(e.sha(b'DB')+'.lock')
        with e.file_lock(path):
            with self.assertRaises((BlockingIOError,PermissionError)):e.run_job(self.cfg,self.job(exclusive_resources=['DB']),quiet=True)
    def test_daemon_singleton_and_minimum_interval(self) -> None:
        e.ensure_root(self.root)
        with self.assertRaises(ValueError):e.daemon(self.cfg,1,True)
        with e.file_lock(self.root/'daemon.lock'):
            with self.assertRaises((BlockingIOError,PermissionError)):e.daemon(self.cfg,60,True)
    def test_maintenance_cooldown_prevents_repeated_model_work(self) -> None:
        self.engine.record(self.row(),True)
        with patch.object(e,'resources',return_value=HOST):e.maintain(self.cfg)
        with patch.object(e,'model_advice',side_effect=AssertionError('retrained')):self.assertEqual(e.maintain(self.cfg)['status'],'COOLDOWN')
    def test_hook_plan_is_readonly_and_owner_scoped(self) -> None:
        root=self.home/'project';root.mkdir();p=root/'VCGC_Launch.py';p.write_text('"""keep doc"""\n# [AST-ANCHOR: KEEP]\ndef main(argv=None):\n    return 0\n');(root/'start.ps1').write_text('python main.py');e.atomic(root/'panorama.manifest.json',e.encoded({'items':[{'path':'VCGC_Launch.py','system':'VCGC'},{'path':'start.ps1','system':'VDF'}]}));before={p.name:p.read_bytes() for p in root.iterdir()};r=e.hook_plan(root,self.home/'plan');self.assertEqual(r['source_changes'],0);self.assertEqual(r['scope_authority'],'MANIFEST');self.assertEqual(before,{p.name:p.read_bytes() for p in root.iterdir()});self.assertTrue(any(h['owner']=='VDF' for h in r['hooks']))
    def test_hook_missing_registered_file_keeps_denominator(self) -> None:
        root=self.home/'project';root.mkdir();e.atomic(root/'panorama.manifest.json',e.encoded({'include_files':['missing.py']}));r=e.hook_plan(root,self.home/'plan');self.assertEqual((r['expected'],r['scanned']),(1,0));self.assertEqual(r['issues'][0]['reason'],'REGISTERED_MISSING')
    def test_hook_manifest_traversal_and_overlap_refused(self) -> None:
        root=self.home/'project';root.mkdir();e.atomic(root/'panorama.manifest.json',e.encoded({'include_files':['../outside.py']}))
        with self.assertRaises(ValueError):e.hook_plan(root,self.home/'plan')
        with self.assertRaises(ValueError):e.hook_plan(root,root/'plan')
    def test_hook_plan_skips_telemetry_self(self) -> None:
        root=self.home/'project';root.mkdir();(root/SOURCE.name).write_bytes(SOURCE.read_bytes());r=e.hook_plan(root,self.home/'plan');self.assertEqual(r['hooks'],[])
    def test_observer_wraps_functions_and_descriptors_without_rewrite(self) -> None:
        source=self.home/'launcher.py';source.write_text('class M:\n    @staticmethod\n    def run_static(x):return x+1\n    @classmethod\n    def run_class(cls,x):return x+2\ndef main(argv=None):\n    return M.run_static(1)+M.run_class(1)\n');before=source.read_bytes();result=e.observe_python(self.cfg,source,[]);self.assertEqual(result,5);self.assertEqual(source.read_bytes(),before);rows=e.history(self.root);self.assertEqual(len(rows),3)
    def test_observer_preserves_systemexit_and_sysargv(self) -> None:
        source=self.home/'launcher.py';source.write_text('def main():\n    raise SystemExit(7)\n');old=sys.argv
        with self.assertRaises(SystemExit) as value:e.observe_python(self.cfg,source,['--original'])
        self.assertEqual(value.exception.code,7);self.assertIs(sys.argv,old)
    def test_observer_sha_mismatch_refused_before_import(self) -> None:
        source=self.home/'launcher.py';marker=self.home/'imported';source.write_text(f'from pathlib import Path\nPath({str(marker)!r}).touch()\ndef main():pass\n')
        with self.assertRaises(ValueError):e.observe_python(self.cfg,source,[],expected_sha256='bad')
        self.assertFalse(marker.exists())
    def test_configuration_types_and_resource_caps(self) -> None:
        for change in ({'max_slots':True},{'max_slots':7},{'thread_cap':3},{'allow_scale_up':'yes'},{'sample_seconds':0}):
            with self.subTest(change=change):
                with self.assertRaises(ValueError):e.validate_config(change)
    def test_cli_init_and_daemon_once(self) -> None:
        cfg=self.home/'config.json';p=subprocess.run([sys.executable,str(SOURCE),'--config',str(cfg),'--state',str(self.root),'init'],capture_output=True,text=True,timeout=5);self.assertEqual(p.returncode,0,p.stderr);self.assertTrue(cfg.exists());p=subprocess.run([sys.executable,str(SOURCE),'--config',str(cfg),'daemon','--once'],capture_output=True,text=True,timeout=5);self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(json.loads(p.stdout)['status'],'PROFILE_UPDATED')


    def test_sampler_start_failure_cannot_mask_business(self) -> None:
        with patch.object(e.threading.Thread,'start',side_effect=RuntimeError('thread quota')):self.assertEqual(self.engine.instrument('A')(lambda:42)(),42)
        self.assertEqual(self.engine.sampler.active,{})
    def test_child_sensor_failure_still_waits_and_returns_original_rc(self) -> None:
        with patch.object(e,'ProcessSampler',side_effect=RuntimeError('sensor')):r=e.run_job(self.cfg,self.job(code='raise SystemExit(6)'),quiet=True)
        self.assertEqual(r['exit_code'],6)
    def test_metaclass_is_not_runtime_patched(self) -> None:
        p=self.home/'meta.py';p.write_text('class Meta(type):\n    def __setattr__(cls,n,v):raise RuntimeError("do not patch")\nclass M(metaclass=Meta):\n    @staticmethod\n    def run():return 3\ndef main():return M.run()\n');self.assertEqual(e.observe_python(self.cfg,p),3)
    def test_child_metadata_config_contains_no_business_argv(self) -> None:
        env=e.child_env({**self.cfg,'jobs':[self.job(code='private-business-args')]},8);cfg=e.read_json(Path(env['VIA_TELEMETRY_CONFIG']));self.assertEqual(cfg['state_root'],self.cfg['state_root']);self.assertEqual(cfg['jobs'],[]);self.assertNotIn('private-business-args',json.dumps(cfg))
    def test_process_identity_change_clears_inherited_pending_rows(self) -> None:
        self.engine.buffer=[self.row()];self.engine.owner_pid=-1;self.engine._own_process();self.assertEqual(self.engine.buffer,[]);self.assertEqual(self.engine.owner_pid,os.getpid())


    def test_dispatch_uses_persisted_hysteresis_cap(self) -> None:
        e.ensure_root(self.root);e.atomic(self.root/'profile.json',e.encoded({'schema':e.SCHEMA,'parallel_slots':2,'batch_size':8}))
        with patch.object(e,'resources',return_value=HOST):r=e.dispatch_profile({**self.cfg,'allow_scale_up':True},self.rows(25))
        self.assertEqual(r['parallel_slots'],2);self.assertEqual(r['applied_profile'],'PERSISTED_PROFILE_AND_LIVE_GUARD')
    def test_dispatch_without_profile_and_corrupt_profile_are_serial(self) -> None:
        cfg={**self.cfg,'allow_scale_up':True}
        with patch.object(e,'resources',return_value=HOST):self.assertEqual(e.dispatch_profile(cfg,self.rows(25))['parallel_slots'],1)
        e.ensure_root(self.root);e.atomic(self.root/'profile.json',e.encoded({'schema':e.SCHEMA,'parallel_slots':False,'batch_size':8}))
        with patch.object(e,'resources',return_value=HOST):self.assertEqual(e.dispatch_profile(cfg,self.rows(25))['parallel_slots'],1)


    def test_accepted_lightgbm_forecast_is_advisory(self) -> None:
        class Model:
            def __init__(self,**kwargs: object) -> None:pass
            def fit(self,*args: object) -> None:pass
            def predict(self,x: list) -> list:return [200.]*len(x)
        rows=self.rows(80,duration_ms=100.)+self.rows(20,duration_ms=200.)
        with patch.object(e,'optional',side_effect=lambda n:SimpleNamespace(LGBMRegressor=Model) if n=='lightgbm' else None):r=e.model_advice(rows)
        self.assertEqual(r['lightgbm']['status'],'HOLDOUT_BETTER_CANDIDATE');self.assertEqual(r['lightgbm']['predicted_reference_duration_ms'],200.);self.assertIn('advisory',r['lightgbm']['forecast_context'])


    def test_microbatch_is_atomic_and_separated_by_utc_month(self) -> None:
        self.engine.record(self.row(started_utc='2026-10-31T23:59:59+00:00'));self.engine.record(self.row(started_utc='2026-11-01T00:00:01+00:00'));self.engine.flush();files=list((self.root/'spool').glob('*.jsonl'));self.assertEqual(len(files),2);self.assertTrue(any('_2026-10' in p.name for p in files));self.assertTrue(any('_2026-11' in p.name for p in files));self.assertEqual(len(e.history(self.root)),2)
    def test_atomic_publication_failure_leaves_events_buffered(self) -> None:
        e.ensure_root(self.root)
        with patch.object(e,'atomic',side_effect=OSError('publication')):self.engine.record(self.row(),True)
        self.assertEqual(list((self.root/'spool').glob('*.jsonl')),[]);self.assertEqual(len(self.engine.buffer),1)

if __name__=='__main__':
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests));sys.stderr.write(stream.getvalue());sys.stdout.write(json.dumps({'passed':result.wasSuccessful(),'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped),'scope':'Linux real psutil/subprocess/JSONL; River/LightGBM/warehouse adapters mocked; Windows/native backends pending'})+'\n');raise SystemExit(0 if result.wasSuccessful() else 2)
