#!/usr/bin/env python3
"""Run traditional H&E Hematoxylin-channel segmentation baseline (Ablation A1) and summarize 4-way ablation."""

from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


def extract_hematoxylin_channel(img_rgb: np.ndarray) -> np.ndarray:
    rgb = img_rgb.astype(np.float32) + 1.0
    od = -np.log(np.clip(rgb / 255.0, 1e-6, 1.0))
    stain_matrix = np.array(
        [
            [0.650, 0.704, 0.286],
            [0.072, 0.990, 0.105],
            [0.268, 0.570, 0.776],
        ],
        dtype=np.float32,
    )
    stain_matrix = stain_matrix / np.linalg.norm(stain_matrix, axis=1, keepdims=True)
    stains = od.reshape(-1, 3) @ np.linalg.inv(stain_matrix)
    h_chan = np.clip(stains[:, 0].reshape(img_rgb.shape[:2]), 0.0, None)
    p1, p99 = np.percentile(h_chan, (1.0, 99.5))
    return np.clip((h_chan - p1) / (p99 - p1 + 1e-6), 0.0, 1.0)


def segment_he_otsu(img_rgb: np.ndarray) -> np.ndarray:
    """Pure classical H&E Hematoxylin Otsu + morphological cleanup baseline (no deep learning)."""
    h_norm = extract_hematoxylin_channel(img_rgb)
    h_u8 = (h_norm * 255).astype(np.uint8)
    h_blur = cv2.GaussianBlur(h_u8, (5, 5), 0)
    _, binary = cv2.threshold(h_blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=1)

    # Filter out tiny noise and giant artifacts
    num_l, cc, stats, _ = cv2.connectedComponentsWithStats((binary > 0).astype(np.uint8), connectivity=8)
    clean = np.zeros_like(binary)
    for i in range(1, num_l):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if 30 <= area <= 4000:
            clean[cc == i] = 255
    return clean


def main() -> None:
    parser = argparse.ArgumentParser(description="Run classical H&E baseline (A1) and generate 4-way ablation chart.")
    parser.add_argument("--data-dir", type=Path, default=Path(r"D:\MoNuSeg_学生数据包"))
    parser.add_argument("--output-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\advanced\ablation_he_only"))
    parser.add_argument("--advanced-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\advanced"))
    parser.add_argument("--sota-summary", type=Path, default=Path(r"D:\pathology-agent\outputs\sota_stardist\summary.json"))
    parser.add_argument("--amg-summary", type=Path, default=Path(r"D:\pathology-agent\outputs\sam_amg\summary.json"))
    parser.add_argument("--ours-summary", type=Path, default=Path(r"D:\pathology-agent\outputs\sam_ours\summary.json"))
    args = parser.parse_args()

    masks_dir = args.output_dir / "masks"
    masks_dir.mkdir(parents=True, exist_ok=True)
    args.advanced_dir.mkdir(parents=True, exist_ok=True)

    manifest_csv = args.data_dir / "XY配对清单.csv"
    with manifest_csv.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    dices, ious, precs, recs, accs, times = [], [], [], [], [], []
    per_sample = []
    for row in rows:
        img_path = args.data_dir / row["X"]
        gt_path = args.data_dir / row["Y"]
        stem = img_path.stem
        img_rgb = np.array(Image.open(img_path).convert("RGB"))
        gt_bin = np.array(Image.open(gt_path).convert("L")) > 0

        t0 = time.perf_counter()
        pred_u8 = segment_he_otsu(img_rgb)
        dt = time.perf_counter() - t0
        Image.fromarray(pred_u8, mode="L").save(masks_dir / f"{stem}_pred.png")

        pred_bin = pred_u8 > 0
        tp = int(np.logical_and(pred_bin, gt_bin).sum())
        fp = int(np.logical_and(pred_bin, ~gt_bin).sum())
        fn = int(np.logical_and(~pred_bin, gt_bin).sum())
        tn = int(np.logical_and(~pred_bin, ~gt_bin).sum())
        eps = 1e-8
        dice = (2.0 * tp) / (2.0 * tp + fp + fn + eps)
        iou = tp / (tp + fp + fn + eps)
        prec = tp / (tp + fp + eps)
        rec = tp / (tp + fn + eps)
        acc = (tp + tn) / (tp + tn + fp + fn + eps)

        dices.append(dice); ious.append(iou); precs.append(prec); recs.append(rec); accs.append(acc); times.append(dt)
        per_sample.append({
            "sample": stem, "dice": round(dice, 6), "iou": round(iou, 6),
            "precision": round(prec, 6), "recall": round(rec, 6), "accuracy": round(acc, 6),
            "elapsed_sec": round(dt, 4),
        })

    with (args.output_dir / "metrics.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(per_sample[0].keys()))
        w.writeheader()
        w.writerows(per_sample)

    he_summary = {
        "method": "Classical H&E Deconvolution + Otsu (No DL)",
        "num_samples": len(per_sample),
        "dice": round(float(np.mean(dices)), 6),
        "iou": round(float(np.mean(ious)), 6),
        "precision": round(float(np.mean(precs)), 6),
        "recall": round(float(np.mean(recs)), 6),
        "accuracy": round(float(np.mean(accs)), 6),
        "avg_elapsed_sec": round(float(np.mean(times)), 4),
    }
    (args.output_dir / "summary.json").write_text(json.dumps(he_summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # Build 4-way ablation summary
    amg = json.loads(args.amg_summary.read_text(encoding="utf-8"))
    sota = json.loads(args.sota_summary.read_text(encoding="utf-8"))
    ours = json.loads(args.ours_summary.read_text(encoding="utf-8"))

    ablation = [
        {"id": "A0", "name": "SAM-AMG (Zero-shot)", "dice": amg["dice"]["mean"], "iou": amg["iou"]["mean"], "precision": amg["precision"]["mean"], "recall": amg["recall"]["mean"]},
        {"id": "A1", "name": "H&E Deconv + Otsu (No DL)", "dice": he_summary["dice"], "iou": he_summary["iou"], "precision": he_summary["precision"], "recall": he_summary["recall"]},
        {"id": "A2", "name": "StarDist SOTA (2D_versatile_he)", "dice": sota["dice"]["mean"], "iou": sota["iou"]["mean"], "precision": sota["precision"]["mean"], "recall": sota["recall"]["mean"]},
        {"id": "A3", "name": "Our SAM-Hybrid (StarDist+H&E+SAM)", "dice": ours["dice"]["mean"], "iou": ours["iou"]["mean"], "precision": ours["precision"]["mean"], "recall": ours["recall"]["mean"]},
    ]
    (args.advanced_dir / "ablation_summary.json").write_text(json.dumps(ablation, ensure_ascii=False, indent=2), encoding="utf-8")

    # Plot 4-way ablation chart
    labels = [f"{a['id']}: {a['name']}" for a in ablation]
    x = np.arange(len(labels))
    w_bar = 0.20
    fig, ax = plt.subplots(figsize=(11.5, 5.2), dpi=150)
    for offset, key, color, title in [
        (-1.5 * w_bar, "dice", "#2E86AB", "Dice"),
        (-0.5 * w_bar, "iou", "#F18F01", "IoU"),
        (0.5 * w_bar, "precision", "#27AE60", "Precision"),
        (1.5 * w_bar, "recall", "#8E44AD", "Recall"),
    ]:
        vals = [a[key] for a in ablation]
        bars = ax.bar(x + offset, vals, w_bar, label=title, color=color)
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.01, f"{b.get_height():.3f}", ha="center", va="bottom", fontsize=7.5)

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylim(0, 1.02)
    ax.set_ylabel("Score")
    ax.set_title("4-Way Component Ablation Study on MoNuSeg (14 Samples)", fontsize=12, fontweight="bold")
    ax.legend(loc="upper left", ncol=4)
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    fig.savefig(args.advanced_dir / "ablation_comparison.png", bbox_inches="tight")
    plt.close(fig)

    print(json.dumps(ablation, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
