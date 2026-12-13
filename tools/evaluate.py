#!/usr/bin/env python3
"""Evaluate binary segmentation predictions against MoNuSeg ground-truth masks."""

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


def compute_binary_metrics(pred_bin: np.ndarray, gt_bin: np.ndarray) -> dict[str, float]:
    """Compute Dice, IoU, Precision, Recall, and Pixel Accuracy."""
    pred = pred_bin.astype(bool)
    gt = gt_bin.astype(bool)

    tp = int(np.logical_and(pred, gt).sum())
    fp = int(np.logical_and(pred, ~gt).sum())
    fn = int(np.logical_and(~pred, gt).sum())
    tn = int(np.logical_and(~pred, ~gt).sum())

    eps = 1e-8
    dice = (2.0 * tp) / (2.0 * tp + fp + fn + eps)
    iou = tp / (tp + fp + fn + eps)
    precision = tp / (tp + fp + eps)
    recall = tp / (tp + fn + eps)
    accuracy = (tp + tn) / (tp + tn + fp + fn + eps)

    return {
        "dice": float(dice),
        "iou": float(iou),
        "precision": float(precision),
        "recall": float(recall),
        "accuracy": float(accuracy),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
    }


def make_error_map(pred_bin: np.ndarray, gt_bin: np.ndarray) -> np.ndarray:
    """Create RGB error map: Green=TP, Red=FP, Blue=FN, Black=TN."""
    h, w = gt_bin.shape
    err = np.zeros((h, w, 3), dtype=np.uint8)
    pred = pred_bin.astype(bool)
    gt = gt_bin.astype(bool)
    err[pred & gt] = [46, 204, 113]      # Green: TP
    err[pred & ~gt] = [231, 76, 60]      # Red: FP
    err[~pred & gt] = [52, 152, 219]     # Blue: FN
    return err


def save_comparison_figure(
    out_path: Path,
    sample: str,
    img_rgb: np.ndarray,
    gt_mask: np.ndarray,
    pred_mask: np.ndarray,
    metrics: dict[str, float],
    method_name: str,
) -> None:
    """Save 4-panel visual comparison figure."""
    err_map = make_error_map(pred_mask > 0, gt_mask > 0)
    fig, axes = plt.subplots(1, 4, figsize=(16, 4.3), dpi=130)

    axes[0].imshow(img_rgb)
    axes[0].set_title("Original H&E", fontsize=10)
    axes[1].imshow(gt_mask, cmap="gray")
    axes[1].set_title("Ground Truth", fontsize=10)
    axes[2].imshow(pred_mask, cmap="gray")
    axes[2].set_title(f"{method_name} Prediction", fontsize=10)
    axes[3].imshow(err_map)
    axes[3].set_title("Error Map (G:TP / R:FP / B:FN)", fontsize=10)

    for ax in axes:
        ax.axis("off")

    fig.suptitle(
        f"{sample} | {method_name} | Dice={metrics['dice']:.4f}  IoU={metrics['iou']:.4f}  "
        f"Prec={metrics['precision']:.4f}  Rec={metrics['recall']:.4f}",
        fontsize=11,
        fontweight="bold",
    )
    plt.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def save_summary_chart(out_path: Path, results: list[dict], method_name: str) -> None:
    """Save per-sample Dice and IoU bar chart."""
    samples = [r["sample"].replace("TCGA-", "")[:12] for r in results]
    dices = [r["dice"] for r in results]
    ious = [r["iou"] for r in results]

    x = np.arange(len(samples))
    width = 0.38

    fig, ax = plt.subplots(figsize=(13, 5), dpi=140)
    ax.bar(x - width / 2, dices, width, label="Dice", color="#2E86AB")
    ax.bar(x + width / 2, ious, width, label="IoU", color="#F18F01")
    ax.axhline(np.mean(dices), color="#2E86AB", linestyle="--", linewidth=1.2, label=f"Mean Dice ({np.mean(dices):.4f})")
    ax.axhline(np.mean(ious), color="#F18F01", linestyle="--", linewidth=1.2, label=f"Mean IoU ({np.mean(ious):.4f})")

    ax.set_xticks(x)
    ax.set_xticklabels(samples, rotation=35, ha="right", fontsize=8)
    ax.set_ylim(0, 1.0)
    ax.set_ylabel("Score")
    ax.set_title(f"MoNuSeg Evaluation ({len(results)} samples) - {method_name}")
    ax.legend(loc="lower right")
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate MoNuSeg binary segmentation masks.")
    parser.add_argument("--data-dir", type=Path, default=Path(r"D:\MoNuSeg_学生数据包"))
    parser.add_argument("--pred-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\sota_stardist"))
    parser.add_argument("--method-name", default="StarDist (2D_versatile_he)")
    parser.add_argument("--no-plots", action="store_true")
    args = parser.parse_args()

    manifest_csv = args.data_dir / "XY配对清单.csv"
    with manifest_csv.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    # Optional inference log for nuclei count and timing
    inf_info: dict[str, dict] = {}
    inf_log = args.pred_dir / "inference_log.csv"
    if inf_log.exists():
        with inf_log.open("r", encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                inf_info[r["sample"]] = r

    comp_dir = args.pred_dir / "comparisons"
    if not args.no_plots:
        comp_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for row in rows:
        img_path = args.data_dir / row["X"]
        gt_path = args.data_dir / row["Y"]
        stem = img_path.stem
        pred_path = args.pred_dir / "masks" / f"{stem}_pred.png"

        if not pred_path.exists():
            continue

        gt_mask = np.array(Image.open(gt_path).convert("L"))
        pred_mask = np.array(Image.open(pred_path).convert("L"))
        if pred_mask.shape != gt_mask.shape:
            raise ValueError(f"Shape mismatch for {stem}: pred={pred_mask.shape}, gt={gt_mask.shape}")

        m = compute_binary_metrics(pred_mask > 0, gt_mask > 0)
        entry = {
            "sample": stem,
            "dice": round(m["dice"], 6),
            "iou": round(m["iou"], 6),
            "precision": round(m["precision"], 6),
            "recall": round(m["recall"], 6),
            "accuracy": round(m["accuracy"], 6),
            "nuclei_count": int(inf_info[stem]["nuclei_count"]) if stem in inf_info else -1,
            "elapsed_sec": float(inf_info[stem]["elapsed_sec"]) if stem in inf_info else -1.0,
        }
        results.append(entry)

        if not args.no_plots:
            img_rgb = np.array(Image.open(img_path).convert("RGB"))
            save_comparison_figure(
                comp_dir / f"{stem}_comparison.png",
                stem,
                img_rgb,
                gt_mask,
                pred_mask,
                m,
                args.method_name,
            )

    if not results:
        raise RuntimeError(f"No prediction masks found under {args.pred_dir / 'masks'}")

    metrics_csv = args.pred_dir / "metrics.csv"
    with metrics_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "sample", "dice", "iou", "precision", "recall", "accuracy",
                "nuclei_count", "elapsed_sec",
            ],
        )
        writer.writeheader()
        writer.writerows(results)

    def agg(key: str) -> dict[str, float]:
        vals = [r[key] for r in results]
        return {
            "mean": round(float(np.mean(vals)), 6),
            "std": round(float(np.std(vals)), 6),
            "min": round(float(np.min(vals)), 6),
            "max": round(float(np.max(vals)), 6),
        }

    sorted_by_dice = sorted(results, key=lambda r: r["dice"])
    summary = {
        "method": args.method_name,
        "num_samples": len(results),
        "dice": agg("dice"),
        "iou": agg("iou"),
        "precision": agg("precision"),
        "recall": agg("recall"),
        "accuracy": agg("accuracy"),
        "avg_nuclei_count": round(float(np.mean([r["nuclei_count"] for r in results if r["nuclei_count"] >= 0])), 2)
        if any(r["nuclei_count"] >= 0 for r in results)
        else None,
        "avg_elapsed_sec": round(float(np.mean([r["elapsed_sec"] for r in results if r["elapsed_sec"] >= 0])), 3)
        if any(r["elapsed_sec"] >= 0 for r in results)
        else None,
        "best_sample": {"sample": sorted_by_dice[-1]["sample"], "dice": sorted_by_dice[-1]["dice"], "iou": sorted_by_dice[-1]["iou"]},
        "worst_sample": {"sample": sorted_by_dice[0]["sample"], "dice": sorted_by_dice[0]["dice"], "iou": sorted_by_dice[0]["iou"]},
    }

    summary_json = args.pred_dir / "summary.json"
    summary_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    if not args.no_plots:
        save_summary_chart(args.pred_dir / "dice_iou_summary.png", results, args.method_name)

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
