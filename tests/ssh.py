"""Loopback-only forwarding fixture. Requires AsyncSSH for the two test SSH nodes."""
import asyncio,sys,tempfile,json,os
from pathlib import Path
import asyncssh
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import portal

async def verify():
    client=asyncssh.generate_private_key('ssh-ed25519')
    host=asyncssh.generate_private_key('ssh-ed25519')
    hits=[]
    def node(dest):
        class Hop(asyncssh.SSHServer):
            def public_key_auth_supported(self):return True
            def validate_public_key(self,user,key):return user=='lab' and key==client.convert_to_public()
            def connection_requested(self,host,port,*_):
                if host=='127.0.0.1' and port==dest:
                    hits.append(dest)
                    return True
                return False
        return Hop
    async def start(dest):
        return await asyncssh.create_server(node(dest),'127.0.0.1',0,server_host_keys=[host])
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        portal.ROOT=root
        target=dict(ip='127.0.0.1',port=9411,user='lab',jump='lab@fixture',local=19488)
        (root/'targets.json').write_text(json.dumps(dict(direct=[],tunnels=[target])))
        client.write_private_key(root/'id')
        (root/'id').chmod(0o600)
        async with await start(9411) as board, await start(board.get_port()) as gateway:
            key=host.export_public_key().decode().strip()
            (root/'hosts').write_text(''.join(f'[127.0.0.1]:{port} {key}\n' for port in [gateway.get_port(),board.get_port()]))
            cfg=root/'ssh_config'
            cfg.write_text(f'''Host fixture
    HostName 127.0.0.1
    Port {gateway.get_port()}
Host 127.0.0.1
    Port {board.get_port()}
Host *
    IdentityFile {root}/id
    IdentitiesOnly yes
    UserKnownHostsFile {root}/hosts
    BatchMode yes
    StrictHostKeyChecking yes
''')
            os.environ['STRATA_SSH_CONFIG']=str(cfg)
            portal.configure()
            try:
                for _ in range(30):
                    await asyncio.sleep(.1)
                    await asyncio.to_thread(portal.fetch,portal.identity(target))
                    if portal.read(target).get('pid'):break
                assert portal.read(target).get('pid') and hits[0]==board.get_port() and 9411 in hits
                print('OpenSSH ProxyJump through two isolated test SSH nodes to live probe OK')
            finally:
                for proc in portal.children:
                    proc.terminate()
                    await asyncio.to_thread(proc.wait,5)
asyncio.run(verify())
