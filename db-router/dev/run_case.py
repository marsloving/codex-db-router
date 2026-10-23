#!/usr/bin/env python3
"""Run one independent model query; keep evaluation answers on the host."""
import argparse,collections,datetime,hashlib,json,os,shutil,subprocess,time,tomllib,uuid
from pathlib import Path
from metrics import report_metrics,load_jsonl
ROOT=Path(__file__).resolve().parents[2]
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case',default='Q01')
    parser.add_argument('--group',choices=['baseline','optimized'],default='baseline')
    parser.add_argument('--timeout',type=int,default=300)
    args=parser.parse_args()
    case=next(c for c in json.loads((ROOT/'db-router/fixture/benchmark_eval.json').read_text()) if c['id']==args.case)
    run=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
    report=ROOT/'db-router/reports'/run;home=ROOT/'db-router/.cache/runs'/run
    report.mkdir(parents=True);home.mkdir(parents=True,mode=0o700)
    source=Path('/home/marsloving/.codex')
    shutil.copyfile(source/'auth.json',home/'auth.json');(home/'auth.json').chmod(0o600)
    conf=tomllib.loads((source/'config.toml').read_text())
    if conf.get('model_provider','openai')!='openai':raise SystemExit('Explicit provider adapter required')
    model=conf.get('model','gpt-6.1-sol');reason=conf.get('model_reasoning_effort','medium')
    config=f'model = {json.dumps(model)}\nmodel_reasoning_effort = {json.dumps(reason)}\napproval_policy = "never"\nsandbox_mode = "read-only"\nweb_search = "disabled"\nproject_doc_max_bytes = 0\n[db_router]\nenabled = true\nrouting_enabled = {str(args.group=="optimized").lower()}\nmetadata_path = "/data/full_schema_by_name.json"\ndatabase_dir = "/data"\nreport_dir = "/reports"\n'
    (home/'config.toml').write_text(config)
    schema={'type':'object','properties':{'sql':{'type':'string'},'columns':{'type':'array','items':{'type':'string'}},'rows':{'type':'array','items':{'type':'array','items':{'anyOf':[{'type':'string'},{'type':'number'},{'type':'boolean'},{'type':'null'}]}}},'answer':{'type':'string'}},'required':['sql','columns','rows','answer'],'additionalProperties':False}
    (home/'output-schema.json').write_text(json.dumps(schema))
    binary=ROOT/'db-router/.cache/build/target/dev-small/codex';image_id=subprocess.check_output(['docker','image','inspect','--format','{{.Id}}','codex-db-router-dev:rust-1.95.0'],text=True).strip();name='codex-db-case-'+run.lower()
    command=['docker','run','-i','--rm','--name',name,'--read-only','--user',f'{os.getuid()}:{os.getgid()}','--workdir','/work','--tmpfs',f'/work:uid={os.getuid()},gid={os.getgid()}','--tmpfs','/tmp','--env','HOME=/runtime','--env','CODEX_HOME=/runtime/codex','--env-file',str(ROOT/'db-router/.env'),'--mount',f'type=bind,src={binary},dst=/usr/local/bin/codex,readonly','--mount',f'type=bind,src={binary.parent/"codex-code-mode-host"},dst=/usr/local/bin/codex-code-mode-host,readonly','--mount',f'type=bind,src={ROOT/"db-router/runtime-data"},dst=/data,readonly','--mount',f'type=bind,src={home},dst=/runtime/codex','--mount',f'type=bind,src={report},dst=/reports',image_id,'/usr/local/bin/codex','exec','--strict-config','--skip-git-repo-check','--json','--color','never','--output-schema','/runtime/codex/output-schema.json','-o','/reports/final.json','-']
    prompt=case['question']+'\n请按提供的业务口径调用db_query执行SQL，再回答。不要猜测结果。最终JSON中sql填写实际成功执行的SQL，columns和rows原样填写该查询返回的列与行，answer用中文解释。金额保留数据库的分单位。'
    start=time.monotonic();timeout=False
    with (report/'events.jsonl').open('w') as out,(report/'stderr.log').open('w') as err:
        proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=out,stderr=err,text=True)
        try:proc.communicate(prompt,timeout=args.timeout)
        except subprocess.TimeoutExpired:
            timeout=True;subprocess.run(['docker','stop','--time','5',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);proc.communicate(timeout=15)
    elapsed=time.monotonic()-start
    events=[]
    for line in (report/'events.jsonl').read_text().splitlines():
        try:events.append(json.loads(line))
        except json.JSONDecodeError:pass
    final=None
    if (report/'final.json').is_file():
        try:final=json.loads((report/'final.json').read_text())
        except json.JSONDecodeError:pass
    def multiset(rows):
        return collections.Counter(json.dumps(r,ensure_ascii=False,separators=(',',':')) for r in rows)
    correct=bool(isinstance(final,dict) and isinstance(final.get('columns'),list) and len(final['columns'])==len(case['expected_columns']) and isinstance(final.get('rows'),list) and multiset(final['rows'])==multiset(case['expected_rows']))
    tool_events=load_jsonl(report/'db-router.jsonl')
    successful=[e for e in tool_events if e.get('event')=='query_tool' and e.get('success')]
    executed=bool(isinstance(final,dict) and successful and any(e.get('result',{}).get('rows')==final.get('rows') and e.get('result',{}).get('columns')==final.get('columns') and not e.get('result',{}).get('truncated') for e in successful))
    correct=correct and executed
    result={'run_id':run,'case_id':case['id'],'group':args.group,'model':model,'reasoning':reason,'git_sha':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'dirty':bool(subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True)),'binary_sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),'code_mode_host_sha256':hashlib.sha256((binary.parent/'codex-code-mode-host').read_bytes()).hexdigest(),'container_image_id':image_id,'metadata_sha256':hashlib.sha256((ROOT/'db-router/runtime-data/full_schema_by_name.json').read_bytes()).hexdigest(),'benchmark_sha256':hashlib.sha256((ROOT/'db-router/fixture/benchmark_eval.json').read_bytes()).hexdigest(),'exit_code':proc.returncode,'timed_out':timeout,'elapsed_seconds':elapsed,'actual':final,'correct':correct,'comparison':'unordered typed exact row multiset; column aliases accepted; no floating tolerance in this integer fixture','usage':[e.get('usage') for e in events if e.get('type')=='turn.completed'],'errors':[e for e in events if e.get('type') in ['error','turn.failed']],'reference_answers_sent_to_model':False,'actual_query_verified':executed,'metrics':report_metrics(report),'runtime_home':str(home)}
    (report/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['run_id','case_id','group','exit_code','timed_out','elapsed_seconds','correct','errors']},ensure_ascii=False),flush=True);print('report='+str(report),flush=True)
    raise SystemExit(0 if proc.returncode==0 else 1)
if __name__=='__main__':main()
