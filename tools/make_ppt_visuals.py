#!/usr/bin/env python3
"""Generate publication-grade real-data visual panels for the Beihang PPTX."""

from __future__ import annotations

from pathlib import Path
import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
from PIL import Image

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

ROOT = Path(r"D:\pathology-agent")
MONUSEG = Path(r"D:\MoNuSeg_学生数据包")
PANNUKE = ROOT / "data" / "PanNuke_MultiOrgan"
OUT = ROOT / "outputs" / "ppt_assets"
OUT.mkdir(parents=True, exist_ok=True)


def extract_h_channel(img_rgb: np.ndarray) -> np.ndarray:
    rgb = img_rgb.astype(np.float32) + 1.0
    od = -np.log(np.clip(rgb / 255.0, 1e-6, 1.0))
    M = np.array([[0.650, 0.704, 0.286], [0.072, 0.990, 0.105], [0.268, 0.570, 0.776]], dtype=np.float32)
    M = M / np.linalg.norm(M, axis=1, keepdims=True)
    h = np.clip((od.reshape(-1, 3) @ np.linalg.inv(M))[:, 0].reshape(img_rgb.shape[:2]), 0.0, None)
    p1, p99 = np.percentile(h, (1.0, 99.5))
    return np.clip((h - p1) / (p99 - p1 + 1e-6), 0.0, 1.0)


def make_dataset_showcase() -> None:
    """2x3 mosaic: MoNuSeg H&E + GT + 4 distinct PanNuke organs."""
    fig, axes = plt.subplots(2, 3, figsize=(9.6, 6.2), dpi=160)
    m_img = np.array(Image.open(MONUSEG / "images" / "TCGA-44-2665-01B-06-BS6.png").convert("RGB"))
    m_gt = np.array(Image.open(MONUSEG / "masks" / "TCGA-44-2665-01B-06-BS6_mask.png").convert("L"))

    # Find 4 PanNuke samples (Breast, Lung, Kidney, Colon)
    pan_imgs = {}
    for organ in ("Breast", "Lung", "Kidney", "Colon"):
        matches = sorted((PANNUKE / "images").glob(f"PanNuke_{organ}_*.png"))
        if matches:
            pan_imgs[organ] = np.array(Image.open(matches[0]).convert("RGB"))

    panels = [
        (m_img, None, "MoNuSeg H&E 原图 (1000×1000)"),
        (m_gt, "gray", "MoNuSeg 二值真值掩膜 (GT)"),
        (pan_imgs["Breast"], None, "PanNuke: 乳腺 (Breast)"),
        (pan_imgs["Lung"], None, "PanNuke: 肺组织 (Lung)"),
        (pan_imgs["Kidney"], None, "PanNuke: 肾组织 (Kidney)"),
        (pan_imgs["Colon"], None, "PanNuke: 结肠 (Colon)"),
    ]
    for ax, (im, cmap, title) in zip(axes.flat, panels):
        ax.imshow(im, cmap=cmap)
        ax.set_title(title, fontsize=10, fontweight="bold", color="#163A6B")
        ax.axis("off")

    plt.tight_layout(pad=0.6)
    fig.savefig(OUT / "dataset_showcase.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("Saved dataset_showcase.png")


def make_method_pipeline_visual() -> None:
    """4-step real-data visual pipeline of H&E-Guided Residual SAM on TCGA-AC-A2FO zoom-in."""
    stem = "TCGA-AC-A2FO-01A-01-TS1"
    img = np.array(Image.open(MONUSEG / "images" / f"{stem}.png").convert("RGB"))
    gt = np.array(Image.open(MONUSEG / "masks" / f"{stem}_mask.png").convert("L")) > 0
    sd = np.load(ROOT / "outputs" / "sota_stardist" / "labels" / f"{stem}_labels.npy") > 0
    ours = np.array(Image.open(ROOT / "outputs" / "sam_ours" / "masks" / f"{stem}_pred.png").convert("L")) > 0

    h_norm = extract_h_channel(img)

    # Crop a 360x360 region rich in recovered nuclei
    y0, x0, sz = 180, 260, 360
    c_img = img[y0:y0+sz, x0:x0+sz]
    c_h = h_norm[y0:y0+sz, x0:x0+sz]
    c_sd = sd[y0:y0+sz, x0:x0+sz]
    c_ours = ours[y0:y0+sz, x0:x0+sz]
    c_gt = gt[y0:y0+sz, x0:x0+sz]

    # Step 3 overlay: StarDist in green, residual SAM-recovered regions with yellow boxes + center points
    step3_vis = c_img.copy()
    sd_cnts, _ = cv2.findContours(c_sd.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(step3_vis, sd_cnts, -1, (0, 230, 118), 1)
    recov = c_ours & (~c_sd)
    num_l, _, stats, cents = cv2.connectedComponentsWithStats(recov.astype(np.uint8), connectivity=8)

    # Step 4 error map comparison: Green=TP, Red=FP, Blue=FN, Cyan outline=SAM recovered
    step4_vis = c_img.copy()
    ours_cnts, _ = cv2.findContours(c_ours.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    recov_cnts, _ = cv2.findContours(recov.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(step4_vis, ours_cnts, -1, (0, 230, 118), 1)
    cv2.drawContours(step4_vis, recov_cnts, -1, (255, 165, 0), 2)

    fig, axes = plt.subplots(1, 4, figsize=(15.5, 4.1), dpi=165)

    axes[0].imshow(c_img)
    axes[0].set_title("Step 1: 原始 H&E 局部区域\n(TCGA-AC-A2FO 360×360)", fontsize=10, fontweight="bold", color="#163A6B")

    axes[1].imshow(c_h, cmap="magma")
    axes[1].set_title("Step 2: Ruifrok-Johnston 反卷积\n苏木精 (Hematoxylin) 光密度通道", fontsize=10, fontweight="bold", color="#163A6B")

    axes[2].imshow(step3_vis)
    for i in range(1, num_l):
        if stats[i, cv2.CC_STAT_AREA] >= 35:
            bx, by, bw, bh = stats[i, cv2.CC_STAT_LEFT], stats[i, cv2.CC_STAT_TOP], stats[i, cv2.CC_STAT_WIDTH], stats[i, cv2.CC_STAT_HEIGHT]
            rect = patches.Rectangle((bx, by), bw, bh, linewidth=1.1, edgecolor="#FFD700", facecolor="none")
            axes[2].add_patch(rect)
            axes[2].plot(cents[i][0], cents[i][1], "o", color="#FF3B30", markersize=2.5)
    axes[2].set_title("Step 3: 残差候选 Prompt 生成\n绿=StarDist | 黄框+红点=漏检提示", fontsize=10, fontweight="bold", color="#163A6B")

    axes[3].imshow(step4_vis)
    axes[3].set_title("Step 4: SAM 精修与残差融合\n橙色轮廓=SAM 补全的漏检细胞核", fontsize=10, fontweight="bold", color="#D35400")

    for ax in axes:
        ax.axis("off")

    plt.tight_layout(pad=0.6)
    fig.savefig(OUT / "method_pipeline_visual.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("Saved method_pipeline_visual.png")


def make_ablation_visual() -> None:
    """4-way ablation mask error-map comparison on TCGA-HT-8564 (zoom-in)."""
    stem = "TCGA-HT-8564-01Z-00-DX1"
    gt = np.array(Image.open(MONUSEG / "masks" / f"{stem}_mask.png").convert("L")) > 0
    a0 = np.array(Image.open(ROOT / "outputs" / "sam_amg" / "masks" / f"{stem}_pred.png").convert("L")) > 0
    a1 = np.array(Image.open(ROOT / "outputs" / "advanced" / "ablation_he_only" / "masks" / f"{stem}_pred.png").convert("L")) > 0
    a2 = np.array(Image.open(ROOT / "outputs" / "sota_stardist" / "masks" / f"{stem}_pred.png").convert("L")) > 0
    a3 = np.array(Image.open(ROOT / "outputs" / "sam_ours" / "masks" / f"{stem}_pred.png").convert("L")) > 0

    def err_map(p, g):
        e = np.zeros((*g.shape, 3), dtype=np.uint8)
        e[p & g] = [46, 204, 113]   # TP green
        e[p & ~g] = [231, 76, 60]   # FP red
        e[~p & g] = [52, 152, 219]  # FN blue
        return e

    y0, x0, sz = 100, 100, 500
    fig, axes = plt.subplots(2, 2, figsize=(7.0, 6.8), dpi=160)
    items = [
        (a0, "A0: 零样本 SAM-AMG (Dice 0.365)"),
        (a1, "A1: 纯 H&E 去卷积+Otsu (Dice 0.758)"),
        (a2, "A2: StarDist SOTA (Dice 0.805)"),
        (a3, "A3: Our SAM-Hybrid (Dice 0.816)"),
    ]
    for ax, (m, title) in zip(axes.flat, items):
        ax.imshow(err_map(m[y0:y0+sz, x0:x0+sz], gt[y0:y0+sz, x0:x0+sz]))
        ax.set_title(title, fontsize=9.5, fontweight="bold", color="#163A6B")
        ax.axis("off")

    fig.suptitle("同一区域四组消融误差图对比（绿=TP / 红=FP / 蓝=FN 漏检）", fontsize=10.5, fontweight="bold", color="#163A6B")
    plt.tight_layout(pad=0.5)
    fig.savefig(OUT / "ablation_visual_4way.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("Saved ablation_visual_4way.png")


def make_dsh_framework_diagram() -> None:
    """Crisp academic schematic of DeepSeek Harness (Cordis microkernel + SDK JSON-RPC + Tool Loop)."""
    fig, ax = plt.subplots(figsize=(8.6, 5.2), dpi=180)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.2)
    ax.axis("off")

    def box(x, y, w, h, title, sub, fc, ec, title_c="#FFFFFF", sub_c="#EAF2F8"):
        rect = patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.12", facecolor=fc, edgecolor=ec, linewidth=1.6)
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h * 0.65, title, ha="center", va="center", fontsize=10.5, fontweight="bold", color=title_c)
        if sub:
            ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center", fontsize=8.3, color=sub_c)

    # Outer frame: DeepSeek Harness Runtime
    outer = patches.FancyBboxPatch((0.2, 0.25), 9.6, 5.7, boxstyle="round,pad=0.08,rounding_size=0.16", facecolor="#F4F8FC", edgecolor="#00529B", linewidth=1.8, linestyle="--")
    ax.add_patch(outer)
    ax.text(5.0, 5.72, "DeepSeek Harness (dsh) — Cordis 插件式智能体运行时架构", ha="center", va="center", fontsize=11.5, fontweight="bold", color="#00529B")

    # Top row: Python SDK & LLM
    box(0.55, 4.35, 2.7, 1.0, "Python Client SDK", "DeepSeekHarness(cwd, dsh_home)\nrun_*_agent.py 任务驱动", "#00529B", "#003B70")
    box(3.85, 4.35, 2.35, 1.0, "JSON-RPC 协议层", "stdio 双向通信\n会话持久化 sessions/", "#163A6B", "#0F294D")
    box(6.80, 4.35, 2.65, 1.0, "DeepSeek LLM", "deepseek-v4-flash\n多轮规划 / 工具调用 / 归因", "#138D75", "#0E6655")

    # Middle row: Cordis Plugin Microkernel
    box(0.55, 2.55, 8.9, 1.25, "Cordis 插件微内核（Everything is a Plugin）",
        "Workspace SOP (AGENTS.md)  |  Shell 执行沙箱  |  文件读写工具  |  权限策略与状态管理",
        "#FFFFFF", "#00529B", title_c="#00529B", sub_c="#222A35")

    # Bottom row: Decoupled Execution Envs
    box(0.55, 0.60, 2.75, 1.25, "环境 A: .conda_stardist", "Python 3.10 + TensorFlow 2.15\nStarDist / Pathomics / 消融", "#EEF5FC", "#2E86AB", title_c="#163A6B", sub_c="#222A35")
    box(3.62, 0.60, 2.75, 1.25, "环境 B: .conda_sam", "Python 3.11 + PyTorch CUDA\nSAM ViT-B (FP16 / RTX 2050)", "#FEF3E7", "#D35400", title_c="#A04000", sub_c="#222A35")
    box(6.70, 0.60, 2.75, 1.25, "数据与产物闭环 (D 盘)", "MoNuSeg + PanNuke\n指标表 / 对比图 / 自动报告", "#EAF8F5", "#138D75", title_c="#0E6655", sub_c="#222A35")

    # Arrows
    akw = dict(arrowstyle="<->", color="#163A6B", lw=1.6, mutation_scale=13)
    ax.annotate("", xy=(3.82, 4.85), xytext=(3.28, 4.85), arrowprops=akw)
    ax.annotate("", xy=(6.77, 4.85), xytext=(6.23, 4.85), arrowprops=akw)
    ax.annotate("", xy=(5.0, 3.83), xytext=(5.0, 4.32), arrowprops=akw)
    for cx in (1.92, 5.0, 8.07):
        ax.annotate("", xy=(cx, 1.88), xytext=(cx, 2.52), arrowprops=akw)

    plt.tight_layout(pad=0.2)
    fig.savefig(OUT / "dsh_framework_diagram.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("Saved dsh_framework_diagram.png")


if __name__ == "__main__":
    make_dataset_showcase()
    make_method_pipeline_visual()
    make_ablation_visual()
    make_dsh_framework_diagram()
