#!/usr/bin/env python3
"""Run SAM (ViT-B) nuclei segmentation on MoNuSeg (native 1000x1000 resolution) in two modes:
  1) amg  : Zero-shot SAM Automatic Mask Generator (points_per_side=16) as SAM baseline.
  2) ours : H&E-Guided Residual SAM ("Our结果") — addresses StarDist's low-recall bottleneck by
            extracting missed nuclear candidates from the Ruifrok-Johnston Hematoxylin optical
            density channel (self-calibrated per slide) and prompting SAM ViT-B with box + center
            point prompts to recover missed nuclei with accurate boundaries.
"""

from __future__ import annotations

import argparse
import csv
import os
import time
from pathlib import Path

os.environ.setdefault("TORCH_HOME", r"D:\pathology-agent\cache\torch")

import cv2
import numpy as np
import torch
from PIL import Image
from segment_anything import SamAutomaticMaskGenerator, SamPredictor, sam_model_registry


def extract_hematoxylin_channel(img_rgb: np.ndarray) -> np.ndarray:
    """Extract normalized Hematoxylin (nuclei) optical density channel via Ruifrok & Johnston deconvolution."""
    rgb = img_rgb.astype(np.float32) + 1.0
    od = -np.log(np.clip(rgb / 255.0, 1e-6, 1.0))

    stain_matrix = np.array(
        [
            [0.650, 0.704, 0.286],  # Hematoxylin
            [0.072, 0.990, 0.105],  # Eosin
            [0.268, 0.570, 0.776],  # Residual
        ],
        dtype=np.float32,
    )
    stain_matrix = stain_matrix / np.linalg.norm(stain_matrix, axis=1, keepdims=True)
    inv_matrix = np.linalg.inv(stain_matrix)

    stains = od.reshape(-1, 3) @ inv_matrix
    h_chan = stains[:, 0].reshape(img_rgb.shape[:2])
    h_chan = np.clip(h_chan, 0.0, None)

    p1, p99 = np.percentile(h_chan, (1.0, 99.5))
    h_norm = np.clip((h_chan - p1) / (p99 - p1 + 1e-6), 0.0, 1.0)
    return h_norm


def draw_contours_on_rgb(rgb: np.ndarray, binary_mask: np.ndarray, color: tuple[int, int, int]) -> np.ndarray:
    """Overlay binary mask contours onto RGB image."""
    vis = rgb.copy()
    contours, _ = cv2.findContours((binary_mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(vis, contours, -1, color, 1)
    return vis


@torch.no_grad()
def run_sam_amg_single(
    img_rgb: np.ndarray,
    mask_generator: SamAutomaticMaskGenerator,
    min_area: int = 25,
    max_area: int = 6000,
) -> tuple[np.ndarray, int]:
    """Run zero-shot SAM Automatic Mask Generator on native 1000x1000 image with area filtering."""
    h, w = img_rgb.shape[:2]
    full_mask = np.zeros((h, w), dtype=np.uint8)
    total_accepted = 0

    with torch.amp.autocast("cuda", enabled=torch.cuda.is_available(), dtype=torch.float16):
        anns = mask_generator.generate(img_rgb)

    for ann in anns:
        area = int(ann["area"])
        if min_area <= area <= max_area:
            full_mask |= ann["segmentation"].astype(np.uint8)
            total_accepted += 1

    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    return full_mask * 255, total_accepted


def extract_missed_hematoxylin_prompts(
    h_norm: np.ndarray,
    covered_mask: np.ndarray,
    min_area: int = 40,
    max_area: int = 2500,
) -> tuple[list[tuple[int, int, int, int]], list[tuple[float, float]], float]:
    """Detect missed nuclei outside StarDist using self-calibrated Hematoxylin intensity."""
    h, w = h_norm.shape
    h_u8 = (h_norm * 255).astype(np.uint8)
    h_blur = cv2.GaussianBlur(h_u8, (5, 5), 0)

    sd_bin = covered_mask > 0
    if sd_bin.sum() > 200:
        sd_h_p20 = float(np.percentile(h_norm[sd_bin], 20))
        sd_h_med = float(np.percentile(h_norm[sd_bin], 50))
        bg_h_p80 = float(np.percentile(h_norm[~sd_bin], 80))
        # Adaptive threshold calibrated to this slide's detected nuclei vs background
        h_thresh = max(sd_h_p20 * 0.95, (sd_h_med * 0.55 + bg_h_p80 * 0.45), 0.36)
    else:
        otsu_val, _ = cv2.threshold(h_blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        h_thresh = max(otsu_val / 255.0 * 1.1, 0.40)

    cand = (h_blur >= int(h_thresh * 255)).astype(np.uint8)

    # Exclude already-covered StarDist regions (dilated by 2px to focus on genuinely missed nuclei)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    covered_dil = cv2.dilate(sd_bin.astype(np.uint8), kernel, iterations=2)
    uncovered = cand & (1 - covered_dil)
    uncovered = cv2.morphologyEx(uncovered, cv2.MORPH_OPEN, kernel, iterations=1)

    num_labels, cc, stats, centroids = cv2.connectedComponentsWithStats(uncovered, connectivity=8)
    boxes: list[tuple[int, int, int, int]] = []
    points: list[tuple[float, float]] = []

    for i in range(1, num_labels):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if not (min_area <= area <= max_area):
            continue
        x = int(stats[i, cv2.CC_STAT_LEFT])
        y = int(stats[i, cv2.CC_STAT_TOP])
        bw = int(stats[i, cv2.CC_STAT_WIDTH])
        bh = int(stats[i, cv2.CC_STAT_HEIGHT])
        aspect = max(bw, bh) / max(1, min(bw, bh))
        if aspect > 4.0:
            continue
        comp_mask = cc[y : y + bh, x : x + bw] == i
        comp_mean_h = float(h_norm[y : y + bh, x : x + bw][comp_mask].mean())
        if comp_mean_h < h_thresh * 1.08:
            continue

        x1 = max(0, x)
        y1 = max(0, y)
        x2 = min(w - 1, x + bw)
        y2 = min(h - 1, y + bh)
        cx, cy = float(centroids[i][0]), float(centroids[i][1])
        boxes.append((x1, y1, x2, y2))
        points.append((cx, cy))

    return boxes, points, h_thresh


@torch.no_grad()
def run_sam_ours_single(
    img_rgb: np.ndarray,
    predictor: SamPredictor,
    stardist_labels: np.ndarray,
    device: str,
    batch_size: int = 32,
    h_recover_thresh: float = 0.78,
) -> tuple[np.ndarray, int, int]:
    """Run H&E-Guided Residual SAM: prompt SAM ViT-B on missed Hematoxylin candidates and fuse with StarDist."""
    h, w = img_rgb.shape[:2]
    sd_bin = stardist_labels > 0
    h_norm = extract_hematoxylin_channel(img_rgb)

    h_boxes, h_points, h_thresh = extract_missed_hematoxylin_prompts(h_norm, sd_bin)
    sd_count = int(stardist_labels.max())
    if not h_boxes:
        return (sd_bin.astype(np.uint8) * 255), sd_count, 0

    with torch.amp.autocast("cuda", enabled=(device == "cuda"), dtype=torch.float16):
        predictor.set_image(img_rgb)

    sam_recovered = np.zeros((h, w), dtype=np.uint8)
    accepted_h = 0

    for start in range(0, len(h_boxes), batch_size):
        batch_b = np.array(h_boxes[start : start + batch_size], dtype=np.float32)
        batch_p = np.array(h_points[start : start + batch_size], dtype=np.float32)[:, None, :]  # (B, 1, 2)
        batch_l = np.ones((len(batch_b), 1), dtype=np.int32)

        boxes_t = torch.as_tensor(batch_b, device=device)
        pts_t = torch.as_tensor(batch_p, device=device)
        lbls_t = torch.as_tensor(batch_l, device=device)

        transformed_boxes = predictor.transform.apply_boxes_torch(boxes_t, (h, w))
        transformed_pts = predictor.transform.apply_coords_torch(pts_t, (h, w))

        with torch.amp.autocast("cuda", enabled=(device == "cuda"), dtype=torch.float16):
            masks_t, iou_preds_t, _ = predictor.predict_torch(
                point_coords=transformed_pts,
                point_labels=lbls_t,
                boxes=transformed_boxes,
                multimask_output=False,
            )
        masks_np = masks_t[:, 0].cpu().numpy()
        scores_np = iou_preds_t[:, 0].cpu().numpy()

        for mask_i, score_i, box_i in zip(masks_np, scores_np, batch_b):
            if score_i < h_recover_thresh:
                continue
            box_area = max(1.0, (box_i[2] - box_i[0]) * (box_i[3] - box_i[1]))
            mask_area = int(mask_i.sum())
            if mask_area < 20 or mask_area > max(2800, box_area * 1.9):
                continue
            # Ensure SAM mask aligns with nuclear Hematoxylin staining (rejects stroma bleed)
            if float(h_norm[mask_i].mean()) >= h_thresh * 1.02:
                sam_recovered |= mask_i.astype(np.uint8)
                accepted_h += 1

    if device == "cuda":
        torch.cuda.empty_cache()

    final_bin = sd_bin | (sam_recovered > 0)
    return (final_bin.astype(np.uint8) * 255), sd_count, accepted_h


def main() -> None:
    parser = argparse.ArgumentParser(description="Run SAM (amg or ours) on MoNuSeg.")
    parser.add_argument("--mode", choices=["amg", "ours"], required=True)
    parser.add_argument("--data-dir", type=Path, default=Path(r"D:\MoNuSeg_学生数据包"))
    parser.add_argument("--stardist-dir", type=Path, default=Path(r"D:\pathology-agent\outputs\sota_stardist"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, default=Path(r"D:\pathology-agent\cache\sam\sam_vit_b_01ec64.pth"))
    parser.add_argument("--model-type", default="vit_b")
    parser.add_argument("--samples", nargs="*", help="Optional specific sample stems to run")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--overwrite", action="store_true", help="Re-run even if prediction mask already exists")
    args = parser.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"[SAM-{args.mode}] Loading {args.model_type} from {args.checkpoint} on {device}...", flush=True)

    t0 = time.perf_counter()
    sam = sam_model_registry[args.model_type](checkpoint=str(args.checkpoint))
    sam.to(device=device)
    sam.eval()
    print(f"[SAM-{args.mode}] Model loaded in {time.perf_counter() - t0:.2f}s.", flush=True)

    manifest_csv = args.data_dir / "XY配对清单.csv"
    with manifest_csv.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    if args.samples:
        sample_set = set(args.samples)
        rows = [r for r in rows if Path(r["X"]).stem in sample_set]
    elif args.limit > 0:
        rows = rows[: args.limit]

    masks_dir = args.output_dir / "masks"
    overlays_dir = args.output_dir / "overlays"
    masks_dir.mkdir(parents=True, exist_ok=True)
    overlays_dir.mkdir(parents=True, exist_ok=True)

    mask_generator = None
    predictor = None
    if args.mode == "amg":
        mask_generator = SamAutomaticMaskGenerator(
            model=sam,
            points_per_side=16,
            points_per_batch=32,
            pred_iou_thresh=0.80,
            stability_score_thresh=0.85,
            min_mask_region_area=25,
        )
    else:
        predictor = SamPredictor(sam)

    log_rows = []
    for idx, row in enumerate(rows, start=1):
        img_path = args.data_dir / row["X"]
        stem = img_path.stem
        out_mask_path = masks_dir / f"{stem}_pred.png"
        if out_mask_path.exists() and not args.overwrite:
            pred_mask = np.array(Image.open(out_mask_path).convert("L"))
            num_cc, _ = cv2.connectedComponents((pred_mask > 0).astype(np.uint8))
            fg_ratio = float((pred_mask > 0).mean())
            log_rows.append(
                {
                    "sample": stem,
                    "image": row["X"],
                    "pred_mask": f"masks/{stem}_pred.png",
                    "nuclei_count": int(num_cc - 1),
                    "prompts_main": -1,
                    "prompts_recovered": -1,
                    "fg_ratio": round(fg_ratio, 6),
                    "elapsed_sec": 0.0,
                }
            )
            print(f"[{idx:02d}/{len(rows):02d}] {stem}: [cached] cc={num_cc - 1}, fg={fg_ratio:.3f}", flush=True)
            continue

        img_rgb = np.array(Image.open(img_path).convert("RGB"))

        t_start = time.perf_counter()
        if args.mode == "amg":
            pred_mask, count_a = run_sam_amg_single(img_rgb, mask_generator)
            count_b = 0
        else:
            sd_label_path = args.stardist_dir / "labels" / f"{stem}_labels.npy"
            sd_labels = np.load(sd_label_path)
            pred_mask, count_a, count_b = run_sam_ours_single(img_rgb, predictor, sd_labels, device=device)
        elapsed = time.perf_counter() - t_start

        Image.fromarray(pred_mask, mode="L").save(masks_dir / f"{stem}_pred.png")
        overlay = draw_contours_on_rgb(
            img_rgb, pred_mask, color=(0, 255, 255) if args.mode == "ours" else (255, 165, 0)
        )
        Image.fromarray(overlay, mode="RGB").save(overlays_dir / f"{stem}_overlay.png")

        num_cc, _ = cv2.connectedComponents((pred_mask > 0).astype(np.uint8))
        fg_ratio = float((pred_mask > 0).mean())

        log_rows.append(
            {
                "sample": stem,
                "image": row["X"],
                "pred_mask": f"masks/{stem}_pred.png",
                "nuclei_count": int(num_cc - 1),
                "prompts_main": count_a,
                "prompts_recovered": count_b,
                "fg_ratio": round(fg_ratio, 6),
                "elapsed_sec": round(elapsed, 3),
            }
        )
        print(
            f"[{idx:02d}/{len(rows):02d}] {stem}: cc={num_cc - 1}, sd={count_a}, "
            f"sam_recov={count_b}, fg={fg_ratio:.3f}, time={elapsed:.2f}s",
            flush=True,
        )

    log_csv = args.output_dir / "inference_log.csv"
    with log_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "sample", "image", "pred_mask", "nuclei_count",
                "prompts_main", "prompts_recovered", "fg_ratio", "elapsed_sec",
            ],
        )
        writer.writeheader()
        writer.writerows(log_rows)

    print(
        f"[SAM-{args.mode}] Done. Processed {len(log_rows)} images in {sum(r['elapsed_sec'] for r in log_rows):.2f}s.",
        flush=True,
    )


if __name__ == "__main__":
    main()
