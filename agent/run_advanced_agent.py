#!/usr/bin/env python3
"""Drive the Pathology Image Analysis Agent via DeepSeek Harness SDK for Optional Task 3:
   1) 4-way component ablation study (SAM-AMG vs Classical H&E vs StarDist SOTA vs Our SAM-Hybrid)
   2) Downstream clinical Pathomics: Nuclear Morphometry & Spatial Microenvironment Profiling (Delaunay Graph, NND, Clark-Evans R, Density Heatmap)
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from deepseek_harness import DeepSeekHarness

DEFAULT_PROMPT = """请作为病理图像分析智能体，完成选做进阶任务（组件消融实验 + 更复杂的下游病理形态学与空间微环境分析）：
1. 使用 D:\\pathology-agent\\.conda_stardist\\python.exe 运行 D:\\pathology-agent\\tools\\run_ablation_he.py，完成传统 H&E 苏木精通道去卷积+Otsu（无深度学习）基线评测，并生成四组组件消融对比（A0: SAM-AMG, A1: 纯H&E, A2: StarDist, A3: Our SAM-Hybrid）结果与柱状图。
2. 使用 D:\\pathology-agent\\.conda_stardist\\python.exe 运行 D:\\pathology-agent\\tools\\run_pathomics.py，基于 Our SAM-Hybrid 分割结果对全部 14 张 TCGA 病理切片执行下游 Pathomics 定量分析（单核面积/圆度/长宽比/苏木精光密度、Delaunay 空间邻接图、最近邻距离 NND、Clark-Evans 聚集指数 R、局部核密度热力图及 14 切片特征热力图）。
3. 读取 D:\\pathology-agent\\outputs\\advanced\\ablation_summary.json、pathomics_summary.json 和 pathomics_features.csv，撰写结构化的中文进阶分析报告写入 D:\\pathology-agent\\outputs\\advanced\\ADVANCED_ANALYSIS_REPORT.md（包含：四组消融实验结论、各模块边际增益、14 例切片细胞核形态与空间微环境分型解读、最密/最疏/最大核/最聚集切片的病理学特征讨论，以及从“像素分割”迈向“临床病理决策支持”的价值总结），并在最终回复中给出简明结论。
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Advanced Pathology Analysis Agent via DeepSeek Harness.")
    parser.add_argument("--workspace", type=Path, default=Path(r"D:\pathology-agent"))
    parser.add_argument("--dsh-home", type=Path, default=Path(r"D:\deepseek-harness-demo\demo-harness-home"))
    parser.add_argument("--profile", default="sdk-minimal")
    parser.add_argument("--provider", default="deepseek-official")
    parser.add_argument("--model", default=os.environ.get("DSH_MODEL", "deepseek-v4-flash"))
    parser.add_argument("--session-id", default="pathology-advanced-task3-001")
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
