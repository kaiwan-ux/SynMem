"""Measure actual framed TCP bytes, end-to-end recovery, and exactness."""
import argparse,csv,ipaddress,json,os,platform,random,socket,statistics,time,traceback
from pathlib import Path
from protocol import Channel,RemoteDB,METHODS,scenarios,host_id
from native import load_engine,recover
from workload import make_values,make_target,fault_state,valid,certificate

FIELDS=('case_id','deployment','records','payload_bytes','target_body_bytes','difference','seed','profile','added_rtt_ms','pacing_mbps','ping_median_ms','bulk_probe_ms','bulk_probe_rx_bytes','method','outcome','fallback','decode_success','e2e_ms','tx_bytes','rx_bytes','total_bytes','rpc_rounds','server_work_ms','error')

def batch_recover(ch,method,obs):
    if method=='inventory_batch':
        m=ch.call('inventory_batch');rows=m['rows'];cand={int(k):b for k,b in rows}
        if len(cand)!=len(rows):raise RuntimeError('duplicate inventory keys')
    else:
        m=ch.call('manifest_batch');keys={int(k) for k in m['keys']}
        if len(keys)!=len(m['keys']):raise RuntimeError('duplicate manifest keys')
        cand={k:b for k,b in obs.items() if k in keys and valid(k,b)}
        missing=sorted(keys-cand.keys())
        if missing:
            f=ch.call('fetch_batch',keys=[str(k) for k in missing],epoch=m['epoch'],cert_hex=bytes(m['cert']).hex())
            if f['epoch']!=m['epoch'] or bytes(f['cert'])!=bytes(m['cert']):raise RuntimeError('epoch/certificate mismatch')
            got={int(k):b for k,b in f['rows']}
            if set(got)!=set(missing) or len(got)!=len(f['rows']):raise RuntimeError('batch missing/extra/duplicate keys')
            cand.update(got)
    if not all(valid(k,b) for k,b in cand.items()) or certificate(cand)!=bytes(m['cert']):return None,{}
    return cand,{'fallback':False,'decode_success':None}

def run_method(Store,ch,method,obs):
    if method in ('manifest_batch','inventory_batch'):return batch_recover(ch,method,obs)
    store=Store.__new__(Store);store.db=RemoteDB(ch)
    native={'synmem_native':'synmem','verified_full_native':'verified_full','verified_index_native':'verified_index','manifest_seq':'manifest_fetch'}[method]
    return recover(store,native,obs)

def connect(a,cfg,name,hashes,token):
    sock=socket.create_connection((a.host,a.port),timeout=300);sock.settimeout(300);ch=Channel(sock)
    try:
        info=ch.call('hello',token=token,profile=name)
        if info['source_sha256']!=hashes:raise RuntimeError('client and server engine file hashes differ')
        if info['profile']!=cfg['profiles'][name]:raise RuntimeError('server profile differs from client')
        peer=sock.getpeername()[0];local=sock.getsockname()[0]
        if a.deployment=='lan' and (ipaddress.ip_address(peer).is_loopback or peer==local or info['server_host']==host_id()):raise RuntimeError('LAN deployment requires distinct host identity and peer IP; use loopback label on same machine')
        if a.deployment=='loopback' and not ipaddress.ip_address(peer).is_loopback:raise RuntimeError('loopback requires localhost')
        ch.profile=info['profile'];ch.reset()
        info.update(client_host=host_id(),client_ip=local,connected_peer=peer)
        return sock,ch,info
    except BaseException:sock.close();raise

def main():
    p=argparse.ArgumentParser();p.add_argument('--project-root',required=True);p.add_argument('--config',required=True);p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=8765);p.add_argument('--deployment',choices=['loopback','lan'],required=True);p.add_argument('--out',required=True);p.add_argument('--allow-source-change',action='store_true');a=p.parse_args()
    token=os.environ.get('E03_TOKEN','')
    if len(token)<16:p.error('Set same private E03_TOKEN as server.')
    cfg=json.loads(Path(a.config).read_text());sc=scenarios(cfg);Store,hashes,diffs=load_engine(a.project_root,a.allow_source_change)
    out=Path(a.out);out.mkdir(parents=True,exist_ok=False)
    md={'status':'RUNNING','deployment':a.deployment,'client_platform':platform.platform(),'client_python':platform.python_version(),'source_sha256':hashes,'source_differences_from_e01':diffs,'config':cfg,'planned_rows':len(sc)*cfg['repeats']*len(METHODS),'methods':list(METHODS),'scope':'E03 TCP adaptation of native durable recovery, not the original checkpoint wire protocol. Native queries sequential; optimized batched baselines additional. Stable authority, warm data, preconnected TCP, trusted private network; no TLS, no authentication/freshness claim.','traffic':'Actual client socket send/recv bytes for successful operation frames, including length prefixes, JSON, escaped bodies, base64, query descriptors and replies; excludes TCP/IP headers, retransmissions, setup, calibration, handshake.','latency':'wall time from immediate before recovery invocation to returned candidate; includes framing, server SQL, RPC waits, local validation; excludes connect, fault generation, setup, independent oracle, calibration and warmup','profiles':'added RTT through half-delay per message send and per-direction application pacing; uncontrolled real TCP network underneath; not packet-level shaping'}
    def save():(out/'run_metadata.json').write_text(json.dumps(md,indent=2),encoding='utf-8')
    save()
    try:
        with (out/'raw_trials.csv').open('w',newline='',encoding='utf-8') as f,(out/'calibration.jsonl').open('w',encoding='utf-8') as cf,(out/'setups.jsonl').open('w',encoding='utf-8') as sf:
            wr=csv.DictWriter(f,fieldnames=FIELDS);wr.writeheader()
            from itertools import groupby
            for (n,payload),group in groupby(sc,key=lambda x:x[:2]):
                target=make_target(make_values(n,payload));total=sum(len(b.encode()) for b in target.values())
                # Out-of-timing setup plus warm-ups. Same source and data on both hosts.
                sock,ch,info=connect(a,cfg,'unshaped',hashes,token)
                try:
                    setup=ch.call('setup',records=n,payload_bytes=payload)
                    if setup['certificate_hex']!=certificate(target).hex() or setup['target_body_bytes']!=total:raise RuntimeError('server target does not match oracle')
                    sf.write(json.dumps(setup)+'\n');sf.flush()
                    md['connection']=info;save()
                    warm=fault_state(target,'delete',min(n,8),-1)
                    for method in METHODS:
                        c,_=run_method(Store,ch,method,dict(warm))
                        if c!=target:raise RuntimeError(f'warmup failed {method}')
                finally:sock.close()
                cal={}
                for _,_,d,name in group:
                    profile=cfg['profiles'][name]
                    if name not in cal:
                        sock,ch,info=connect(a,cfg,name,hashes,token)
                        try:
                            pings=[]
                            for _ in range(3):
                                t=time.perf_counter_ns();ch.call('ping');pings.append((time.perf_counter_ns()-t)/1e6)
                            ch.reset();t=time.perf_counter_ns();blob=ch.call('bulk_probe');bulk=(time.perf_counter_ns()-t)/1e6
                            if len(blob)!=262144:raise RuntimeError('bad probe')
                            cal[name]=(statistics.median(pings),bulk,ch.rx)
                            cf.write(json.dumps(dict(records=n,payload_bytes=payload,profile=name,ping_ms=pings,bulk_probe_ms=bulk,bulk_probe_rx_bytes=ch.rx,connection=info))+'\n');cf.flush()
                        finally:sock.close()
                    for seed in range(cfg['repeats']):
                        obs=fault_state(target,'delete',d,seed)
                        order=list(METHODS);random.Random(f'{n}|{payload}|{d}|{name}|{seed}').shuffle(order)
                        cid=f'N{n}-P{payload}-D{d}-{name}-S{seed}'
                        for method in order:
                            row=dict(case_id=cid,deployment=a.deployment,records=n,payload_bytes=payload,target_body_bytes=total,difference=d,seed=seed,profile=name,added_rtt_ms=profile['rtt_ms'],pacing_mbps=profile['mbps'],ping_median_ms=cal[name][0],bulk_probe_ms=cal[name][1],bulk_probe_rx_bytes=cal[name][2],method=method,error='')
                            sock=None;ch=None
                            try:
                                sock,ch,_=connect(a,cfg,name,hashes,token)
                                carried=dict(obs);ch.reset();t=time.perf_counter_ns()
                                candidate,stats=run_method(Store,ch,method,carried);elapsed=(time.perf_counter_ns()-t)/1e6
                                outcome='refused' if candidate is None else ('correct_release' if candidate==target else 'incorrect_release')
                                row.update(outcome=outcome,fallback=stats.get('fallback',''),decode_success=stats.get('decode_success',''),e2e_ms=elapsed,tx_bytes=ch.tx,rx_bytes=ch.rx,total_bytes=ch.tx+ch.rx,rpc_rounds=ch.rounds,server_work_ms=ch.server_ms)
                            except Exception as e:
                                row.update(outcome='execution_error',error=f'{type(e).__name__}: {e}')
                                if ch:row.update(tx_bytes=ch.tx,rx_bytes=ch.rx,total_bytes=ch.tx+ch.rx,rpc_rounds=ch.rounds,server_work_ms=ch.server_ms)
                            finally:
                                if sock:sock.close()
                            wr.writerow(row);f.flush()
                            if row['outcome']!='correct_release':raise RuntimeError(f'{cid} {method}: {row["outcome"]} {row["error"]}')
                    print(f'Completed N={n} P={payload} D={d} profile={name}',flush=True)
        md['status']='COMPLETE';save();print('Completed',md['planned_rows'],'primary trials',flush=True)
    except BaseException as e:
        md['status']='INCOMPLETE';md['error']=repr(e);save();raise
if __name__=='__main__':main()
