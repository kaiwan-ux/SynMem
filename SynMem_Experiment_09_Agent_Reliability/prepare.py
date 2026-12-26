"""Build the supplied upstream official codec, run its own tests, record provenance."""
import hashlib,json,os,re,subprocess,sys
from pathlib import Path
from official import ROOT,EXE,Bridge,OfficialEncoder,OfficialDecoder
REPO=ROOT/'official_riblt'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(args,cwd=REPO):
    print(' '.join(map(str,args)),flush=True)
    r=subprocess.run(args,cwd=cwd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    print(r.stdout,flush=True)
    r.check_returncode()
    return r.stdout
def verify_source():
    expected=json.loads((ROOT/'upstream_source_hashes.json').read_text())
    for name,h in expected.items():
        if sha(REPO/name)!=h:raise RuntimeError('upstream source hash mismatch: '+name)
    return expected
def verify_codec(exe=EXE):
    a=Bridge(exe);b=Bridge(exe)
    try:
        for x,y in [(set(),set()),({1,2,3},{2,3,4}),(set(range(800)),set(range(100,900))),({0,2**64-1},{0,2**63})]:
            enc=OfficialEncoder(x,a);dec=OfficialDecoder(y,b)
            for i in range(128):
                dec.append(enc.take(32))
                if dec.proposal()==(x-y,y-x):break
            else:raise RuntimeError('official codec failed exact difference test')
    finally:a.close();b.close()
def main():
    upstream=verify_source()
    try:
        v=subprocess.run(['go','version'],capture_output=True,text=True,timeout=10)
        m=re.match(r'go version go(\d+)\.(\d+)',v.stdout)
        if v.returncode or not m or tuple(map(int,m.groups()))<(1,21):raise ValueError('Go 1.21+ required')
    except (OSError,ValueError,subprocess.TimeoutExpired) as e:
        raise SystemExit('Go compiler 1.21+ not found. Install it from https://go.dev/dl/ and reopen terminal.') from e
    (ROOT/'bin').mkdir(exist_ok=True)
    log=run(['go','mod','download'])+run(['go','mod','verify'])+run(['go','test','./...'])
    log+=run(['go','build','-trimpath','-o',str(EXE),'./cmd/synmembridge'])
    log+=run(['go','version','-m',str(EXE)])
    (ROOT/'bin'/'build.log').write_text(log,encoding='utf-8')
    verify_source();verify_codec()
    metadata=dict(upstream_commit='4afa6bc06cb2237d9ea273a51d97a7e05b3f573b',upstream_archive_sha256='a8061782c11eba6b564471b81ca8f070f96e99518a885f1101fec1e9b985a88a',upstream_files=upstream,go_version=v.stdout.strip(),bridge_source_sha256=sha(REPO/'cmd/synmembridge/main.go'),executable_sha256=sha(EXE),upstream_tests='PASS',bridge_selftest='PASS',build_log_sha256=sha(ROOT/'bin'/'build.log'))
    (ROOT/'bin'/'build_metadata.json').write_text(json.dumps(metadata,indent=2))
    print('Official upstream tests and bridge conformance: PASS')
if __name__=='__main__':main()
