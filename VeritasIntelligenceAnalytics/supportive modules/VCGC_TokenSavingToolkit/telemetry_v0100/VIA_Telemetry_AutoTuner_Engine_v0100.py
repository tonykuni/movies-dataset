#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE]
"""VIA 獨立遙測／安全自調校引擎：只量測動作與資源，不自動重寫業務程式。"""
from __future__ import annotations
import argparse
import ast
import asyncio
import atexit
import collections
import contextlib
import copy
import datetime as dt
import functools
import hashlib
import html
import importlib
import importlib.util
import inspect
import io
import json
import math
import marshal
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import tokenize
import uuid
from typing import Any,Callable,Iterator

# [AST-ANCHOR: PARAMETERS]
VERSION='v0100'
SCHEMA='VIA.TelemetryAutoTuner.v1'
OWNER='VCGC'
DEFAULT_ROOT=Path(os.environ.get('LOCALAPPDATA',tempfile.gettempdir()))/'VIA'/'TelemetryAutoTuner'
DEFAULT_SAMPLE_SECONDS=.10
DEFAULT_BATCH_ROWS=32
DEFAULT_FLUSH_SECONDS=2.0
DEFAULT_THREAD_CAP=2
MAX_SLOTS=6
MAX_EVENT_BYTES=4096
MAX_JSON_BYTES=8*1024*1024
MAX_SOURCE_BYTES=2*1024*1024
MAX_SPOOL_BYTES=64*1024*1024
MAX_HISTORY_EVENTS=4000
MAX_BUFFER_ROWS=512
MAX_HOOK_FILES=5000
MIN_HISTORY=20
MIN_LGB_ROWS=80
MODEL_ROWS=1000
TUNE_COOLDOWN_SECONDS=60
TAIPEI_UTC_HOURS=8
LGB_HOLDOUT_FRACTION=.20
MIN_MODEL_GAIN=.05
MAX_FORECAST_LOG=30
PROFILE_BACKUP_VERSIONS=5
LGB_PARAMS={'n_estimators':40,'max_depth':4,'num_leaves':15,'min_child_samples':10,'n_jobs':DEFAULT_THREAD_CAP,'device_type':'cpu','verbosity':-1,'random_state':0,'deterministic':True,'force_col_wise':True}
THREAD_ENV=('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','POLARS_MAX_THREADS','NUMEXPR_NUM_THREADS')
ACCEL_PIN={'version':'v1141','sha256':'ddcb5460bf64b0d8d773a8878cca1b4e642eac977f2d7aa2b0e267745d1ecea5'}
SKIP_DIRS={'.git','__pycache__','.venv','node_modules','via_database','.sdd_bak','.sdd_tmp','_archive'}
ACTION_PREFIXES=('start','boot','run','execute','dispatch','collect','sync','schedule','launch','main')
FEATURES=('units','batch','concurrency','hour_sin','hour_cos')
OPTIONAL_LIBS=('psutil','polars','duckdb','river','lightgbm','optuna','torch','onnxruntime','scipy','ortools')
CONFIG_DEFAULTS={'schema':SCHEMA,'state_root':str(DEFAULT_ROOT),'sample_seconds':DEFAULT_SAMPLE_SECONDS,'batch_rows':DEFAULT_BATCH_ROWS,'flush_seconds':DEFAULT_FLUSH_SECONDS,'thread_cap':DEFAULT_THREAD_CAP,'max_slots':MAX_SLOTS,'allow_scale_up':False,'reserve_ram_mb':1536,'cpu_ceiling':75.0,'batch_min':8,'batch_max':4096,'target_batch_ms':2000,'auto_tune':True,'jobs':[]}
_LOCK_LOCAL=threading.local()
_SINGLETON=None
_SINGLETON_LOCK=threading.Lock()


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def encoded(value: Any) -> bytes:
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def atomic(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_symlink() or any(p.is_symlink() for p in path.parents):raise ValueError('OUTPUT_LINK_REFUSED')
    temp=path.with_name('.'+path.name+'.'+uuid.uuid4().hex+'.sdd_tmp')
    try:
        with temp.open('xb') as handle:handle.write(raw);handle.flush();os.fsync(handle.fileno())
        os.replace(temp,path)
    finally:
        with contextlib.suppress(FileNotFoundError):temp.unlink()


def read_json(path: Path) -> Any:
    if path.is_symlink() or path.stat().st_size>MAX_JSON_BYTES:raise ValueError('JSON_FILE_BOUNDARY')
    return json.loads(path.read_bytes())


@contextlib.contextmanager
def file_lock(path: Path) -> Iterator[None]:
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_symlink():raise ValueError('LOCK_LINK_REFUSED')
    with path.open('a+b') as handle:
        if os.name=='nt':
            import msvcrt
            handle.seek(0,2)
            if handle.tell()==0:handle.write(b'0');handle.flush()
            handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
            try:yield
            finally:handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
            try:yield
            finally:fcntl.flock(handle,fcntl.LOCK_UN)


def safe_id(value: str) -> str:
    if isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9_.:-]{1,120}',value):return value
    return 'id_'+sha(str(value).encode())[:20]


def validate_config(value: dict | None = None) -> dict:
    if value is not None and not isinstance(value,dict):raise ValueError('CONFIG_OBJECT')
    cfg={**CONFIG_DEFAULTS,**(value or {})}
    if cfg['schema']!=SCHEMA:raise ValueError('CONFIG_SCHEMA')
    for name in ('max_slots','thread_cap','batch_rows','reserve_ram_mb','batch_min','batch_max','target_batch_ms'):
        if type(cfg[name]) is not int or cfg[name]<1:raise ValueError('CONFIG_POSITIVE_INT:'+name)
    if cfg['max_slots']>MAX_SLOTS or cfg['thread_cap']>DEFAULT_THREAD_CAP or cfg['batch_rows']>MAX_BUFFER_ROWS:raise ValueError('CONFIG_RESOURCE_CAP')
    for name in ('allow_scale_up','auto_tune'):
        if type(cfg[name]) is not bool:raise ValueError('CONFIG_BOOL:'+name)
    for name in ('sample_seconds','flush_seconds'):
        if isinstance(cfg[name],bool) or not isinstance(cfg[name],(float,int)) or not math.isfinite(cfg[name]) or cfg[name]<.01:raise ValueError('CONFIG_INTERVAL:'+name)
    if not 10<=cfg['cpu_ceiling']<=95 or cfg['batch_min']>cfg['batch_max']:raise ValueError('CONFIG_LIMITS')
    if not isinstance(cfg['jobs'],list):raise ValueError('CONFIG_JOBS')
    if not isinstance(cfg['state_root'],str) or not cfg['state_root']:raise ValueError('CONFIG_STATE')
    cfg['state_root']=str(Path(cfg['state_root']).expanduser().resolve())
    return cfg


def ensure_root(root: Path) -> None:
    if root.is_symlink():raise ValueError('STATE_LINK_REFUSED')
    marker=root/'.telemetry_owner.json'
    if marker.exists():
        if read_json(marker).get('schema')!=SCHEMA:raise ValueError('STATE_OWNER_MISMATCH')
        return
    if root.exists() and any(p.name!='.init.lock' for p in root.iterdir()):raise ValueError('STATE_ROOT_NOT_DEDICATED')
    root.mkdir(parents=True,exist_ok=True)
    with file_lock(root/'.init.lock'):
        marker=root/'.telemetry_owner.json'
        if marker.exists():
            if read_json(marker).get('schema')!=SCHEMA:raise ValueError('STATE_OWNER_MISMATCH')
        else:
            if any(p.name!='.init.lock' for p in root.iterdir()):raise ValueError('STATE_ROOT_NOT_DEDICATED')
            atomic(marker,encoded({'schema':SCHEMA,'owner':OWNER}))


def optional(name: str) -> Any:
    try:
        with contextlib.redirect_stdout(sys.stderr):return importlib.import_module(name)
    except (ImportError,OSError,RuntimeError):return None


def accel_env(project_root: Path | None = None) -> dict:
    """本層配額先行；鎖定加速器缺少時不影響被觀測動作。"""
    for key in THREAD_ENV:
        old=os.environ.get(key,'')
        os.environ[key]=str(min(DEFAULT_THREAD_CAP,int(old))) if old.isdigit() and int(old)>0 else str(DEFAULT_THREAD_CAP)
    result={'thread_cap':DEFAULT_THREAD_CAP,'locked_accelerator':False,'backend':'stdlib_telemetry'}
    if project_root is None:return result
    try:
        root=project_root.resolve();book_path=root/'VeritasIntelligenceAnalytics/supportive modules/registry/VIA_ToolVersion_Lock_v0100.json'
        if not book_path.exists():book_path=root/'supportive modules/registry/VIA_ToolVersion_Lock_v0100.json'
        pin=read_json(book_path)['accelerator']
        if any(pin.get(k)!=v for k,v in ACCEL_PIN.items()):raise ValueError('ACCEL_PIN')
        path=(root/pin['path']).resolve()
        if not path.is_file() and pin['path'].startswith('VeritasIntelligenceAnalytics/'):path=(root/Path(pin['path']).relative_to('VeritasIntelligenceAnalytics')).resolve()
        if not path.is_relative_to(root) or path.is_symlink() or sha(path.read_bytes())!=ACCEL_PIN['sha256']:raise ValueError('ACCEL_SHA')
        spec=importlib.util.spec_from_file_location('_via_telemetry_accel_'+sha(str(path).encode())[:12],path);module=importlib.util.module_from_spec(spec)
        with contextlib.redirect_stdout(sys.stderr):spec.loader.exec_module(module);budget=module.thread_budget('balanced')
        if type(budget) is not int or budget<1:raise ValueError('ACCEL_API')
        result.update(locked_accelerator=True,version=pin['version'],sha256=pin['sha256'],thread_cap=min(DEFAULT_THREAD_CAP,budget))
    except (OSError,ValueError,KeyError,AttributeError,ImportError,RuntimeError) as exc:result['reason']=type(exc).__name__
    return result


class ProcessSampler:
    """單一採樣執行緒；CPU 使用累積時間差，不重置共享 cpu_percent。"""
    def __init__(self, pid: int | None = None, interval: float = DEFAULT_SAMPLE_SECONDS, include_children: bool = False) -> None:
        self.pid=pid or os.getpid();self.interval=interval;self.psutil=optional('psutil');self.proc=None;self.active={};self.mutex=threading.Lock();self.stop=threading.Event();self.thread=None;self.include_children=include_children;self.cpu_seen={};self.io_seen={};self.snapshot_lock=threading.Lock()
        if self.psutil is not None:
            with contextlib.suppress(Exception):self.proc=self.psutil.Process(self.pid)
    def snapshot(self) -> dict:
        if self.proc is None:return {'rss_mb':None,'cpu_s':None,'read_bytes':None,'write_bytes':None}
        if self.include_children:
            with self.snapshot_lock:
                processes=[self.proc]
                with contextlib.suppress(Exception):processes+=self.proc.children(recursive=True)
                rss=0.;observed=False
                for proc in processes:
                    with contextlib.suppress(Exception):rss+=proc.memory_info().rss/(1024*1024);observed=True
                    with contextlib.suppress(Exception):
                        identity=(proc.pid,proc.create_time());cpu=proc.cpu_times();self.cpu_seen[identity]=max(self.cpu_seen.get(identity,0),float(cpu.user+cpu.system))
                    with contextlib.suppress(Exception):
                        identity=(proc.pid,proc.create_time());io_=proc.io_counters();self.io_seen[identity]=(int(io_.read_bytes),int(io_.write_bytes))
                return {'rss_mb':rss if observed else None,'cpu_s':sum(self.cpu_seen.values()) if self.cpu_seen else None,'read_bytes':sum(v[0] for v in self.io_seen.values()) if self.io_seen else None,'write_bytes':sum(v[1] for v in self.io_seen.values()) if self.io_seen else None}
        value={'rss_mb':None,'cpu_s':None,'read_bytes':None,'write_bytes':None}
        with contextlib.suppress(Exception):value['rss_mb']=self.proc.memory_info().rss/(1024*1024)
        with contextlib.suppress(Exception):
            cpu=self.proc.cpu_times();value['cpu_s']=float(cpu.user+cpu.system)
        with contextlib.suppress(Exception):
            io_=self.proc.io_counters();value['read_bytes']=int(io_.read_bytes);value['write_bytes']=int(io_.write_bytes)
        return value
    def begin(self, identifier: str) -> dict:
        sample=self.snapshot();state={'start':sample,'peak':sample['rss_mb'],'samples':0,'overlapped':False}
        with self.mutex:
            if self.active:
                state['overlapped']=True
                for old in self.active.values():old['overlapped']=True
            self.active[identifier]=state
            if self.thread is None:
                self.thread=threading.Thread(target=self.loop,name='VIA_TELEMETRY_SAMPLER',daemon=True)
                try:self.thread.start()
                except BaseException:self.thread=None;self.active.pop(identifier,None);raise
        return state
    def loop(self) -> None:
        while not self.stop.wait(self.interval):
            value=self.snapshot()['rss_mb']
            with self.mutex:
                for state in self.active.values():
                    state['samples']+=1
                    if value is not None:state['peak']=max(value,state['peak'] or 0)
    def end(self, identifier: str) -> dict:
        end=self.snapshot()
        with self.mutex:state=self.active.pop(identifier)
        before=state['start'];peak=max(v for v in (state['peak'],end['rss_mb']) if v is not None) if state['peak'] is not None or end['rss_mb'] is not None else None
        def delta(key: str) -> float | None:
            return max(0,end[key]-before[key]) if before[key] is not None and end[key] is not None else None
        return {'rss_start_mb':before['rss_mb'],'rss_end_mb':end['rss_mb'],'observed_peak_rss_mb':peak,'process_cpu_s':delta('cpu_s'),'io_read_bytes':delta('read_bytes'),'io_write_bytes':delta('write_bytes'),'sampling_points':state['samples'],'overlapped':state['overlapped'],'metric_scope':'OBSERVED_PROCESS_TREE' if self.include_children else 'PROCESS_SHARED' if state['overlapped'] else 'PROCESS','peak_scope':'OBSERVED_SAMPLES_NOT_OS_ABSOLUTE_PEAK','sensor':'psutil' if self.proc is not None else 'UNAVAILABLE'}
    def close(self) -> None:
        self.stop.set()
        if self.thread:self.thread.join(timeout=max(1,self.interval*2))


class TelemetryEngine:
    def __init__(self, config: dict | None = None) -> None:
        self.cfg=validate_config(config);self.root=Path(self.cfg['state_root']);self.buffer=[];self.mutex=threading.RLock();self.last_flush=time.monotonic();self.dropped=0;self.errors=collections.Counter();self.segment=uuid.uuid4().hex;self.sampler=None;self.session=uuid.uuid4().hex;self.last_tune=0.;self.river=None;self.owner_pid=os.getpid()
        # 不建立目錄、不啟動採樣、不訓練模型；import 與裝飾器宣告無檔案副作用。
    def _own_process(self) -> None:
        if self.owner_pid!=os.getpid():
            self.owner_pid=os.getpid();self.mutex=threading.RLock();self.buffer=[];self.sampler=None;self.segment=uuid.uuid4().hex;self.errors=collections.Counter()
    def record(self, event: dict, flush: bool = False) -> None:
        self._own_process()
        try:
            data=validate_event(event)
            with self.mutex:
                if len(self.buffer)>=MAX_BUFFER_ROWS:self.dropped+=1;return
                self.buffer.append(data)
                if flush or len(self.buffer)>=self.cfg['batch_rows'] or time.monotonic()-self.last_flush>=self.cfg['flush_seconds']:self.flush()
        except BaseException as exc:self.errors[type(exc).__name__]+=1
    def flush(self) -> dict:
        self._own_process()
        with self.mutex:
            if not self.buffer:return {'status':'EMPTY','rows':0,'dropped':self.dropped}
            try:
                ensure_root(self.root);folder=self.root/'spool';folder.mkdir(exist_ok=True)
                groups=collections.defaultdict(list)
                for row in self.buffer:groups[dt.datetime.fromisoformat(row['started_utc']).astimezone(dt.timezone.utc).strftime('%Y-%m')].append(row)
                total=sum(p.stat().st_size for base in (folder,self.root/'sealed') for p in base.glob('*.jsonl'))
                payloads={month:b''.join(encoded(r)+b'\n' for r in rows) for month,rows in groups.items()}
                if total+sum(len(raw) for raw in payloads.values())>MAX_SPOOL_BYTES:raise ValueError('SPOOL_FULL_PAUSE_NO_DELETE')
                for month,raw in payloads.items():
                    path=folder/(self.segment+'_'+month+'.jsonl')
                    with file_lock(folder/(path.stem+'.lock')):
                        if path.exists():
                            if sha(path.read_bytes())!=sha(raw):raise ValueError('SPOOL_SEGMENT_COLLISION')
                        else:atomic(path,raw)
                n=len(self.buffer);self.buffer=[];self.last_flush=time.monotonic();self.segment=uuid.uuid4().hex
                return {'status':'SPOOLED_JSONL','rows':n,'parquet':'PENDING_EXPORT','dropped':self.dropped}
            except BaseException as exc:self.errors[type(exc).__name__]+=1;return {'status':'BUFFERED_STORAGE_FAILURE','reason':type(exc).__name__,'rows':len(self.buffer),'dropped':self.dropped}
    def _start(self, action: str, system: str, units: int, batch: int, mode: str, code_sha256: str | None = None, func_name: str | None = None, module_name: str | None = None) -> dict:
        self._own_process()
        if self.sampler is None:
            with self.mutex:
                if self.sampler is None:self.sampler=ProcessSampler(interval=self.cfg['sample_seconds'])
        identifier=uuid.uuid4().hex;self.sampler.begin(identifier)
        return {'id':identifier,'action':safe_id(action),'system':safe_id(system),'units':max(1,int(units)),'batch':max(1,int(batch)),'mode':mode,'wall':time.perf_counter(),'thread_cpu':time.thread_time(),'started':utc_now(),'code_sha256':code_sha256,'func_name':func_name,'module_name':module_name}
    def _end(self, state: dict, status: str, error: str | None) -> None:
        metrics=self.sampler.end(state['id']);duration=max(0,(time.perf_counter()-state['wall'])*1000)
        event={'schema':SCHEMA,'event_id':state['id'],'action':state['action'],'system':state['system'],'started_utc':state['started'],'duration_ms':duration,'thread_cpu_s':max(0,time.thread_time()-state['thread_cpu']),'thread_scope':'ASYNC_THREAD_SHARED' if state['mode']=='async' else 'CALLING_THREAD','status':status,'error_type':error,'work_units':state['units'],'batch_size':state['batch'],'pid':os.getpid(),'concurrency':1,'mode':state['mode'],'code_sha256':state['code_sha256'],'func_name':state['func_name'],'module_name':state['module_name'],**metrics}
        cpu=event['process_cpu_s'];event['process_cpu_pct']=None if cpu is None else cpu/max(duration/1000,1e-9)*100;event['machine_cpu_pct']=None if cpu is None else event['process_cpu_pct']/max(1,os.cpu_count() or 1);self.record(event)
    def instrument(self, action: str, system: str = 'VCGC', units: int = 1, batch: int = 1) -> Callable:
        def decorate(fn: Callable) -> Callable:
            if getattr(fn,'__via_telemetered__',False):return fn
            if inspect.isasyncgenfunction(fn):return fn  # 不改 asend/athrow 契約；掛載計畫列 owner review。
            fingerprint=sha(marshal.dumps(fn.__code__)) if hasattr(fn,'__code__') else None
            if inspect.iscoroutinefunction(fn):
                @functools.wraps(fn)
                async def async_wrapper(*args: Any,**kwargs: Any) -> Any:
                    state=None;status='SUCCESS';error=None
                    try:
                        with contextlib.suppress(BaseException):state=self._start(action,system,units,batch,'async',fingerprint,safe_id(fn.__qualname__),safe_id(fn.__module__))
                        return await fn(*args,**kwargs)
                    except BaseException as exc:status='CANCELLED' if isinstance(exc,(asyncio.CancelledError,KeyboardInterrupt,GeneratorExit)) else 'FAILED';error=type(exc).__name__;raise
                    finally:
                        if state is not None:
                            with contextlib.suppress(BaseException):self._end(state,status,error)
                wrapper=async_wrapper
            elif inspect.isgeneratorfunction(fn):
                @functools.wraps(fn)
                def generator_wrapper(*args: Any,**kwargs: Any) -> Any:
                    state=None;status='SUCCESS';error=None
                    try:
                        with contextlib.suppress(BaseException):state=self._start(action,system,units,batch,'generator',fingerprint,safe_id(fn.__qualname__),safe_id(fn.__module__))
                        return (yield from fn(*args,**kwargs))
                    except BaseException as exc:status='CANCELLED' if isinstance(exc,(GeneratorExit,KeyboardInterrupt)) else 'FAILED';error=type(exc).__name__;raise
                    finally:
                        if state is not None:
                            with contextlib.suppress(BaseException):self._end(state,status,error)
                wrapper=generator_wrapper
            else:
                @functools.wraps(fn)
                def sync_wrapper(*args: Any,**kwargs: Any) -> Any:
                    state=None;status='SUCCESS';error=None
                    try:
                        with contextlib.suppress(BaseException):state=self._start(action,system,units,batch,'sync',fingerprint,safe_id(fn.__qualname__),safe_id(fn.__module__))
                        return fn(*args,**kwargs)
                    except BaseException as exc:status='CANCELLED' if isinstance(exc,KeyboardInterrupt) else 'FAILED';error=type(exc).__name__;raise
                    finally:
                        if state is not None:
                            with contextlib.suppress(BaseException):self._end(state,status,error)
                wrapper=sync_wrapper
            wrapper.__via_telemetered__=True;return wrapper
        return decorate
    def close(self) -> dict:
        result=self.flush()
        if self.sampler and not self.sampler.active:
            with contextlib.suppress(BaseException):self.sampler.close()
            self.sampler=None
        return result
    def __enter__(self) -> Any:return self
    def __exit__(self,*args: Any) -> None:self.close()


def get_engine(config: dict | None = None) -> TelemetryEngine:
    global _SINGLETON
    with _SINGLETON_LOCK:
        if _SINGLETON is None:
            cfg=config
            if cfg is None and os.environ.get('VIA_TELEMETRY_CONFIG'):cfg=read_json(Path(os.environ['VIA_TELEMETRY_CONFIG']))
            _SINGLETON=TelemetryEngine(cfg);atexit.register(_SINGLETON.close)
        return _SINGLETON


def _after_fork() -> None:
    global _SINGLETON,_SINGLETON_LOCK
    _SINGLETON=None;_SINGLETON_LOCK=threading.Lock()


if hasattr(os,'register_at_fork'):os.register_at_fork(after_in_child=_after_fork)


def track_action(action: str, system: str = 'VCGC', units: int = 1, batch: int = 1) -> Callable:
    """可直接掛入 owner Action 入口；初始化延到實際呼叫。"""
    def decorate(fn: Callable) -> Callable:
        if getattr(fn,'__via_telemetered__',False):return fn
        if inspect.isasyncgenfunction(fn):return fn
        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def aw(*args: Any,**kwargs: Any) -> Any:
                try:wrapped=get_engine().instrument(action,system,units,batch)(fn)
                except Exception:return await fn(*args,**kwargs)
                return await wrapped(*args,**kwargs)
            aw.__via_telemetered__=True;return aw
        if inspect.isgeneratorfunction(fn):
            @functools.wraps(fn)
            def gw(*args: Any,**kwargs: Any) -> Any:
                try:wrapped=get_engine().instrument(action,system,units,batch)(fn)
                except Exception:return (yield from fn(*args,**kwargs))
                return (yield from wrapped(*args,**kwargs))
            gw.__via_telemetered__=True;return gw
        @functools.wraps(fn)
        def sw(*args: Any,**kwargs: Any) -> Any:
            try:wrapped=get_engine().instrument(action,system,units,batch)(fn)
            except Exception:return fn(*args,**kwargs)
            return wrapped(*args,**kwargs)
        sw.__via_telemetered__=True;return sw
    return decorate



VIATelemetryAutoTuner = TelemetryEngine

class _LazyTelemetryProxy:
    def instrument(self, action: str, system: str = 'VCGC', units: int = 1, batch: int = 1) -> Callable:
        return track_action(action,system,units,batch)
    def __getattr__(self, name: str) -> Any:
        return getattr(get_engine(),name)

TELEMETRY_ENGINE = _LazyTelemetryProxy()


def validate_event(row: dict) -> dict:
    if not isinstance(row,dict) or row.get('schema')!=SCHEMA or not re.fullmatch(r'[0-9a-f]{32}',str(row.get('event_id',''))):raise ValueError('EVENT_SCHEMA')
    if row.get('status') not in {'SUCCESS','FAILED','CANCELLED','TIMEOUT'}:raise ValueError('EVENT_STATUS')
    try:
        stamp=dt.datetime.fromisoformat(row['started_utc'])
        if stamp.tzinfo is None:raise ValueError('EVENT_TIMEZONE')
    except (KeyError,ValueError,TypeError):raise ValueError('EVENT_TIMESTAMP')
    for name in ('duration_ms','work_units','batch_size'):
        value=row.get(name)
        if isinstance(value,bool) or not isinstance(value,(float,int)) or not math.isfinite(value) or value<0:raise ValueError('EVENT_NUMBER')
    for name in ('observed_peak_rss_mb','rss_start_mb','rss_end_mb','process_cpu_s','thread_cpu_s','process_cpu_pct','machine_cpu_pct','io_read_bytes','io_write_bytes','sampling_points'):
        value=row.get(name)
        if value is not None and (isinstance(value,bool) or not isinstance(value,(float,int)) or not math.isfinite(value) or value<0):raise ValueError('EVENT_OPTIONAL_NUMBER')
    # 不接受引數、傳回值、環境、網路內容或錯誤原文欄位。
    allowed={'schema','event_id','action','system','started_utc','duration_ms','thread_cpu_s','thread_scope','status','error_type','work_units','batch_size','pid','concurrency','mode','rss_start_mb','rss_end_mb','observed_peak_rss_mb','process_cpu_s','io_read_bytes','io_write_bytes','sampling_points','overlapped','metric_scope','peak_scope','sensor','process_cpu_pct','machine_cpu_pct','command_sha256','code_sha256','func_name','module_name','exit_code'}
    if set(row)-allowed:raise ValueError('EVENT_UNSAFE_FIELDS')
    value={k:copy.deepcopy(v) for k,v in row.items() if k in allowed};value['action']=safe_id(value.get('action','unknown'));value['system']=safe_id(value.get('system','unknown'))
    if len(encoded(value))>MAX_EVENT_BYTES:raise ValueError('EVENT_SIZE')
    return value


def history(root: Path, limit: int = MAX_HISTORY_EVENTS) -> list[dict]:
    """有界 metadata 重播；不讀業務資料庫，不讀 pickle。"""
    limit=min(limit,MAX_HISTORY_EVENTS)
    if limit<1:return []
    rows=[];seen=set();remaining=MAX_JSON_BYTES*2
    paths=sorted([p for base in (root/'spool',root/'sealed') for p in base.glob('*.jsonl')],key=lambda p:p.stat().st_mtime_ns,reverse=True)[:128]
    for path in paths:
        if path.is_symlink():continue
        with path.open('rb') as handle:
            handle.seek(0,2);size=handle.tell();budget=min(remaining,MAX_JSON_BYTES);offset=max(0,size-budget);handle.seek(offset);raw=handle.read(budget);remaining-=len(raw)
        lines=raw.splitlines()[1:] if offset else raw.splitlines()
        for line in reversed(lines):
            if len(line)>MAX_EVENT_BYTES:continue
            try:r=validate_event(json.loads(line))
            except (ValueError,UnicodeError,TypeError):continue
            if r['event_id'] not in seen:seen.add(r['event_id']);rows.append(r)
            if len(rows)>=limit:break
        if len(rows)>=limit or remaining<=0:break
    return sorted(rows,key=lambda r:dt.datetime.fromisoformat(r['started_utc']).timestamp())


def features(row: dict) -> dict[str,float]:
    try:hour=dt.datetime.fromisoformat(row['started_utc']).astimezone(dt.timezone(dt.timedelta(hours=TAIPEI_UTC_HOURS))).hour
    except (ValueError,KeyError):hour=0
    return {'units':math.log1p(max(1,row.get('work_units',1)))/10,'batch':math.log1p(max(1,row.get('batch_size',1)))/10,'concurrency':min(MAX_SLOTS,max(1,row.get('concurrency',1)))/MAX_SLOTS,'hour_sin':math.sin(hour*math.pi/12),'hour_cos':math.cos(hour*math.pi/12)}


def model_advice(rows: list[dict]) -> dict:
    """River 增量重播、LightGBM CPU 時序 holdout；只建議，不越過硬上限。"""
    groups=collections.defaultdict(list)
    for row in rows:groups[(row['system'],row['action']+(':'+row['func_name'] if row.get('func_name') else ''),row.get('code_sha256') or row.get('command_sha256') or 'unknown')].append(row)
    if len(groups)>1:return {'scope':'PER_ACTION_AND_CODE_EPOCH','actions':{system+':'+action+':'+epoch[:12]:model_advice(values) for (system,action,epoch),values in groups.items()}}
    clean=[r for r in rows if r['status']=='SUCCESS' and not r.get('overlapped') and r.get('duration_ms',0)>0][-MODEL_ROWS:]
    result={'river':{'status':'INSUFFICIENT_HISTORY'},'lightgbm':{'status':'INSUFFICIENT_HISTORY'},'selection':'CONSERVATIVE_P95_RULES','unsafe_deserialization':False}
    if len(clean)<MIN_HISTORY:return result
    linear=optional('river.linear_model')
    if linear is None:result['river']={'status':'MISSING_OPTIONAL_LIBRARY'}
    else:
        try:
            model=linear.LinearRegression();errors=[]
            for i,row in enumerate(clean):
                x=features(row);y=math.log1p(row['duration_ms']);pred=model.predict_one(x)
                if i>=MIN_HISTORY and pred is not None:errors.append(abs(math.expm1(max(0,min(MAX_FORECAST_LOG,float(pred))))-row['duration_ms']))
                model.learn_one(x,y)
            next_value=float(model.predict_one(features(clean[-1])))
            if not math.isfinite(next_value):raise ValueError('RIVER_PREDICTION_NOT_FINITE')
            forecast=math.expm1(max(0,min(MAX_FORECAST_LOG,next_value)))
            result['river']={'status':'ONLINE_REPLAY_CANDIDATE','rows':len(clean),'prequential_mae_ms':statistics.mean(errors) if errors else None,'predicted_reference_duration_ms':forecast,'forecast_context':'last observed metadata; advisory only','feature_schema':list(FEATURES),'scope':'local metadata; not native quality acceptance'}
        except Exception as exc:result['river']={'status':'ADAPTER_ERROR','reason':type(exc).__name__}
    if len(clean)>=MIN_LGB_ROWS:
        lgb=optional('lightgbm')
        if lgb is None:result['lightgbm']={'status':'MISSING_OPTIONAL_LIBRARY'}
        else:
            try:
                cut=int(len(clean)*(1-LGB_HOLDOUT_FRACTION));train=clean[:cut];test=clean[cut:];x=lambda rs:[[features(r)[k] for k in FEATURES] for r in rs]
                model=lgb.LGBMRegressor(**LGB_PARAMS)
                with contextlib.redirect_stdout(sys.stderr):model.fit(x(train),[r['duration_ms'] for r in train]);pred=model.predict(x(test))
                if len(pred)!=len(test) or any(not math.isfinite(float(p)) or float(p)<0 for p in pred):raise ValueError('MODEL_PREDICTION_COVERAGE_OR_VALUE')
                baseline=statistics.median(r['duration_ms'] for r in train);mae=statistics.mean(abs(float(p)-r['duration_ms']) for p,r in zip(pred,test));base=statistics.mean(abs(baseline-r['duration_ms']) for r in test)
                accepted=math.isfinite(mae) and base>0 and mae<base*(1-MIN_MODEL_GAIN)
                forecast=None
                if accepted:
                    future=model.predict(x([clean[-1]]))
                    if len(future)!=1 or not math.isfinite(float(future[0])) or float(future[0])<0:raise ValueError('LGB_FORECAST_INVALID')
                    forecast=float(future[0])
                result['lightgbm']={'status':'HOLDOUT_BETTER_CANDIDATE' if accepted else 'REJECTED_NOT_BETTER','train_rows':len(train),'test_rows':len(test),'mae_ms':mae,'baseline_mae_ms':base,'predicted_reference_duration_ms':forecast,'forecast_context':'last observed metadata; advisory only','threads':DEFAULT_THREAD_CAP,'device':'cpu','native':'PENDING'}
            except Exception as exc:result['lightgbm']={'status':'ADAPTER_ERROR','reason':type(exc).__name__}
    return result


def resources() -> dict:
    ps=optional('psutil')
    if ps is None:return {'status':'UNAVAILABLE','cpu_pct':None,'available_mb':None,'physical_cpus':1}
    try:
        memory=getattr(ps,'virtual_memory',None) or getattr(ps,'memory_physical');return {'status':'MEASURED','cpu_pct':float(ps.cpu_percent(interval=.05)),'available_mb':memory().available/(1024*1024),'physical_cpus':max(1,ps.cpu_count(logical=False) or 1)}
    except Exception:return {'status':'UNAVAILABLE','cpu_pct':None,'available_mb':None,'physical_cpus':1}


def percentile(values: list[float], p: float = .95) -> float:
    values=sorted(values)
    if not values:return 0.
    return values[min(len(values)-1,max(0,math.ceil(len(values)*p)-1))]


def recommend(config: dict, rows: list[dict], host: dict | None = None) -> dict:
    cfg=validate_config(config);host=host or resources();good=[r for r in rows if r['status']=='SUCCESS' and not r.get('overlapped') and r.get('sensor')=='psutil' and r.get('observed_peak_rss_mb') is not None];failed=sum(r['status']!='SUCCESS' for r in rows)
    epochs={}
    for row in rows:epochs[(row['system'],row['action'],row.get('func_name'))]=row.get('code_sha256') or row.get('command_sha256') or 'unknown'
    good=[r for r in good if (r.get('code_sha256') or r.get('command_sha256') or 'unknown')==epochs[(r['system'],r['action'],r.get('func_name'))]]
    expected={}
    for job in cfg['jobs']:
        if job.get('enabled',True) and isinstance(job.get('argv'),list):
            cwd=str(Path(job.get('cwd') or os.getcwd()).resolve());expected[(safe_id(job.get('system','VCGC')),safe_id(job['id']))]=sha(encoded({'argv':job['argv'],'cwd':cwd}))
    good=[r for r in good if (r['system'],r['action']) not in expected or r.get('command_sha256')==expected[(r['system'],r['action'])]]
    groups=collections.defaultdict(list)
    for row in good:groups[row['system']+':'+row['action']+(':'+row['func_name'] if row.get('func_name') else '')].append(row)
    required={safe_id(j.get('system','VCGC'))+':'+safe_id(j['id']) for j in cfg['jobs'] if j.get('enabled',True)} or set(groups)
    warm=bool(required) and all(len(groups.get(name,[]))>=MIN_HISTORY for name in required)
    per_action={name:{'samples':len(values),'p95_rss_mb':percentile([r['observed_peak_rss_mb'] for r in values]),'p95_duration_ms':percentile([r['duration_ms'] for r in values])} for name,values in groups.items()}
    peak=max(64,max(v['p95_rss_mb'] for v in per_action.values())) if per_action else 256
    available=max(0,(host.get('available_mb') or 0)-cfg['reserve_ram_mb']);memory_slots=max(1,int(available/max(peak,1)))
    cpu_slots=max(1,int(host.get('physical_cpus') or 1)//cfg['thread_cap']);safe=min(cfg['max_slots'],memory_slots,cpu_slots)
    reasons=[]
    if host.get('status')!='MEASURED':safe=1;reasons.append('RESOURCE_PROBE_UNAVAILABLE')
    if (host.get('cpu_pct') or 0)>=cfg['cpu_ceiling'] or available<peak:safe=1;reasons.append('HIGH_LOAD_DE_PRESSURE')
    if not warm:safe=1;reasons.append('COLD_START')
    if failed or not cfg['allow_scale_up']:safe=1;reasons.append('FAILURE_OR_SCALE_UP_NOT_ENABLED')
    durations=[r['duration_ms'] for r in good];last_batch=int(good[-1].get('batch_size',cfg['batch_min'])) if good else cfg['batch_min'];p95=percentile(durations)
    proposed=round(last_batch*cfg['target_batch_ms']/max(1,p95)) if p95 else last_batch
    proposed=max(math.ceil(last_batch*.75),min(math.floor(last_batch*1.25),proposed));batch=max(cfg['batch_min'],min(cfg['batch_max'],proposed))
    admission='HOLD' if host.get('status')=='MEASURED' and (available<peak or (host.get('cpu_pct') or 0)>95) else 'SERIAL_OR_BOUNDED'
    return {'schema':SCHEMA,'status':'BOUNDED_RECOMMENDATION','admission':admission,'parallel_slots':max(1,safe),'batch_size':batch,'history_rows':len(rows),'exclusive_success_rows':len(good),'per_action':per_action,'p95_duration_ms':p95,'p95_peak_rss_mb':peak,'host':host,'reasons':reasons,'max_slots':cfg['max_slots'],'batch_applied':'ONLY_IF_JOB_HAS_BATCH_SIZE_PLACEHOLDER','source_code_changes':0,'native_acceptance':False}


def tune(config: dict) -> dict:
    cfg=validate_config(config);root=Path(cfg['state_root']);ensure_root(root)
    with file_lock(root/'tune.lock'):
        rows=history(root);profile=recommend(cfg,rows);path=root/'profile.json';old=read_json(path) if path.exists() else None
        if old:
            # 上調最多一步；冷卻尚未結束時保持既有較低上限，降壓立即生效。
            prior=int(old.get('parallel_slots',1));elapsed=time.time()-float(old.get('created_epoch',0))
            profile['parallel_slots']=min(profile['parallel_slots'],prior+1)
            if elapsed<TUNE_COOLDOWN_SECONDS:profile['parallel_slots']=min(profile['parallel_slots'],prior)
        else:profile['parallel_slots']=1
        profile['models']=model_advice(rows);profile['model_usage']='ADVISORY_FORECAST; RESOURCE_LIMITS_ALWAYS_USE_LIVE_GUARD_AND_P95';profile['at']=utc_now();profile['created_epoch']=time.time()
        if old:
            backups=root/'profile_backups';backups.mkdir(exist_ok=True);atomic(backups/(str(time.time_ns())+'.json'),encoded(old))
        atomic(path,encoded(profile))
        if read_json(path)!=profile:raise ValueError('PROFILE_VERIFY')
        for p in sorted((root/'profile_backups').glob('*.json'))[:-PROFILE_BACKUP_VERSIONS]:p.unlink()
        return profile


def export_parquet(config: dict) -> dict:
    """單一 exporter、封存 segment、同目錄原子 Parquet；缺依賴不冒稱落湖成功。"""
    cfg=validate_config(config);root=Path(cfg['state_root']);ensure_root(root);pl=optional('polars');duck=optional('duckdb')
    if pl is None or duck is None:return {'status':'PENDING_LIBRARIES','missing':[n for n,m in (('polars',pl),('duckdb',duck)) if m is None],'source_spool_preserved':True}
    exported=[];errors=[]
    with file_lock(root/'export.lock'):
        folder=root/'spool';sealed=root/'sealed';sealed.mkdir(exist_ok=True)
        for path in sorted(folder.glob('*.jsonl')):
            try:
                with file_lock(folder/(path.stem+'.lock')):
                    dest=sealed/path.name
                    if dest.exists():raise ValueError('SEGMENT_COLLISION')
                    os.replace(path,dest)
            except (BlockingIOError,PermissionError):continue
        for path in sorted(sealed.glob('*.jsonl')):
            if path.is_symlink() or path.stat().st_size>MAX_JSON_BYTES:errors.append({'segment':path.stem,'reason':'SEGMENT_BOUNDARY'});continue
            try:
                rows=[];seen=set()
                for line in path.read_bytes().splitlines():
                    try:row=validate_event(json.loads(line))
                    except (ValueError,UnicodeError,TypeError):continue
                    if row['event_id'] not in seen:rows.append(row);seen.add(row['event_id'])
                if not rows:raise ValueError('NO_VALID_EVENTS')
                month=dt.datetime.fromisoformat(rows[0]['started_utc']).astimezone(dt.timezone.utc).strftime('%Y-%m');part=root/'parquet'/('ym='+month);part.mkdir(parents=True,exist_ok=True);final=part/(path.stem+'.parquet');receipt=sealed/(path.stem+'.export.json');source_hash=sha(path.read_bytes())
                if final.exists():
                    proof=read_json(receipt) if receipt.exists() else None
                    if proof is None or proof.get('source_sha256')!=source_hash or proof.get('parquet_sha256')!=sha(final.read_bytes()):raise ValueError('UNVERIFIED_EXISTING_PARQUET')
                else:
                    temp=part/(path.stem+'.sdd_tmp')
                    try:
                        overrides={k:pl.Float64 for k in ('duration_ms','thread_cpu_s','rss_start_mb','rss_end_mb','observed_peak_rss_mb','process_cpu_s','process_cpu_pct','machine_cpu_pct') if any(k in row for row in rows)}
                        overrides.update({k:pl.Int64 for k in ('work_units','batch_size','pid','concurrency','io_read_bytes','io_write_bytes','sampling_points','exit_code') if any(k in row for row in rows)})
                        frame=pl.DataFrame(rows,schema_overrides=overrides);frame.write_parquet(temp,compression='zstd')
                        with temp.open('rb+') as h:os.fsync(h.fileno())
                        # 出版前先驗列數與 event ID，不以 write_parquet 無例外冒稱正確。
                        check=pl.read_parquet(temp)
                        if check.height!=len(rows) or set(check['event_id'].to_list())!=seen:raise ValueError('PARQUET_VERIFY')
                        digest=sha(temp.read_bytes());atomic(receipt,encoded({'source_sha256':source_hash,'parquet_sha256':digest,'rows':len(rows),'state':'PREPARED'}));os.replace(temp,final)
                    finally:
                        with contextlib.suppress(FileNotFoundError):temp.unlink()
                with duck.connect(str(root/'telemetry.duckdb')) as db:
                    db.execute('CREATE TABLE IF NOT EXISTS telemetry_exports(segment VARCHAR PRIMARY KEY, path VARCHAR, sha256 VARCHAR, rows BIGINT)')
                    db.execute('INSERT OR REPLACE INTO telemetry_exports VALUES (?, ?, ?, ?)',[path.stem,str(final),sha(final.read_bytes()),len(rows)])
                proof=read_json(receipt);proof['state']='INDEXED';atomic(receipt,encoded(proof));exported.append({'segment':path.stem,'rows':len(rows),'path':str(final),'sha256':proof['parquet_sha256']})
            except Exception as exc:errors.append({'segment':path.stem,'reason':type(exc).__name__})
    return {'status':'EXPORTED' if exported and not errors else 'DEGRADED' if errors else 'EMPTY','segments':exported,'errors':errors,'source_spool_preserved':True,'database_writer':'SINGLE_EXPORTER'}


def validate_job(job: dict) -> dict:
    if not isinstance(job,dict):raise ValueError('JOB_OBJECT')
    argv=job.get('argv')
    if not isinstance(argv,list) or not argv or len(argv)>128 or any(not isinstance(x,str) or '\x00' in x or len(x)>4096 for x in argv):raise ValueError('JOB_ARGV')
    if Path(argv[0]).suffix.lower() in {'.bat','.cmd'}:raise ValueError('BATCH_SHELL_NOT_ALLOWED')
    if type(job.get('enabled',True)) is not bool or type(job.get('approved',False)) is not bool:raise ValueError('JOB_FLAGS')
    if type(job.get('batch_parameter_enabled',False)) is not bool:raise ValueError('JOB_BATCH_FLAG')
    if not job.get('approved') or not job.get('enabled',True):raise ValueError('JOB_NOT_APPROVED_OR_ENABLED')
    cwd=Path(job.get('cwd') or os.getcwd()).resolve()
    if not cwd.is_dir():raise ValueError('JOB_CWD')
    value={**job,'id':safe_id(job['id']),'system':safe_id(job.get('system','VCGC')),'cwd':str(cwd),'argv':list(argv)}
    digest=sha(encoded({'argv':value['argv'],'cwd':value['cwd']}))
    if job.get('command_sha256') and job['command_sha256']!=digest:raise ValueError('JOB_COMMAND_DRIFT')
    if job.get('source_file'):
        source=Path(job['source_file']).resolve()
        if not job.get('source_sha256') or not source.is_file() or source.is_symlink() or source.stat().st_size>MAX_SOURCE_BYTES or sha(source.read_bytes())!=job['source_sha256']:raise ValueError('JOB_SOURCE_DRIFT')
    value['command_sha256']=digest
    if not isinstance(value.get('depends_on',[]),list) or not isinstance(value.get('exclusive_resources',[]),list):raise ValueError('JOB_DEPENDENCIES')
    return value


def child_env(config: dict, batch: int) -> dict[str,str]:
    env=dict(os.environ)
    for key in THREAD_ENV:
        old=env.get(key,'');env[key]=str(min(config['thread_cap'],int(old))) if old.isdigit() and int(old)>0 else str(config['thread_cap'])
    env['VIA_TELEMETRY_PARENT']='YES';env['VIA_TELEMETRY_BATCH_SIZE']=str(batch)
    with contextlib.suppress(Exception):
        root=Path(config['state_root']);ensure_root(root);safe={k:v for k,v in config.items() if k in CONFIG_DEFAULTS and k!='jobs'};safe['jobs']=[];data=encoded(safe);path=root/'effective_configs'/(sha(data)+'.json')
        if not path.exists():atomic(path,data)
        env['VIA_TELEMETRY_CONFIG']=str(path)
    return env


def run_job(config: dict, job: dict, batch: int | None = None, timeout: float | None = None, concurrency: int = 1, quiet: bool = False) -> dict:
    """獨立 Popen/PID；原 argv/cwd 及 rc 保留，輸出不被遙測吞掉。"""
    cfg=validate_config(config);job=validate_job(job);root=Path(cfg['state_root']);storage='READY'
    if batch is not None and (type(batch) is not int or batch<1):raise ValueError('JOB_BATCH_RANGE')
    if type(concurrency) is not int or not 1<=concurrency<=MAX_SLOTS:raise ValueError('JOB_CONCURRENCY_RANGE')
    if timeout is not None and (isinstance(timeout,bool) or not isinstance(timeout,(int,float)) or not math.isfinite(timeout) or timeout<=0):raise ValueError('JOB_TIMEOUT_RANGE')
    try:ensure_root(root)
    except (OSError,ValueError):
        if job.get('exclusive_resources'):raise ValueError('RESOURCE_LEASE_STORAGE_UNAVAILABLE')
        storage='UNAVAILABLE_FAIL_OPEN'
    batch=batch or cfg['batch_min'];batch_applied=job.get('batch_parameter_enabled',False) and '{batch_size}' in job['argv'];argv=[str(batch) if batch_applied and s=='{batch_size}' else s for s in job['argv']];identifier=uuid.uuid4().hex;started=utc_now();begin=time.perf_counter();sampler=None;status='FAILED';rc=None;timed_out=False;metrics={};proc=None
    with contextlib.ExitStack() as resources_:
        for resource in sorted(set(job.get('exclusive_resources',[]))):resources_.enter_context(file_lock(root/'leases'/(sha(str(resource).encode())+'.lock')))
        kwargs={'cwd':job['cwd'],'env':child_env(cfg,batch),'shell':False}
        if quiet:kwargs.update(stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if os.name=='nt':kwargs['creationflags']=subprocess.BELOW_NORMAL_PRIORITY_CLASS
        try:
            proc=subprocess.Popen(argv,**kwargs)
            with contextlib.suppress(BaseException):sampler=ProcessSampler(proc.pid,cfg['sample_seconds'],include_children=True);sampler.begin(identifier)
            try:rc=proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out=True;proc.terminate()
                try:rc=proc.wait(timeout=2)
                except subprocess.TimeoutExpired:proc.kill();rc=proc.wait(timeout=2)
            status='TIMEOUT' if timed_out else 'SUCCESS' if rc==0 else 'FAILED'
        finally:
            elapsed=max(0,(time.perf_counter()-begin)*1000)
            if sampler:
                with contextlib.suppress(BaseException):metrics=sampler.end(identifier);sampler.close()
            if proc is not None:
                event={'schema':SCHEMA,'event_id':identifier,'action':job['id'],'system':job['system'],'started_utc':started,'duration_ms':elapsed,'status':status,'error_type':None if status=='SUCCESS' else 'TIMEOUT' if timed_out else 'NONZERO_EXIT','work_units':max(1,job.get('work_units',1)),'batch_size':batch if batch_applied else job.get('batch_size',1),'pid':proc.pid,'concurrency':concurrency,'mode':'subprocess','command_sha256':job['command_sha256'],'code_sha256':job.get('source_sha256'),'exit_code':rc,'metric_scope':'OWNED_PROCESS','sensor':'UNAVAILABLE',**metrics}
                event['metric_scope']=metrics.get('metric_scope','OWNED_PROCESS');event['overlapped']=False
                with contextlib.suppress(BaseException):
                    engine=TelemetryEngine(cfg);engine.record(event,True);engine.close()
        result={'id':job['id'],'system':job['system'],'status':status,'pid':proc.pid if proc else None,'exit_code':rc,'timeout':timed_out,'command_sha256':job['command_sha256'],'batch_size':batch,'batch_applied':batch_applied,'native_acceptance':False,'source_changes':0}
        result['telemetry_storage']=storage
        try:
            if storage=='READY':atomic(root/'receipts'/(identifier+'.json'),encoded(result))
        except BaseException:result['telemetry_storage']='RECEIPT_FAILED_ORIGINAL_RC_PRESERVED'
        return result


def dispatch_jobs(config: dict, identifiers: list[str] | None = None, quiet: bool = False) -> dict:
    """獨立程序的依賴排程；單點失敗不阻斷無相依的其他流程。"""
    import concurrent.futures
    cfg=validate_config(config);root=Path(cfg['state_root']);ensure_root(root);jobs=[validate_job(j) for j in cfg['jobs'] if identifiers is None or j.get('id') in identifiers]
    if not jobs or identifiers and len(jobs)!=len(set(identifiers)):raise ValueError('JOB_SELECTION_MISSING')
    by_id={j['id']:j for j in jobs}
    if len(by_id)!=len(jobs):raise ValueError('JOB_ID_COLLISION')
    if any(dep not in by_id for j in jobs for dep in j.get('depends_on',[])):raise ValueError('DEPENDENCY_OUT_OF_SCOPE')
    profile=dispatch_profile(cfg,history(root));slots=profile['parallel_slots'];results={};pending=set(by_id);active={};peak=0
    if profile['admission']=='HOLD':return {'status':'HELD_RESOURCE','jobs':{i:{'status':'HELD_RESOURCE'} for i in by_id},'profile_used':profile,'peak_children':0,'native_acceptance':False}
    with file_lock(root/'dispatcher.lock'),concurrent.futures.ThreadPoolExecutor(max_workers=slots) as pool:
        while pending or active:
            ready=sorted(i for i in pending if all(d in results and results[d]['status']=='SUCCESS' for d in by_id[i].get('depends_on',[])))
            for identifier in ready:
                if len(active)>=slots:break
                job=by_id[identifier];future=pool.submit(run_job,cfg,job,profile['batch_size'],job.get('timeout_seconds'),slots,quiet);active[future]=identifier;pending.remove(identifier);peak=max(peak,len(active))
            for identifier in list(pending):
                if any(d in results and results[d]['status']!='SUCCESS' for d in by_id[identifier].get('depends_on',[])):results[identifier]={'id':identifier,'status':'SKIPPED_DEPENDENCY'};pending.remove(identifier)
            if active:
                done,_=concurrent.futures.wait(active,return_when=concurrent.futures.FIRST_COMPLETED)
                for future in done:
                    identifier=active.pop(future)
                    try:results[identifier]=future.result()
                    except Exception as exc:results[identifier]={'id':identifier,'status':'BLOCKED','reason':type(exc).__name__}
            elif pending:
                for identifier in sorted(pending):results[identifier]={'id':identifier,'status':'BLOCKED_CYCLE'}
                pending.clear()
    try:maintenance=maintain(cfg) if cfg['auto_tune'] else {'status':'DISABLED'}
    except Exception as exc:maintenance={'status':'DEGRADED','reason':type(exc).__name__}
    result={'schema':SCHEMA,'status':'PASS' if all(r['status']=='SUCCESS' for r in results.values()) else 'DEGRADED','jobs':results,'profile_used':profile,'peak_children':peak,'independent_pids':[r['pid'] for r in results.values() if r.get('pid')],'maintenance':maintenance,'native_acceptance':False};atomic(root/'latest_dispatch.json',encoded(result));return result


def run_three_independent_flows(config: dict, flow_ids: list[str], quiet: bool = False) -> dict:
    if len(flow_ids)!=3 or len(set(flow_ids))!=3:raise ValueError('THREE_DISTINCT_FLOWS_REQUIRED')
    return dispatch_jobs(config,flow_ids,quiet)


def dispatch_profile(config: dict, rows: list[dict]) -> dict:
    """即時硬上限 ∩ 已落盤且受遲滯限制的 profile；沒有 profile 從 1 道起。"""
    cfg=validate_config(config);live=recommend(cfg,rows);path=Path(cfg['state_root'])/'profile.json';slots=1;batch=cfg['batch_min'];status='COLD_SAFE'
    if path.exists():
        try:
            saved=read_json(path)
            if saved.get('schema')!=SCHEMA or type(saved.get('parallel_slots')) is not int or not 1<=saved['parallel_slots']<=cfg['max_slots'] or type(saved.get('batch_size')) is not int or saved['batch_size']<1:raise ValueError('PROFILE_CONTRACT')
            slots=saved['parallel_slots'];batch=min(cfg['batch_max'],max(cfg['batch_min'],saved['batch_size']));status='PERSISTED_PROFILE_AND_LIVE_GUARD'
        except (OSError,ValueError,TypeError):status='INVALID_PROFILE_COLD_SAFE'
    live.update(parallel_slots=min(live['parallel_slots'],slots),batch_size=min(live['batch_size'],batch),applied_profile=status)
    return live


def maintain(config: dict) -> dict:
    cfg=validate_config(config);root=Path(cfg['state_root']);ensure_root(root);path=root/'profile.json'
    if path.exists():
        old=read_json(path)
        if time.time()-old.get('created_epoch',0)<TUNE_COOLDOWN_SECONDS:return {'status':'COOLDOWN','profile':old}
    export=export_parquet(cfg);profile=tune(cfg);result={'schema':SCHEMA,'at':utc_now(),'status':'PROFILE_UPDATED','export':export,'profile':profile,'native_acceptance':False};atomic(root/'maintenance_status.json',encoded(result));return result


class HookNodeCollector(ast.NodeVisitor):
    def __init__(self) -> None:self.nodes=[];self.path=[]
    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.path.append(node.name);self.generic_visit(node);self.path.pop()
    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        if node.name.lower().startswith(ACTION_PREFIXES):self.nodes.append({'symbol':'.'.join([*self.path,node.name]),'line':min([node.lineno,*[d.lineno for d in node.decorator_list]]),'end':node.end_lineno,'async':False,'generator':any(isinstance(n,(ast.Yield,ast.YieldFrom)) for n in ast.walk(node)),'already_hooked':any('track_action' in ast.unparse(d) or 'instrument' in ast.unparse(d) for d in node.decorator_list)})
        # 不把巢狀閉包當成可直接註冊的 Action。
    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        if node.name.lower().startswith(ACTION_PREFIXES):self.nodes.append({'symbol':'.'.join([*self.path,node.name]),'line':node.lineno,'end':node.end_lineno,'async':True,'generator':any(isinstance(n,ast.Yield) for n in ast.walk(node)),'already_hooked':any('track_action' in ast.unparse(d) or 'instrument' in ast.unparse(d) for d in node.decorator_list)})


def hook_plan(root: Path, output: Path, engine_path: Path | None = None) -> dict:
    """只讀掛載清冊，優先產 command envelope；不整檔覆寫任何 launcher。"""
    root=root.resolve();output=output.resolve()
    if not root.is_dir() or output.is_relative_to(root):raise ValueError('HOOK_OUTPUT_MUST_BE_OUTSIDE_SOURCE')
    manifest=root/'panorama.manifest.json';authority='MANIFEST' if manifest.exists() else 'DISCOVERY_ONLY';book=read_json(manifest) if manifest.exists() else {};owners={x['path']:x.get('system','UNKNOWN') for x in book.get('items',[]) if isinstance(x,dict) and 'path' in x};registered=sorted(set(book.get('include_files',[]))|set(owners));candidates=[];issues=[];scanned=0;expected=len(registered)
    if registered:
        paths=[]
        for name in registered:
            p=(root/name).resolve()
            if not p.is_relative_to(root):raise ValueError('MANIFEST_TRAVERSAL')
            if not p.exists():issues.append({'path':name,'reason':'REGISTERED_MISSING'});continue
            paths.append(p)
    else:
        paths=[]
        for folder,dirs,files in os.walk(root,followlinks=False):
            dirs[:]=[d for d in dirs if d not in SKIP_DIRS and not (Path(folder)/d).is_symlink()]
            for file in sorted(files):
                if Path(file).suffix.lower() in {'.py','.ps1','.yml','.yaml','.json'}:
                    paths.append(Path(folder)/file)
                    if len(paths)>MAX_HOOK_FILES:raise ValueError('HOOK_FILE_LIMIT')
        expected=len(paths)
    if len(paths)>MAX_HOOK_FILES:raise ValueError('HOOK_FILE_LIMIT')
    for p in sorted(paths):
        name=p.relative_to(root).as_posix();scanned+=1
        if p.name.startswith(('VIA_Telemetry_AutoTuner','test_')) or 'tests' in p.relative_to(root).parts:issues.append({'path':name,'reason':'TEST_OR_TELEMETRY_SELF_NOT_HOOK_TARGET'});continue
        if p.is_symlink() or p.stat().st_size>MAX_SOURCE_BYTES:issues.append({'path':name,'reason':'SOURCE_BOUNDARY'});continue
        raw=p.read_bytes();owner=owners.get(name,'VCGC' if p.name.startswith(('CGC_','VCGC_')) or 'supportive modules' in p.parts else 'UNKNOWN')
        if p.suffix.lower()=='.py':
            try:tree=ast.parse(raw);compile(tree,str(p),'exec');visitor=HookNodeCollector();visitor.visit(tree)
            except (SyntaxError,UnicodeError,ValueError) as exc:issues.append({'path':name,'reason':type(exc).__name__});continue
            for node in visitor.nodes:
                candidates.append({'path':name,'owner':owner,'source_sha256':sha(raw),**node,'status':'ALREADY_HOOKED' if node['already_hooked'] else 'OWNER_REVIEW_ASYNC_GENERATOR' if node['async'] and node['generator'] else 'OWNER_ADAPTER_PENDING','preferred_attachment':'EXISTING_COMMAND_ENVELOPE_OR_ACTION_HOOK','in_place_write':False})
        elif p.suffix.lower() in {'.ps1','.yml','.yaml'}:candidates.append({'path':name,'owner':owner,'source_sha256':sha(raw),'symbol':None,'status':'OWNER_LAUNCHER_ENVELOPE_PENDING','preferred_attachment':'WRAP_EXISTING_PYTHON_ENTRY_KEEP_TRIGGER_THIN','in_place_write':False})
    output.mkdir(parents=True,exist_ok=False);engine_path=engine_path or Path(__file__).resolve();request={'schema':SCHEMA,'version':VERSION,'scope_authority':authority,'expected':expected,'scanned':scanned,'coverage_claim':'PENDING_NATIVE_RECEIPTS','hooks':candidates,'issues':issues,'source_changes':0,'engine_sha256':sha(engine_path.read_bytes()),'commands':{'process_wrapper':['python','-X','utf8',str(engine_path),'--config','<telemetry-config.json>','run','--action','<ACTION_ID>','--system','<OWNER>','--','<既有執行檔>','<既有參數>'],'maintenance':['python','-X','utf8',str(engine_path),'--config','<telemetry-config.json>','daemon','--interval','60']},'registration':'各 SystemManager 接納各自 hook；不由 VCGC 改他系統正本'};atomic(output/'hook_plan.json',encoded(request));atomic(output/'hook_matrix.html',report_html(request).encode());return request


def report_html(value: dict) -> str:
    rows=value.get('hooks',[]);body=''.join('<tr>'+''.join('<td>'+html.escape(str(r.get(k,'')))+'</td>' for k in ('owner','path','symbol','status','preferred_attachment'))+'</tr>' for r in rows)
    return '<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>VIA 遙測掛載矩陣</title><style>body{font:14px/1.5 system-ui;background:#101828;color:#e6edf7;margin:24px}table{border-collapse:collapse;width:100%}td,th{border:1px solid #34445d;padding:8px;overflow-wrap:anywhere}th{background:#20334d}</style><h1>理 · Telemetry AutoTuner '+VERSION+'</h1><p>來源唯讀；正式掛載與主機驗收待收據</p><table><tr><th>Owner</th><th>檔案</th><th>Action</th><th>狀態</th><th>掛載方式</th></tr>'+body+'</table><p>應掃 '+str(value.get('expected',0))+'／已掃 '+str(value.get('scanned',0))+'／缺項 '+str(len(value.get('issues',[])))+'；來源改動 0。</p></html>'


def daemon(config: dict, interval: float = 60, once: bool = False) -> dict:
    cfg=validate_config(config);root=Path(cfg['state_root']);ensure_root(root)
    if interval<60:raise ValueError('MAINTENANCE_MIN_INTERVAL_60_SECONDS')
    with file_lock(root/'daemon.lock'):
        while True:
            try:result=maintain(cfg)
            except Exception as exc:result={'status':'DEGRADED','reason':type(exc).__name__}
            atomic(root/'daemon_health.json',encoded({'schema':SCHEMA,'pid':os.getpid(),'at':utc_now(),'result':result,'native_acceptance':False}))
            if once:return result
            # 分段 wait，便於 Ctrl+C；沒有背景遞迴啟動其他 daemon。
            deadline=time.monotonic()+interval
            while time.monotonic()<deadline:time.sleep(min(1,deadline-time.monotonic()))


def observe_python(config: dict, script: Path, arguments: list[str] | None = None, system: str = 'VCGC', expected_sha256: str | None = None) -> Any:
    """明確啟動指定 Python main；只在載入副本掛 wrapper，不改原始碼。"""
    path=script.resolve()
    if not path.is_file() or path.is_symlink() or path==Path(__file__).resolve() or path.stat().st_size>MAX_SOURCE_BYTES:raise ValueError('OBSERVE_SOURCE_BOUNDARY')
    raw=path.read_bytes();fingerprint=sha(raw)
    if expected_sha256 is not None and fingerprint!=expected_sha256:raise ValueError('OBSERVE_SOURCE_DRIFT')
    tree=ast.parse(raw)
    if not any(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name=='main' for n in tree.body):raise ValueError('OBSERVE_MAIN_REQUIRED_USE_PROCESS_WRAPPER')
    engine=TelemetryEngine(config);module_name='_via_observed_'+fingerprint[:16];old_argv=sys.argv;old_path=list(sys.path);old_module=sys.modules.get(module_name);spec=importlib.util.spec_from_file_location(module_name,path);module=importlib.util.module_from_spec(spec);sys.modules[module_name]=module;applied=[]
    def selected(name: str) -> bool:
        return name in {'main','ui_main','ui_run','run_workflow','token_dispatch'} or not name.startswith('_') and name.lower().startswith(ACTION_PREFIXES)
    def wrap(fn: Callable, name: str) -> Callable:
        if inspect.isasyncgenfunction(fn):return fn
        value=engine.instrument(fingerprint[:12]+':'+name,system)(fn)
        if value is not fn:applied.append(name)
        return value
    try:
        sys.argv=[str(path),*(arguments or [])];sys.path.insert(0,str(path.parent))
        spec.loader.exec_module(module)
        for name,value in list(vars(module).items()):
            if inspect.isfunction(value) and value.__module__==module_name and selected(name):setattr(module,name,wrap(value,name))
            elif inspect.isclass(value) and value.__module__==module_name and type(value) is type:
                for method,descriptor in list(vars(value).items()):
                    if not selected(method):continue
                    if isinstance(descriptor,staticmethod):setattr(value,method,staticmethod(wrap(descriptor.__func__,name+'.'+method)))
                    elif isinstance(descriptor,classmethod):setattr(value,method,classmethod(wrap(descriptor.__func__,name+'.'+method)))
                    elif inspect.isfunction(descriptor):setattr(value,method,wrap(descriptor,name+'.'+method))
        entry=module.main;params=inspect.signature(entry).parameters;result=entry(arguments or []) if 'argv' in params else entry()
        if inspect.isawaitable(result):result=asyncio.run(result)
        return result
    finally:
        engine.close();sys.argv=old_argv;sys.path[:]=old_path
        if old_module is None:sys.modules.pop(module_name,None)
        else:sys.modules[module_name]=old_module
        with contextlib.suppress(BaseException):
            root=Path(engine.cfg['state_root']);ensure_root(root);atomic(root/'observed_launchers'/(fingerprint+'.json'),encoded({'schema':SCHEMA,'source_filename':path.name,'source_sha256':fingerprint,'source_unchanged':sha(path.read_bytes())==fingerprint,'applied_hooks':applied,'at':utc_now(),'runtime_patch':'IN_MEMORY_ONLY','native_acceptance':False}))


def selftest() -> int:
    path=Path(__file__).with_name('test_telemetry_autotuner_v0100.py')
    if not path.exists():sys.stdout.write(json.dumps({'status':'BLOCKED','reason':'USE_COMPLETE_PACKAGE_FOR_TESTS'})+'\n');return 2
    result=subprocess.run([sys.executable,'-B',str(path)],capture_output=True,text=True,timeout=120)
    sys.stdout.write(result.stdout);sys.stderr.write(result.stderr);return result.returncode


def main(argv: list[str] | None = None) -> int:
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config',type=Path);parser.add_argument('--state',type=Path);parser.add_argument('--project-root',type=Path);sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('init');sub.add_parser('status');sub.add_parser('tune');sub.add_parser('export');sub.add_parser('selftest')
    p=sub.add_parser('run');p.add_argument('--action',default='VCGC_ACTION');p.add_argument('--system',default='VCGC');p.add_argument('--cwd',type=Path);p.add_argument('--timeout',type=float);p.add_argument('argv',nargs=argparse.REMAINDER)
    p=sub.add_parser('three');p.add_argument('ids',nargs=3)
    p=sub.add_parser('hooks');p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p=sub.add_parser('observe-python');p.add_argument('--script',type=Path,required=True);p.add_argument('--sha256');p.add_argument('--system',default='VCGC');p.add_argument('argv',nargs=argparse.REMAINDER)
    p=sub.add_parser('daemon');p.add_argument('--interval',type=float,default=60);p.add_argument('--once',action='store_true')
    args=parser.parse_args(argv)
    if args.command=='selftest':return selftest()
    cfg=validate_config(read_json(args.config) if args.config and args.config.exists() else None)
    if args.config and not args.config.exists() and args.command!='init':raise ValueError('CONFIG_NOT_FOUND')
    if args.state:cfg['state_root']=str(args.state.resolve())
    accelerator=accel_env(args.project_root)
    if args.command=='init':
        if args.config and args.config.exists():result={'status':'EXISTING_CONFIG_PRESERVED','config':str(args.config)}
        else:
            ensure_root(Path(cfg['state_root']));path=args.config or Path(cfg['state_root'])/'telemetry_config.json';atomic(path,encoded(cfg));result={'status':'CONFIG_READY','config':str(path),'accelerator':accelerator}
    elif args.command=='status':result={'schema':SCHEMA,'state_root':cfg['state_root'],'libraries':{n:importlib.util.find_spec(n) is not None for n in OPTIONAL_LIBS},'accelerator':accelerator,'profile':read_json(Path(cfg['state_root'])/'profile.json') if (Path(cfg['state_root'])/'profile.json').exists() else None,'native_acceptance':False}
    elif args.command=='tune':result=tune(cfg)
    elif args.command=='export':result=export_parquet(cfg)
    elif args.command=='hooks':result=hook_plan(args.root,args.out)
    elif args.command=='three':result=run_three_independent_flows(cfg,args.ids)
    elif args.command=='daemon':result=daemon(cfg,args.interval,args.once)
    elif args.command=='observe-python':
        arguments=args.argv[1:] if args.argv[:1]==['--'] else args.argv
        value=observe_python(cfg,args.script,arguments,args.system,args.sha256)
        if cfg['auto_tune']:
            with contextlib.suppress(Exception):maintain(cfg)
        return value if type(value) is int else 0
    elif args.command=='run':
        command=args.argv[1:] if args.argv[:1]==['--'] else args.argv
        job={'id':args.action,'system':args.system,'argv':command,'cwd':str(args.cwd or Path.cwd()),'approved':True};result=run_job(cfg,job,timeout=args.timeout)
        if cfg['auto_tune']:
            with contextlib.suppress(Exception):maintain(cfg)
        # 業務 stdout 原樣保留；遙測收據只寫自己的 state，不額外混入 stdout JSON。
        return result['exit_code'] if result['exit_code'] is not None else 2
    else:raise ValueError('COMMAND')
    sys.stdout.buffer.write(encoded(result)+b'\n');return 2 if result.get('status') in {'BLOCKED','DEGRADED'} else 0


if __name__=='__main__':
    try:raise SystemExit(main())
    except (ValueError,OSError,KeyError) as exc:sys.stderr.write('VCGC_TELEMETRY_BLOCKED:'+type(exc).__name__+'\n');raise SystemExit(2)
