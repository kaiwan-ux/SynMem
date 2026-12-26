"""Fail-closed pipeline: native builds, tests, study, audit, self-contained review ZIP."""
import argparse,datetime,hashlib,json,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        h,n=line.split('  ',1)
        if sha(ROOT/n)!=h:raise RuntimeError('source hash mismatch: '+n)
def main():
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group();g.add_argument('--smoke',action='store_true');g.add_argument('--local-smoke',action='store_true');a=p.parse_args()
    stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    dest=ROOT/'results'/('e09_'+stamp);dest.parent.mkdir(exist_ok=True)
    log=dest.parent/('console_'+stamp+'.txt');log.touch()
    def run(*args):
        with log.open('a',encoding='utf8') as f:
            f.write('\n> '+str(args)+'\n');f.flush()
            proc=subprocess.Popen([sys.executable,*args],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace')
            try:
                for line in proc.stdout:print(line,end='',flush=True);f.write(line);f.flush()
                if proc.wait():raise RuntimeError('failed stage: '+args[0])
            except BaseException:
                if proc.poll() is None:proc.terminate();proc.wait()
                raise
    ok=False
    try:
        verify()
        if sys.flags.optimize:raise RuntimeError('Disable Python optimization for audits')
        run('-m','unittest','discover','-s','tests','-v')
        if not a.local_smoke:
            run('prepare.py');run('prepare_minisketch.py')
        flags=['--smoke'] if a.smoke else ['--local-smoke'] if a.local_smoke else []
        run('study.py','--out',str(dest),*flags);run('audit_report.py',str(dest))
        ok=True
    except BaseException as e:
        with log.open('a',encoding='utf8') as f:f.write('\nPIPELINE FAILED: '+repr(e)+'\n')
        raise
    finally:
        suffix=('local_smoke' if a.local_smoke else 'smoke' if a.smoke else 'complete') if ok else 'incomplete'
        out=ROOT/f'e09_review_{stamp}_{suffix}.zip'
        files={'console.txt':log}
        if dest.exists():files.update({'results/'+x.relative_to(dest).as_posix():x for x in dest.rglob('*') if x.is_file()})
        for name in ('build_metadata.json','build.log','minisketch_metadata.json','minisketch_build.log','minisketch_source.zip'):
            p=ROOT/'bin'/name
            if p.is_file():files['build/'+name]=p
        for line in (ROOT/'SHA256SUMS').read_text().splitlines():
            _,name=line.split('  ',1);p=ROOT/name
            if p.is_file():files['source/'+name]=p
        files['source/SHA256SUMS']=ROOT/'SHA256SUMS'
        with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for name,p in files.items():z.write(p,name)
            z.writestr('SHA256SUMS.json',json.dumps({n:sha(p) for n,p in files.items()},indent=2))
        with zipfile.ZipFile(out) as z:
            if z.testzip() is not None:raise RuntimeError('archive CRC failure')
        print(('SUCCESS: ' if ok else 'INCOMPLETE: ')+'Upload '+str(out),flush=True)
if __name__=='__main__':main()
