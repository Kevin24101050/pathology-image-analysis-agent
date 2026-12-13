#!/usr/bin/env python3
"""Compare StarDist (SOTA), SAM-AMG (Baseline SAM), and SAM-Ours (Our结果) on MoNuSeg."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


def load_metrics(metrics_csv: Path) -> dict[str, dict]:
    with metrics_csv.open("r", encoding="utf-8-sig", newline="") as f:
        return {r["sample"]: r for r in csv.DictReader(f)}


def make_error_map(pred_bin: np.ndarray, gt_bin: np.ndarray) -> np.ndarray:
    h, w = gt_bin.shape
    err = np.zeros((h, w, 3), dtype=np.uint8)
    pred = pred_bin.astype(bool)
    gt = gt_bin.astype(bool)
    err[pred & gt] = [46, 204, 113]      # Green: TP
    err[pred & ~gt] = [231, 76, 60]      # Red: FP
    err[~pred & gt] = [52, 152, 219]     # Blue: FN
    return err


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare SOTA StarDist vs SAM Baseline vs Our SAM.")
    parser.add_argument("--data-dir", type=Path, default=Path(r"D:\MoNuSeg_学生数据包"))
    parser.add_argument("--sota-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\sota_stardist"))
    parser.add_argument("--amg-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\sam_amg"))
    parser.add_argument("--ours-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\sam_ours"))
    parser.add_argument("--output-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\comparison"))
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    vis_dir = args.output_dir / "visual_comparisons"
    vis_dir.mkdir(parents=True, exist_ok=True)

    sota_m = load_metrics(args.sota_dir / "metrics.csv")
    amg_m = load_metrics(args.amg_dir / "metrics.csv")
    ours_m = load_metrics(args.ours_dir / "metrics.csv")

    manifest_csv = args.data_dir / "XY配对清单.csv"
    with manifest_csv.open("r", encoding="utf-8-sig", newline="") as f:
        manifest_rows = list(csv.DictReader(f))

    comp_rows = []
    for row in manifest_rows:
        img_path = args.data_dir / row["X"]
        gt_path = args.data_dir / row["Y"]
        stem = img_path.stem
        if stem not in sota_m or stem not in amg_m or stem not in ours_m:
            continue

        sd_d, sd_i, sd_p, sd_r = float(sota_m[stem]["dice"]), float(sota_m[stem]["iou"]), float(sota_m[stem]["precision"]), float(sota_m[stem]["recall"])
        amg_d, amg_i, amg_p, amg_r = float(amg_m[stem]["dice"]), float(amg_m[stem]["iou"]), float(amg_m[stem]["precision"]), float(amg_m[stem]["recall"])
        our_d, our_i, our_p, our_r = float(ours_m[stem]["dice"]), float(ours_m[stem]["iou"]), float(ours_m[stem]["precision"]), float(ours_m[stem]["recall"])

        comp_rows.append(
            {
                "sample": stem,
                "sota_dice": round(sd_d, 6),
                "amg_dice": round(amg_d, 6),
                "ours_dice": round(our_d, 6),
                "delta_dice_ours_vs_sota": round(our_d - sd_d, 6),
                "sota_iou": round(sd_i, 6),
                "amg_iou": round(amg_i, 6),
                "ours_iou": round(our_i, 6),
                "delta_iou_ours_vs_sota": round(our_i - sd_i, 6),
                "sota_precision": round(sd_p, 6),
                "ours_precision": round(our_p, 6),
                "sota_recall": round(sd_r, 6),
                "ours_recall": round(our_r, 6),
            }
        )

        # Save 6-panel visual comparison
        img_rgb = np.array(Image.open(img_path).convert("RGB"))
        gt_mask = np.array(Image.open(gt_path).convert("L"))
        sd_mask = np.array(Image.open(args.sota_dir / "masks" / f"{stem}_pred.png").convert("L"))
        amg_mask = np.array(Image.open(args.amg_dir / "masks" / f"{stem}_pred.png").convert("L"))
        our_mask = np.array(Image.open(args.ours_dir / "masks" / f"{stem}_pred.png").convert("L"))
        err_our = make_error_map(our_mask > 0, gt_mask > 0)

        fig, axes = plt.subplots(1, 6, figsize=(22, 4.0), dpi=130)
        panels = [
            (img_rgb, None, "Original H&E"),
            (gt_mask, "gray", "Ground Truth"),
            (sd_mask, "gray", f"SOTA StarDist\nDice={sd_d:.4f}"),
            (amg_mask, "gray", f"SAM-AMG Baseline\nDice={amg_d:.4f}"),
            (our_mask, "gray", f"Our SAM-Hybrid\nDice={our_d:.4f}"),
            (err_our, None, f"Our Error Map\nΔDice={our_d - sd_d:+.4f}"),
        ]
        for ax, (im, cmap, title) in zip(axes, panels):
            ax.imshow(im, cmap=cmap)
            ax.set_title(title, fontsize=9)
            ax.axis("off")
        fig.suptitle(f"{stem} — SOTA vs SAM-AMG vs Our SAM-Hybrid", fontsize=11, fontweight="bold")
        plt.tight_layout()
        fig.savefig(vis_dir / f"{stem}_compare.png", bbox_inches="tight")
        plt.close(fig)

    # Save CSV
    comp_csv = args.output_dir / "comparison_metrics.csv"
    with comp_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(comp_rows[0].keys()))
        writer.writeheader()
        writer.writerows(comp_rows)

    # Load individual summaries
    sota_sum = json.loads((args.sota_dir / "summary.json").read_text(encoding="utf-8"))
    amg_sum = json.loads((args.amg_dir / "summary.json").read_text(encoding="utf-8"))
    ours_sum = json.loads((args.ours_dir / "summary.json").read_text(encoding="utf-8"))

    wins_vs_sota = sum(1 for r in comp_rows if r["ours_dice"] > r["sota_dice"])
    summary = {
        "num_samples": len(comp_rows),
        "sota_stardist": {
            "dice": sota_sum["dice"]["mean"],
            "iou": sota_sum["iou"]["mean"],
            "precision": sota_sum["precision"]["mean"],
            "recall": sota_sum["recall"]["mean"],
            "accuracy": sota_sum["accuracy"]["mean"],
            "avg_elapsed_sec": sota_sum["avg_elapsed_sec"],
        },
        "sam_amg_baseline": {
            "dice": amg_sum["dice"]["mean"],
            "iou": amg_sum["iou"]["mean"],
            "precision": amg_sum["precision"]["mean"],
            "recall": amg_sum["recall"]["mean"],
            "accuracy": amg_sum["accuracy"]["mean"],
            "avg_elapsed_sec": amg_sum["avg_elapsed_sec"],
        },
        "sam_ours_hybrid": {
            "dice": ours_sum["dice"]["mean"],
            "iou": ours_sum["iou"]["mean"],
            "precision": ours_sum["precision"]["mean"],
            "recall": ours_sum["recall"]["mean"],
            "accuracy": ours_sum["accuracy"]["mean"],
            "avg_elapsed_sec": ours_sum["avg_elapsed_sec"],
        },
        "ours_vs_sota_delta": {
            "dice": round(ours_sum["dice"]["mean"] - sota_sum["dice"]["mean"], 6),
            "iou": round(ours_sum["iou"]["mean"] - sota_sum["iou"]["mean"], 6),
            "precision": round(ours_sum["precision"]["mean"] - sota_sum["precision"]["mean"], 6),
            "recall": round(ours_sum["recall"]["mean"] - sota_sum["recall"]["mean"], 6),
            "wins_count": wins_vs_sota,
        },
    }
    (args.output_dir / "comparison_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Chart 1: Overall metric comparison bar chart
    metric_names = ["Dice", "IoU", "Precision", "Recall", "Accuracy"]
    keys = ["dice", "iou", "precision", "recall", "accuracy"]
    sota_vals = [summary["sota_stardist"][k] for k in keys]
    amg_vals = [summary["sam_amg_baseline"][k] for k in keys]
    ours_vals = [summary["sam_ours_hybrid"][k] for k in keys]

    x = np.arange(len(metric_names))
    w = 0.25
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=150)
    b1 = ax.bar(x - w, sota_vals, w, label="SOTA: StarDist (2D_versatile_he)", color="#2E86AB")
    b2 = ax.bar(x, amg_vals, w, label="SAM Baseline: Zero-shot AMG (ViT-B)", color="#95A5A6")
    b3 = ax.bar(x + w, ours_vals, w, label="Our Result: Prompt-Guided SAM-Hybrid", color="#E67E22")
    for bars in (b1, b2, b3):
        for bar in bars:
            val = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, val + 0.01, f"{val:.3f}", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(metric_names, fontsize=10)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Score")
    ax.set_title("MoNuSeg (14 Samples): SOTA StarDist vs SAM-AMG vs Our SAM-Hybrid", fontsize=12, fontweight="bold")
    ax.legend(loc="lower right")
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    fig.savefig(args.output_dir / "model_comparison_bar.png", bbox_inches="tight")
    plt.close(fig)

    # Chart 2: Per-sample Dice comparison
    samples = [r["sample"].replace("TCGA-", "")[:12] for r in comp_rows]
    sx = np.arange(len(samples))
    fig, ax = plt.subplots(figsize=(13.5, 5.2), dpi=150)
    ax.plot(sx, [r["sota_dice"] for r in comp_rows], marker="o", linewidth=2, label=f"SOTA StarDist (Mean {summary['sota_stardist']['dice']:.4f})", color="#2E86AB")
    ax.plot(sx, [r["amg_dice"] for r in comp_rows], marker="s", linewidth=1.8, linestyle="--", label=f"SAM-AMG Baseline (Mean {summary['sam_amg_baseline']['dice']:.4f})", color="#7F8C8D")
    ax.plot(sx, [r["ours_dice"] for r in comp_rows], marker="^", linewidth=2.2, label=f"Our SAM-Hybrid (Mean {summary['sam_ours_hybrid']['dice']:.4f})", color="#E67E22")
    ax.set_xticks(sx)
    ax.set_xticklabels(samples, rotation=35, ha="right", fontsize=8.5)
    ax.set_ylim(0.3, 0.95)
    ax.set_ylabel("Dice Score")
    ax.set_title("Per-Sample Dice Comparison Across 14 MoNuSeg Images", fontsize=12, fontweight="bold")
    ax.legend(loc="lower right")
    ax.grid(alpha=0.3)
    plt.tight_layout()
    fig.savefig(args.output_dir / "per_sample_dice_comparison.png", bbox_inches="tight")
    plt.close(fig)

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
