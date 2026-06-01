"""
run_3dgs_pipeline.py — 3DGS end-to-end pipeline: video → PLY

Directory layout (per video):
    OUTPUT_ROOT/<video_name>/
        processed/          ← frames + COLMAP + transforms.json
        splatfacto/         ← training checkpoints
        splat_raw.ply       ← raw export (before crop)
        splat.ply           ← final output (after crop)

Usage (via setup_env.bat):
    setup_env.bat --video C:\path\to\video.mp4
    setup_env.bat --video C:\path\to\video.mp4 --output-dir C:\other\root
    setup_env.bat --video C:\path\to\video.mp4 --max-iter 30000
    setup_env.bat --video C:\path\to\video.mp4 --no-crop

Usage (if env vars already set):
    python run_3dgs_pipeline.py --video C:\path\to\video.mp4
"""

import argparse
import glob
import json
import os
import subprocess
import sys
from pathlib import Path

# --- Machine-specific paths ---
CONDA_ENV = r"C:\Users\yangfei\miniconda3\envs\nerfstudio"
PYTHON = os.path.join(CONDA_ENV, "python.exe")

# --- Crop PLY functions (inlined to avoid external dependency) ---
import numpy as np


def _crop_read_ply(path):
    """Read binary PLY. Returns (props_list, data_ndarray)."""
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
        while f.readline().strip() != b"end_header":
            pass
        raw = f.read()
    data = np.frombuffer(raw, dtype=np.float32).reshape(num_verts, len(props))
    return props, data


def _crop_write_ply(path, props, data):
    """Write binary PLY."""
    with open(path, "wb") as f:
        f.write(b"ply\nformat binary_little_endian 1.0\n")
        f.write(("element vertex %d\n" % len(data)).encode())
        for p in props:
            f.write(("property float %s\n" % p).encode())
        f.write(b"end_header\n")
        f.write(data.tobytes())


def _read_sparse_pc(sparse_path):
    """Read sparse point cloud (ASCII PLY with x,y,z + optional rgb).
    Returns xyz ndarray (N, 3) in float32.
    """
    points = []
    with open(sparse_path, "r") as f:
        in_data = False
        for line in f:
            line = line.strip()
            if line == "end_header":
                in_data = True
                continue
            if in_data and line:
                vals = line.split()
                if len(vals) >= 3:
                    points.append([float(vals[0]), float(vals[1]), float(vals[2])])
    return np.array(points, dtype=np.float32)


def _compute_camera_aabb(transforms_path, margin=0.2):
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
    import json as _json
    with open(transforms_path) as f:
        d = _json.load(f)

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


def run(cmd, **kwargs):
    """Run a command, exit on failure."""
    desc = kwargs.pop("desc", "")
    if desc:
        print(f"\n{'='*60}")
        print(f"  {desc}")
        print(f"{'='*60}")
    print(f"  CMD: {' '.join(cmd) if isinstance(cmd, list) else cmd}")
    result = subprocess.run(cmd, **kwargs)
    if result.returncode != 0:
        print(f"\nERROR: Command failed with return code {result.returncode}")
        sys.exit(result.returncode)
    return result


def find_latest_config(work_dir):
    """Find the most recent config.yml under splatfacto/ subdirectory."""
    pattern = os.path.join(work_dir, "splatfacto", "splatfacto", "*", "config.yml")
    configs = sorted(glob.glob(pattern))
    if not configs:
        print(f"ERROR: No config.yml found matching: {pattern}")
        sys.exit(1)
    config = configs[-1]
    print(f"  Found config: {config}")
    return config


def video_stem(video_path):
    """Get video filename without extension, e.g. '1642251808'."""
    return Path(video_path).stem


def step_process_video(video_path, processed_dir, num_downscales, num_frames):
    """Step 1: Extract frames and run COLMAP SfM."""
    os.makedirs(processed_dir, exist_ok=True)

    cmd = [
        PYTHON, "-m", "nerfstudio.scripts.process_data", "video",
        "--data", str(video_path),
        "--output-dir", str(processed_dir),
        "--camera-type", "perspective",
    ]
    if num_frames > 0:
        cmd += ["--num-frames-target", str(num_frames)]
    if num_downscales > 0:
        cmd += ["--num-downscales", str(num_downscales)]

    desc = f"Step 1/3: Processing video"
    if num_frames > 0:
        desc += f" (target {num_frames} frames)"
    desc += " + COLMAP SfM"
    run(cmd, desc=desc)
    print(f"  Output: {processed_dir}")


def step_train(processed_dir, work_dir, max_iter):
    """Step 2: Train splatfacto."""
    cmd = [
        PYTHON, "-m", "nerfstudio.scripts.train",
        "splatfacto",
        "--max-num-iterations", str(max_iter),
        "--viewer.quit-on-train-completion", "True",
        "--output-dir", str(work_dir),
        "--experiment-name", "splatfacto",
        "nerfstudio-data",
        "--data", str(processed_dir),
    ]
    run(cmd, desc=f"Step 2/3: Training splatfacto ({max_iter} iterations)")

    config_path = find_latest_config(work_dir)
    return config_path


def step_export(config_path, ply_path):
    """Step 3: Export PLY (raw, before cropping)."""
    ply_dir = os.path.dirname(ply_path)
    os.makedirs(ply_dir, exist_ok=True)

    # Export to splat_raw.ply — the crop step will produce final splat.ply
    raw_path = str(ply_path).replace("splat.ply", "splat_raw.ply")

    cmd = [
        PYTHON, "-m", "nerfstudio.scripts.exporter",
        "gaussian-splat",
        "--load-config", str(config_path),
        "--output-dir", str(ply_dir),
    ]
    run(cmd, desc="Step 3/4: Exporting Gaussian Splat PLY")

    # nerfstudio exporter outputs splat.ply — rename to splat_raw.ply
    if os.path.exists(str(ply_path)):
        size_mb = os.path.getsize(str(ply_path)) / (1024 * 1024)
        if os.path.exists(raw_path):
            os.remove(raw_path)
        os.rename(str(ply_path), raw_path)
        print(f"\n{'='*60}")
        print(f"  Raw PLY exported: {raw_path}")
        print(f"  File size: {size_mb:.1f} MB")
        print(f"{'='*60}")
    else:
        print(f"\nWARNING: Expected PLY not found at {ply_path}")


def step_crop(ply_path, processed_dir, crop_aabb_margin, crop_opacity):
    """Step 4: Crop PLY to remove outlier gaussians using camera AABB.

    Strategy:
      1. Read camera positions from transforms.json (COLMAP-derived, nerfstudio space)
      2. Compute AABB from camera positions + margin
      3. Remove gaussians outside the AABB
      4. Remove low-opacity gaussians (optional)

    The raw export is preserved as splat_raw.ply for potential re-cropping.
    """
    raw_path = str(ply_path).replace("splat.ply", "splat_raw.ply")
    if not os.path.exists(raw_path):
        if os.path.exists(str(ply_path)):
            raw_path = str(ply_path)
        else:
            print(f"\nWARNING: No PLY found, skipping crop")
            return

    if raw_path == str(ply_path):
        import shutil
        tmp_raw = str(ply_path) + ".raw"
        shutil.copy2(str(ply_path), tmp_raw)
        raw_path = tmp_raw

    props, data = _crop_read_ply(raw_path)
    xi, yi, zi = props.index("x"), props.index("y"), props.index("z")
    oi = props.index("opacity")
    xyz = data[:, [xi, yi, zi]]
    opacity = 1.0 / (1.0 + np.exp(-data[:, oi]))

    mask = np.ones(len(data), dtype=bool)

    # --- AABB crop from camera positions ---
    transforms_path = os.path.join(processed_dir, "transforms.json")
    if os.path.exists(transforms_path):
        aabb_min, aabb_max = _compute_camera_aabb(transforms_path, margin=crop_aabb_margin)
        aabb_mask = (
            (xyz[:, 0] >= aabb_min[0]) & (xyz[:, 0] <= aabb_max[0]) &
            (xyz[:, 1] >= aabb_min[1]) & (xyz[:, 1] <= aabb_max[1]) &
            (xyz[:, 2] >= aabb_min[2]) & (xyz[:, 2] <= aabb_max[2])
        )
        removed = np.sum(~aabb_mask)
        print(f"  [Camera AABB] margin={crop_aabb_margin:.0%}")
        print(f"    X: [{aabb_min[0]:.3f}, {aabb_max[0]:.3f}]")
        print(f"    Y: [{aabb_min[1]:.3f}, {aabb_max[1]:.3f}]")
        print(f"    Z: [{aabb_min[2]:.3f}, {aabb_max[2]:.3f}]")
        print(f"    removed={removed} ({100*removed/len(data):.1f}%)")
        mask &= aabb_mask
    else:
        print(f"  WARNING: No transforms.json found, skipping AABB crop")

    # --- Opacity filter ---
    if crop_opacity > 0:
        op_mask = opacity >= crop_opacity
        removed = np.sum(~op_mask)
        print(f"  [Opacity] thresh={crop_opacity:.2f} removed={removed}")
        mask &= op_mask

    kept = data[mask]
    _crop_write_ply(str(ply_path), props, kept)

    in_mb = os.path.getsize(raw_path) / (1024 * 1024)
    out_mb = os.path.getsize(str(ply_path)) / (1024 * 1024)
    print(f"  Crop: {len(data)} -> {len(kept)} gaussians ({in_mb:.1f} -> {out_mb:.1f} MB)")

    # Keep raw file for potential re-cropping
    final_raw = str(ply_path).replace("splat.ply", "splat_raw.ply")
    if raw_path != final_raw:
        os.rename(raw_path, final_raw)
        print(f"  Raw export preserved: {final_raw}")


def main():
    parser = argparse.ArgumentParser(
        description="3DGS Pipeline: video → COLMAP → splatfacto → PLY\n\n"
                    "Each video gets its own directory under OUTPUT_ROOT/<video_name>/"
    )
    parser.add_argument(
        "--video", required=True, type=Path,
        help="Path to input video file (.mp4, .mov, .avi)",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=Path("C:/Users/yangfei/Code/3DGS/outputs"),
        help="Root output directory. Video sub-dir created automatically. "
             "(default: C:/Users/yangfei/Code/3DGS/outputs)",
    )
    parser.add_argument(
        "--max-iter", type=int, default=5000,
        help="Training iterations (default: 5000; use 20000 for quality)",
    )
    parser.add_argument(
        "--num-downscales", type=int, default=2,
        help="Number of times to downscale images by 2x (default: 2; 0 for full res)",
    )
    parser.add_argument(
        "--num-frames", type=int, default=0,
        help="Target number of frames to extract from video (default: 0 = auto, ~1/10 of total frames)",
    )
    parser.add_argument(
        "--skip-train", action="store_true",
        help="Skip training (re-export PLY from existing checkpoint)",
    )
    parser.add_argument(
        "--skip-export", action="store_true",
        help="Skip PLY export (only process + train)",
    )
    parser.add_argument(
        "--no-crop", action="store_true",
        help="Skip PLY cropping (keep raw export with outliers)",
    )
    parser.add_argument(
        "--crop-aabb-margin", type=float, default=0.2,
        help="Margin added to camera AABB for cropping (default: 0.2 = 20%%). "
             "Camera positions define the outer bound; margin expands the box. "
             "Smaller values = tighter crop. 0.1 = aggressive, 0.3 = conservative.",
    )
    parser.add_argument(
        "--crop-opacity", type=float, default=0.1,
        help="Opacity threshold for cropping (default: 0.1; remove gaussians below this)",
    )
    args = parser.parse_args()

    video_path = args.video.resolve()
    output_root = args.output_dir.resolve()

    # --- Per-video work directory ---
    name = video_stem(video_path)
    work_dir = output_root / name          # e.g. outputs/1642251808/
    processed_dir = work_dir / "processed"  # e.g. outputs/1642251808/processed/
    ply_path = work_dir / "splat.ply"       # e.g. outputs/1642251808/splat.ply

    print(f"\n{'='*60}")
    print(f"  Video:    {video_path}")
    print(f"  Work dir: {work_dir}")
    print(f"{'='*60}")

    if not video_path.exists():
        print(f"ERROR: Video file not found: {video_path}")
        sys.exit(1)

    # --- Auto frame count: ~1/10 of total frames ---
    num_frames = args.num_frames
    if num_frames <= 0:
        _ffprobe = os.path.join(CONDA_ENV, "Library", "bin", "ffprobe.exe")
        try:
            _r = subprocess.run([_ffprobe, "-v", "quiet", "-print_format", "json",
                "-show_streams", str(video_path)],
                capture_output=True, text=True, timeout=10)
            _info = json.loads(_r.stdout)
            _vs = [s for s in _info["streams"] if s["codec_type"] == "video"][0]
            _total = int(_vs.get("nb_frames", 0))
            num_frames = max(_total // 10, 30) if _total > 0 else 50
        except Exception:
            num_frames = 50
    print(f"  Frame target: {num_frames}")

    # --- Step 1: Process (auto-skip if already done) ---
    transforms_json = processed_dir / "transforms.json"
    if transforms_json.exists():
        print(f"\n  Skipping video processing (found existing: {transforms_json})")
    else:
        step_process_video(video_path, processed_dir, args.num_downscales, num_frames)

    # --- Step 2: Train ---
    if not args.skip_train:
        config_path = step_train(processed_dir, work_dir, args.max_iter)
    else:
        print("\n  Skipping training (--skip-train)")
        config_path = find_latest_config(work_dir)

    # --- Step 3: Export ---
    if not args.skip_export:
        step_export(config_path, str(ply_path))
    else:
        print("\n  Skipping export (--skip-export)")

    # --- Step 4: Crop outliers ---
    if not args.skip_export and not args.no_crop:
        print(f"\n{'='*60}")
        print(f"  Step 4/4: Cropping PLY (camera AABB margin={args.crop_aabb_margin:.0%}, opacity>={args.crop_opacity})")
        print(f"{'='*60}")
        step_crop(ply_path, str(processed_dir), args.crop_aabb_margin, args.crop_opacity)
        if os.path.exists(ply_path):
            size_mb = os.path.getsize(str(ply_path)) / (1024 * 1024)
            print(f"\n{'='*60}")
            print(f"  FINAL: {ply_path}")
            print(f"  Size: {size_mb:.1f} MB")
            print(f"{'='*60}")
    elif args.no_crop and os.path.exists(str(ply_path).replace("splat.ply", "splat_raw.ply")):
        # If skipping crop, just rename raw to final
        raw_path = str(ply_path).replace("splat.ply", "splat_raw.ply")
        if os.path.exists(raw_path) and not os.path.exists(str(ply_path)):
            os.rename(raw_path, str(ply_path))
            size_mb = os.path.getsize(str(ply_path)) / (1024 * 1024)
            print(f"\n{'='*60}")
            print(f"  FINAL (no crop): {ply_path}")
            print(f"  Size: {size_mb:.1f} MB")
            print(f"{'='*60}")


if __name__ == "__main__":
    main()
