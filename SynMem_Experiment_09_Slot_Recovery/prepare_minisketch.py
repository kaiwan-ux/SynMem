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
    import zipfile,shutil
    commit='d44dca4e3f64a8db6335e444fdbb6da2d15a028b'
    archive=ROOT/'minisketch_source.zip'
    if sha(archive)!='b64265e91e4b53996325663654ab8645f00d03c3f449249210e8a01a06f00c8c':raise RuntimeError('source mismatch')
    with zipfile.ZipFile(archive) as z:z.extractall(REPO)
    meta=BIN/'minisketch_metadata.json'
    run(['cmake','-S',str(REPO),'-B',str(BUILD),'-DBUILD_SHARED_LIBS=ON','-DCMAKE_BUILD_TYPE=Release'])
    run(['cmake','--build',str(BUILD),'--config','Release','--parallel','2'])
    run(['ctest','--test-dir',str(BUILD),'-C','Release','--output-on-failure','--no-tests=error'])
    candidates=[p for p in BUILD.rglob('*') if p.is_file() and p.name.lower() in ('minisketch.dll','libminisketch.dll','libminisketch.so','libminisketch.dylib')]
    if not candidates:
        candidates=[p for p in BUILD.rglob('libminisketch.so.*') if p.is_file()]
    if not candidates:raise RuntimeError('shared library not produced; see README')
    p=sorted(candidates,key=lambda x:(len(str(x)),str(x)))[0]
    m=Mini(p);m.selftest()
    meta.write_text(json.dumps(dict(url=URL,commit=commit,library=str(p.relative_to(ROOT)),sha256=sha(p),implementation=m.impl,upstream_tests='PASS',adapter_selftest='PASS',cmake=run(['cmake','--version']),source_dirty=False,source_archive_sha256=sha(archive)),indent=2))
    print('Native minisketch ready:',p,flush=True)
if __name__=='__main__':main()
