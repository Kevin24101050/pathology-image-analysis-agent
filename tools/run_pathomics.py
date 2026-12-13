#!/usr/bin/env python3
"""Advanced Pathology Downstream Task: Nuclear Morphometrics & Spatial Microenvironment Profiling (Pathomics).

Extracts clinically interpretable single-nucleus features & tissue spatial topology from Our SAM-Hybrid masks:
  - Morphometrics: Area, Circularity (pleomorphism), Aspect Ratio / Eccentricity, Solidity
  - Stain Chromatin Density: Mean Hematoxylin Optical Density (hyperchromasia)
  - Spatial Microenvironment: Delaunay Triangulation Graph, Mean Nearest-Neighbor Distance (NND),
    Clark-Evans Aggregation Index R (<1 clustered tumor nests, ~1 random, >1 regular), Local Density Map
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from scipy.spatial import Delaunay, cKDTree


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


def separate_nuclei_instances(binary_mask: np.ndarray, stardist_labels: np.ndarray | None = None) -> np.ndarray:
    """Create instance label map preserving StarDist instances and adding SAM-recovered nuclei as new IDs."""
    mask = (binary_mask > 0).astype(np.uint8)
    if stardist_labels is not None:
        inst = stardist_labels.astype(np.int32).copy()
        next_id = int(inst.max()) + 1
        # Residual pixels added by SAM
        extra = (mask > 0) & (inst == 0)
        num_cc, cc, stats, _ = cv2.connectedComponentsWithStats(extra.astype(np.uint8), connectivity=8)
        for i in range(1, num_cc):
            if int(stats[i, cv2.CC_STAT_AREA]) >= 20:
                inst[cc == i] = next_id
                next_id += 1
        return inst

    # Fallback: distance transform watershed
    num_cc, cc = cv2.connectedComponents(mask, connectivity=8)
    return cc.astype(np.int32)


def analyze_slide_pathomics(
    stem: str,
    img_rgb: np.ndarray,
    inst_labels: np.ndarray,
    vis_out: Path | None = None,
) -> dict:
    """Compute morphometric, optical-density, and spatial graph features for one 1000x1000 slide."""
    h, w = inst_labels.shape
    h_norm = extract_hematoxylin_channel(img_rgb)

    areas, circularities, aspect_ratios, solidities, h_ods = [], [], [], [], []
    centroids = []

    ys, xs = np.nonzero(inst_labels)
    vals = inst_labels[ys, xs]
    order = np.argsort(vals)
    vals_s, ys_s, xs_s = vals[order], ys[order], xs[order]
    uniq, idx_start = np.unique(vals_s, return_index=True)
    idx_end = np.append(idx_start[1:], len(vals_s))

    for uid, s, e in zip(uniq, idx_start, idx_end):
        py, px = ys_s[s:e], xs_s[s:e]
        area = len(py)
        if area < 20:
            continue
        y0, y1 = int(py.min()), int(py.max()) + 1
        x0, x1 = int(px.min()), int(px.max()) + 1
        patch = np.zeros((y1 - y0 + 2, x1 - x0 + 2), dtype=np.uint8)
        patch[py - y0 + 1, px - x0 + 1] = 255
        contours, _ = cv2.findContours(patch, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue
        cnt = max(contours, key=cv2.contourArea)
        c_area = float(cv2.contourArea(cnt))
        perim = float(cv2.arcLength(cnt, True))
        if perim <= 1e-6 or c_area <= 1.0:
            continue
        circ = min(1.0, (4.0 * np.pi * c_area) / (perim * perim))
        hull = cv2.convexHull(cnt)
        hull_area = float(cv2.contourArea(hull))
        solidity = min(1.0, c_area / (hull_area + 1e-6))
        (_, _), (rw, rh), _ = cv2.minAreaRect(cnt)
        aspect = max(rw, rh) / max(1.0, min(rw, rh))

        areas.append(float(area))
        circularities.append(circ)
        aspect_ratios.append(aspect)
        solidities.append(solidity)
        h_ods.append(float(h_norm[py, px].mean()))
        centroids.append((float(px.mean()), float(py.mean())))

    pts = np.array(centroids, dtype=np.float32)
    n_nuclei = len(pts)

    # Spatial topology via cKDTree & Delaunay
    if n_nuclei >= 4:
        tree = cKDTree(pts)
        dists, _ = tree.query(pts, k=2)
        nnd = dists[:, 1]
        mean_nnd = float(np.mean(nnd))
        std_nnd = float(np.std(nnd))
        # Clark-Evans Aggregation Index R = mean_nnd / (0.5 / sqrt(density))
        density = n_nuclei / float(h * w)
        expected_nnd = 0.5 / np.sqrt(density + 1e-12)
        clark_evans_r = float(mean_nnd / (expected_nnd + 1e-6))

        tri = Delaunay(pts)
        # Collect unique edges <= 80px for local cellular neighborhood graph
        edges = set()
        for simp in tri.simplices:
            for a, b in ((simp[0], simp[1]), (simp[1], simp[2]), (simp[2], simp[0])):
                edge = (min(a, b), max(a, b))
                if np.linalg.norm(pts[edge[0]] - pts[edge[1]]) <= 80.0:
                    edges.add(edge)
    else:
        mean_nnd, std_nnd, clark_evans_r = 0.0, 0.0, 1.0
        edges = set()

    # Pleomorphism / Atypia composite index: higher area variance + lower circularity + higher aspect ratio
    area_cv = float(np.std(areas) / (np.mean(areas) + 1e-6)) if areas else 0.0
    nuclear_area_fraction = float((inst_labels > 0).mean())

    # Classify cellular spatial pattern
    if clark_evans_r < 0.85:
        spatial_pattern = "Clustered (聚集巢状)"
    elif clark_evans_r <= 1.15:
        spatial_pattern = "Random/Mixed (随机混合)"
    else:
        spatial_pattern = "Dispersed/Regular (均匀分散)"

    # Optional 4-panel spatial microenvironment visualization
    if vis_out is not None:
        # Build smooth local density map using Gaussian blur of centroid impulses
        dens_map = np.zeros((h, w), dtype=np.float32)
        for cx, cy in pts:
            ix, iy = int(np.clip(cx, 0, w - 1)), int(np.clip(cy, 0, h - 1))
            dens_map[iy, ix] += 1.0
        dens_smooth = cv2.GaussianBlur(dens_map, (0, 0), sigmaX=45, sigmaY=45)
        dens_smooth = dens_smooth / (dens_smooth.max() + 1e-8)

        fig, axes = plt.subplots(1, 4, figsize=(18, 4.4), dpi=135)
        axes[0].imshow(img_rgb)
        axes[0].set_title(f"H&E Slide (N={n_nuclei})", fontsize=10)
        axes[0].axis("off")

        axes[1].imshow(img_rgb)
        axes[1].imshow(dens_smooth, cmap="jet", alpha=0.45)
        axes[1].set_title(f"Nuclear Density Heatmap\nAreaFrac={nuclear_area_fraction:.3f}", fontsize=10)
        axes[1].axis("off")

        axes[2].imshow(img_rgb, alpha=0.55)
        for a, b in edges:
            axes[2].plot([pts[a, 0], pts[b, 0]], [pts[a, 1], pts[b, 1]], color="#00D2D3", linewidth=0.45, alpha=0.7)
        if n_nuclei > 0:
            axes[2].scatter(pts[:, 0], pts[:, 1], s=4, c="#FF4757", alpha=0.85)
        axes[2].set_xlim(0, w)
        axes[2].set_ylim(h, 0)
        axes[2].set_title(f"Delaunay Spatial Graph\nNND={mean_nnd:.1f}px | R={clark_evans_r:.2f}", fontsize=10)
        axes[2].axis("off")

        axes[3].scatter(areas, circularities, s=10, c=h_ods, cmap="viridis", alpha=0.75)
        axes[3].set_xlabel("Nuclear Area (px²)", fontsize=8.5)
        axes[3].set_ylabel("Circularity", fontsize=8.5)
        axes[3].set_ylim(0.2, 1.05)
        axes[3].set_title("Morphometry (Color=H-OD)", fontsize=10)
        axes[3].grid(alpha=0.3)

        fig.suptitle(f"{stem} — Pathomics & Spatial Microenvironment Profiling", fontsize=11.5, fontweight="bold")
        plt.tight_layout()
        fig.savefig(vis_out, bbox_inches="tight")
        plt.close(fig)

    return {
        "sample": stem,
        "nuclei_count": n_nuclei,
        "nuclear_area_fraction": round(nuclear_area_fraction, 4),
        "mean_area_px": round(float(np.mean(areas)), 2) if areas else 0.0,
        "area_cv": round(area_cv, 4),
        "mean_circularity": round(float(np.mean(circularities)), 4) if circularities else 0.0,
        "mean_aspect_ratio": round(float(np.mean(aspect_ratios)), 4) if aspect_ratios else 0.0,
        "mean_solidity": round(float(np.mean(solidities)), 4) if solidities else 0.0,
        "mean_h_od": round(float(np.mean(h_ods)), 4) if h_ods else 0.0,
        "mean_nnd_px": round(mean_nnd, 2),
        "std_nnd_px": round(std_nnd, 2),
        "clark_evans_r": round(clark_evans_r, 4),
        "spatial_pattern": spatial_pattern,
    }


def save_pathomics_heatmap(out_path: Path, records: list[dict]) -> None:
    """Save z-score standardized heatmap of 7 key Pathomics features across all 14 TCGA slides."""
    feat_keys = [
        ("nuclei_count", "Nuclei Count"),
        ("nuclear_area_fraction", "Area Fraction"),
        ("mean_area_px", "Mean Area"),
        ("area_cv", "Size Heterogeneity (CV)"),
        ("mean_circularity", "Circularity"),
        ("mean_h_od", "H-Stain Density"),
        ("mean_nnd_px", "Mean NND"),
        ("clark_evans_r", "Clark-Evans R"),
    ]
    mat = np.array([[r[k] for k, _ in feat_keys] for r in records], dtype=np.float32)
    z_mat = (mat - mat.mean(axis=0, keepdims=True)) / (mat.std(axis=0, keepdims=True) + 1e-6)

    fig, ax = plt.subplots(figsize=(11, 6.5), dpi=150)
    im = ax.imshow(z_mat, cmap="RdBu_r", vmin=-2.2, vmax=2.2, aspect="auto")
    ax.set_xticks(np.arange(len(feat_keys)))
    ax.set_xticklabels([label for _, label in feat_keys], rotation=28, ha="right", fontsize=9)
    ax.set_yticks(np.arange(len(records)))
    ax.set_yticklabels([r["sample"] for r in records], fontsize=8.5)
    for i in range(z_mat.shape[0]):
        for j in range(z_mat.shape[1]):
            ax.text(j, i, f"{z_mat[i, j]:+.1f}", ha="center", va="center", fontsize=7.5, color="black")
    cbar = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cbar.set_label("Z-Score Across 14 TCGA Slides")
    ax.set_title("Pathomics Morphometric & Spatial Microenvironment Profile (14 MoNuSeg Slides)", fontsize=11.5, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Pathomics morphometrics & spatial microenvironment profiling.")
    parser.add_argument("--data-dir", type=Path, default=Path(r"D:\MoNuSeg_学生数据包"))
    parser.add_argument("--ours-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\sam_ours"))
    parser.add_argument("--stardist-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\sota_stardist"))
    parser.add_argument("--output-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\advanced"))
    args = parser.parse_args()

    spatial_dir = args.output_dir / "spatial_microenvironment"
    spatial_dir.mkdir(parents=True, exist_ok=True)

    manifest_csv = args.data_dir / "XY配对清单.csv"
    with manifest_csv.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    records = []
    for idx, row in enumerate(rows, start=1):
        img_path = args.data_dir / row["X"]
        stem = img_path.stem
        img_rgb = np.array(Image.open(img_path).convert("RGB"))
        ours_mask = np.array(Image.open(args.ours_dir / "masks" / f"{stem}_pred.png").convert("L"))
        sd_label_path = args.stardist_dir / "labels" / f"{stem}_labels.npy"
        sd_labels = np.load(sd_label_path) if sd_label_path.exists() else None

        inst_labels = separate_nuclei_instances(ours_mask, sd_labels)
        rec = analyze_slide_pathomics(
            stem=stem,
            img_rgb=img_rgb,
            inst_labels=inst_labels,
            vis_out=spatial_dir / f"{stem}_spatial.png",
        )
        records.append(rec)
        print(
            f"[{idx:02d}/{len(rows):02d}] {stem}: N={rec['nuclei_count']}, area={rec['mean_area_px']}, "
            f"circ={rec['mean_circularity']}, NND={rec['mean_nnd_px']}px, R={rec['clark_evans_r']} ({rec['spatial_pattern']})",
            flush=True,
        )

    csv_out = args.output_dir / "pathomics_features.csv"
    with csv_out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        w.writeheader()
        w.writerows(records)

    save_pathomics_heatmap(args.output_dir / "pathomics_heatmap.png", records)

    # Summary stats
    by_count = sorted(records, key=lambda r: r["nuclei_count"])
    by_area = sorted(records, key=lambda r: r["mean_area_px"])
    by_r = sorted(records, key=lambda r: r["clark_evans_r"])
    summary = {
        "num_slides": len(records),
        "mean_nuclei_count": round(float(np.mean([r["nuclei_count"] for r in records])), 1),
        "mean_area_px": round(float(np.mean([r["mean_area_px"] for r in records])), 2),
        "mean_circularity": round(float(np.mean([r["mean_circularity"] for r in records])), 4),
        "mean_nnd_px": round(float(np.mean([r["mean_nnd_px"] for r in records])), 2),
        "mean_clark_evans_r": round(float(np.mean([r["clark_evans_r"] for r in records])), 4),
        "densest_slide": {"sample": by_count[-1]["sample"], "nuclei_count": by_count[-1]["nuclei_count"], "nnd_px": by_count[-1]["mean_nnd_px"]},
        "sparsest_slide": {"sample": by_count[0]["sample"], "nuclei_count": by_count[0]["nuclei_count"], "nnd_px": by_count[0]["mean_nnd_px"]},
        "largest_nuclei_slide": {"sample": by_area[-1]["sample"], "mean_area_px": by_area[-1]["mean_area_px"]},
        "most_clustered_slide": {"sample": by_r[0]["sample"], "clark_evans_r": by_r[0]["clark_evans_r"]},
        "most_dispersed_slide": {"sample": by_r[-1]["sample"], "clark_evans_r": by_r[-1]["clark_evans_r"]},
    }
    (args.output_dir / "pathomics_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
