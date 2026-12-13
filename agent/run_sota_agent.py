#!/usr/bin/env python3
"""Drive the Pathology Image Analysis Agent via DeepSeek Harness SDK to produce SOTA (StarDist) results."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from deepseek_harness import DeepSeekHarness

DEFAULT_PROMPT = """请作为病理图像分析智能体，完成 MoNuSeg 数据集上的 SOTA 基准（StarDist）细胞核分割任务：
1. 检查 D:\\MoNuSeg_学生数据包\\XY配对清单.csv，确认样本数量与数据完整性。
2. 调用 D:\\pathology-agent\\.conda_stardist\\python.exe 运行 D:\\pathology-agent\\tools\\run_stardist.py，对全部 14 张样本生成 StarDist (2D_versatile_he) 分割结果，输出到 D:\\pathology-agent\\outputs\\sota_stardist。
3. 调用 D:\\pathology-agent\\.conda_stardist\\python.exe 运行 D:\\pathology-agent\\tools\\evaluate.py，计算全部 14 张样本的 Dice、IoU、Precision、Recall 等指标并生成对比可视化图。
4. 读取生成的 D:\\pathology-agent\\outputs\\sota_stardist\\summary.json 和 metrics.csv，将完整的中文 SOTA 基准分析报告写入 D:\\pathology-agent\\outputs\\sota_stardist\\SOTA_REPORT.md（包含整体指标汇总表、逐样本表现、最好与最差样本分析、以及后续对比 SAM 模型的改进建议），并在最终回复中给出简明结论。
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Pathology SOTA Agent via DeepSeek Harness.")
    parser.add_argument("--workspace", type=Path, default=Path(r"D:\pathology-agent"))
    parser.add_argument("--dsh-home", type=Path, default=Path(r"D:\deepseek-harness-demo\demo-harness-home"))
    parser.add_argument("--profile", default="sdk-minimal")
    parser.add_argument("--provider", default="deepseek-official")
    parser.add_argument("--model", default=os.environ.get("DSH_MODEL", "deepseek-v4-flash"))
    parser.add_argument("--session-id", default="pathology-sota-stardist-001")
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
