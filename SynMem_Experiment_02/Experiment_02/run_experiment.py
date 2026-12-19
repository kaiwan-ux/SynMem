import argparse,csv,hashlib,json,os,platform,random,shutil,sqlite3,subprocess,sys,tempfile,time,traceback
from pathlib import Path
from workload import make_values,make_target,fault_state,cases,certificate
from native import load_engine,METHODS,measured,recover

METRICS=('sql_queries','sql_rows','sql_text_bytes','sql_blob_bytes','sql_scalar_decimal_bytes','sql_logical_bytes','body_bytes','sketch_bytes','certificate_bytes','identifier_bytes','other_bytes')
FIELDS=('case_id','sweeps','records','payload_bytes','mean_body_bytes','target_body_bytes','difference','fault','seed','method','outcome','fallback','decode_success','latency_ms','query_counts_json','python_peak_bytes','error')+METRICS

def git_commit(root):
    try:return subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],stderr=subprocess.DEVNULL,text=True).strip()
    except (OSError,subprocess.CalledProcessError):return None

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--project-root',required=True);p.add_argument('--config',required=True);p.add_argument('--out',required=True)
    p.add_argument('--db-dir',default=None,help='Temporary SQLite DB parent (fast local disk recommended)')
    p.add_argument('--allow-source-change',action='store_true');p.add_argument('--memory',action='store_true',help='Separate incremental Python allocation peak on seed 0 only')
    a=p.parse_args()
    cfg=json.loads(Path(a.config).read_text()); allcases=cases(cfg)
    if cfg['repeats']<1:raise ValueError('repeats must be positive')
    root=Path(a.project_root).resolve(); Store,hashes,diffs=load_engine(root,a.allow_source_change)
    out=Path(a.out).resolve();out.mkdir(parents=True,exist_ok=False)
    md={'status':'RUNNING','implementation':'original native DurableStore SQLite','source_sha256':hashes,'source_differences_from_e01':diffs,'git_commit':git_commit(root),'config':cfg,'python':sys.version,'sqlite':sqlite3.sqlite_version,'platform':platform.platform(),'processor':platform.processor(),'logical_cpu_count':os.cpu_count(),'method_mapping':{'synmem':'verified','verified_full':'scan (native conditional scan policy)','verified_index':'indexed','manifest_fetch':'full current identifier manifest + selective fetch + independent equivalent gate'},'timing':'perf_counter_ns, uninstrumented native recovery, warm local database; excludes setup, cache copy, oracle and accounting rerun','accounting':'separate instrumented repetition; SQL text UTF-8 + BLOB bytes + decimal numeric bytes; no row framing, pages, disk or network bytes','history':'one committed initial state; writer paused; no lifecycle update or realistic historical replay costs','memory_metric':'optional separate tracemalloc peak during invocation, excludes pre-existing cache and native allocations, not RSS','memory_enabled':a.memory,'planned_rows':len(allcases)*cfg['repeats']*len(METHODS)}
    def save(): (out/'run_metadata.json').write_text(json.dumps(md,indent=2),encoding='utf-8')
    save()
    db_parent=Path(a.db_dir).resolve() if a.db_dir else out
    db_parent.mkdir(parents=True,exist_ok=True)
    try:
        with (out/'raw_trials.csv').open('w',newline='',encoding='utf-8') as f, (out/'setup_metrics.csv').open('w',newline='',encoding='utf-8') as sf:
            writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader()
            sw=csv.DictWriter(sf,fieldnames=['records','payload_bytes','target_body_bytes','mean_body_bytes','setup_ms','db_bytes','page_size','page_count','journal_mode','synchronous','cache_size','manifest_index_added','manifest_query_plan']);sw.writeheader()
            from itertools import groupby
            for (n,payload),group in groupby(allcases,key=lambda x:x[:2]):
                approx=n*(payload+100)
                if shutil.disk_usage(db_parent).free<max(100*1024**2,approx*6):raise RuntimeError('Insufficient free disk space for native SQLite group; choose larger --db-dir')
                with tempfile.TemporaryDirectory(prefix='e02db_',dir=db_parent) as tmp:
                    db=Path(tmp)/'authority.sqlite';store=Store(str(db))
                    try:
                        t=time.perf_counter_ns()
                        values=make_values(n,payload); target=make_target(values)
                        store.update('init',values)
                        # Ensure selective manifest fetching has an indexed point lookup.
                        # Added to the temporary database for every compared method.
                        plan=store.db.execute('EXPLAIN QUERY PLAN SELECT body FROM current WHERE key=?',('0',)).fetchall()
                        idx_added=not any('SEARCH' in str(r[-1]).upper() for r in plan)
                        if idx_added:
                            store.db.execute('CREATE INDEX e02_current_key_lookup ON current(key)')
                            store.db.commit()
                            plan=store.db.execute('EXPLAIN QUERY PLAN SELECT body FROM current WHERE key=?',('0',)).fetchall()
                            if not any('SEARCH' in str(r[-1]).upper() for r in plan):raise RuntimeError('Manifest lookup remains unindexed')
                        setup_ms=(time.perf_counter_ns()-t)/1e6
                        del values
                        actual={int(k):b for k,b in store.db.execute('SELECT key,body FROM current')}
                        if actual!=target:raise RuntimeError('Native canonicalization/IDs differ from generated target')
                        del actual
                        if bytes(store.db.execute('SELECT epoch,side,cert FROM meta WHERE id=1').fetchone()[2])!=certificate(target):raise RuntimeError('Native committed certificate differs from oracle')
                        total=sum(len(b.encode('utf-8')) for b in target.values())
                        pragmas={k:store.db.execute('PRAGMA '+k).fetchone()[0] for k in ('page_size','page_count','journal_mode','synchronous','cache_size')}
                        sw.writerow(dict(records=n,payload_bytes=payload,target_body_bytes=total,mean_body_bytes=total/n,setup_ms=setup_ms,db_bytes=sum(q.stat().st_size for q in Path(tmp).glob('authority.sqlite*')),manifest_index_added=idx_added,manifest_query_plan=json.dumps(plan),**pragmas));sf.flush()
                        # Warm each method once, outside measured results. Includes sparse path.
                        warm=fault_state(target,'delete',min(8,n),-1)
                        for method in METHODS:
                            cand,_=recover(store,method,dict(warm))
                            if cand!=target:raise RuntimeError(f'Warm-up oracle failed: {method}')
                        for _,_,d,fault,sweeps in group:
                            for seed in range(cfg['repeats']):
                                obs=fault_state(target,fault,d,seed)
                                order=list(METHODS);random.Random(f'{n}|{payload}|{d}|{fault}|{seed}').shuffle(order)
                                cid=f'N{n}-P{payload}-D{d}-{fault}-S{seed}'
                                for method in order:
                                    row=dict(case_id=cid,sweeps=sweeps,records=n,payload_bytes=payload,mean_body_bytes=total/n,target_body_bytes=total,difference=d,fault=fault,seed=seed,method=method,error='')
                                    try:
                                        cand,stats,ms,meter=measured(store,method,obs)
                                        outcome='refused' if cand is None else ('correct_release' if cand==target else 'incorrect_release')
                                        peak=''
                                        if a.memory and seed==0:
                                            import tracemalloc
                                            cache_copy=dict(obs)
                                            tracemalloc.start()
                                            try:
                                                mem_candidate,_=recover(store,method,cache_copy)
                                                peak=tracemalloc.get_traced_memory()[1]
                                            finally:tracemalloc.stop()
                                            if mem_candidate!=cand:raise RuntimeError('Memory repeat disagrees with timed repeat')
                                            del mem_candidate,cache_copy
                                        row.update(python_peak_bytes=peak,outcome=outcome,fallback=stats.get('fallback',''),decode_success=stats.get('decode_success',''),latency_ms=ms,query_counts_json=json.dumps(dict(meter.queries),sort_keys=True),**{x:meter.c[x] for x in METRICS})
                                    except Exception as e:
                                        row.update(outcome='execution_error',error=f'{type(e).__name__}: {e}')
                                    writer.writerow(row);f.flush()
                                    if row['outcome']=='execution_error':
                                        raise RuntimeError(f'{cid} {method}: {row["error"]}')
                            print(f'Completed N={n:,} payload={payload} d={d} fault={fault}',flush=True)
                    finally:store.close()
        md['status']='COMPLETE';save();print('Completed',md['planned_rows'],'rows:',out)
    except BaseException as e:
        md['status']='INCOMPLETE';md['error']=repr(e);save();raise
if __name__=='__main__':main()
