#!/usr/bin/env python3
"""Build the modified CLI in the dedicated container; persist logs and exit code."""
import hashlib
import json
import subprocess
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
REPORTS=ROOT/'db-router/reports'
def main():
    REPORTS.mkdir(exist_ok=True)
    command=['docker','exec','-e','RUSTY_V8_ARCHIVE=/cache/cargo/.rusty_v8/codex-152.2.0/librusty_v8_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.a.gz','-e','RUSTY_V8_SRC_BINDING_PATH=/cache/cargo/.rusty_v8/codex-152.2.0/src_binding_ptrcomp_sandbox_release_x86_64-unknown-linux-gnu.rs','-w','/workspace/codex/codex-rs','codex-db-router-dev','cargo','build','--locked','-p','codex-cli','-p','codex-code-mode-host','--profile','dev-small','-j','2']
    start=time.time()
    with (REPORTS/'extension-build.log').open('w') as log:
        process=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
        for line in process.stdout:
            print(line,end='',flush=True)
            log.write(line);log.flush()
        code=process.wait()
    result={'command':command,'exit_code':code,'elapsed_seconds':time.time()-start,'upstream_sha':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'rust_toolchain_sha256':hashlib.sha256((ROOT/'codex-rs/rust-toolchain.toml').read_bytes()).hexdigest(),'binary':'/build/target/dev-small/codex','status':'built' if code==0 else 'failed'}
    (REPORTS/'extension-build.json').write_text(json.dumps(result,indent=2)+'\n')
    if code==0:
        check=subprocess.run(['docker','exec','codex-db-router-dev','/build/target/dev-small/codex','--version'],text=True,capture_output=True)
        result.update(version_stdout=check.stdout,version_stderr=check.stderr,version_exit_code=check.returncode)
        (REPORTS/'extension-build.json').write_text(json.dumps(result,indent=2)+'\n')
        code=check.returncode
    raise SystemExit(code)
if __name__=='__main__':main()
