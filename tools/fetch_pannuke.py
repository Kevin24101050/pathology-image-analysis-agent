#!/usr/bin/env python3
"""Extract a balanced 8-organ (40-image) benchmark subset from PanNuke fold3 parquet."""

from __future__ import annotations

import argparse
import csv
import io
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from PIL import Image

TISSUE_NAMES = [
    "Adrenal Gland", "Bile Duct", "Bladder", "Breast", "Cervix", "Colon",
    "Esophagus", "Head & Neck", "Kidney", "Liver", "Lung", "Ovarian",
    "Pancreatic", "Prostate", "Skin", "Stomach", "Testis", "Thyroid", "Uterus",
]
CATEGORY_NAMES = ["Neoplastic", "Inflammatory", "Connective", "Dead", "Epithelial"]
TARGET_ORGANS = ["Breast", "Colon", "Lung", "Kidney", "Liver", "Prostate", "Pancreatic", "Stomach"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract balanced multi-organ PanNuke subset.")
    parser.add_argument("--parquet", type=Path, default=Path(r"D:\pathology-agent\cache\hf\pannuke_fold3.parquet"))
    parser.add_argument("--output-dir", type=Path, default=Path(r"D:\pathology-agent\data\PanNuke_MultiOrgan"))
    parser.add_argument("--per-organ", type=int, default=5)
    parser.add_argument("--min-nuclei", type=int, default=20)
    args = parser.parse_args()

    for sub in ("images", "masks", "gt_instances"):
        (args.output_dir / sub).mkdir(parents=True, exist_ok=True)

    print(f"[PanNuke] Reading {args.parquet} ...", flush=True)
    table = pq.read_table(args.parquet, columns=["image", "instances", "categories", "tissue"])
    n_total = table.num_rows
    print(f"[PanNuke] Total rows in fold3: {n_total}. Selecting {args.per_organ} samples/organ across {len(TARGET_ORGANS)} organs...", flush=True)

    target_ids = {TISSUE_NAMES.index(o): o for o in TARGET_ORGANS}
    counts_by_organ = Counter()
    manifest_rows = []
    category_totals = Counter()

    tissues_col = table["tissue"].to_pylist()
    cats_col = table["categories"].to_pylist()

    # First pick indices cleanly without decoding all images
    selected_indices: list[tuple[int, str]] = []
    for idx in range(n_total):
        t_id = int(tissues_col[idx])
        if t_id not in target_ids:
            continue
        organ = target_ids[t_id]
        if counts_by_organ[organ] >= args.per_organ:
            continue
        cats = cats_col[idx]
        if len(cats) < args.min_nuclei:
            continue
        selected_indices.append((idx, organ))
        counts_by_organ[organ] += 1
        if all(counts_by_organ[o] >= args.per_organ for o in TARGET_ORGANS):
            break

    print(f"[PanNuke] Selected {len(selected_indices)} samples: {dict(counts_by_organ)}", flush=True)

    for seq, (row_idx, organ) in enumerate(selected_indices, start=1):
        img_struct = table["image"][row_idx].as_py()
        inst_list = table["instances"][row_idx].as_py()
        cats = cats_col[row_idx]

        img_pil = Image.open(io.BytesIO(img_struct["bytes"])).convert("RGB")
        w, h = img_pil.size

        gt_inst = np.zeros((h, w), dtype=np.int32)
        for inst_id, inst_struct in enumerate(inst_list, start=1):
            m = np.array(Image.open(io.BytesIO(inst_struct["bytes"])).convert("L"))
            gt_inst[m > 127] = inst_id

        gt_bin = (gt_inst > 0).astype(np.uint8) * 255
        organ_slug = organ.replace(" ", "_").replace("&", "and")
        stem = f"PanNuke_{organ_slug}_{row_idx:04d}"

        img_pil.save(args.output_dir / "images" / f"{stem}.png")
        Image.fromarray(gt_bin, mode="L").save(args.output_dir / "masks" / f"{stem}_mask.png")
        np.save(args.output_dir / "gt_instances" / f"{stem}_inst.npy", gt_inst)

        c_cnt = Counter(cats)
        for cid, cnt in c_cnt.items():
            category_totals[CATEGORY_NAMES[int(cid)]] += cnt

        manifest_rows.append(
            {
                "X": f"images/{stem}.png",
                "Y": f"masks/{stem}_mask.png",
                "gt_inst": f"gt_instances/{stem}_inst.npy",
                "tissue": organ,
                "num_gt_nuclei": len(inst_list),
                "Neoplastic": c_cnt.get(0, 0),
                "Inflammatory": c_cnt.get(1, 0),
                "Connective": c_cnt.get(2, 0),
                "Dead": c_cnt.get(3, 0),
                "Epithelial": c_cnt.get(4, 0),
            }
        )

    csv_path = args.output_dir / "XY配对清单.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(manifest_rows[0].keys()))
        w.writeheader()
        w.writerows(manifest_rows)

    meta = {
        "source": "RationAI/PanNuke (fold3)",
        "num_samples": len(manifest_rows),
        "organs": dict(counts_by_organ),
        "total_gt_nuclei": sum(r["num_gt_nuclei"] for r in manifest_rows),
        "category_distribution": dict(category_totals),
    }
    (args.output_dir / "dataset_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
