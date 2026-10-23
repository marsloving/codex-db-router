"""Aggregate original response usage. Unknown fields remain unknown."""
import json
from decimal import Decimal,InvalidOperation

def load_jsonl(path):
    if not path.exists():return []
    return [json.loads(s) for s in path.read_text().splitlines() if s.strip()]

def integer(v):
    return v if isinstance(v,int) and not isinstance(v,bool) and v>=0 else None

def model_metrics(records, unknown_attempts=0):
    responses={};duplicates=0;conflicts=0
    for record in records:
        key=record.get('response_id')
        if not key:continue
        if key in responses:
            duplicates+=1
            if any(responses[key].get(k)!=record.get(k) for k in ['usage','raw_usage']):conflicts+=1
            continue
        responses[key]=record
    n=len(responses);observed=n+unknown_attempts;inputs=0;outputs=0;output_known=0;input_known=0;cache_known=0;hits=0;cache_inputs=0;reads=0;writes=0;write_known=0;anomalies=0
    per_response=[]
    for key,record in responses.items():
        raw=record.get('raw_usage') or {};normal=record.get('usage') or {}
        total=integer(raw.get('input_tokens',normal.get('input_tokens')))
        output=integer(raw.get('output_tokens',normal.get('output_tokens')))
        details=raw.get('input_tokens_details') or {}
        cached=integer(details.get('cached_tokens'));write=integer(details.get('cache_write_tokens'))
        available=total is not None and cached is not None and cached<=total
        if total is not None:inputs+=total;input_known+=1
        if output is not None:outputs+=output;output_known+=1
        if cached is not None and total is not None and cached>total:anomalies+=1
        if available:cache_known+=1;cache_inputs+=total;reads+=cached;hits+=int(cached>0)
        if write is not None:write_known+=1;writes+=write
        ordinary=total-cached-write if available and write is not None and cached+write<=total else None
        per_response.append({'response_id':key,'input_tokens':total,'output_tokens':output,'cached_input_tokens':cached if available else None,'cache_write_input_tokens':write,'ordinary_input_tokens':ordinary,'cache_usage_available':available,'cache_hit':cached>0 if available else None,'cached_token_ratio':cached/total if available and total else None})
    return {'responses':n,'observed_attempts':observed,'usage_unknown_attempt_notices':unknown_attempts,'duplicate_records_ignored':duplicates,'conflicting_response_records':conflicts,'input_tokens':inputs if input_known else None,'output_tokens':outputs if output_known else None,'output_usage_coverage':output_known/observed if observed else None,'input_usage_coverage':input_known/observed if observed else None,'cache_usage_coverage':cache_known/observed if observed else None,'cache_hit_request_rate':hits/cache_known if cache_known else None,'weighted_cached_token_ratio':reads/cache_inputs if cache_inputs else None,'cached_input_tokens':reads if cache_known else None,'cache_write_input_tokens':writes if write_known else None,'cache_write_usage_coverage':write_known/observed if observed else None,'invalid_cache_counts':anomalies,'per_response':per_response}

def sqwish_metrics(events):
    calls=[e for e in events if e.get('event')=='database_context' and e.get('sqwish')]
    seen=set();tokens=0;amount=Decimal('0');charges=0;responses=0
    for e in calls:
        response=e['sqwish'].get('response') or {};key=(response.get('charge') or {}).get('operation_id') or response.get('id')
        if not key or key in seen:continue
        seen.add(key);responses+=1
        usage=response.get('usage') or {};v=integer(usage.get('input_tokens'))
        if v is not None:tokens+=v
        try:
            value=(response.get('charge') or {}).get('amount_usd')
            if isinstance(value,str):
                parsed=Decimal(value)
                if parsed.is_finite() and parsed>=0:amount+=parsed;charges+=1
        except InvalidOperation:pass
    attempts=sum(len(e['sqwish'].get('attempts',[])) for e in calls)
    return {'route_calls':len(calls),'http_attempts':attempts,'responses':responses,'input_tokens':tokens if responses else None,'charge_usd':str(amount) if charges==responses and (responses or attempts==0) else None,'known_charge_usd':str(amount),'charge_coverage':charges/responses if responses else None,'fallback_count':sum(e.get('status')=='full_schema_fallback' for e in calls)}

def unknown_attempt_notices(report):
    events=load_jsonl(report/'events.jsonl')
    return sum(e.get('type')=='error' and 'reconnecting' in str(e.get('message','')).lower() for e in events)+sum(e.get('type')=='turn.failed' for e in events)

def report_metrics(report):
    return {'main_model':model_metrics(load_jsonl(report/'model-usage.jsonl'),unknown_attempt_notices(report)),'sqwish':sqwish_metrics(load_jsonl(report/'db-router.jsonl'))}
