#!/usr/bin/env python3
"""Balanced A/B runs against one fixed build; all failures remain in the manifest."""
import argparse,concurrent.futures,datetime,hashlib,json,math,statistics,subprocess,sys,threading,time
from pathlib import Path
from metrics import load_jsonl,model_metrics,sqwish_metrics,unknown_attempt_notices
ROOT=Path(__file__).resolve().parents[2]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--repetitions',type=int,default=3);ap.add_argument('--jobs',type=int,default=2);ap.add_argument('--cases',default='all');args=ap.parse_args()
    cases=json.loads((ROOT/'db-router/fixture/benchmark_eval.json').read_text())
    if args.cases!='all':cases=[c for c in cases if c['id'] in args.cases.split(',')]
    if not cases or not 1<=args.repetitions<=3 or not 1<=args.jobs<=2:raise SystemExit('Expected cases, 1-3 repetitions, and 1-2 workers')
    binaries=[ROOT/'db-router/.cache/build/target/dev-small'/n for n in ['codex','codex-code-mode-host']]
    if not all(p.is_file() for p in binaries):raise SystemExit('Build both runtime binaries first')
    fingerprints=[sha(p) for p in binaries];git=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    suite='suite-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ');folder=ROOT/'db-router/reports'/suite;folder.mkdir(parents=True)
    records=[];lock=threading.Lock();stop=threading.Event();fatal=[];start=time.time()
    def persist():
        data={'suite':suite,'git_sha':git,'binary_sha256':dict(zip(['codex','codex-code-mode-host'],fingerprints)),'repetitions':args.repetitions,'workers':args.jobs,'elapsed_seconds':time.time()-start,'planned_runs':len(cases)*args.repetitions*2,'completed_runs':len(records),'stopped_for_environment_error':stop.is_set(),'fatal_errors':fatal,'runs':records}
        temporary=folder/'manifest.next.json';temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n');temporary.replace(folder/'manifest.json')
    def pair(index,repeat,case):
        groups=['baseline','optimized'] if (index+repeat)%2==0 else ['optimized','baseline']
        for order,group in enumerate(groups):
            if stop.is_set():return
            proc=subprocess.run([sys.executable,str(ROOT/'db-router/dev/run_case.py'),'--case',case['id'],'--group',group],cwd=ROOT,text=True,capture_output=True)
            paths=[line[7:] for line in proc.stdout.splitlines() if line.startswith('report=')]
            if not paths:
                with lock:fatal.append({'case_id':case['id'],'group':group,'error':'runner did not produce a result','stderr_tail':proc.stderr[-1000:]});stop.set();persist()
                return
            report=Path(paths[-1]);result=json.loads((report/'result.json').read_text())
            if result['binary_sha256']!=fingerprints[0] or result.get('code_mode_host_sha256')!=fingerprints[1] or result['git_sha']!=git:
                with lock:fatal.append({'error':'source or binary changed during experiment'});stop.set();persist()
                return
            context=[e for e in load_jsonl(report/'db-router.jsonl') if e.get('event')=='database_context']
            required=set(case['required_tables']);route=context[0] if context else {}
            result.update(repetition=repeat+1,pair_order=order+1,report_dir=str(report),reference_initial_table_recall=len(required.intersection(route.get('selected_tables',[])))/len(required) if required and group=='optimized' else None,reference_expanded_table_recall=len(required.intersection(route.get('expanded_tables',[])))/len(required) if required else None,context_bytes=route.get('context_bytes'),expanded_table_count=len(route.get('expanded_tables',[])),route_status=route.get('status'))
            result.pop('actual',None)
            with lock:
                records.append(result);persist();print(json.dumps({k:result[k] for k in ['case_id','group','repetition','correct','elapsed_seconds','route_status']},ensure_ascii=False),flush=True)
                messages=str(result.get('errors',[])).lower()
                if result['exit_code']!=0 and any(word in messages for word in ['not supported','invalid_grant','usage limit','quota','unauthorized']):
                    fatal.append({'case_id':case['id'],'group':group,'error':'persistent model/account configuration error','detail':result['errors']});stop.set();persist()
    persist()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures=[pool.submit(pair,i,rep,case) for rep in range(args.repetitions) for i,case in enumerate(cases)]
        for future in concurrent.futures.as_completed(futures):future.result()
    summary={}
    for group in ['baseline','optimized']:
        selected=[r for r in records if r['group']==group];times=sorted(r['elapsed_seconds'] for r in selected)
        responses=[];routes=[];unknown=0
        for item in selected:
            report=Path(item['report_dir']);unknown+=unknown_attempt_notices(report);responses.extend(load_jsonl(report/'model-usage.jsonl'));routes.extend(load_jsonl(report/'db-router.jsonl'))
        summary[group]={'runs':len(selected),'correct':sum(r['correct'] for r in selected),'success_rate':sum(r['correct'] for r in selected)/len(selected) if selected else None,'median_seconds':statistics.median(times) if times else None,'p95_seconds':times[math.ceil(.95*len(times))-1] if times else None,'median_context_bytes':statistics.median(r['context_bytes'] for r in selected if r['context_bytes'] is not None) if any(r['context_bytes'] is not None for r in selected) else None,'main_model':model_metrics(responses,unknown),'sqwish':sqwish_metrics(routes)}
    data={'suite':suite,'git_sha':git,'completed':len(records)==len(cases)*args.repetitions*2,'groups':summary,'main_model_monetary_cost':'unknown: ChatGPT authentication supplies usage, not per-request API billing','reference_recall_note':'Reference table sets can include an equivalent alternative SQL plan; this is reference coverage, not proof of minimum necessary tables.'}
    (folder/'summary.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n');persist();print('suite_report='+str(folder),flush=True)
    raise SystemExit(0 if data['completed'] else 1)
if __name__=='__main__':main()
