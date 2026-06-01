# Iteration Count vs Quality — Real Data

Measured on video_20260601_093821.mp4 (HEVC 1080p, RTX 3080 10GB).

| Iter | Raw Gaussians | AABB Outliers | Final (margin=5%, op≥0.2) | Train Time |
|------|--------------|---------------|---------------------------|------------|
| 3,000 | 167,822 | 29.4% | 93,707 | ~45s |
| 10,000 | 155,089 | 10.7% | 113,295 | ~2.5min |
| 20,000 | 140,685 | 4.4% | 113,295 | ~5min |

Key findings:

1. **Convergence**: Outlier ratio drops from 29% → 11% → 4% as training progresses. Most quality gain happens between 3K-10K iter.

2. **Gaussian count stabilizes**: Raw count decreases (convergence prunes bad splats) while final output count stays ~113K after clean cropping. More iterations don't increase gaussians, they improve their placement.

3. **Diminishing returns after 10K**: Going from 10K to 20K cuts outliers from 11% to 4% but doubles training time. For preview/quick tests, 5K-10K is reasonable.

4. **Opacity matters more than AABB**: At higher iterations, AABB margin is less important (outliers are fewer). Opacity threshold of 0.2 removes ~10-15% consistently across all iteration counts. This is the primary noise filter.

## Recommended Settings by Use Case

| Use Case | Iterations | Notes |
|----------|-----------|-------|
| Quick sanity check | 3,000 | High outlier %, may look noisy |
| Preview / testing | 5,000-7,000 | Decent quality, fast |
| Production | 10,000-20,000 | Low outliers, stable |
