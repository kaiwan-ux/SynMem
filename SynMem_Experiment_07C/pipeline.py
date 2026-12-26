"""One command: verify package, run tests, build genuine codec, benchmark, audit, pack."""
import argparse,datetime,hashlib,json,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify_package():
    for line in (ROOT/'SHA256SUMS').read_text().splitlines():
        h,name=line.split('  ',1)
        if sha(ROOT/name)!=h:raise RuntimeError('package source changed: '+name)
def main():
    p=argparse.ArgumentParser();p.add_argument('--smoke',action='store_true');args=p.parse_args()
    verify_package()
    stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    dest=ROOT/'results'/('e07c_'+stamp);dest.parent.mkdir(exist_ok=True)
    log=dest.parent/('console_'+stamp+'.txt')
    def run(*parts):
        with log.open('a',encoding='utf8') as f:
            f.write('\n> '+str(parts)+'\n');f.flush()
            proc=subprocess.Popen([sys.executable,*parts],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace')
            for line in proc.stdout:
                print(line,end='',flush=True);f.write(line);f.flush()
            if proc.wait():raise RuntimeError('failed stage: '+parts[0])
    ok=False
    try:
        run('-m','unittest','discover','-s','tests','-v')
        run('prepare.py')
        run('run_7c.py','--out',str(dest),*(['--smoke'] if args.smoke else []))
        run('audit_7c.py',str(dest));run('report_7c.py',str(dest))
        ok=True
    finally:
        suffix='smoke' if ok and args.smoke else 'complete' if ok else 'incomplete'
        out=ROOT/f'e07c_review_{stamp}_{suffix}.zip'
        files={}
        if dest.exists():
            files.update({'results/'+x.relative_to(dest).as_posix():x for x in dest.rglob('*') if x.is_file()})
        files['console.txt']=log
        for name in ('build_metadata.json','build.log'):
            x=ROOT/'bin'/name
            if x.is_file():files['build/'+name]=x
        for line in (ROOT/'SHA256SUMS').read_text().splitlines():
            _,name=line.split('  ',1);files['source/'+name]=ROOT/name
        files['source/SHA256SUMS']=ROOT/'SHA256SUMS'
        with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for name,x in files.items():z.write(x,name)
            z.writestr('SHA256SUMS.json',json.dumps({name:sha(x) for name,x in files.items()},indent=2))
        with zipfile.ZipFile(out) as z:
            if z.testzip() is not None:raise RuntimeError('archive damaged')
        print(('SUCCESS: ' if ok else 'INCOMPLETE diagnostics: ')+'Upload '+str(out),flush=True)
if __name__=='__main__':main()
