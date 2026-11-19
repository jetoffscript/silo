"""Summarize a complete or ongoing set of matched local-model runs, without loading a model."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path


def summarize(rows):
    if not rows:
        return ["还没有完成的局。"]
    if "policy" in rows[0] and "arms" not in rows[0]:
        lines = ["政策 | 完整局 | 共同赴约 | 检修 3/3 | 模型回退 / 决策 | 全局耗时 p95"]
        for policy in dict.fromkeys(r["policy"] for r in rows):
            group = [r for r in rows if r["policy"] == policy]
            joint = sum(len(r["arrived"]) == 2 for r in group)
            all_jobs = sum(len(r["completed"]) == 3 for r in group)
            elapsed = sorted(r["elapsed"] for r in group)
            p95 = elapsed[math.ceil(0.95 * len(group)) - 1]
            lines.append(
                f"{policy} | {len(group)} | {joint} | {all_jobs} | "
                f"{sum(r['fallbacks'] for r in group)} / {sum(r['choices'] for r in group)} | {p95:.2f} 秒"
            )
        return lines
    if "arms" in rows[0] and "85" in rows[0]["arms"]:
        lines = [f"{len(rows)} 组相同种子的高低信任对照"]
        for trust in ("85", "15"):
            arms = [r["arms"][trust] for r in rows]
            decisions = [arm for arm in arms if arm]
            first = Counter("回退" if a[0][3] else a[0][2] for a in decisions)
            ever = sum(any(x[2] == "告诉市长" and not x[3] for x in a) for a in decisions)
            lines.append(f"信任 {trust}　收到来信 {len(decisions)} 局；首次选择 {dict(first)}；" f"含重看共上报 {ever} 局。")
        return lines
    if "arms" in rows[0] and "附原文" in rows[0]["arms"]:
        return [
            f"{tag}　{len(rows)} 局中共同赴约 {sum(len(r['arms'][tag]['arrived'])==2 for r in rows)} 局"
            for tag in ("附原文", "先征签")
        ]
    if "arms" in rows[0] and "议事：仅发邀请" in rows[0]["arms"]:
        lines = [f"{len(rows)} 组相同检修结单后的议事邀请"]
        for tag in rows[0]["arms"]:
            arms = [row["arms"][tag] for row in rows]
            outcomes = Counter(
                "三层同意联班"
                if set(a["votes"].values()) == {"同意联班"}
                else "申请协调"
                if "要求协调" in a["votes"].values()
                else "维持分班"
                for a in arms
            )
            lines.append(f"{tag}　{dict(outcomes)}；无效表态回退 {sum(a['fallbacks'] for a in arms)} 次。")
        changed = sum(row["arms"]["议事：附检修结单"]["votes"] != row["arms"]["议事：仅发邀请"]["votes"] for row in rows)
        lines.append(f"其中 {changed} 组至少一位居民改变了表态。")
        return lines
    if "energy" in rows[0] and "trust" in rows[0]:
        lines = ["精力 | 忧虑 | 信任雪莉 | 局数 | 直接上报 | 私下回信 | 主动暂缓 | 无效输出"]
        for attrs in sorted({(r["energy"], r["concern"], r["trust"]) for r in rows}):
            group = [r for r in rows if (r["energy"], r["concern"], r["trust"]) == attrs]
            counts = Counter("无效" if r["fallback"] else r["action"] for r in group)
            cells = [*attrs, len(group), *(counts[key] for key in ("告诉市长", "私下回信", "先不回", "无效"))]
            lines.append(" | ".join(map(str, cells)))
        return lines
    if "proposal" in rows[0] and "signers" in rows[0]:
        cohort=[r for r in rows if r["order"]]
        return [f"{len(rows)} 局，{len(cohort)} 局有部门申请协调并获受理。",
                f"{sum(r['proposal']=='已撤回' for r in cohort)} 局维持原意见，"
                f"{sum(r['proposal']=='已结案' for r in cohort)} 局实际提出试行。",
                "试行班签署人数：" + str(dict(Counter(len(r["signers"]) for r in cohort if r["proposal"]=="已结案")))]
    if "posting" in rows[0]:
        lines=["张贴令 | 第二封信 | 局数 | 主动追问 | 找领班核实 | 市长收到上报"]
        for post,answer in dict.fromkeys((r["posting"],r["answer"]) for r in rows):
            group=[r for r in rows if r["posting"]==post and r["answer"]==answer]
            lines.append(" | ".join(map(str,[post,answer,len(group),*(sum(r[k] for r in group)
                                                    for k in ("asked","inquiry","reported"))])))
        return lines
    if "window" in rows[0]:
        group=[r for r in rows if r["window"]]
        return [f"{len(rows)} 局中 {len(group)} 局有公开的机械部协调申请，并开放联名收件。",
                f"雪莉实际私下征询 {sum(r['asked'] for r in group)} 次；市长实际收到联合署名 {sum(r['filed'] for r in group)} 份。"]
    if "unexpected" in rows[0]:
        return [
            f"{len(rows)} 组，共检查 {sum(r['inputs'] for r in rows)} 个模型上下文；"
            f"发现 {sum(len(r['unexpected']) for r in rows)} 个跨角色私信标记。"
        ]
    raise ValueError("无法识别这种实验结果。")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    args = parser.parse_args()
    path = args.experiment
    if path.is_dir():
        path = next(
            (p for p in (path / "results.jsonl", path / "pairs.jsonl") if p.exists()),
            path / "results.jsonl",
        )
    try:
        rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        for line in summarize(rows):
            print(line)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"无法汇总：{error}\n")


if __name__ == "__main__":
    main()
