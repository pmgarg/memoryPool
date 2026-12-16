"""Build every valid feature combination and run both examples on each architecture."""
import io, itertools, json, os, subprocess, sys, tempfile, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from generate import DEFAULT,generate

keys=('trace','cpu','memory','pool','live')
for target in ['x86_64','aarch64']:
    env=os.environ.copy()
    run=[]
    if target=='aarch64':
        if 'STRATA_ARM_SYSROOT' in env:
            env['SYSROOT']=env['STRATA_ARM_SYSROOT']
        run=['qemu-aarch64','-L',env.get('QEMU_LD_PREFIX','/usr/aarch64-linux-gnu')]
    count=0
    for flags in itertools.product([False,True],repeat=5):
        trace,cpu,memory,pool,live=flags
        probe=cpu or memory or pool
        cfg=dict(DEFAULT,target=target,classes=[[2048,8],[256,16]],history=(16,64,128,256)[count%4],
                 alignment=(64,128,256)[count%3],**dict(zip(keys,flags)))
        if live and not probe:
            try: generate(cfg)
            except ValueError: continue
            raise AssertionError('Empty HTTP profile accepted')
        blob,built=generate(cfg)
        assert built, target
        with tempfile.TemporaryDirectory() as d:
            z=zipfile.ZipFile(io.BytesIO(blob))
            assert z.testzip() is None
            assert ('src/hooks.cpp' in z.namelist())==memory
            assert ('strata.ini' in z.namelist())==live
            assert ('src/probe.cpp' in z.namelist())==probe
            assert json.loads(z.read('profile.json'))==cfg
            z.extractall(d)
            base=Path(d)/'build'/target
            lib=base/'libstrata_probe.so'
            assert lib.exists()==probe
            if probe:
                assert lib.read_bytes()[18:20]==(b'\xb7\0' if run else b'>\0')
                symbols=subprocess.check_output(['nm','-D',lib],text=True)
                assert (' T malloc' in symbols)==memory
                assert ('clock_gettime' in symbols)
            assert ('st_recent' in subprocess.check_output(['nm',base/'libstrata.a'],text=True))==trace
            subprocess.run(['make','-j2','examples'],cwd=d,env=env,check=True,stdout=subprocess.DEVNULL)
            for name in ('example-c','example-cpp'):
                subprocess.run(run+[base/name],check=True,stdout=subprocess.DEVNULL,timeout=10)
            count+=1
            print(target,count,','.join(k for k,v in zip(keys,flags) if v) or 'release','OK',flush=True)
    assert count==30
