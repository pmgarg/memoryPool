"""Single-operator dashboard. Only connect to endpoints approved in targets.json."""
import argparse
import advisor
import math
import collections
import concurrent.futures
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from generate import ROOT, DEFAULT, generate, check

lock=threading.Lock()
build_lock=threading.BoundedSemaphore(2)
analysis_lock=threading.BoundedSemaphore(1)
last_seen={}
children=[]
routes={}
history=collections.defaultdict(lambda:collections.deque(maxlen=60))
latest={}
demo=[]
names=['IQ capture','Channel filter','FFT engine','Frame decoder']

def identity(t):
    check(type(t) is dict and type(t.get('ip')) is str,'Invalid host')
    ip=str(ipaddress.IPv4Address(t['ip']))
    port=t['port']
    check(type(port) is int and 0<port<65536,'Invalid port')
    key=f'{ip}:{port}'
    if t.get('jump'):
        key+=f" via {t['user']}@{ip} through {t['jump']}"
    return key

def configure():
    access=json.loads((ROOT/'targets.json').read_text())
    for key in access['direct']:
        ip,port=key.split(':')
        check(key==identity(dict(ip=ip,port=int(port))),'Invalid endpoint')
        routes[key]=(ip,int(port))
    for t in access['tunnels']:
        key=identity(t)
        check(re.fullmatch(r'[a-zA-Z0-9_][\w.-]*',t['user']) and
              re.fullmatch(r'[a-zA-Z0-9_][\w.@-]*(?::[0-9]+)?',t['jump']),'Invalid SSH route')
        local=t['local']
        check(type(local) is int and 1024<=local<=65535,'Invalid forwarding port')
        cmd=['ssh']+(['-F',os.environ['STRATA_SSH_CONFIG']] if os.getenv('STRATA_SSH_CONFIG') else [])+['-NT','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
             '-o','ExitOnForwardFailure=yes','-o','ServerAliveInterval=15',
             '-J',t['jump'],'-L',f"127.0.0.1:{local}:127.0.0.1:{t['port']}",
             f"{t['user']}@{t['ip']}"]
        child=subprocess.Popen(cmd,stdin=subprocess.DEVNULL)
        children.append(child)
        routes[key]=('127.0.0.1',local,child)

def checked_snapshot(v):
    def number(x):
        return x is None or (type(x) in (int,float) and 0<=x<1e24 and math.isfinite(x))
    check(type(v) is dict and v.get('version')==1 and type(v.get('pid')) is int and
          type(v.get('time_ms')) is int and v['pid']>0 and 'history' not in v,'Invalid probe data')
    for k in ['cpu','rss','heap','data','bss']:check(number(v.get(k)),'Invalid measurement')
    for k,limit in [('classes',24),('threads',256),('active',288),('recent',144)]:
        items=v.get(k,[])
        check(type(items) is list and len(items)<=limit and all(type(x) is dict for x in items),'Invalid list')
    classes=v.get('classes',[])
    for c in classes:
        check(all(type(c.get(k)) is int for k in ('size','count','used','peak','misses')) and
              0<c['size']<=536870912 and 0<=c['used']<=c['peak']<=c['count'] and
              0<c['count']<=262144 and c['misses']>=0,'Invalid class')
    check(sum(c['count'] for c in classes)<=262144,'Invalid capacity')
    for t in v.get('threads',[]):
        check(type(t.get('tid')) is int and type(t.get('name')) is str and number(t.get('cpu')),'Invalid thread')
    rates=v.get('rates',{})
    check(type(rates) is dict and all(number(x) for x in rates.values()),'Invalid rates')
    for r in v.get('active',[])+v.get('recent',[]):
        check(all(type(r.get(k)) is int and r[k]>=0 for k in ('class','slot','bytes','tag','born_ms','freed_ms'))
              and r['class']<len(classes) and str(r.get('id','')).isdigit(),'Invalid record')
    return classes

def fetch(key):
    ip,port,*tunnel=routes[key]
    conn=http.client.HTTPConnection(ip,port,timeout=0.55)
    try:
        if tunnel and tunnel[0].poll() is not None:
            raise ValueError('Tunnel stopped')
        conn.request('GET','/v1/stats')
        response=conn.getresponse()
        check(response.status==200,'Invalid response')
        v=json.loads(response.read(262145))
        classes=checked_snapshot(v)
        rates=v.get('rates',{})
        point=dict(t=v['time_ms'],cpu=v.get('cpu'),rss=v.get('rss'),
                   used=sum(x['size']*x['used'] for x in classes),
                   total=sum(x['size']*x['count'] for x in classes),
                   count=sum(x['used'] for x in classes),
                   rate=None if rates.get('malloc') is None else rates['malloc']+(rates.get('new') or 0))
        with lock:
            q=history[key]
            old=latest.get(key,{})
            if old.get('pid')!=v['pid'] or old.get('instance')!=v.get('instance') or (q and point['t']<q[-1]['t']):
                q.clear()
            if not q or point['t']!=q[-1]['t']:
                q.append(point)
                last_seen[key]=time.monotonic()
            latest[key]=v
    except (OSError,http.client.HTTPException,ValueError,TypeError,KeyError,AttributeError,RecursionError,OverflowError):
        with lock:
            latest[key]={}
    finally:
        conn.close()

def poll():
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        while True:
            start=time.monotonic()
            list(pool.map(fetch,routes))
            time.sleep(max(0,1+start-time.monotonic()))

def read(t):
    key=identity(t)
    if key not in routes:
        return dict(error='Approve this endpoint in targets.json and restart the portal.')
    with lock:
        if not latest.get(key):return dict(error='No probe response')
        if time.monotonic()-last_seen[key]>3.5:return dict(error='Stale probe data')
        return dict(latest[key],history=list(history[key]))

def export_records(t):
    v=read(t)
    check('active' in v,'Trace data unavailable')
    ip,port,*_=routes[identity(t)]
    classes=v['classes']
    check(len(classes)<=24 and sum(c['count'] for c in classes)<=262144,'Invalid class counts')
    pages=[]
    for index,c in enumerate(classes):
        for offset in range(0,c['count'],1024):
            conn=http.client.HTTPConnection(ip,port,timeout=3)
            try:
                conn.request('GET',f'/v1/records?class={index}&offset={offset}')
                response=conn.getresponse()
                check(response.status==200,'Probe cannot export records')
                page=response.read(262145)
                obj=json.loads(page)
                check(obj['pid']==v['pid'] and obj['capacity']==c['count'] and obj.get('instance')==v.get('instance') and obj['size']==c['size'] and obj.get('class',index)==index and obj.get('offset',offset)==offset,'Process changed during export')
                pages.append(page)
            finally:
                conn.close()
    return b'{"pages":['+b','.join(pages)+b']}'

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send(self,data,status=200,mime='application/json',built=None):
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'self'")
        if built is not None:
            self.send_header('X-Compiled','yes' if built else 'no')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.path in ('/manual.pdf','/design.pdf'):
            file='User-Manual.pdf' if self.path=='/manual.pdf' else 'Engineering-Design.pdf'
            return self.send((ROOT/'docs'/file).read_bytes(),mime='application/pdf')
        if self.path=='/api/setup':
            return self.send(json.dumps(dict(profile=DEFAULT,targets=demo,providers=advisor.configured())).encode())
        static={'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),
                '/style.css':('style.css','text/css'),'/favicon.svg':('favicon.svg','image/svg+xml')}
        if self.path not in static: return self.send_error(404)
        f,mime=static[self.path]
        self.send((ROOT/'web'/f).read_bytes(),mime=mime+'; charset=utf-8')
    def do_POST(self):
        self.connection.settimeout(15)
        try:
            check(self.headers.get('Sec-Fetch-Site') in (None,'same-origin','none'),'Cross-site request refused')
            check(self.headers.get('Content-Type')=='application/json','Expected JSON')
            n=int(self.headers.get('Content-Length','0'))
            check(0<n<=32768,'Invalid request length')
            data=json.loads(self.rfile.read(n))
            if self.path=='/api/sample':
                check(type(data) is list and len(data)<=32,'Limit is 32 endpoints')
                return self.send(json.dumps([read(t) for t in data]).encode())
            if self.path=='/api/records':
                with build_lock:
                    return self.send(export_records(data))
            if self.path=='/api/profile':
                from generate import validate
                return self.send(json.dumps(validate(data)).encode())
            if self.path=='/api/analyze':
                check(type(data.get('options')) is dict,'Missing options')
                if not analysis_lock.acquire(blocking=False):
                    return self.send(b'"Another analysis is running. Retry shortly."',429)
                try:
                    report=advisor.analyze(read(data['target']),data['options'])
                finally:
                    analysis_lock.release()
                return self.send(json.dumps(report).encode())
            if self.path=='/api/build':
                with build_lock:
                    payload,built=generate(data)
                return self.send(payload,200,'application/zip',built)
            self.send_error(404)
        except (ValueError,KeyError,TypeError,AttributeError,RecursionError,OverflowError) as e:
            if self.path=='/api/analyze' and not isinstance(e,ValueError):
                return self.send(b'"Invalid analysis request"',400)
            self.send(json.dumps(str(e)).encode(),400)
        except (OSError,http.client.HTTPException):
            self.send(b'"Probe connection lost"',502)
        except subprocess.SubprocessError:
            self.send(b'"Build failed. Check compiler and sysroot in the portal terminal."',500)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--version',action='version',version='Strata '+(ROOT/'VERSION').read_text().strip())
    p.add_argument('--local-model',action='store_true')
    p.add_argument('--demo',action='store_true')
    p.add_argument('--bind',default='127.0.0.1')
    p.add_argument('--port',default=3000,type=int)
    args=p.parse_args()
    server=ThreadingHTTPServer((args.bind,args.port),Handler)
    signal.signal(signal.SIGTERM,lambda *_:exit(0))
    with tempfile.TemporaryDirectory() as d:
        try:
            if args.local_model:advisor.launch_local(ROOT,d,children)
            configure()
            if args.demo:
                binary=ROOT/'build/x86_64'
                for i,name in enumerate(names):
                    port=9411+i
                    cfg=Path(d)/str(port)
                    cfg.write_text(f'bind=127.0.0.1\nport={port}\n')
                    env=dict(os.environ,STRATA_CONFIG=str(cfg),LD_PRELOAD=str(binary/'libstrata_probe.so'))
                    children.append(subprocess.Popen([binary/'workload',str(i)],env=env))
                    demo.append(dict(name=name,ip='127.0.0.1',port=port))
            threading.Thread(target=poll,daemon=True).start()
            print(f'Strata on {args.bind}:{args.port}',flush=True)
            server.serve_forever()
        finally:
            for child in children:
                child.terminate()
            for child in children:
                try:child.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
if __name__=='__main__':main()
