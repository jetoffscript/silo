"""Exercise the production HTTP client and command line against a temporary local MLX server."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from datetime import datetime
from urllib.request import urlopen

from reader_report import FIRST, SECOND, ROOT
from bunker.tools.audit import verify
from bunker.simulation.world import READER, SHIRLEY
from bunker.tools.reenact import reenact
from bunker.tools.replay import compare_reader, read_events


def foreman_pair(common, env, folder):
    traces = []
    for trust in (85, 15):
        branch = folder / f"信任{trust}"
        branch.mkdir()
        profile = json.loads((ROOT / "data" / "residents.json").read_text())
        profile[READER]["信任"][SHIRLEY] = trust
        path = branch / "residents.json"
        path.write_text(json.dumps(profile, ensure_ascii=False, indent=2))
        play = subprocess.run(
            [*common, "--log-dir", str(branch), "--residents", str(path)],
            input="\n".join([FIRST, "等到交班结束", SECOND, *(["等候"] * 4), "q", ""]),
            text=True,
            capture_output=True,
            timeout=240,
            env=env,
        )
        (branch / "终端.txt").write_text(play.stdout + play.stderr)
        play.check_returncode()
        (tracefile,) = branch.glob("*.jsonl")
        with tracefile.open() as trace:
            records = list(read_events(trace))
        if verify(records).errors or any(r["event"] == "model_error" for r in records):
            raise ValueError(f"{tracefile} 的投递或模型服务异常")
        reenact(records)
        traces.append(records)
    sent = [any(r.get("occasion") == "处理雪莉的核实来信" for r in trace) for trace in traces]
    if all(sent):
        result = "\n".join(compare_reader(*traces))
    else:
        result = f"两局是否出现领班处理私信的机会：{sent}"
    (folder / "接口领班对照.txt").write_text(result + "\n")
    print(result, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--foreman", action="store_true", help="另用本机模型服务跑一对领班对照局")
    args = parser.parse_args()
    folder = ROOT / "runs" / ("本机API验收-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    folder.mkdir(parents=True)
    print(folder, flush=True)
    weights = ROOT / ".models" / "Qwen2.5-1.5B-Instruct-4bit"
    if not (weights / "model.safetensors").is_file():
        raise ValueError("验收需要本机已安装的 Qwen 权重")
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    base = f"http://127.0.0.1:{port}/v1"
    env = {**os.environ, "HF_HUB_OFFLINE": "1", "NO_PROXY": "127.0.0.1,localhost"}
    env.pop("SILO_API_KEY", None)
    with (folder / "server.txt").open("w") as output:
        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "mlx_lm.server",
                "--model",
                str(weights),
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
            ],
            stdout=output,
            stderr=output,
            env=env,
        )
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("本机模型服务未启动，详见 server.txt")
                try:
                    with urlopen(base + "/models", timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(0.3)
            else:
                raise RuntimeError("模型服务启动超时")
            common = [
                sys.executable,
                str(ROOT / "silo.py"),
                "--api-base",
                base,
                "--api-model",
                "default_model",
                "--decision-seed",
                "16",
            ]
            command = "给雪莉：银色雨燕，这是你的回执号。；给农场值班员：青色水轮，这是你的回执号。"
            play = subprocess.run(
                [*common, "--log-dir", str(folder), "--command", command, "--advance", "4"],
                capture_output=True,
                text=True,
                timeout=180,
                env=env,
            )
            (folder / "终端.txt").write_text(play.stdout + play.stderr)
            play.check_returncode()
            if args.foreman:
                foreman_pair(common, env, folder)
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
    (tracefile,) = folder.glob("*.jsonl")
    with tracefile.open() as source:
        records = list(read_events(source))
    assert records[0]["backend"] == "HTTP 聊天接口"
    assert not any(r["event"] == "model_error" for r in records)
    prompts = [r for r in records if r["event"] == "model_input"]
    assert len(prompts) == 2
    for r in prompts:
        view = str(r["messages"])
        assert ("银色雨燕" in view) == (r["resident"] == "雪莉")
        assert ("青色水轮" in view) == (r["resident"] == "农场值班员")
    _, stats = reenact(records)
    print("本机接口收到两个独立的私信上下文。", stats, flush=True)


if __name__ == "__main__":
    main()
