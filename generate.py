"""Validate a pool profile, build a minimal SDK, return a ZIP."""
import io
import ipaddress
import json
import os
import platform
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
DEFAULT = dict(target='x86_64', alignment=64, history=256, trace=True, cpu=True, memory=True,
               live=True, pool=True, bind='127.0.0.1', port=9411,
               classes=[[64,512],[256,256],[1024,128],[4096,96],[16384,64],[65536,32]])

def check(ok, reason):
    if not ok:
        raise ValueError(reason)

def validate(cfg):
    if isinstance(cfg,dict) and 'history' not in cfg:
        cfg=dict(cfg,history=256)  # v0.1 profile
    check(isinstance(cfg,dict) and cfg.keys()==DEFAULT.keys(),'Invalid profile keys')
    check(cfg['target'] in ('x86_64','aarch64'),'Invalid target')
    for k in ('trace','cpu','memory','live','pool'):
        check(type(cfg[k]) is bool,'Invalid switch')
    check(type(cfg['history']) is int and cfg['history'] in (16,64,128,256),'Invalid release history length')
    a=cfg['alignment']
    check(type(a) is int and a in (64,128,256),'Invalid alignment')
    check(type(cfg['port']) is int and 1<=cfg['port']<=65535,'Invalid port')
    check(isinstance(cfg['bind'],str) and str(ipaddress.IPv4Address(cfg['bind']))==cfg['bind'],'Invalid bind address')
    rows=cfg['classes']
    check(isinstance(rows,list) and 1<=len(rows)<=24,'Choose 1–24 classes')
    for row in rows:
        check(type(row) is list and len(row)==2 and all(type(x) is int and x>0 for x in row),'Sizes and counts must be positive integers')
        check(row[0]%a==0,f'Sizes must be multiples of {a} bytes')
    check(len({r[0] for r in rows})==len(rows),'Class sizes must be unique')
    check(sum(b*n for b,n in rows)<=512*1024**2 and sum(n for b,n in rows)<=262144,
          'Limit is 512 MiB of payload and 262,144 slots')
    cfg['classes']=sorted(rows)
    check(not cfg['live'] or cfg['cpu'] or cfg['memory'] or cfg['pool'],'Select at least one live metric')
    return cfg

def header(cfg):
    fields=dict(ALIGNMENT=cfg['alignment'],TRACE=cfg['trace'],HISTORY=cfg['history'],
                HTTP=cfg['live'],CPU=cfg['cpu'],MEMORY=cfg['memory'],LIVE_POOL=cfg['pool'])
    macros=''.join(f'#define ST_{k} {int(v)}\n' for k,v in fields.items())
    sep=' '+chr(92)+'\n '
    return '#pragma once\n'+macros+'#define ST_CLASSES(X)'+sep+sep.join(
        f'X({i},{b},{n})' for i,(b,n) in enumerate(cfg['classes']))+'\n'

def generate(cfg):
    cfg=validate(cfg)
    target=cfg['target']
    probe=cfg['pool'] or cfg['cpu'] or cfg['memory']
    files=['include/strata.h','include/strata.hpp','src/pool.c','examples/basic.c','examples/pmr.cpp','docs/INTEGRATION.md','VERSION']
    if probe:
        files.append('src/probe.cpp')
    if cfg['memory']:
        files.extend(['src/hooks.cpp','include/strata_heap.h'])
    with tempfile.TemporaryDirectory() as d:
        out=Path(d)
        for f in files:
            (out/f).parent.mkdir(exist_ok=True)
            shutil.copyfile(ROOT/f,out/f)
        make=(ROOT/'Makefile').read_text().split('\ndemo:')[0].replace('TARGET ?= x86_64','TARGET ?= '+target)
        (out/'Makefile').write_text(make.replace('all demo test examples','all examples'))
        (out/'include/strata_config.h').write_text(header(cfg))
        (out/'profile.json').write_text(json.dumps(cfg,indent=2))
        if cfg['live']:
            (out/'strata.ini').write_text(f"bind={cfg['bind']}\nport={cfg['port']}\n")
        env=os.environ.copy()
        if target=='aarch64' and env.get('STRATA_ARM_SYSROOT'):
            env['SYSROOT']=env['STRATA_ARM_SYSROOT']
        prefix=env.get('CROSS','' if target==platform.machine() else target+'-linux-gnu-')
        compiled=all(shutil.which(name) for name in
                     ('make',prefix+'gcc',prefix+'g++',prefix+'ar'))
        if compiled:
            # The generator owns the output directory, target and compiler family.
            for variable in ('MAKEFLAGS','MFLAGS','MAKEOVERRIDES','MAKEFILES','OUT'):
                env.pop(variable,None)
            env['TARGET']=target
            env['CROSS']=prefix
            subprocess.run(['make','-j2','all','examples'],cwd=d,env=env,check=True,timeout=45,
                           stdout=subprocess.DEVNULL)
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for f in sorted(out.rglob('*')):
                if f.is_file() and ('build' not in f.parts or f.suffix in ('.so','.a')):
                    z.write(f,f.relative_to(out))
        return buf.getvalue(),bool(compiled)

if __name__=='__main__':
    import sys
    cfg=json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv)>1 else DEFAULT.copy()
    data,built=generate(cfg)
    dest=Path('strata-'+cfg['target']+'.zip')
    dest.write_bytes(data)
    print(dest,'with libraries' if built else 'source only')
