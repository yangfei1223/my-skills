"""
crop_ply.py — 裁切 3DGS PLY 文件，去除离群点

推荐模式 — 基于 COLMAP 相机位置 AABB（pipeline 默认）：
  python crop_ply.py input.ply output.ply --transforms processed/transforms.json
  python crop_ply.py input.ply output.ply --transforms processed/transforms.json --aabb-margin 0.1

其他模式（可叠加）：
  --bbox x1 y1 z1 x2 y2 z2            手动指定包围盒
  --auto-bbox PERCENT                  自动计算包围盒（保留距中心 PERCENT% 距离内的点）
  --opacity-thresh VALUE               过滤低透明度高斯（0~1）
"""

import argparse
import json
import os
import sys

import numpy as np


def read_ply(path):
    """Read a binary PLY file. Returns (header_props, data_array, header_lines)."""
    with open(path, "rb") as f:
        header_lines = []
        while True:
            line = f.readline().decode("ascii", errors="replace").strip()
            header_lines.append(line)
            if line == "end_header":
                break

    props = []
    num_verts = 0
    for line in header_lines:
        if line.startswith("element vertex"):
            num_verts = int(line.split()[-1])
        elif line.startswith("property"):
            props.append(line.split()[-1])

    with open(path, "rb") as f:
        while True:
            line = f.readline()
            if line.strip() == b"end_header":
                break
        raw = f.read()

    data = np.frombuffer(raw, dtype=np.float32).reshape(num_verts, len(props))
    return props, data, header_lines


def write_ply(path, props, data):
    """Write a binary PLY file."""
    with open(path, "wb") as f:
        f.write(b"ply\n")
        f.write(b"format binary_little_endian 1.0\n")
        f.write(("element vertex %d\n" % len(data)).encode())
        for p in props:
            f.write(("property float %s\n" % p).encode())
        f.write(b"end_header\n")
        f.write(data.tobytes())


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def compute_camera_aabb(transforms_path, margin=0.2):
    """Compute AABB from camera positions in transforms.json (nerfstudio space).

    Camera positions come from COLMAP SfM and are already in nerfstudio's
    coordinate system (after auto_scale_and_center). The scene being observed
    must lie within the camera frustum bounds, so the camera AABB + margin
    gives a tight crop box for outlier removal.

    Args:
        transforms_path: Path to transforms.json
        margin: Fraction of AABB span to add on each side (default: 0.2 = 20%)

    Returns:
        (aabb_min, aabb_max) as numpy arrays shape (3,)
    """
    with open(transforms_path) as f:
        d = json.load(f)

    cam_positions = []
    for fr in d["frames"]:
        T = np.array(fr["transform_matrix"])
        cam_positions.append(T[:3, 3])
    cam_positions = np.array(cam_positions)

    aabb_min = cam_positions.min(axis=0)
    aabb_max = cam_positions.max(axis=0)
    span = aabb_max - aabb_min

    aabb_min -= span * margin
    aabb_max += span * margin

    return aabb_min, aabb_max


def main():
    parser = argparse.ArgumentParser(description="Crop 3DGS PLY file")
    parser.add_argument("input", help="Input PLY file path")
    parser.add_argument("output", help="Output PLY file path")
    parser.add_argument(
        "--transforms",
        type=str,
        default=None,
        metavar="PATH",
        help="Path to transforms.json — computes camera AABB from COLMAP camera "
             "positions (recommended). Camera AABB defines the visible scene bounds, "
             "margin is added via --aabb-margin.",
    )
    parser.add_argument(
        "--aabb-margin",
        type=float,
        default=0.2,
        metavar="MARGIN",
        help="Margin added to camera AABB as fraction of span (default: 0.2 = 20%%). "
             "Smaller = tighter crop. 0.1 = aggressive, 0.3 = conservative.",
    )
    parser.add_argument(
        "--bbox",
        nargs=6,
        type=float,
        metavar=("X1", "Y1", "Z1", "X2", "Y2", "Z2"),
        help="Manual bounding box: x1 y1 z1 x2 y2 z2 (min corner, max corner)",
    )
    parser.add_argument(
        "--auto-bbox",
        type=float,
        metavar="PERCENT",
        help="Auto bounding box: keep points within PERCENT%% distance percentile "
             "(e.g. 95 keeps 95%% of points by distance from centroid)",
    )
    parser.add_argument(
        "--opacity-thresh",
        type=float,
        default=0.0,
        help="Remove gaussians with opacity < VALUE (default: 0, keep all)",
    )
    parser.add_argument(
        "--shrink",
        type=float,
        default=0.0,
        metavar="MARGIN",
        help="Shrink the bounding box by MARGIN on each side (applied after bbox/auto-bbox)",
    )
    args = parser.parse_args()

    if not args.transforms and not args.bbox and args.auto_bbox is None and args.opacity_thresh == 0.0:
        print("ERROR: Must specify at least one filter: --transforms, --bbox, --auto-bbox, or --opacity-thresh")
        sys.exit(1)

    # Read
    print("Reading:", args.input)
    props, data, _ = read_ply(args.input)
    print("  Gaussians:", len(data))
    print("  Properties:", len(props))

    xi, yi, zi = props.index("x"), props.index("y"), props.index("z")
    oi = props.index("opacity")

    xyz = data[:, [xi, yi, zi]]
    opacity = sigmoid(data[:, oi])

    mask = np.ones(len(data), dtype=bool)

    # --- Camera AABB crop (recommended) ---
    if args.transforms:
        if not os.path.exists(args.transforms):
            print("ERROR: transforms.json not found:", args.transforms)
            sys.exit(1)
        aabb_min, aabb_max = compute_camera_aabb(args.transforms, margin=args.aabb_margin)
        aabb_mask = (
            (xyz[:, 0] >= aabb_min[0]) & (xyz[:, 0] <= aabb_max[0])
            & (xyz[:, 1] >= aabb_min[1]) & (xyz[:, 1] <= aabb_max[1])
            & (xyz[:, 2] >= aabb_min[2]) & (xyz[:, 2] <= aabb_max[2])
        )
        removed = np.sum(~aabb_mask)
        print("\n[Camera AABB] margin=%.0f%%" % (args.aabb_margin * 100))
        print("  X: [%.3f, %.3f]" % (aabb_min[0], aabb_max[0]))
        print("  Y: [%.3f, %.3f]" % (aabb_min[1], aabb_max[1]))
        print("  Z: [%.3f, %.3f]" % (aabb_min[2], aabb_max[2]))
        print("  removed=%d (%.1f%%)" % (removed, 100 * removed / len(data)))
        mask &= aabb_mask

    # --- Opacity filter ---
    if args.opacity_thresh > 0:
        op_mask = opacity >= args.opacity_thresh
        removed = np.sum(~op_mask)
        print("\n[Opacity filter] thresh=%.3f  removed=%d (%.1f%%)" % (
            args.opacity_thresh, removed, 100 * removed / len(data)))
        mask &= op_mask

    # --- Manual BBox ---
    if args.bbox:
        x1, y1, z1, x2, y2, z2 = args.bbox
        xmin, xmax = min(x1, x2), max(x1, x2)
        ymin, ymax = min(y1, y2), max(y1, y2)
        zmin, zmax = min(z1, z2), max(z1, z2)

        if args.shrink > 0:
            xmin += args.shrink
            ymin += args.shrink
            zmin += args.shrink
            xmax -= args.shrink
            ymax -= args.shrink
            zmax -= args.shrink

        bbox_mask = (
            (xyz[:, 0] >= xmin) & (xyz[:, 0] <= xmax)
            & (xyz[:, 1] >= ymin) & (xyz[:, 1] <= ymax)
            & (xyz[:, 2] >= zmin) & (xyz[:, 2] <= zmax)
        )
        removed = np.sum(~bbox_mask)
        print("\n[BBox filter] [%.3f,%.3f,%.3f] ~ [%.3f,%.3f,%.3f]  removed=%d (%.1f%%)" % (
            xmin, ymin, zmin, xmax, ymax, zmax, removed, 100 * removed / len(data)))
        mask &= bbox_mask

    # --- Auto BBox ---
    if args.auto_bbox is not None:
        centroid = np.median(xyz, axis=0)
        dists = np.sqrt(np.sum((xyz - centroid) ** 2, axis=1))
        threshold = np.percentile(dists, args.auto_bbox)
        auto_mask = dists <= threshold
        removed = np.sum(~auto_mask)
        print("\n[Auto bbox] percentile=%.1f  centroid=[%.3f,%.3f,%.3f]  max_dist=%.3f  thresh=%.3f" % (
            args.auto_bbox, centroid[0], centroid[1], centroid[2], dists.max(), threshold))
        print("  removed=%d (%.1f%%)" % (removed, 100 * removed / len(data)))
        mask &= auto_mask

    # Apply mask
    kept = data[mask]
    print("\n=== Result ===")
    print("  Kept: %d / %d (%.1f%%)" % (len(kept), len(data), 100 * len(kept) / len(data)))
    print("  Removed: %d" % (len(data) - len(kept)))

    if len(kept) == 0:
        print("\nERROR: All points removed! Relax your filters.")
        sys.exit(1)

    # Write
    write_ply(args.output, props, kept)
    out_size = os.path.getsize(args.output) / (1024 * 1024)
    in_size = os.path.getsize(args.input) / (1024 * 1024)
    print("  Size: %.1f MB -> %.1f MB" % (in_size, out_size))
    print("  Saved:", args.output)


if __name__ == "__main__":
    main()
