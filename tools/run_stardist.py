#!/usr/bin/env python3
"""Run StarDist (2D_versatile_he) nuclei segmentation on MoNuSeg dataset."""

from __future__ import annotations

import argparse
import csv
import os
import time
from pathlib import Path

# Redirect all caches to D: drive to avoid filling up C: drive
os.environ.setdefault("KERAS_HOME", r"D:\pathology-agent\cache\keras")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import cv2
import numpy as np
from PIL import Image
from csbdeep.utils import normalize
from stardist.models import StarDist2D


def draw_instance_contours(rgb: np.ndarray, labels: np.ndarray) -> np.ndarray:
    """Draw thin green boundaries of predicted nuclei instances on RGB image."""
    vis = rgb.copy()
    # Boundary mask: pixel belongs to a nucleus and differs from at least one 4-neighbor
    fg = labels > 0
    edge = np.zeros_like(fg)
    edge[1:, :] |= fg[1:, :] & (labels[1:, :] != labels[:-1, :])
    edge[:-1, :] |= fg[:-1, :] & (labels[:-1, :] != labels[1:, :])
    edge[:, 1:] |= fg[:, 1:] & (labels[:, 1:] != labels[:, :-1])
    edge[:, :-1] |= fg[:, :-1] & (labels[:, :-1] != labels[:, 1:])
    vis[edge] = [0, 255, 0]
    return vis


def main() -> None:
    parser = argparse.ArgumentParser(description="Run StarDist 2D_versatile_he on MoNuSeg.")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(r"D:\MoNuSeg_学生数据包"),
        help="Path to MoNuSeg dataset directory containing XY配对清单.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(r"D:\pathology-agent\outputs\sota_stardist"),
        help="Output directory for masks, labels, overlays, and inference log",
    )
    parser.add_argument(
        "--model-name",
        default="2D_versatile_he",
        help="Pretrained StarDist2D model name (default: 2D_versatile_he)",
    )
    parser.add_argument(
        "--n-tiles",
        type=int,
        nargs=3,
        default=[2, 2, 1],
        help="Tiling grid (y x c) for predict_instances (default: 2 2 1)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Optional limit on number of images to process (0 = all)",
    )
    args = parser.parse_args()

    manifest_csv = args.data_dir / "XY配对清单.csv"
    if not manifest_csv.exists():
        raise FileNotFoundError(f"Manifest CSV not found: {manifest_csv}")

    masks_dir = args.output_dir / "masks"
    labels_dir = args.output_dir / "labels"
    overlays_dir = args.output_dir / "overlays"
    for d in (masks_dir, labels_dir, overlays_dir):
        d.mkdir(parents=True, exist_ok=True)

    with manifest_csv.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    if args.limit > 0:
        rows = rows[: args.limit]

    print(f"[StarDist] Loading pretrained model '{args.model_name}' (KERAS_HOME={os.environ['KERAS_HOME']})...")
    t0 = time.perf_counter()
    model = StarDist2D.from_pretrained(args.model_name)
    print(f"[StarDist] Model loaded in {time.perf_counter() - t0:.2f}s. Processing {len(rows)} image(s)...")

    log_rows = []
    n_tiles = tuple(args.n_tiles)

    for idx, row in enumerate(rows, start=1):
        img_path = args.data_dir / row["X"]
        stem = img_path.stem

        img_rgb = np.array(Image.open(img_path).convert("RGB"))
        img_norm = normalize(img_rgb, 1, 99.8, axis=(0, 1, 2))

        t_start = time.perf_counter()
        labels, details = model.predict_instances(img_norm, n_tiles=n_tiles, show_tile_progress=False)
        elapsed = time.perf_counter() - t_start

        binary_mask = (labels > 0).astype(np.uint8) * 255
        nuclei_count = int(labels.max())
        fg_ratio = float((labels > 0).mean())

        Image.fromarray(binary_mask, mode="L").save(masks_dir / f"{stem}_pred.png")
        np.save(labels_dir / f"{stem}_labels.npy", labels.astype(np.int32))
        overlay = draw_instance_contours(img_rgb, labels)
        Image.fromarray(overlay, mode="RGB").save(overlays_dir / f"{stem}_overlay.png")

        log_rows.append(
            {
                "sample": stem,
                "image": row["X"],
                "pred_mask": f"masks/{stem}_pred.png",
                "nuclei_count": nuclei_count,
                "fg_ratio": round(fg_ratio, 6),
                "elapsed_sec": round(elapsed, 3),
            }
        )
        print(
            f"[{idx:02d}/{len(rows):02d}] {stem}: nuclei={nuclei_count}, "
            f"fg_ratio={fg_ratio:.3f}, time={elapsed:.2f}s"
        )

    log_csv = args.output_dir / "inference_log.csv"
    with log_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["sample", "image", "pred_mask", "nuclei_count", "fg_ratio", "elapsed_sec"],
        )
        writer.writeheader()
        writer.writerows(log_rows)

    total_time = sum(r["elapsed_sec"] for r in log_rows)
    print(f"[StarDist] Done. Processed {len(log_rows)} images in {total_time:.2f}s. Log: {log_csv}")


if __name__ == "__main__":
    main()
