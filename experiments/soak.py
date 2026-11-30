"""Paced, local-only stability test with one loaded model and durable per-round results."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import resource
import time

from episodes import POLICIES, ROOT, episode
from bunker.cli import load_responder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--until", type=datetime.fromisoformat, required=True, help="带时区的结束时刻")
    parser.add_argument("--interval", type=float, default=120, help="两组开始时间之间的秒数")
    parser.add_argument("--first-seed", type=int, default=5000)
    parser.add_argument("--log-dir", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    if args.until.tzinfo is None or args.until.timestamp() <= time.time() or args.interval <= 0:
        parser.error("结束时间须在未来且带时区，间隔须为正数")
    out = args.log_dir / ("夜间耐久-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    out.mkdir(parents=True)
    files = sorted((ROOT / "bunker").rglob("*.py")) + sorted((ROOT / "experiments").glob("*.py"))
    manifest = {str(f.relative_to(ROOT)): sha256(f.read_bytes()).hexdigest() for f in files}
    settings = dict(
        until=args.until.isoformat(), interval=args.interval, first_seed=args.first_seed, sources=manifest
    )
    (out / "manifest.json").write_text(json.dumps(settings, ensure_ascii=False, indent=2))
    print(out, flush=True)
    model = load_responder()
    import mlx.core as mx

    seed = args.first_seed
    with (out / "results.jsonl").open("x", buffering=1) as results:
        while time.time() < args.until.timestamp():
            start = time.monotonic()
            for tag in POLICIES:
                row = episode(model, seed, tag, out / f"{seed}-{tag}.jsonl")
                row.update(
                    at=datetime.now().astimezone().isoformat(timespec="seconds"),
                    mlx_active_bytes=mx.get_active_memory(),
                    max_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                )
                results.write(json.dumps(row, ensure_ascii=False) + "\n")
            seed += 1
            if (seed - args.first_seed) % 10 == 0:
                print(f"{datetime.now():%H:%M} 已完成 {seed-args.first_seed} 组", flush=True)
            while time.time() < args.until.timestamp() and time.monotonic() < start + args.interval:
                time.sleep(
                    max(
                        0,
                        min(
                            30,
                            args.until.timestamp() - time.time(),
                            start + args.interval - time.monotonic(),
                        ),
                    )
                )
    (out / "complete.json").write_text(
        json.dumps({"groups": seed - args.first_seed, "finished": datetime.now().astimezone().isoformat()})
    )
    print(f"完成 {seed-args.first_seed} 组。", flush=True)


if __name__ == "__main__":
    main()
