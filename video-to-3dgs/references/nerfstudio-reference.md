# Nerfstudio & 3DGS Reference

## Official Documentation

| Resource | URL |
|----------|-----|
| Nerfstudio Installation | https://docs.nerf.studio/quickstart/installation.html |
| Nerfstudio CLI Reference | https://docs.nerf.studio/quickstart/first_nerf.html |
| Splatfacto Model | https://docs.nerf.studio/models/splatfacto.html |
| Data Processing | https://docs.nerf.studio/quickstart/custom_dataset.html |
| Export Formats | https://docs.nerf.studio/quickstart/export.html |
| gsplat Documentation | https://docs.gsplat.studio/ |
| gsplat GitHub | https://github.com/nerfstudio-project/gsplat |
| gsplat Windows Install | https://github.com/nerfstudio-project/gsplat/blob/main/docs/INSTALL_WIN.md |
| Nerfstudio GitHub | https://github.com/nerfstudio-project/nerfstudio |
| CUDA Toolkit Archive | https://developer.nvidia.com/cuda-toolkit-archive |
| COLMAP Documentation | https://colmap.github.io/ |

## CLI Quick Reference

### ns-process-data

```bat
:: From video
python -m nerfstudio.scripts.process_data video --data VIDEO.mp4 --output-dir OUTPUT

:: From images
python -m nerfstudio.scripts.process_data images --data IMAGE_DIR --output-dir OUTPUT

:: Key options
--colmap-model sparse       :: SfM model type (sparse or dense)
--camera-type auto          :: Camera model: auto, opencv, opencv-fisheye
--downscale-factor 2        :: Reduce image resolution
--skip-colmap               :: Skip COLMAP if poses exist
--matching-method exhaustive :: Feature matching: exhaustive, sequential, vocab_tree
--num-downscales 3          :: Number of downscale levels
--gpu true                  :: Use GPU for COLMAP
```

### ns-train

```bat
:: Arg structure: ns-train MODEL [model-opts] DATA-PARSER [data-opts]
python -m nerfstudio.scripts.train splatfacto [splatfacto-opts] nerfstudio-data [data-opts]

:: splatfacto options
--max-num-iterations 10000  :: Training steps
--viewer.quit-on-train-completion True  :: Auto-quit after training
--output-dir DIR            :: Root output directory
--experiment-name NAME      :: Subdirectory name
--pipeline.model.cull-alpha-thresh 0.005  :: Alpha threshold for culling

:: nerfstudio-data options (MUST come after nerfstudio-data subcommand)
--data DIR                  :: Directory with transforms.json
--scale-factor 1.0          :: Scale camera origins
--downscale-factor N        :: Downscale images
--eval-mode fraction        :: Train/eval split: fraction, filename, interval, all
```

**IMPORTANT: Argument placement matters!** Options before `nerfstudio-data` apply to splatfacto, options after apply to the data parser.

### ns-export

```bat
:: Gaussian Splat PLY
python -m nerfstudio.scripts.exporter gaussian-splat --load-config CONFIG.yml --output-dir DIR

:: Other export formats
python -m nerfstudio.scripts.exporter pointcloud --load-config CONFIG.yml --output-dir DIR --num-points 1000000
python -m nerfstudio.scripts.exporter tsdf --load-config CONFIG.yml --output-dir DIR
```

## Troubleshooting Guide

### 1. MSVC / CUDA Compatibility

**Symptom:** `unsupported Microsoft Visual Studio version!`

```
C:\...\include\crt\host_config.h(153): fatal error C1189: #error:  
unsupported Microsoft Visual Studio version!
```

**Root cause:** The `host_config.h` from the CUDA toolkit in use has an `_MSC_VER` upper bound that's too low for your MSVC version.

| CUDA Version | MSVC Range | VS 2019 | VS 2022 v17.10 | VS 2022 v17.14 |
|-------------|-----------|---------|----------------|----------------|
| 11.8 (conda) | 1910–1940 | ✅ 1929 | ❌ 1940+ | ❌ 1944 |
| 12.4 (system) | 1910–1950 | ✅ | ✅ | ✅ 1944 |

**Fix:** Ensure `CUDA_HOME` points to system CUDA 12.4, not conda's CUDA 11.8:
```bat
set CUDA_HOME=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4
set PATH=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4\bin;%PATH%
```

### 2. gsplat JIT Compilation Failures

**Symptom:** `cannot import name 'csrc' from 'gsplat'` or `AttributeError: 'NoneType'`

**Root cause:** gsplat JIT-compiles CUDA kernels on first use, requiring MSVC `cl.exe` in PATH.

**Fix:** Must call `vcvars64.bat` before any Python that imports gsplat:
```bat
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
```

**Symptom:** `cl: error D8021: invalid numeric argument "/Wno-attributes"`

**Root cause:** gsplat 1.5.x passes GCC-style `-Wno-attributes` to MSVC, which doesn't support it.

**Fix:** Use gsplat 1.4.0 (compatible with nerfstudio 1.1.5):
```bash
pip install gsplat==1.4.0 --no-deps
```

### 3. CUB Header Conflict

**Symptom:** CUB compilation errors with conda's CUDA headers.

**Root cause:** Conda CUDA toolkit places CUB headers at `$CONDA_PREFIX/include/cub/`. PyTorch JIT adds `$CONDA_PREFIX/include` to the include path with higher priority than PyTorch's own CUB headers. Conda's CUB may be incompatible with the MSVC version.

**Fix (preferred):** Use system CUDA toolkit instead of conda's (set `CUDA_HOME` to system path).

**Fix (workaround):** Rename conda's CUB: `rename include\cub cub.bak` (fragile — `conda update` may restore it).

### 4. COLMAP 3.13 Compatibility

**Symptom:** `Unrecognized option: '--SiftExtraction.use_gpu'`

**Root cause:** COLMAP 3.13 renamed SfM flags. nerfstudio 1.1.5 uses old flag names.

**Fix:** Patch `nerfstudio/process_data/colmap_utils.py`:

```python
# Line ~129: Change
"--SiftExtraction.use_gpu", str(gpu).lower(),
# To:
"--FeatureExtraction.use_gpu", str(gpu).lower(),

# Line ~143: Change
"--SiftMatching.use_gpu", str(gpu).lower(),
# To:
"--FeatureMatching.use_gpu", str(gpu).lower(),
```

**Permanent fix:** Use COLMAP 3.9 or 3.10 instead of 3.13.

### 5. pip SSL / Network Issues

**Symptom:** `SSLZeroReturnError: TLS/SSL connection has been closed (EOF)`

**Fix options (pick one):**
```bat
:: Option 1: Use local proxy
set HTTP_PROXY=http://127.0.0.1:7078
set HTTPS_PROXY=http://127.0.0.1:7078

:: Option 2: Use HTTP mirror instead of HTTPS
pip install PACKAGE --index-url http://mirrors.tuna.tsinghua.edu.cn/pypi/web/simple --trusted-host mirrors.tuna.tsinghua.edu.cn

:: Option 3: Download wheel manually, install locally
pip install C:\path\to\downloaded.whl
```

### 6. Python 3.8 Limitations

nerfstudio 1.1.5 supports Python 3.8, but many newer dependencies don't. If upgrading:

- Python 3.9+ is needed for PyTorch 2.5+ via conda
- Python 3.10+ is recommended for current nerfstudio
- Consider creating a fresh conda env with Python 3.10 for future work

### 7. Training OOM (Out of Memory)

**Symptom:** `CUDA out of memory` during training

**Fixes:**
```bat
:: Reduce image size
--downscale-factor 4

:: Reduce batch size (in nerfstudio-data)
--train-split-percentage 0.9

:: Use fewer Gaussians
--pipeline.model.cull-alpha-thresh 0.01
```

RTX 3080 10GB can handle ~64K Gaussians at 720p comfortably.

### 8. "No CUDA toolkit found"

**Symptom:** `gsplat: No CUDA toolkit found. gsplat will be disabled.`

**Root cause:** `CUDA_HOME` / `CUDA_PATH` not set, or `nvcc` not in PATH.

**Fix:** Ensure all three are set before importing gsplat:
```bat
set CUDA_HOME=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4
set CUDA_PATH=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4
set PATH=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4\bin;%PATH%
```

## Environment Version Matrix

Tested and working combination on this machine:

| Component | Version | Notes |
|-----------|---------|-------|
| Python | 3.8.19 | conda env |
| PyTorch | 2.4.1+cu124 | pip wheel from pytorch.org |
| gsplat | 1.4.0 | JIT-compiled with VS 2022 + CUDA 12.4 |
| nerfstudio | 1.1.5 | editable install from `C:\Users\yangfei\Code\nerfstudio` |
| CUDA Toolkit | 12.4.1 | System install (NOT conda) |
| MSVC | 19.44 (VS 2022 v17.14) | BuildTools only |
| COLMAP | 3.13.0 | conda install (needs flag patch) |
| CUDA Driver | 550+ | Must support CUDA 12.4 |
| GPU | RTX 3080 10GB | SM 8.6 |

### 9. `distutils._msvccompiler` not found (setuptools 75.x)

**Symptom:** `AttributeError: module 'distutils' has no attribute '_msvccompiler'` during gsplat JIT compilation.

**Root cause:** setuptools >= 75 removed `_msvccompiler._get_vc_env` from its bundled distutils. PyTorch's `_run_ninja_build` calls this unconditionally when `VSCMD_ARG_TGT_ARCH` is not set.

**Fix:** Set both env vars before running:
```bash
export DISTUTILS_USE_SDK=1
export VSCMD_ARG_TGT_ARCH=x64
```
This tells PyTorch to use SDK env vars directly instead of calling `_get_vc_env`.

### 10. Ninja not found during JIT compilation

**Symptom:** `RuntimeError: Ninja is required to load C++ extensions` — even though ninja is installed.

**Root cause:** On Windows, PATH entries in MSYS/bash style (`/c/Program Files/...`) are not recognized by Windows native subprocesses. `ninja.exe` must be reachable via Windows-style paths (`C:\Program Files\...`).

**Fix:** In bash wrapper scripts, export PATH using Windows-style paths:
```bash
export PATH="C:\\Program Files\\NVIDIA GPU Computing Toolkit\\CUDA\\v12.4\\bin;..."
```
NOT MSYS-style:
```bash
export PATH="/c/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.4/bin:..."  # WRONG
```

### 11. Process hangs with zero output in background mode

**Symptom:** `bash run_pipeline.sh ...` runs fine in foreground but hangs silently in background with no output captured.

**Root cause:** The last line of the bash wrapper launches Python as a child process. In background mode, signal handling differs and the child process may hang waiting for stdin or due to output buffering.

**Fix:** Use `exec` to replace the bash process instead of spawning a child:
```bash
# WRONG:
"${CONDA_ENV}\\python.exe" ... "$@"

# RIGHT:
exec "${CONDA_ENV}\\python.exe" ... "$@"
```

### 12. av/libvpx DLL corruption

**Symptom:** `OSError: Error loading libvpx-1-...dll` when importing `av` or `torchvision.io`.

**Root cause:** Reinstalling `av` with `--no-deps` flag can break the DLL bundle. The packaged `libvpx` DLL becomes unloadable.

**Fix:** Never use `--no-deps` when reinstalling av. If already broken:
```bash
pip uninstall av -y
pip install av  # reinstall with dependencies
```

- gsplat issues: https://github.com/nerfstudio-project/gsplat/issues
- nerfstudio issues: https://github.com/nerfstudio-project/nerfstudio/issues
- nerfstudio Discord: https://discord.gg/uMbNqcraCx
- CUDA compatibility matrix: https://docs.nvidia.com/cuda/cuda-compiler-driver-nvcc/index.html#supported-host-compilers
