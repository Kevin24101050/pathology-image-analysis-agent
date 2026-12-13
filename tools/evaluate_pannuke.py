#!/usr/bin/env python3
"""Evaluate StarDist SOTA vs SAM-AMG vs Our SAM-Hybrid on PanNuke Multi-Organ dataset:
   - Pixel-level: Dice, IoU, Precision, Recall
   - True Instance-level: AJI (Aggregated Jaccard Index) & PQ (Panoptic Quality = DQ * SQ)
   - Per-Organ Breakdown across 8 organs (Breast, Colon, Lung, Kidney, Liver, Prostate, Pancreatic, Stomach)
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


def compute_pixel_metrics(pred_bin: np.ndarray, gt_bin: np.ndarray) -> dict[str, float]:
    pred = pred_bin.astype(bool)
    gt = gt_bin.astype(bool)
    tp = int(np.logical_and(pred, gt).sum())
    fp = int(np.logical_and(pred, ~gt).sum())
    fn = int(np.logical_and(~pred, gt).sum())
    eps = 1e-8
    return {
        "dice": (2.0 * tp) / (2.0 * tp + fp + fn + eps),
        "iou": tp / (tp + fp + fn + eps),
        "precision": tp / (tp + fp + eps),
        "recall": tp / (tp + fn + eps),
    }


def compute_pq_and_aji(pred_inst: np.ndarray, gt_inst: np.ndarray) -> dict[str, float]:
    """Compute true instance-level PQ (DQ, SQ) and AJI following standard PanNuke / MoNuSeg definitions."""
    gt_ids = [int(i) for i in np.unique(gt_inst) if i > 0]
    pred_ids = [int(i) for i in np.unique(pred_inst) if i > 0]

    if not gt_ids and not pred_ids:
        return {"pq": 1.0, "dq": 1.0, "sq": 1.0, "aji": 1.0}
    if not gt_ids or not pred_ids:
        return {"pq": 0.0, "dq": 0.0, "sq": 0.0, "aji": 0.0}

    # Build fast intersection table using 2D pairing
    gt_areas = {i: int((gt_inst == i).sum()) for i in gt_ids}
    pred_areas = {j: int((pred_inst == j).sum()) for j in pred_ids}

    # Overlap counts via bincount on flattened (gt, pred) pairs
    mask_both = (gt_inst > 0) & (pred_inst > 0)
    g_vals = gt_inst[mask_both].astype(np.int64)
    p_vals = pred_inst[mask_both].astype(np.int64)
    max_p = max(pred_ids) + 1
    pair_codes = g_vals * max_p + p_vals
    uniq_codes, counts = np.unique(pair_codes, return_counts=True)

    overlaps: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for code, cnt in zip(uniq_codes, counts):
        gid = int(code // max_p)
        pid = int(code % max_p)
        overlaps[gid].append((pid, int(cnt)))

    # PQ: unique match with IoU > 0.5
    tp_pq = 0
    iou_sum = 0.0
    matched_preds_pq = set()
    for gid in gt_ids:
        best_iou = 0.0
        best_pid = -1
        for pid, inter in overlaps.get(gid, []):
            union = gt_areas[gid] + pred_areas[pid] - inter
            iou = inter / (union + 1e-8)
            if iou > best_iou:
                best_iou = iou
                best_pid = pid
        if best_iou > 0.5 and best_pid not in matched_preds_pq:
            tp_pq += 1
            iou_sum += best_iou
            matched_preds_pq.add(best_pid)

    fp_pq = len(pred_ids) - tp_pq
    fn_pq = len(gt_ids) - tp_pq
    dq = tp_pq / (tp_pq + 0.5 * fp_pq + 0.5 * fn_pq + 1e-8)
    sq = iou_sum / (tp_pq + 1e-8) if tp_pq > 0 else 0.0
    pq = dq * sq

    # AJI: Aggregated Jaccard Index
    overall_inter = 0
    overall_union = 0
    used_preds = set()
    for gid in gt_ids:
        best_iou = 0.0
        best_pid = -1
        best_inter = 0
        for pid, inter in overlaps.get(gid, []):
            union = gt_areas[gid] + pred_areas[pid] - inter
            iou = inter / (union + 1e-8)
            if iou > best_iou:
                best_iou = iou
                best_pid = pid
                best_inter = inter
        if best_pid != -1 and best_iou > 0:
            overall_inter += best_inter
            overall_union += gt_areas[gid] + pred_areas[best_pid] - best_inter
            used_preds.add(best_pid)
        else:
            overall_union += gt_areas[gid]

    for pid in pred_ids:
        if pid not in used_preds:
            overall_union += pred_areas[pid]

    aji = overall_inter / (overall_union + 1e-8)
    return {"pq": float(pq), "dq": float(dq), "sq": float(sq), "aji": float(aji)}


def build_ours_instances(ours_mask: np.ndarray, stardist_labels: np.ndarray) -> np.ndarray:
    """Preserve StarDist instance IDs and assign new instance IDs to SAM-recovered nuclei."""
    inst = stardist_labels.astype(np.int32).copy()
    next_id = int(inst.max()) + 1
    extra = (ours_mask > 0) & (inst == 0)
    num_cc, cc, stats, _ = cv2.connectedComponentsWithStats(extra.astype(np.uint8), connectivity=8)
    for i in range(1, num_cc):
        if int(stats[i, cv2.CC_STAT_AREA]) >= 15:
            inst[cc == i] = next_id
            next_id += 1
    return inst


def build_cc_instances(binary_mask: np.ndarray) -> np.ndarray:
    _, cc = cv2.connectedComponents((binary_mask > 0).astype(np.uint8), connectivity=8)
    return cc.astype(np.int32)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate 3 methods on PanNuke Multi-Organ with PQ/AJI & organ breakdown.")
    parser.add_argument("--data-dir", type=Path, default=Path(r"D:\pathology-agent\data\PanNuke_MultiOrgan"))
    parser.add_argument("--sota-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\pannuke\sota_stardist"))
    parser.add_argument("--amg-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\pannuke\sam_amg"))
    parser.add_argument("--ours-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\pannuke\sam_ours"))
    parser.add_argument("--output-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\pannuke\comparison"))
    args = parser.parse_args()

    vis_dir = args.output_dir / "visual_comparisons"
    vis_dir.mkdir(parents=True, exist_ok=True)

    with (args.data_dir / "XY配对清单.csv").open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    records = []
    organ_buckets: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    saved_organ_vis = set()

    for row in rows:
        img_path = args.data_dir / row["X"]
        gt_mask_path = args.data_dir / row["Y"]
        gt_inst_path = args.data_dir / row["gt_inst"]
        organ = row["tissue"]
        stem = img_path.stem

        gt_bin = np.array(Image.open(gt_mask_path).convert("L")) > 0
        gt_inst = np.load(gt_inst_path)

        sd_mask = np.array(Image.open(args.sota_dir / "masks" / f"{stem}_pred.png").convert("L"))
        sd_inst = np.load(args.sota_dir / "labels" / f"{stem}_labels.npy")
        amg_mask = np.array(Image.open(args.amg_dir / "masks" / f"{stem}_pred.png").convert("L"))
        amg_inst = build_cc_instances(amg_mask)
        ours_mask = np.array(Image.open(args.ours_dir / "masks" / f"{stem}_pred.png").convert("L"))
        ours_inst = build_ours_instances(ours_mask, sd_inst)

        m_sd = {**compute_pixel_metrics(sd_mask > 0, gt_bin), **compute_pq_and_aji(sd_inst, gt_inst)}
        m_amg = {**compute_pixel_metrics(amg_mask > 0, gt_bin), **compute_pq_and_aji(amg_inst, gt_inst)}
        m_ours = {**compute_pixel_metrics(ours_mask > 0, gt_bin), **compute_pq_and_aji(ours_inst, gt_inst)}

        rec = {
            "sample": stem,
            "tissue": organ,
            "num_gt_nuclei": int(row["num_gt_nuclei"]),
            "sota_dice": round(m_sd["dice"], 5),
            "amg_dice": round(m_amg["dice"], 5),
            "ours_dice": round(m_ours["dice"], 5),
            "delta_dice": round(m_ours["dice"] - m_sd["dice"], 5),
            "sota_iou": round(m_sd["iou"], 5),
            "ours_iou": round(m_ours["iou"], 5),
            "sota_recall": round(m_sd["recall"], 5),
            "ours_recall": round(m_ours["recall"], 5),
            "sota_precision": round(m_sd["precision"], 5),
            "ours_precision": round(m_ours["precision"], 5),
            "sota_aji": round(m_sd["aji"], 5),
            "amg_aji": round(m_amg["aji"], 5),
            "ours_aji": round(m_ours["aji"], 5),
            "sota_pq": round(m_sd["pq"], 5),
            "amg_pq": round(m_amg["pq"], 5),
            "ours_pq": round(m_ours["pq"], 5),
        }
        records.append(rec)

        for k in ("sota_dice", "amg_dice", "ours_dice", "sota_aji", "ours_aji", "sota_pq", "ours_pq", "sota_recall", "ours_recall"):
            organ_buckets[organ][k].append(rec[k])

        # Save 1 representative visual comparison per organ (first sample of each organ)
        if organ not in saved_organ_vis:
            saved_organ_vis.add(organ)
            img_rgb = np.array(Image.open(img_path).convert("RGB"))
            fig, axes = plt.subplots(1, 5, figsize=(17, 3.6), dpi=135)
            panels = [
                (img_rgb, None, f"{organ}\nOriginal (N={row['num_gt_nuclei']})"),
                (gt_bin.astype(np.uint8) * 255, "gray", "Ground Truth"),
                (sd_mask, "gray", f"SOTA StarDist\nDice={m_sd['dice']:.3f} PQ={m_sd['pq']:.3f}"),
                (amg_mask, "gray", f"SAM-AMG\nDice={m_amg['dice']:.3f} PQ={m_amg['pq']:.3f}"),
                (ours_mask, "gray", f"Our SAM-Hybrid\nDice={m_ours['dice']:.3f} PQ={m_ours['pq']:.3f}"),
            ]
            for ax, (im, cmap, title) in zip(axes, panels):
                ax.imshow(im, cmap=cmap)
                ax.set_title(title, fontsize=9)
                ax.axis("off")
            fig.suptitle(f"PanNuke Cross-Organ Generalization: {stem}", fontsize=11, fontweight="bold")
            plt.tight_layout()
            fig.savefig(vis_dir / f"{organ.replace(' ', '_')}_compare.png", bbox_inches="tight")
            plt.close(fig)

    # Save CSV
    with (args.output_dir / "pannuke_metrics.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        w.writeheader()
        w.writerows(records)

    def mean_of(key: str) -> float:
        return round(float(np.mean([r[key] for r in records])), 6)

    per_organ_summary = {}
    for org in sorted(organ_buckets.keys()):
        b = organ_buckets[org]
        per_organ_summary[org] = {
            "sota_dice": round(float(np.mean(b["sota_dice"])), 4),
            "amg_dice": round(float(np.mean(b["amg_dice"])), 4),
            "ours_dice": round(float(np.mean(b["ours_dice"])), 4),
            "delta_dice": round(float(np.mean(b["ours_dice"]) - np.mean(b["sota_dice"])), 4),
            "sota_aji": round(float(np.mean(b["sota_aji"])), 4),
            "ours_aji": round(float(np.mean(b["ours_aji"])), 4),
            "sota_pq": round(float(np.mean(b["sota_pq"])), 4),
            "ours_pq": round(float(np.mean(b["ours_pq"])), 4),
        }

    wins_dice = sum(1 for r in records if r["ours_dice"] > r["sota_dice"])
    wins_aji = sum(1 for r in records if r["ours_aji"] > r["sota_aji"])
    summary = {
        "dataset": "PanNuke Multi-Organ (fold3, 8 organs x 5 samples = 40 images)",
        "num_samples": len(records),
        "sota_stardist": {
            "dice": mean_of("sota_dice"),
            "iou": mean_of("sota_iou"),
            "precision": mean_of("sota_precision"),
            "recall": mean_of("sota_recall"),
            "aji": mean_of("sota_aji"),
            "pq": mean_of("sota_pq"),
        },
        "sam_amg_baseline": {
            "dice": mean_of("amg_dice"),
            "aji": mean_of("amg_aji"),
            "pq": mean_of("amg_pq"),
        },
        "sam_ours_hybrid": {
            "dice": mean_of("ours_dice"),
            "iou": mean_of("ours_iou"),
            "precision": mean_of("ours_precision"),
            "recall": mean_of("ours_recall"),
            "aji": mean_of("ours_aji"),
            "pq": mean_of("ours_pq"),
        },
        "ours_vs_sota_delta": {
            "dice": round(mean_of("ours_dice") - mean_of("sota_dice"), 6),
            "iou": round(mean_of("ours_iou") - mean_of("sota_iou"), 6),
            "recall": round(mean_of("ours_recall") - mean_of("sota_recall"), 6),
            "aji": round(mean_of("ours_aji") - mean_of("sota_aji"), 6),
            "pq": round(mean_of("ours_pq") - mean_of("sota_pq"), 6),
            "dice_wins": wins_dice,
            "aji_wins": wins_aji,
        },
        "per_organ": per_organ_summary,
    }
    (args.output_dir / "pannuke_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # Chart 1: Overall pixel + instance metrics (Dice, IoU, Recall, AJI, PQ)
    m_names = ["Dice", "IoU", "Recall", "AJI (Inst)", "PQ (Inst)"]
    sota_v = [summary["sota_stardist"][k] for k in ("dice", "iou", "recall", "aji", "pq")]
    ours_v = [summary["sam_ours_hybrid"][k] for k in ("dice", "iou", "recall", "aji", "pq")]
    amg_v = [summary["sam_amg_baseline"]["dice"], 0.0, 0.0, summary["sam_amg_baseline"]["aji"], summary["sam_amg_baseline"]["pq"]]

    x = np.arange(len(m_names))
    w = 0.28
    fig, ax = plt.subplots(figsize=(10, 5.0), dpi=150)
    b1 = ax.bar(x - w / 2, sota_v, w, label="SOTA: StarDist (2D_versatile_he)", color="#2E86AB")
    b2 = ax.bar(x + w / 2, ours_v, w, label="Our Result: H&E-Guided Residual SAM", color="#E67E22")
    for bars in (b1, b2):
        for bar in bars:
            val = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, val + 0.012, f"{val:.3f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(m_names, fontsize=10.5)
    ax.set_ylim(0, 1.0)
    ax.set_ylabel("Score")
    ax.set_title("PanNuke Multi-Organ (40 Images, 8 Organs): Pixel & Instance Metrics", fontsize=12, fontweight="bold")
    ax.legend(loc="upper right")
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    fig.savefig(args.output_dir / "pannuke_overall_comparison.png", bbox_inches="tight")
    plt.close(fig)

    # Chart 2: Per-Organ Dice Breakdown (8 Organs)
    organs = sorted(per_organ_summary.keys())
    ox = np.arange(len(organs))
    ow = 0.26
    fig, ax = plt.subplots(figsize=(12, 5.0), dpi=150)
    ob1 = ax.bar(ox - ow, [per_organ_summary[o]["sota_dice"] for o in organs], ow, label="SOTA StarDist", color="#2E86AB")
    ob2 = ax.bar(ox, [per_organ_summary[o]["amg_dice"] for o in organs], ow, label="SAM-AMG Baseline", color="#95A5A6")
    ob3 = ax.bar(ox + ow, [per_organ_summary[o]["ours_dice"] for o in organs], ow, label="Our SAM-Hybrid", color="#E67E22")
    for bars in (ob1, ob3):
        for bar in bars:
            val = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, val + 0.01, f"{val:.2f}", ha="center", va="bottom", fontsize=7.5)
    ax.set_xticks(ox)
    ax.set_xticklabels(organs, fontsize=10)
    ax.set_ylim(0, 1.0)
    ax.set_ylabel("Dice Score")
    ax.set_title("PanNuke Cross-Organ Generalization: Dice Across 8 Human Organs", fontsize=12, fontweight="bold")
    ax.legend(loc="lower right")
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    fig.savefig(args.output_dir / "pannuke_by_organ.png", bbox_inches="tight")
    plt.close(fig)

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
