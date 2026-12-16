"""Smoke-test the preload on a long-running workload natively or with QEMU."""
import json,os,subprocess,sys,tempfile,time
from pathlib import Path
from urllib.request import urlopen
arm='--arm' in sys.argv
binary=Path('build', 'aarch64' if arm else 'x86_64').resolve()
with tempfile.TemporaryDirectory() as d:
    ini=Path(d)/'config.ini'
    ini.write_text('bind=127.0.0.1\nport=19422\n')
    env=os.environ.copy()
    extra={'LD_PRELOAD':str(binary/'libstrata_probe.so'),'STRATA_CONFIG':str(ini)}
    cmd=[]
    if arm:
        cmd=['qemu-aarch64','-L',os.environ.get('QEMU_LD_PREFIX','/usr/aarch64-linux-gnu')]
        for k,v in extra.items():cmd+=['-E',k+'='+v]
    else:env.update(extra)
    child=subprocess.Popen(cmd+[binary/'workload','2'],env=env)
    try:
        time.sleep(2.6)
        with urlopen('http://127.0.0.1:19422/v1/stats',timeout=3) as stream:
            s=json.load(stream)
        worker=next(t['cpu'] for t in s['threads'] if t['name']=='sample-worker')
        print('Process',s['cpu'],'worker',worker,'rates',s['rates'])
        assert s['cpu']>0 and worker>0 and s['cpu']+3>=worker
        assert s['rates']['malloc']>0 and s['rates']['new']>0
        assert len(s['classes'])==6 and s['active'] and s['recent']
    finally:
        child.terminate()
        child.wait()
