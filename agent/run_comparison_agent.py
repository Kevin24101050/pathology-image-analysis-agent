#!/usr/bin/env python3
"""Drive the Pathology Image Analysis Agent via DeepSeek Harness SDK to run SAM ('Our结果') and compare with StarDist ('SOTA结果')."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from deepseek_harness import DeepSeekHarness

DEFAULT_PROMPT = """请作为病理图像分析智能体，完成 MoNuSeg 数据集上的 SAM 模型实验（“Our结果”）并与已有的 StarDist SOTA 结果进行全面对比：
1. 核查已有 StarDist SOTA 产物（D:\\pathology-agent\\outputs\\sota_stardist\\summary.json 与 14 个实例标签 labels/）以及 SAM 权重（D:\\pathology-agent\\cache\\sam\\sam_vit_b_01ec64.pth）是否就绪。
2. 使用 D:\\pathology-agent\\.conda_sam\\python.exe 运行 D:\\pathology-agent\\tools\\run_sam.py --mode amg --output-dir D:\\pathology-agent\\outputs\\sam_amg，再用 evaluate.py 评测输出（--method-name "SAM-AMG Baseline (ViT-B)"）。
3. 使用 D:\\pathology-agent\\.conda_sam\\python.exe 运行 D:\\pathology-agent\\tools\\run_sam.py --mode ours --output-dir D:\\pathology-agent\\outputs\\sam_ours，再用 evaluate.py 评测输出（--method-name "Our SAM-Hybrid (H&E + Prompted SAM)"）。
4. 运行 D:\\pathology-agent\\.conda_sam\\python.exe D:\\pathology-agent\\tools\\compare_models.py，生成三方横向对比指标表、柱状图、逐样本曲线图及 14 张六联可视化对比图（输出到 D:\\pathology-agent\\outputs\\comparison）。
5. 读取 D:\\pathology-agent\\outputs\\comparison\\comparison_summary.json 和 comparison_metrics.csv，撰写结构化的中文对比报告写入 D:\\pathology-agent\\outputs\\comparison\\COMPARISON_REPORT.md（包含：方法设计动机、三方核心指标对比表、逐样本胜负分析、最好/最差与显著提升样本剖析、优缺点讨论与 PPT 汇报建议），并在最终回复中给出简明结论。
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Pathology SAM Comparison Agent via DeepSeek Harness.")
    parser.add_argument("--workspace", type=Path, default=Path(r"D:\pathology-agent"))
    parser.add_argument("--dsh-home", type=Path, default=Path(r"D:\deepseek-harness-demo\demo-harness-home"))
    parser.add_argument("--profile", default="sdk-minimal")
    parser.add_argument("--provider", default="deepseek-official")
    parser.add_argument("--model", default=os.environ.get("DSH_MODEL", "deepseek-v4-flash"))
    parser.add_argument("--session-id", default="pathology-sam-comparison-001")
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
