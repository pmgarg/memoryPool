"""Provider request contracts, redaction, consent, snapshot freshness, restart and errors."""
import sys,os,json,time
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import advisor,portal
v=dict(version=1,pid=88,time_ms=47000,instance='test',cpu=95,rss=6000,threads=[dict(name='never-send-name',tid=1234,cpu=92)],
       classes=[dict(size=512,used=7,peak=9,count=10,misses=1)],active=[dict(id='78901',slot=0,tag=455,
       born_ms=10000,freed_ms=0,bytes=1,**{'class':0})],history=[dict(t=1,cpu=95,rss=5000)])
calls=[]
class MockHTTP:
    def __init__(self,host,port,timeout): self.host=host
    def request(self,method,path,data,headers):
        body=json.loads(data)
        assert b'never-send-name' not in data and b'78901' not in data and b'1234' not in data
        assert method=='POST' and body['model']=='test'
        if self.host=='api.anthropic.com':
            assert path=='/v1/messages' and headers['x-api-key']=='dummy-secret' and 'system' in body
        else:
            assert path=='/v1/chat/completions' and headers['Authorization']=='Bearer dummy-secret'
        calls.append((self.host,path))
    def getresponse(self):
        text=json.dumps({'tool':'cpu' if len(calls)%2 else 'correlate_load'})
        payload={'content':[{'type':'text','text':text}]} if self.host=='api.anthropic.com' else {'choices':[{'message':{'content':text}}]}
        return SimpleNamespace(status=200,read=lambda _:json.dumps(payload))
    def close(self):pass
with patch.dict(os.environ,{'STRATA_COMPATIBLE_URL':'https://models.example.org/v1'}),patch('http.client.HTTPSConnection',MockHTTP):
    for provider in ['openai','anthropic','compatible']:
        o=dict(provider=provider,question='How busy is the CPU?',model='test',url='https://models.example.org/v1',key='dummy-secret')
        try:advisor.analyze(v,o)
        except ValueError:pass
        else:raise AssertionError('Consent bypassed')
        r=advisor.analyze(v,dict(o,consent=True))
        assert r['engine']==provider and 'dummy-secret' not in json.dumps(r) and r['decision']=='correlate_load'
    assert len(calls)==6
    r=advisor.analyze(v,dict(o,consent=True,url='https://unapproved.example.org'))
    assert r['engine']=='rules' and r['warning'] and len(calls)==6
    with patch.object(MockHTTP,'getresponse',lambda self:SimpleNamespace(status=401)):
        r=advisor.analyze(v,dict(o,consent=True))
        assert '401' in r['warning'] and 'dummy-secret' not in json.dumps(r)
def cli(cmd,**kw):
    assert '--tools' in cmd and cmd[cmd.index('--tools')+1]=='' and '--strict-mcp-config' in cmd
    assert not kw.get('shell') and '--no-session-persistence' in cmd
    return SimpleNamespace(returncode=0,stdout='cpu' if 'Allowed options: cpu' in kw['input'] else 'measure_latency')
with patch('shutil.which',return_value='/fixture/claude'),patch('subprocess.run',cli):
    assert advisor.analyze(v,dict(provider='claude',model='test',question='CPU',consent=True))['decision']=='measure_latency'
with patch('advisor.invoke',return_value='choose an unsupported operation'):
    assert advisor.analyze(v,dict(provider='local',question='CPU'))['engine']=='rules'
assert '12 blocks' in advisor.pool(v)[2]
assert '37.0 s' in advisor.lifetime(v)[1]
for bad in [dict(cpu='nan'),dict(classes=[{}]),dict(threads=[None]),dict(classes=[dict(v['classes'][0],count=0)])]:
    try:portal.checked_snapshot({k:x for k,x in dict(v,**bad).items() if k!='history'})
    except ValueError:pass
    else:raise AssertionError('Invalid metric accepted')
target=dict(ip='127.0.0.1',port=19495)
key=portal.identity(target)
portal.routes[key]=(target['ip'],target['port'])
class Probe:
    def __init__(self,*a,**kw):pass
    def request(self,*a):pass
    def getresponse(self):
        return SimpleNamespace(status=200,read=lambda _:json.dumps({k:x for k,x in v.items() if k!='history'}))
    def close(self):pass
with patch('http.client.HTTPConnection',Probe):
    portal.fetch(key)
    assert portal.read(target)['pid']==88
    portal.last_seen[key]-=5
    portal.fetch(key)
    assert 'Stale' in portal.read(target)['error']
    v.update(instance='new',time_ms=49000)
    portal.fetch(key)
    assert len(portal.read(target)['history'])==1
print('Provider contracts, consent, redaction, HTTP 401, malformed inputs, stale probe and PID reuse passed')
