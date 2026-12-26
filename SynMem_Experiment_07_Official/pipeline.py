"""One-command build, official pilot, audit and evidence ZIP."""
import datetime,json,subprocess,sys,zipfile
from pathlib import Path
from official import ROOT
def main():
    if Path.cwd()!=ROOT:raise SystemExit('Open terminal INSIDE the experiment folder.')
    stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    dest=ROOT/'results'/('official_pilot_'+stamp)
    def run(*args):subprocess.run([sys.executable,*args],check=True,cwd=ROOT)
    run('prepare.py');run('run.py','--out',str(dest));run('audit.py',str(dest))
    if json.loads((dest/'audit.json').read_text())['audit']!='PASS':raise RuntimeError('audit not passed')
    out=ROOT/('e07_official_pilot_review_'+stamp+'.zip')
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p in dest.rglob('*'):
            if p.is_file():z.write(p,'results/'+p.relative_to(dest).as_posix())
        for name in ('build_metadata.json','build.log'):
            z.write(ROOT/'bin'/name,'build/'+name)
        for directory in ('official_riblt','engine_source'):
            for p in (ROOT/directory).rglob('*'):
                if p.is_file() and '__pycache__' not in p.parts:z.write(p,'source/'+p.relative_to(ROOT).as_posix())
        for name in ('core.py','air.py','prefix.py','progressive.py','official.py','prepare.py','run.py','audit.py','pipeline.py','pilot_config.json','upstream_source_hashes.json','e06_runner_reference.py','README.md'):
            z.write(ROOT/name,'source/'+name)
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
    print('SUCCESS. Upload this file:',out)
if __name__=='__main__':main()
