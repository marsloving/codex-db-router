#!/usr/bin/env python3
"""Open the database-enabled Codex TUI in a dedicated persistent container."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
NAME = "codex-db-router-user"
IMAGE = "codex-db-router-dev:rust-1.95.0"
LABEL = "local.codex-db-router.interactive"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shell", action="store_true", help="Enter bash; then run codex --strict-config --no-daemon")
    args = parser.parse_args()
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise SystemExit("请在自己的 WSL 交互终端运行此命令。")
    check = subprocess.run(["docker", "info", "--format", "{{.ServerVersion}}"], capture_output=True, text=True)
    if check.returncode:
        raise SystemExit("当前 WSL 无法连接 Docker。请先确认 Docker Desktop 正在运行、此 WSL 的集成已连接，再重试。\n" + check.stderr.strip())
    binary = ROOT / "db-router/.cache/build/target/dev-small"
    auth = Path("/home/marsloving/.codex/auth.json")
    for path in [binary / "codex", binary / "codex-code-mode-host", ROOT / "db-router/.env", ROOT / "db-router/runtime-data/full_schema_by_name.json", auth]:
        if not path.is_file():
            raise SystemExit("缺少运行文件：" + str(path))
    home = ROOT / "db-router/.cache/interactive"
    reports = ROOT / "db-router/reports/interactive"
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    home.chmod(0o700)
    reports.mkdir(parents=True, exist_ok=True)
    inspect = subprocess.run(["docker", "container", "inspect", NAME], capture_output=True, text=True)
    existing = json.loads(inspect.stdout)[0] if inspect.returncode == 0 else None
    if existing and existing["Config"].get("Labels", {}).get(LABEL) != str(ROOT):
        raise SystemExit("同名容器不是本项目创建的，未修改：" + NAME)
    if existing and existing["State"]["Running"]:
        processes = subprocess.check_output(["docker", "top", NAME, "-eo", "comm"], text=True)
        if "codex" in processes.split():
            raise SystemExit("此交互容器已有 Codex 在运行，请先退出原会话，避免并发改写同一运行配置。")
        runtime = subprocess.check_output(["docker", "exec", NAME, "sha256sum", "/usr/local/bin/codex", "/usr/local/bin/codex-code-mode-host"], text=True)
        mounted = [line.split()[0] for line in runtime.splitlines()]
        current = [hashlib.sha256((binary / name).read_bytes()).hexdigest() for name in ("codex", "codex-code-mode-host")]
        if mounted != current:
            # The container is idle: remount replaced binary files, retaining all bind-mounted history.
            subprocess.run(["docker", "restart", NAME], check=True, stdout=subprocess.DEVNULL)
    target = home / "auth.json"
    if target.exists():
        target.chmod(0o600)
    with auth.open("rb") as source, os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as dest:
        shutil.copyfileobj(source, dest)
    config = (ROOT / "db-router/config.example.toml").read_text().replace("routing_enabled = false", "routing_enabled = true")
    (home / "config.toml").write_text(config)
    if not existing:
        subprocess.run(["docker", "create", "--name", NAME, "--label", LABEL + "=" + str(ROOT), "--read-only", "--user", f"{os.getuid()}:{os.getgid()}", "--workdir", "/work", "--tmpfs", f"/work:uid={os.getuid()},gid={os.getgid()}", "--tmpfs", "/tmp", "--env", "HOME=/runtime", "--env", "CODEX_HOME=/runtime/codex", "--env", "TERM=xterm-256color", "--mount", f"type=bind,src={binary / 'codex'},dst=/usr/local/bin/codex,readonly", "--mount", f"type=bind,src={binary / 'codex-code-mode-host'},dst=/usr/local/bin/codex-code-mode-host,readonly", "--mount", f"type=bind,src={ROOT / 'db-router/runtime-data'},dst=/data,readonly", "--mount", f"type=bind,src={home},dst=/runtime/codex", "--mount", f"type=bind,src={reports},dst=/reports", IMAGE, "sleep", "infinity"], check=True, stdout=subprocess.DEVNULL)
    if not existing or not existing["State"]["Running"]:
        subprocess.run(["docker", "start", NAME], check=True, stdout=subprocess.DEVNULL)
    print("容器：" + NAME + "；模型：gpt-6.1-sol；选表路由：开启。", flush=True)
    print("请直接输入数据库问题，可在同一线程追问；/new 开始独立话题。最近两轮路由状态在本次进程内维护。", flush=True)
    command = ["bash"] if args.shell else ["codex", "--strict-config", "--no-daemon"]
    raise SystemExit(subprocess.call(["docker", "exec", "-it", "--env-file", str(ROOT / "db-router/.env"), NAME, *command]))


if __name__ == "__main__":
    main()
