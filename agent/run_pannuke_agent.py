#!/usr/bin/env python3
"""Drive the Pathology Image Analysis Agent via DeepSeek Harness SDK for PanNuke Multi-Organ Generalization (Task 3B)."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from deepseek_harness import DeepSeekHarness

DEFAULT_PROMPT = """请作为病理图像分析智能体，在更复杂的跨器官实例分割数据集 PanNuke（D:\\pathology-agent\\data\\PanNuke_MultiOrgan，含 8 种人体器官共 40 张样本及真实单核实例 ID 与 5 类细胞标签）上完成跨数据集泛化验证：
1. 核查 D:\\pathology-agent\\data\\PanNuke_MultiOrgan\\dataset_meta.json 与 XY配对清单.csv。
2. 使用 D:\\pathology-agent\\.conda_stardist\\python.exe 运行 D:\\pathology-agent\\tools\\run_stardist.py --data-dir D:\\pathology-agent\\data\\PanNuke_MultiOrgan --output-dir D:\\pathology-agent\\outputs\\pannuke\\sota_stardist --n-tiles 1 1 1。
3. 使用 D:\\pathology-agent\\.conda_sam\\python.exe 运行 D:\\pathology-agent\\tools\\run_sam.py --mode amg --data-dir D:\\pathology-agent\\data\\PanNuke_MultiOrgan --output-dir D:\\pathology-agent\\outputs\\pannuke\\sam_amg。
4. 使用 D:\\pathology-agent\\.conda_sam\\python.exe 运行 D:\\pathology-agent\\tools\\run_sam.py --mode ours --data-dir D:\\pathology-agent\\data\\PanNuke_MultiOrgan --stardist-dir D:\\pathology-agent\\outputs\\pannuke\\sota_stardist --output-dir D:\\pathology-agent\\outputs\\pannuke\\sam_ours。
5. 使用 D:\\pathology-agent\\.conda_stardist\\python.exe 运行 D:\\pathology-agent\\tools\\evaluate_pannuke.py，计算像素级（Dice/IoU/Precision/Recall）与真实实例级（AJI/PQ）指标，以及 8 种器官的分器官对比图。
6. 读取 D:\\pathology-agent\\outputs\\pannuke\\comparison\\pannuke_summary.json，将完整的中文跨器官泛化分析报告写入 D:\\pathology-agent\\outputs\\pannuke\\comparison\\PANNUKE_REPORT.md（涵盖像素级与实例级 AJI/PQ 对比、8 器官鲁棒性分析、与 MoNuSeg 的跨数据集一致性讨论），并在最终回复中给出简明结论。
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Run PanNuke Multi-Organ Generalization Agent via DeepSeek Harness.")
    parser.add_argument("--workspace", type=Path, default=Path(r"D:\pathology-agent"))
    parser.add_argument("--dsh-home", type=Path, default=Path(r"D:\deepseek-harness-demo\demo-harness-home"))
    parser.add_argument("--profile", default="sdk-minimal")
    parser.add_argument("--provider", default="deepseek-official")
    parser.add_argument("--model", default=os.environ.get("DSH_MODEL", "deepseek-v4-flash"))
    parser.add_argument("--session-id", default="pathology-pannuke-multiorgan-001")
    parser.add_argument("--prompt", default=DEFAULT_PROMPT)
    args = parser.parse_args()

    runtime_cwd = Path(os.environ.get("SystemDrive", "C:") + "/") if os.name == "nt" else None

    print(f"[Agent] Starting DeepSeekHarness (profile={args.profile}, model={args.model}, session={args.session_id})...")
    with DeepSeekHarness(
        provider=args.provider,
        model=args.model,
        cwd=str(args.workspace.resolve()),
        runtime_cwd=str(runtime_cwd.resolve()) if runtime_cwd else None,
        dsh_home=str(args.dsh_home.resolve()),
        profile=args.profile,
    ) as harness:
        result = harness.run(args.prompt, session_id=args.session_id, time_zone="Asia/Shanghai")

    if result.finish_reason not in (None, "completed"):
        print(f"[Agent] Finished with non-completed reason: {result.finish_reason}", file=sys.stderr)
        print(result.final_response, file=sys.stderr)
        sys.exit(1)

    print("\n=== DeepSeek Harness Agent Final Response ===")
    print(result.final_response)


if __name__ == "__main__":
    main()
