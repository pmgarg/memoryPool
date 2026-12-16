"""Opt-in local Ollama and compatible API integration. Uses a synthetic CPU record."""
import sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import advisor
base=os.environ.get('STRATA_OLLAMA_URL','http://127.0.0.1:11434')
assert base.startswith(('http://127.0.0.1:','http://localhost:'))
os.environ.update(STRATA_COMPATIBLE_SCHEMA='1',STRATA_COMPATIBLE_URL=base+'/v1',COMPATIBLE_API_KEY='')
snapshot={'pid':123,'time_ms':122000,'cpu':33,'history':[{'cpu':33}], 'threads':[{'cpu':25,'tid':1}]}
for provider,url in [('ollama',base),('compatible',base+'/v1')]:
    report=advisor.analyze(snapshot,dict(provider=provider,url=url,model=sys.argv[1],consent=True,question='How busy is my CPU?'))
    assert report['engine']==provider and report['focus']=='cpu',report['warning']
    print(provider,report['focus'],report['decision'],'OK')
