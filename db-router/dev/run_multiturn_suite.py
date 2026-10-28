#!/usr/bin/env python3
"""Frozen A/B multi-turn comparison; preserve all failures and stop on environment failure."""
import concurrent.futures,csv,datetime,hashlib,json,math,statistics,subprocess,sys,threading
from pathlib import Path
from metrics import load_jsonl,model_metrics,sqwish_metrics
ROOT=Path(__file__).resolve().parents[2]
def trim(x):
    if isinstance(x,dict):return {k:trim(v) for k,v in x.items() if k!='per_response'}
    if isinstance(x,list):return [trim(v) for v in x]
    return x

def main():
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    folder=ROOT/'db-router/reports'/('multiturn-suite-'+stamp);folder.mkdir()
    sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    binary=ROOT/'db-router/.cache/build/target/dev-small/codex';binary_hash=hashlib.sha256(binary.read_bytes()).hexdigest()
    records=[];fatal=[];lock=threading.Lock();stop=threading.Event()
    def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
    frozen={"git_sha":sha,"binary_sha256":binary_hash,"host_sha256":digest(binary.parent/'codex-code-mode-host'),"benchmark_sha256":digest(ROOT/'db-router/fixture/benchmark_multiturn.json'),"metadata_sha256":digest(ROOT/'db-router/runtime-data/full_schema_by_name.json'),"model":"gpt-6.1-terra","reasoning":"low","output_format":"schema","guards":{"max_bytes":262144,"max_outside_string_whitespace":4096},"runtime_source":"8756c629f6","repetitions":3,"workers":1,"database_sha256":{p.name:digest(p) for p in (ROOT/"db-router/runtime-data").glob("*.sqlite")}}
    (folder/'frozen.json').write_text(json.dumps(frozen,ensure_ascii=False,indent=2)+'\n')
    def save():
        (folder/'manifest.json').write_text(json.dumps({'git_sha':sha,'binary_sha256':binary_hash,'planned_sessions':30,'planned_turns':120,'runs':records,'fatal':fatal},ensure_ascii=False,indent=2)+'\n')
    def pair(case,rep):
        groups=['baseline','optimized'] if (int(case[-1])+rep)%2==0 else ['optimized','baseline']
        for group in groups:
            if stop.is_set():return
            p=subprocess.run([sys.executable,'-B','db-router/dev/run_multiturn.py','--scenario',case,'--group',group,'--model','gpt-6.1-terra','--effort','low','--format','schema','--max-output-bytes','262144'],cwd=ROOT,text=True,capture_output=True)
            paths=[v[7:] for v in p.stdout.splitlines() if v.startswith('report=')]
            with lock:
                if not paths:
                    fatal.append({'case':case,'group':group,'repetition':rep,'error':p.stderr[-1500:]});stop.set();save();return
                path=Path(paths[-1]);r=json.loads((path/'result.json').read_text());r.update(repetition=rep,report_dir=str(path));records.append(r)
                if r['git_sha']!=sha or r['binary_sha256']!=binary_hash or r.get('model')!=frozen['model'] or r.get('reasoning')!=frozen['reasoning'] or any(word in str(r.get('error','')).lower() for word in ('usage limit','usagelimitexceeded','quota','invalid_grant','unauthorized')):
                    fatal.append({'case':case,'group':group,'error':r.get('error','Frozen source/build changed')});stop.set()
                save();print(json.dumps({'scenario':case,'group':group,'repetition':rep,'turns':len(r['turns']),'correct':sum(t['correct'] for t in r['turns']),'complete':r.get('complete'),'error':r.get('error')},ensure_ascii=False),flush=True)
    save()
    if subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip():raise SystemExit('Freeze a clean source tree before formal comparison')
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        futures=[pool.submit(pair,'M%02d'%i,rep) for rep in range(1,4) for i in range(1,6)]
        for f in concurrent.futures.as_completed(futures):f.result()
    summary={'git_sha':sha,'complete':len(records)==30,'all_sessions_completed':all(r.get('complete') for r in records),'sessions':len(records),'planned_turns':120,'groups':{},'fatal':fatal}
    rows=[]
    for g in ('baseline','optimized'):
        rs=[r for r in records if r['group']==g];turns=[t for r in rs for t in r['turns']];times=sorted(t['elapsed_seconds'] for t in turns)
        usages=[];routes=[]
        for r in rs:usages+=load_jsonl(Path(r['report_dir'])/'model-usage.jsonl');routes+=load_jsonl(Path(r['report_dir'])/'db-router.jsonl')
        submitted=0
        for r in rs:
            notifications=load_jsonl(Path(r['report_dir'])/'app-server.jsonl')
            submitted+=len({x['params']['turn']['id'] for x in notifications if x.get('method')=='turn/started'})
        stats={'submitted_rounds':submitted,'failed_or_interrupted_rounds':submitted-len(turns),'not_submitted_rounds':60-submitted,'sessions':len(rs),'completed_turns':len(turns),'correct_turns':sum(t['correct'] for t in turns),'correct_sessions':sum(len(r['turns'])==4 and all(t['correct'] for t in r['turns']) for r in rs),'history_invariants_passed':sum(t['history_verified'] for t in turns),'median_round_seconds':statistics.median(times) if times else None,'p95_round_seconds':times[math.ceil(.95*len(times))-1] if times else None,'median_startup_seconds':statistics.median(r['startup_seconds'] for r in rs) if rs else None,'main_model':trim(model_metrics(usages,sum(r.get('usage_unknown_notices',0) for r in rs))),'sqwish':sqwish_metrics(routes)}
        stats['planned_rounds']=60
        summary['groups'][g]=stats
        for r in rs:
            for t in r['turns']:
                mm=t['main_model'];sq=t['sqwish'];rows.append({'scenario':r['scenario'],'group':g,'repetition':r['repetition'],'round':t['index'],'correct':t['correct'],'elapsed_seconds':t['elapsed_seconds'],'input_tokens':mm['input_tokens'],'cached_input_tokens':mm['cached_input_tokens'],'output_tokens':mm['output_tokens'],'history_count':t['history_count'],'history_verified':t['history_verified'],'route_status':t['route_status'],'sqwish_calls':sq['route_calls'],'sqwish_http_attempts':sq['http_attempts'],'sqwish_charge_usd':sq['charge_usd'],'context_bytes':t['context_bytes'],'table_count':t['table_count'],'query_calls':t['query_calls'],'schema_calls':t['schema_calls'],'sql_elapsed_ms':t['sql_elapsed_ms']})
    (folder/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    if rows:
        with (folder/'turns.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    report='# 多轮数据库查询A/B对照报告\n\n实验源码：`'+sha+'`。状态：'+('计划会话均已尝试' if summary['complete'] else '实验提前停止，不能当作全量比较')+'。\n\n5类场景，每类4轮、每组重复3次，计划30段会话/120轮。每段独立线程和容器，段内复用同一CLI进程，组间交替AB/BA，串行执行以限制瞬时用量。主模型gpt-6.1-terra、low，唯一实验开关为routing_enabled。参考SQL/答案只供宿主比较，不挂入被测容器。\n\n| 指标 | 完整结构A | 路由B |\n|---|---:|---:|\n'
    for label,key in [('计划轮数','planned_rounds'),('实际提交轮数','submitted_rounds'),('失败或中止轮数','failed_or_interrupted_rounds'),('未提交轮数','not_submitted_rounds'),('已观测完成轮数','completed_turns'),('正确轮数','correct_turns'),('全4轮正确会话数','correct_sessions'),('历史窗口检查通过轮数','history_invariants_passed'),('每轮耗时中位（秒）','median_round_seconds'),('每轮耗时P95（秒）','p95_round_seconds'),('启动耗时中位（秒）','median_startup_seconds')]:
        vals=[summary['groups'][g][key] for g in ('baseline','optimized')];report+='| '+label+' | '+' | '.join(f'{v:.3f}' if isinstance(v,float) else str(v) for v in vals)+' |\n'
    for label,key in [('主模型输入Token','input_tokens'),('输出Token','output_tokens'),('缓存读取Token','cached_input_tokens'),('加权缓存读取比例','weighted_cached_token_ratio'),('用量统计覆盖率','input_usage_coverage')]:
        report+='| '+label+' | '+' | '.join(str(summary['groups'][g]['main_model'][key]) for g in ('baseline','optimized'))+' |\n'
    for label,key in [('Sqwish总费用USD','charge_usd'),('路由调用','route_calls'),('HTTP尝试','http_attempts'),('完整结构回退','fallback_count')]:
        report+='| '+label+' | '+' | '.join(str(summary['groups'][g]['sqwish'][key]) for g in ('baseline','optimized'))+' |\n'
    if summary['complete'] and summary['all_sessions_completed']:
        a,b=(summary['groups'][g] for g in ('baseline','optimized'))
        report+=f"\n主模型输入Token变化：{(b['main_model']['input_tokens']/a['main_model']['input_tokens']-1)*100:+.2f}%；每轮耗时中位变化：{(b['median_round_seconds']/a['median_round_seconds']-1)*100:+.2f}%。负值为减少，正值为增加。\n"
    report+='\n本轮新增流式保护：单轮累计输出最多262144字节，JSON字符串外连续空白最多4096字符；异常发送turn/interrupt，记录原因，中止当前会话，不重跑；后续独立会话继续。账号/鉴权故障则停止全套实验。保护不是上游空白生成根因已修复的证明。耗时中位和P95只针对完整完成轮次，失败/未提交单列，不能把完成条件下的正确率当成全部计划轮数成功率。\n\n每轮耗时从客户端提交turn/start前到收到turn/completed，包含本轮路由；启动单独记录。完整会话活动时间含启动、评估及退出另存原始result，不能用本次每轮指标直接对比上次包含冷启动的37–40秒。SQL耗时为执行器内部观测，不能当成总请求时间。缓存按原始usage逐响应去重、加权；未知不填0。主模型为订阅登录，无逐次货币账单，总费用变化未知；Sqwish使用返回的十进制charge。\n\n这是新增固定开发回归集，覆盖条件替换、集合指代、跨库追问、源数据为空和话题切换；没有含混指代澄清、恢复进程或压缩验收。不以本次样本宣称泛化或生产可用。旧Schema仍可能留在主模型历史，多轮Token是累计历史下真实请求用量，不仅是本轮新结构大小。预先固定协议后不调题、不降低阈值、不删除错误或回退样本。\n\n逐轮指标见turns.csv，完整记录见manifest.json及各report_dir。\n'
    (folder/'REPORT.md').write_text(report)
    print('suite_report='+str(folder),flush=True)
    return 0 if summary['complete'] else 1
if __name__=='__main__':raise SystemExit(main())
