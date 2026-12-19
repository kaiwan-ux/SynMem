"""Download the two public files on the researcher's own machine, not an API model call."""
import argparse,hashlib,json,urllib.request
from pathlib import Path
from prepare_benchmark import lines
def main():
    a=argparse.ArgumentParser();a.add_argument('--out',type=Path,default=Path('benchmark_raw'));a.add_argument('--ref',default='main');a=a.parse_args()
    if not all(c.isalnum() or c in '-_.' for c in a.ref):raise ValueError('Use a branch or commit ID')
    a.out.mkdir(parents=True,exist_ok=False)
    urls={}
    try:
        for name in ('qa_dataset.jsonl','Mem2ACT_conversation.jsonl'):
            url=f'https://raw.githubusercontent.com/Cantaloupe-M/Mem2ActBench/{a.ref}/Mem2ACTBench_small/{name}'
            path=a.out/name;print('Downloading',name,flush=True)
            with urllib.request.urlopen(url,timeout=120) as r,path.open('wb') as f:
                size=0
                while True:
                    b=r.read(1024*1024)
                    if not b:break
                    size+=len(b)
                    if size>500*1024*1024:raise ValueError('Unexpected file >500 MiB')
                    f.write(b)
            n=sum(1 for _ in lines(path))
            if n<1:raise ValueError('Empty file')
            urls[name]={'url':url,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'rows':n}
            print(n,'JSONL rows')
    except Exception as e:raise SystemExit(f'Download failed or format differs: {e}. Use official repository ZIP and point prepare_benchmark.py at Mem2ACTBench_small. Use a new output folder if retrying.')
    (a.out/'download_metadata.json').write_text(json.dumps(urls,indent=2),encoding='utf-8')
if __name__=='__main__':main()
