"""Run from the project root with python3 tests/profiles.py."""
import io,json,os,subprocess,sys,tempfile,time,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from generate import DEFAULT,generate,validate
from urllib.request import urlopen

def probe(binary,lib,config):
    env=dict(os.environ,LD_PRELOAD=str(lib),STRATA_CONFIG=str(config))
    process=subprocess.Popen(binary,env=env,stderr=subprocess.PIPE)
    try:
        if config.exists():
            time.sleep(1.3)
            with urlopen('http://127.0.0.1:19469/v1/stats',timeout=2) as stream:
                sample=json.load(stream)
        else:
            sample=json.loads(process.stderr.readline())
        assert sample['pid']==process.pid
        return sample
    finally:
        process.terminate()
        process.wait()

for classes in ([],[[12,3]],[[64,0]],[[64,1],[64,3]],[[64,500000]],[[64,'abc']],[[64,True]]):
    try:validate(dict(DEFAULT,classes=classes))
    except ValueError:continue
    raise AssertionError('Bad class accepted')

for features in ['','trace','cpu live','memory live','cpu memory','pool live','pool trace live','trace pool cpu memory live']:
    cfg=dict(DEFAULT,port=19469,classes=[[512,9],[128,24]],alignment=128)
    for k in ['trace','cpu','memory','pool','live']:cfg[k]=k in features.split()
    blob,built=generate(cfg)
    assert built
    with tempfile.TemporaryDirectory() as d:
        zipfile.ZipFile(io.BytesIO(blob)).extractall(d)
        out=Path(d)
        base=out/'build/x86_64'
        lib=base/'libstrata_probe.so'
        assert lib.exists()==bool(cfg['memory'] or cfg['cpu'] or cfg['pool'])
        assert (out/'src/hooks.cpp').exists()==cfg['memory']
        assert (out/'strata.ini').exists()==cfg['live']
        subprocess.run(['make','examples'],cwd=out,check=True,stdout=subprocess.DEVNULL)
        for name in ['example-c','example-cpp']:
            subprocess.run([base/name],check=True,stdout=subprocess.DEVNULL)
        symbols=subprocess.check_output(['nm',base/'libstrata.a'],text=True)
        assert ('st_active' in symbols)==cfg['trace']
        if lib.exists():
            s=probe(['/bin/sleep','5'],lib,out/'strata.ini')
            assert ('cpu' in s)==cfg['cpu'] and ('rates' in s)==cfg['memory']
            assert 'classes' not in s
    print('OK',features or 'release',flush=True)
