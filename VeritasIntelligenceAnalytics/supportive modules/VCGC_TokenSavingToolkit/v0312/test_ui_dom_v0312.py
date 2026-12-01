from __future__ import annotations
import importlib.util,tempfile,sys,json,threading,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE;OUT=HERE
def main() -> None:
    s=importlib.util.spec_from_file_location('via_dom_http',OUT/'VIA_PanoramaFusion_SuperEngine_v0312.py');e=importlib.util.module_from_spec(s);sys.modules[s.name]=e;s.loader.exec_module(e)
    with tempfile.TemporaryDirectory(prefix='via-dom-') as tmp:
        home=Path(tmp);root=home/'source';root.mkdir();work=home/'work'
        sources={'CGC_Module_demo.py':'import json\nimport json\ndef clean(x: str) -> str:\n    return x.strip()\n','VIA_Engine_demo.py':'def run(x: int) -> int:\n    return x\n','FNC_lib.py':'def normalize(x: str) -> str:\n    return x\n','VRN_other.py':'from VIA_Engine_demo import run\n','sample.pdf':'metadata only',"CGC_amp&quote'.py":'x=1\n','broken.py':'def broken(:\n'}
        for name,text in sources.items():(root/name).write_text(text)
        e.save(root/'panorama.manifest.json',{'items':[{'path':name,'system':'VRN' if name.startswith('VRN') else 'VCGC'} for name in sources]})
        before={p.name:p.read_bytes() for p in root.iterdir()};c=e.UIController(work);c.pick=lambda kind:str(root);server=e.ui_server(c);t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        try:
            config={'url':f'http://127.0.0.1:{server.server_port}','key':c.key,'target':str(root),'report':str(OUT/'VIA_UI_Demo_Matrix_v0312.html'),'result':str(OUT/'VIA_UI_DOM_Test_v0312.json')};p=home/'test.json';p.write_text(json.dumps(config));result=subprocess.run(['node',str(HERE/'test_ui_dom_v0312.cjs'),str(p)],capture_output=True,text=True,timeout=30)
            print(result.stdout);sys.stderr.write(result.stderr)
            if result.returncode:raise RuntimeError('DOM_TEST_FAILED')
            assert before=={p.name:p.read_bytes() for p in root.iterdir()}
        finally:
            server.shutdown();server.server_close();t.join(3)
            if c.active:c.active.join(3)

if __name__=='__main__':main()
