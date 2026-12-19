"""Launch the supplied TCP handler and a separate loopback client, then clean up."""
import json, os, secrets, subprocess, sys, threading
from pathlib import Path
from server import Authority, Server, Handler, load_engine, scenarios

def run(name, out):
    config = 'configs/' + name + '.json'
    cfg = json.loads(Path(config).read_text())
    root = str(Path('../..').resolve())
    Store, hashes, changes = load_engine(root, False)
    assert not changes
    au = Authority(Store, {(n,p) for n,p,_,_ in scenarios(cfg)}, str(Path.cwd()))
    with Server(('127.0.0.1',0),Handler) as srv:
        srv.authority, srv.hashes, srv.profiles = au, hashes, cfg['profiles']
        srv.token = secrets.token_hex(32)
        def serve():
            try:
                srv.serve_forever()
            finally:
                au.close()
        worker = threading.Thread(target=serve)
        worker.start()
        try:
            subprocess.run([sys.executable,'client.py','--project-root',root,'--config',config,
                '--deployment','loopback','--port',str(srv.server_address[1]),'--out',out],
                env=dict(os.environ,E03_TOKEN=srv.token),check=True)
        finally:
            srv.shutdown()
            worker.join()
if __name__ == '__main__':
    run(*sys.argv[1:])
