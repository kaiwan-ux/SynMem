"""Build authentic upstream library once; record commit, compiler, binary and tests."""
import hashlib,json,subprocess,sys
from pathlib import Path
from mini import Mini
ROOT=Path(__file__).resolve().parent
REPO=ROOT/'native_minisketch';BUILD=ROOT/'mini_build';BIN=ROOT/'bin'
URL='https://github.com/bitcoin-core/minisketch.git'
def run(args,cwd=ROOT):
    print('+',' '.join(map(str,args)),flush=True)
    p=subprocess.run(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace')
    with (BIN/'minisketch_build.log').open('a',encoding='utf8') as f:f.write('$ '+' '.join(map(str,args))+'\n'+p.stdout+'\n')
    print(p.stdout,flush=True);p.check_returncode();return p.stdout.strip()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    BIN.mkdir(exist_ok=True);(BIN/'minisketch_build.log').write_text('')
    if not REPO.exists():run(['git','clone',URL,str(REPO)])
    if run(['git','remote','get-url','origin'],REPO)!=URL:raise RuntimeError('unexpected upstream origin')
    if run(['git','status','--porcelain'],REPO):raise RuntimeError('upstream checkout must be clean')
    commit=run(['git','rev-parse','HEAD'],REPO)
    meta=BIN/'minisketch_metadata.json'
    if meta.exists() and json.loads(meta.read_text())['commit']!=commit:raise RuntimeError('upstream commit changed after setup')
    run(['cmake','-S',str(REPO),'-B',str(BUILD),'-DBUILD_SHARED_LIBS=ON','-DCMAKE_BUILD_TYPE=Release'])
    run(['cmake','--build',str(BUILD),'--config','Release','--parallel','2'])
    run(['ctest','--test-dir',str(BUILD),'-C','Release','--output-on-failure','--no-tests=error'])
    candidates=[p for p in BUILD.rglob('*') if p.is_file() and p.name.lower() in ('minisketch.dll','libminisketch.dll','libminisketch.so','libminisketch.dylib')]
    if not candidates:
        candidates=[p for p in BUILD.rglob('libminisketch.so.*') if p.is_file()]
    if not candidates:raise RuntimeError('shared library not produced; see README')
    p=sorted(candidates,key=lambda x:(len(str(x)),str(x)))[0]
    m=Mini(p);m.selftest()
    archive=BIN/'minisketch_source.zip'
    run(['git','archive','--format=zip','--output='+str(archive),commit],REPO)
    meta.write_text(json.dumps(dict(url=URL,commit=commit,library=str(p.relative_to(ROOT)),sha256=sha(p),implementation=m.impl,upstream_tests='PASS',adapter_selftest='PASS',cmake=run(['cmake','--version']),source_dirty=False,source_archive_sha256=sha(archive)),indent=2))
    print('Native minisketch ready:',p,flush=True)
if __name__=='__main__':main()
