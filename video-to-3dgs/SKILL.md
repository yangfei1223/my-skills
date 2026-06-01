---
name: video-to-3dgs
description: "Convert a video file to a 3D Gaussian Splatting PLY model using nerfstudio splatfacto on this Windows machine. Covers the full pipeline from video input through processing, training, to PLY export."
version: 1.1.1
author: yangfei
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [3DGS, Gaussian-Splatting, nerfstudio, Video-Processing, 3D-Reconstruction]
    related_skills: []
---

# Video to 3DGS Pipeline

End-to-end pipeline: input video → COLMAP SfM → splatfacto training → PLY export.

Each video gets its own directory. Existing `transforms.json` auto-skips preprocessing on re-run.

## Quick Start

**From Git Bash (Hermes default):**
```bash
bash scripts/run_pipeline.sh --video C:/path/to/video.mp4
```

**From Windows CMD:**
```bat
scripts\run_pipeline.bat --video C:\path\to\video.mp4
```

Runs 4 steps: process → train (5000 iter default) → export → crop. Output is `splat.ply`.

## Before You Run

1. **Confirm the video file** — When multiple videos exist in cache (e.g. from re-uploads or multiple messages), always ask the user which file to use. Never guess or pick the newest without confirmation. Show the list of candidates with timestamps and sizes, and wait for the user to choose.

2. **Check skill discovery** — This skill may not appear in `skills_list` results. Fall back to `search_files` with the pattern `(?i)gauss|splat|nerf|3dgs|colmap` inside the skills directory if `skills_list` misses it.

## Prerequisites

| Component | Location | Version |
|-----------|----------|---------|
| Conda env `nerfstudio` | `C:\Users\yangfei\miniconda3\envs\nerfstudio` | Python 3.8 |
| PyTorch | conda env | 2.4.1+cu124 |
| gsplat | conda env | 1.4.0 |
| nerfstudio (editable) | `C:\Users\yangfei\Code\nerfstudio` | 1.1.5 |
| CUDA Toolkit | `C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4` | 12.4.1 |
| VS 2022 BuildTools | `C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools` | 17.14 |
| COLMAP / FFmpeg | conda env | any |
| GPU | RTX 3080 | 10GB VRAM |

## Options

```
--video PATH            (required) Input video path
--output-dir PATH       Default: C:\Users\yangfei\Code\3DGS\outputs
--max-iter N            Default: 5000; 10000 for preview; 20000+ for quality
--num-downscales N      Default: 2 (images_4); 0 for full res
--num-frames N          Default: nerfstudio auto (300); pass to override
--skip-train / --skip-export / --no-crop
--crop-aabb-margin F    Default: 0.2 (20%)
--crop-opacity F        Default: 0.1
```

## Output Layout

```
outputs/<video_name>/
  processed/          ← frames + COLMAP + transforms.json
  splatfacto/         ← training checkpoints
  splat_raw.ply       ← raw export (backup)
  splat.ply           ← FINAL OUTPUT
```

## Hemes / Git Bash Notes

Hermes runs commands through git-bash on Windows. Key implications:

- **PATH must use Windows backslash style** (`C:\...` not `/c/...`) — Windows native tools (ninja, nvcc, cl.exe) can't resolve MSYS paths.
- **MSVC env set manually** — `run_pipeline.sh` replicates vcvars64.bat by exporting INCLUDE, LIB, LIBPATH, VSCMD_ARG_TGT_ARCH.
- **Use `exec` in bash wrapper** — avoids background-process hangs.

## Troubleshooting

| Error | Fix |
|-------|-----|
| `AttributeError: module 'typing' has no attribute '_SpecialGenericAlias'` | Hermes venv PYTHONPATH leaks into conda subprocess. `run_pipeline.sh` unsets PYTHONPATH, PYTHONHOME, VIRTUAL_ENV before launch (added v1.1.1). |
| `AttributeError: distutils._msvccompiler` | `run_pipeline.sh` sets DISTUTILS_USE_SDK=1 + VSCMD_ARG_TGT_ARCH=x64 |
| `RuntimeError: Ninja is required` | `run_pipeline.sh` uses Windows-style PATH (already handled) |
| `OSError: Error loading libiconv-*.dll` | av.libs residual DLLs. Even if `pip uninstall av -y` says "not installed", the `av.libs/` directory under site-packages can persist. Fix: `rm -rf <env>/Lib/site-packages/av <env>/Lib/site-packages/av.libs` |
| `OSError: Error loading libvpx-*.dll` | Same root cause — av.libs residual DLLs. Use the same rm -rf fix above. |
| Process hangs, zero output | Fixed: `run_pipeline.sh` uses `exec` |
| `unsupported MSVC version` | Ensure `run_pipeline.sh` points to system CUDA 12.4 |
| COLMAP flag errors | See `references/nerfstudio-reference.md` |
| SSL / network errors | Use proxy `http://127.0.0.1:7078` |

## Quality Tuning

### Iteration Count

| Iter | AABB outlier % | Use case |
|------|---------------|----------|
| 3,000 | ~29% | Quick test |
| 10,000 | ~11% | Preview |
| 20,000 | ~4% | Production |

### Cropping

Opacity threshold matters more than AABB margin. Recommended clean preset:

```bash
python scripts/crop_ply.py splat_raw.ply splat.ply \
  --transforms processed/transforms.json \
  --aabb-margin 0.05 --opacity-thresh 0.2
```

The raw export (`splat_raw.ply`) is preserved for re-cropping without retraining.

## Key Files

| File | Purpose |
|------|---------|
| `scripts/run_pipeline.sh` | Git Bash wrapper — env setup + launch |
| `scripts/run_pipeline.bat` | CMD wrapper |
| `scripts/run_3dgs_pipeline.py` | 4-step pipeline |
| `scripts/crop_ply.py` | Standalone PLY cropping |
| `references/nerfstudio-reference.md` | Full error reference and CLI docs |
