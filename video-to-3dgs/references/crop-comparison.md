# Crop Comparison Data

Session: 2026-06-01, video_20260601_093821.mp4 (167,822 raw gaussians, 39.7 MB)

## Video 1 — Full Comparison

| Mode | AABB Margin | Opacity≥ | AABB Removed | Opacity Removed | Remaining | Size | Removal % |
|------|------------|----------|-------------|-----------------|-----------|------|-----------|
| Default (splat.ply) | 20% | 0.10 | 49,359 (29.4%) | 2,245 (1.3%) | 116,239 | 27.5MB | 30.7% |
| Tight (splat_tight.ply) | 5% | 0.15 | 55,735 (33.2%) | 7,179 (4.3%) | 105,046 | 24.8MB | 37.4% |
| Zero (splat_zero.ply) | 0% | 0.15 | 58,525 (34.9%) | 7,179 (4.3%) | 102,282 | 24.2MB | 39.1% |
| Clean (splat_clean.ply) | 5% | 0.30 | 55,735 (33.2%) | 18,737 (11.2%) | 93,707 | 22.2MB | **44.2%** |

## Video 2 — Default Crop

| Mode | AABB Margin | Opacity≥ | AABB Removed | Opacity Removed | Remaining | Size |
|------|------------|----------|-------------|-----------------|-----------|------|
| Default | 20% | 0.10 | 1,120 (0.8%) | 1,585 (1.1%) | 145,888 | 34.5MB |

## Key Finding

- **AABB margin** has diminishing returns: 20%→5% removes ~4% more, 5%→0% removes only ~2% more
- **Opacity threshold** is the primary lever: 0.1→0.3 removes ~10% more gaussians
- Most background noise comes from low-opacity gaussians, not spatial outliers
- For clean output, use `--aabb-margin 0.05 --opacity-thresh 0.3`
