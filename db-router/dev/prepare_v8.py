#!/usr/bin/env python3
"""Use the repository's official setup-rusty-v8 CI asset/checksum recipe."""
import hashlib,json,os,time,tomllib,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def download(url,path):
    part=path.with_name(path.name+'.part')
    print('Downloading '+path.name,flush=True)
    with urllib.request.urlopen(url,timeout=30) as response,part.open('wb') as out:
        count=0;last=time.monotonic()
        while True:
            block=response.read(1024*1024)
            if not block:break
            out.write(block);count+=len(block)
            if time.monotonic()-last>=15:
                print(path.name+': '+str(count//(1024*1024))+' MiB',flush=True);last=time.monotonic()
    part.replace(path)
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda:f.read(1024*1024),b''):h.update(data)
    return h.hexdigest()
def main():
    lock=tomllib.loads((ROOT/'codex-rs/Cargo.lock').read_text())
    version=next(p['version'] for p in lock['package'] if p['name']=='v8')
    target='x86_64-unknown-linux-gnu';profile='ptrcomp_sandbox_release'
    archive=f'librusty_v8_{profile}_{target}.a.gz';binding=f'src_binding_{profile}_{target}.rs';manifest=f'rusty_v8_{profile}_{target}.sha256'
    trusted=ROOT/f'third_party/v8/rusty_v8_{version.replace(".","_")}_release_manifests.sha256'
    known={line.split()[1]:line.split()[0] for line in trusted.read_text().splitlines() if line.strip()}
    expected=known[manifest]
    cache=Path(os.environ.get('CARGO_HOME','/cache/cargo'))/'.rusty_v8'/('codex-'+version);cache.mkdir(parents=True,exist_ok=True)
    url=f'https://github.com/openai/codex/releases/download/rusty-v8-v{version}/'
    checks=cache/manifest
    if not checks.exists() or digest(checks)!=expected:download(url+manifest,checks)
    if digest(checks)!=expected:raise SystemExit('Trusted release manifest SHA-256 mismatch')
    artifacts={line.split()[1].lstrip('*'):line.split()[0] for line in checks.read_text().splitlines() if line.strip()}
    if set(artifacts)!={archive,binding}:raise SystemExit('Unexpected artifact manifest entries')
    for name,sha in artifacts.items():
        path=cache/name
        if not path.exists() or digest(path)!=sha:download(url+name,path)
        if digest(path)!=sha:raise SystemExit('Artifact SHA-256 mismatch: '+name)
    print(json.dumps({'status':'verified','version':version,'trusted_manifest_sha256':expected,'RUSTY_V8_ARCHIVE':str(cache/archive),'RUSTY_V8_SRC_BINDING_PATH':str(cache/binding)}),flush=True)
if __name__=='__main__':main()
