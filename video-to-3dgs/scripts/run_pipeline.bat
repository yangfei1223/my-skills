@echo off
REM ============================================================
REM  run_pipeline.bat — MSVC 2022 + CUDA 12.4 environment for
REM  nerfstudio splatfacto 3DGS pipeline on this machine.
REM
REM  Usage:
REM    run_pipeline.bat --video C:\path\to\video.mp4 [options]
REM
REM  All arguments are forwarded to run_3dgs_pipeline.py
REM ============================================================

REM --- MSVC 2022 BuildTools ---
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
if errorlevel 1 (
    echo ERROR: Failed to initialize MSVC 2022 environment.
    echo Ensure VS 2022 BuildTools is installed at:
    echo   C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\
    exit /b 1
)

REM --- System CUDA 12.4 (NOT conda's CUDA) ---
set CUDA_HOME=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4
set CUDA_PATH=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4
set PATH=C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4\bin;%PATH%

REM --- Conda env binaries (COLMAP, ffmpeg, etc.) ---
set PATH=C:\Users\yangfei\miniconda3\envs\nerfstudio;C:\Users\yangfei\miniconda3\envs\nerfstudio\Library\bin;C:\Users\yangfei\miniconda3\envs\nerfstudio\Scripts;%PATH%

REM --- Python / encoding ---
set PYTHONIOENCODING=utf-8
set TORCH_CUDA_ARCH_LIST=8.6
set DISTUTILS_USE_SDK=1
set MSSdk=1
set VSCMD_ARG_TGT_ARCH=x64

REM --- Launch pipeline (%~dp0 = directory of this script) ---
set SCRIPT_DIR=%~dp0
C:\Users\yangfei\miniconda3\envs\nerfstudio\python.exe "%SCRIPT_DIR%run_3dgs_pipeline.py" %*
