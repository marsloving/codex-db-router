#!/usr/bin/env python3
"""Verify only the dedicated development container, mounts and exit status."""
import json
import subprocess
import sys
import uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
REPORTS=ROOT/'db-router/reports'
NAME='codex-db-router-dev'

def execute(args, expected=0):
    result=subprocess.run(args,text=True,capture_output=True)
    print(json.dumps({'command':args,'stdout':result.stdout,'stderr':result.stderr,'exit_code':result.returncode,'expected_exit_code':expected}),flush=True)
    if result.returncode!=expected:
        raise RuntimeError('Unexpected exit code')
    return result

def main():
    REPORTS.mkdir(exist_ok=True)
    result={'container':NAME,'status':'failed'}
    try:
        execute(['docker','version'])
        execute(['docker','exec',NAME,'sh','-lc','printf "CODEX_DOCKER_OK\\n"; uname -s; pwd; printf "CODEX_DOCKER_STDERR_OK\\n" >&2'])
        execute(['docker','exec',NAME,'sh','-lc','exit 7'],expected=7)
        marker='mount-probe-'+uuid.uuid4().hex+'.txt'
        token=uuid.uuid4().hex
        host=REPORTS/marker
        back=REPORTS/(marker+'.back')
        host.write_text(token)
        try:
            observed=execute(['docker','exec',NAME,'cat','/reports/'+marker]).stdout
            assert observed==token
            execute(['docker','exec',NAME,'cp','/reports/'+marker,'/reports/'+marker+'.back'])
            assert back.read_text()==token
        finally:
            host.unlink(missing_ok=True)
            back.unlink(missing_ok=True)
        mounts=json.loads(execute(['docker','inspect','--format','{{json .Mounts}}',NAME]).stdout)
        assert any(m['Destination']=='/data' and not m['RW'] for m in mounts)
        result.update(status='passed',checks=['engine','stdout','stderr','exit_7','host_to_container','container_to_host','data_read_only'])
    finally:
        (REPORTS/'docker-check.json').write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':main()
