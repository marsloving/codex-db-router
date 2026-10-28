#!/usr/bin/env python3
"""Validate one three-turn database conversation through the existing app-server."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import threading
import time
import uuid
from metrics import model_metrics, sqwish_metrics, load_jsonl
from stream_guard import StreamGuard, StreamGuardError

ROOT = Path(__file__).resolve().parents[2]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--group", choices=["baseline", "optimized"], default="optimized")
    ap.add_argument("--timeout", type=int, default=240, help="Per RPC/turn timeout in seconds")
    ap.add_argument("--scenario", default="smoke")
    ap.add_argument("--model", default="gpt-6.1-terra")
    ap.add_argument("--effort", default="low", choices=["low","medium","high"])
    ap.add_argument("--format", choices=["schema", "prompt"], default="schema")
    ap.add_argument("--max-output-bytes", type=int, default=262144)
    args = ap.parse_args()
    run = "multiturn-" + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    folder = ROOT / "db-router/reports" / run
    home = ROOT / "db-router/.cache/runs" / run
    folder.mkdir(parents=True)
    home.mkdir(parents=True, mode=0o700)
    shutil.copyfile("/home/marsloving/.codex/auth.json", home / "auth.json")
    (home / "auth.json").chmod(0o600)
    conf = (ROOT / "db-router/config.example.toml").read_text()
    if args.group == "optimized":
        conf = conf.replace("routing_enabled = false", "routing_enabled = true")
    conf = conf.replace('model = "gpt-6.1-sol"', "model = " + json.dumps(args.model)).replace('model_reasoning_effort = "medium"', "model_reasoning_effort = " + json.dumps(args.effort))
    (home / "config.toml").write_text(conf)
    binary = ROOT / "db-router/.cache/build/target/dev-small"
    image = subprocess.check_output(["docker", "image", "inspect", "--format", "{{.Id}}", "codex-db-router-dev:rust-1.95.0"], text=True).strip()
    name = "codex-db-" + run.lower()
    command = ["docker", "run", "--rm", "-i", "--name", name, "--read-only", "--user", f"{os.getuid()}:{os.getgid()}", "--workdir", "/work", "--tmpfs", f"/work:uid={os.getuid()},gid={os.getgid()}", "--tmpfs", "/tmp", "--env", "HOME=/runtime", "--env", "CODEX_HOME=/runtime/codex", "--env-file", str(ROOT / "db-router/.env"), "--mount", f"type=bind,src={binary},dst=/opt/db-router,readonly", "--mount", f"type=bind,src={ROOT / 'db-router/runtime-data'},dst=/data,readonly", "--mount", f"type=bind,src={home},dst=/runtime/codex", "--mount", f"type=bind,src={folder},dst=/reports", image, "/opt/db-router/codex", "app-server", "--strict-config"]
    events = queue.Queue()
    replies, completed, finals = {}, {}, {}
    records = []
    schema = {"type": "object", "properties": {"sql": {"type": "string"}, "columns": {"type": "array", "items": {"type": "string"}}, "rows": {"type": "array", "items": {"type": "array", "items": {"anyOf": [{"type": "string"}, {"type": "number"}, {"type": "boolean"}, {"type": "null"}]}}}, "answer": {"type": "string"}}, "required": ["sql", "columns", "rows", "answer"], "additionalProperties": False}
    source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    provenance = {"run_id": run, "group": args.group, "scenario":args.scenario, "git_sha": source, "dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)), "binary_sha256": hashlib.sha256((binary / "codex").read_bytes()).hexdigest(), "code_mode_host_sha256": hashlib.sha256((binary / "codex-code-mode-host").read_bytes()).hexdigest(), "image_id": image, "model": args.model, "reasoning":args.effort, "output_format":args.format, "guards":{"bytes":args.max_output_bytes,"outside_whitespace":4096}, "turns": records}
    guard = StreamGuard(max_bytes=args.max_output_bytes)
    active = {"turn":None}
    session_start = time.monotonic()
    with (folder / "stderr.log").open("w") as err:
        proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, text=True, bufsize=1)
        def reader():
            with (folder / "app-server.jsonl").open("w") as log:
                for line in proc.stdout:
                    log.write(line)
                    log.flush()
                    try:
                        value=json.loads(line)
                        if value.get("method")=="item/agentMessage/delta":
                            q=value["params"]
                            try:guard.feed(q.get("turnId"),q.get("itemId"),q.get("delta",""))
                            except StreamGuardError as error:
                                events.put(error)
                                return
                        events.put(value)
                    except json.JSONDecodeError:
                        continue
            events.put(None)
        worker = threading.Thread(target=reader, daemon=True)
        worker.start()
        def send(value):
            proc.stdin.write(json.dumps(value, ensure_ascii=False) + "\n")
            proc.stdin.flush()
        def pump(deadline):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("app-server RPC/turn deadline exceeded")
            try:value = events.get(timeout=remaining)
            except queue.Empty:raise TimeoutError("app-server RPC/turn deadline exceeded") from None
            if isinstance(value,StreamGuardError):raise value
            if value is None:
                raise RuntimeError("app-server exited")
            if "id" in value and "method" not in value:
                replies[value["id"]] = value
            elif "id" in value:
                send({"id": value["id"], "error": {"code": -32601, "message": "No external tools in database test"}})
            else:
                method, params = value.get("method"), value.get("params", {})
                if method == "turn/started":active["turn"]=params["turn"]["id"]
                if method == "turn/completed":
                    completed[params["turn"]["id"]] = params["turn"]
                    if active["turn"]==params["turn"]["id"]:active["turn"]=None
                if method == "item/completed" and params.get("item", {}).get("type") == "agentMessage":
                    finals[params["turnId"]] = params["item"].get("text", "")
        def rpc(ident, method, params):
            send({"id": ident, "method": method, "params": params})
            deadline = time.monotonic() + args.timeout
            while ident not in replies:
                pump(deadline)
            reply = replies.pop(ident)
            if "error" in reply:
                raise RuntimeError(str(reply["error"]))
            return reply["result"]
        try:
            rpc(1, "initialize", {"clientInfo": {"name": "db_router_multiturn_test", "version": "1"}, "capabilities": {"experimentalApi": True}})
            send({"method": "initialized"})
            started = rpc(2, "thread/start", {"model": args.model, "cwd": "/work", "approvalPolicy": "never", "sandbox": "read-only"})
            thread = started["thread"]["id"]
            provenance["startup_seconds"] = time.monotonic() - session_start
            fixture = next(c for c in json.loads((ROOT / "db-router/fixture/benchmark_eval.json").read_text()) if c["id"] == "Q12")
            first = fixture["expected_rows"][0]
            questions = [fixture["question"], "只看调拨单号 STOCK_TRANSFERS-0001，列还是刚才那三列。", "它的调入仓库名称是什么？只返回调拨单号和调入仓库名称。"]
            expected = [fixture["expected_rows"], [first], [[first[0], first[2]]]]
            if args.scenario != "smoke":
                case = next(c for c in json.loads((ROOT / "db-router/fixture/benchmark_multiturn.json").read_text()) if c["id"] == args.scenario)
                questions = [v["question"] for v in case["turns"]]
                expected = [v["expected_rows"] for v in case["turns"]]
            column_counts = [len(t[0]) if t else 0 for t in expected]
            if args.scenario != "smoke":column_counts=[len(v["expected_columns"]) for v in case["turns"]]
            for n, question in enumerate(questions):
                start = time.monotonic()
                params = {"threadId": thread, "input": [{"type": "text", "text": question + "\n请实际调用db_query。最终只返回一个紧凑JSON对象，字段为sql、columns、rows、answer；sql与columns、rows原样填写实际成功SQL和工具返回结果，answer为简短中文结论。不要猜测，不要输出Markdown或额外空白。"}], "effort":args.effort}
                if args.format == "schema":params["outputSchema"] = schema
                response = rpc(10 + n, "turn/start", params)
                turn = response["turn"]["id"]
                deadline = time.monotonic() + args.timeout
                while turn not in completed:
                    pump(deadline)
                status = completed[turn]
                if status.get("status") != "completed":
                    raise RuntimeError("turn failed: " + str(status.get("error")))
                text=finals[turn].strip()
                if text.startswith("```json\n") and text.endswith("\n```"):text=text[8:-4]
                final = json.loads(text)
                db = [json.loads(v) for v in (folder / "db-router.jsonl").read_text().splitlines()]
                context = next(v for v in db if v.get("event") == "database_context" and v["turn_id"] == turn)
                actual = [v for v in db if v.get("event") == "query_tool" and v["turn_id"] == turn and v.get("success")]
                same_rows = sorted(json.dumps(row, ensure_ascii=False) for row in final["rows"]) == sorted(json.dumps(row, ensure_ascii=False) for row in expected[n])
                same_rows = same_rows and len(final["columns"]) == column_counts[n]
                executed = any(v["result"]["rows"] == final["rows"] and v["result"]["columns"] == final["columns"] and v["arguments"]["sql"] == final["sql"] and not v["result"]["truncated"] for v in actual)
                history = context.get("routing_history", [])
                history_ok = len(history) == min(n, 2) and (n < 2 or "final_conclusion" not in history[0]) and (not n or history[-1].get("final_conclusion") is not None)
                routed = args.group != "optimized" or context["status"] == "routed"
                item = {"index": n + 1, "turn_id": turn, "question": question, "correct": same_rows and executed, "rows_correct": same_rows, "actual_query_verified": executed, "history_verified": history_ok, "history_count": len(history), "route_status": context["status"], "elapsed_seconds": time.monotonic() - start, "final": final}
                usage = [v for v in load_jsonl(folder / "model-usage.jsonl") if v.get("turn_id") == turn]
                turn_events = [v for v in db if v.get("turn_id") == turn]
                item.update(main_model=model_metrics(usage), sqwish=sqwish_metrics(turn_events), context_bytes=context.get("context_bytes"), table_count=len(context.get("expanded_tables", [])), sql_elapsed_ms=sum(v["result"].get("elapsed_ms", 0) for v in actual), schema_calls=sum(v.get("event")=="schema_tool" for v in turn_events), query_calls=sum(v.get("event")=="query_tool" for v in turn_events))
                records.append(item)
                (folder / "result.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + "\n")
                print(json.dumps({k: v for k, v in item.items() if k != "final"}, ensure_ascii=False), flush=True)
                if not item["correct"] and args.scenario == "smoke":
                    raise RuntimeError("multi-turn verification failed")
            provenance["complete"] = True
        except Exception as error:
            provenance["complete"] = False
            provenance["error"] = str(error)
            provenance["error_type"] = type(error).__name__
            if "thread" in locals() and active["turn"] is not None:
                try:
                    send({"id":999,"method":"turn/interrupt","params":{"threadId":thread,"turnId":active["turn"]}})
                    provenance["interrupt_requested"] = True
                except (BrokenPipeError,OSError):pass
            raise
        finally:
            (folder / "result.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + "\n")
            if proc.poll() is None:
                proc.stdin.close()
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    subprocess.run(["docker", "stop", "--time", "3", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    proc.wait(timeout=10)
            worker.join(timeout=5)
            provenance["session_seconds"] = time.monotonic() - session_start
            provenance["usage_unknown_notices"] = int(not provenance.get("complete") and (active["turn"] is not None or str(provenance.get("error", "")).startswith("turn failed:")))
            provenance["main_model"] = model_metrics(load_jsonl(folder / "model-usage.jsonl"), provenance["usage_unknown_notices"])
            provenance["sqwish"] = sqwish_metrics(load_jsonl(folder / "db-router.jsonl"))
            (folder / "result.json").write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + "\n")
            print("report=" + str(folder), flush=True)


if __name__ == "__main__":
    main()
