# av.libs Residual DLL Issue

## Symptom

Training fails with:
```
OSError: Error loading libiconv-2-a9598045862e058f4dac97a1ce46f839.dll; 操作成功完成。
```

The Chinese text "操作成功完成" (= "The operation completed successfully") is misleading — it's a Windows `ctypes.FormatError` quirk where the last error code is 0 despite the DLL load failure.

## Root Cause

Even after `pip uninstall av -y` successfully removes the `av` package, the `av.libs/` directory under `site-packages/` can persist. This directory contains native DLLs (libiconv, avcodec, avformat, etc.) that `torchvision` tries to load on import, causing the `OSError`.

## Diagnosis

```bash
# Check if residual DLLs exist
find "<conda_env>/Lib/site-packages" -name "libiconv*" -o -name "av.libs" -type d 2>/dev/null
```

If `av.libs/` directory exists with DLL files, this is the problem.

## Fix

```bash
rm -rf "<conda_env>/Lib/site-packages/av" "<conda_env>/Lib/site-packages/av.libs"
```

No pip reinstall needed — training (nerfstudio/splatfacto) doesn't use `av` at all. The issue is purely `torchvision` importing it on startup.

## Prevention

After any `pip install av` (for video processing experiments), always clean up:
```bash
pip uninstall av -y
rm -rf "<conda_env>/Lib/site-packages/av.libs"
```
