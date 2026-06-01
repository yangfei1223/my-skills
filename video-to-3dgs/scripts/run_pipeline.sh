#!/usr/bin/env bash
# run_pipeline.sh — MSVC 2022 + CUDA 12.4 environment for nerfstudio splatfacto
# Bash-compatible wrapper (use this from git-bash / MSYS2)
#
# Usage:
#   bash scripts/run_pipeline.sh --video C:/path/to/video.mp4 [options]
#
# All arguments are forwarded to run_3dgs_pipeline.py

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# --- System CUDA 12.4 ---
CUDA_HOME_WIN="C:\\Program Files\\NVIDIA GPU Computing Toolkit\\CUDA\\v12.4"
export CUDA_HOME="$CUDA_HOME_WIN"
export CUDA_PATH="$CUDA_HOME_WIN"

# --- MSVC 2022 BuildTools environment (manually set, equivalent to vcvars64.bat) ---
MSVC_ROOT="C:\\Program Files (x86)\\Microsoft Visual Studio\\2022\\BuildTools"
MSVC_VER="14.44.35207"
WKITS_ROOT="C:\\Program Files (x86)\\Windows Kits\\10"
WKITS_VER="10.0.26100.0"

export INCLUDE="${MSVC_ROOT}\\VC\\Tools\\MSVC\\${MSVC_VER}\\include;${MSVC_ROOT}\\VC\\Auxiliary\\VS\\include;${WKITS_ROOT}\\include\\${WKITS_VER}\\ucrt;${WKITS_ROOT}\\include\\${WKITS_VER}\\um;${WKITS_ROOT}\\include\\${WKITS_VER}\\shared;${WKITS_ROOT}\\include\\${WKITS_VER}\\winrt;${WKITS_ROOT}\\include\\${WKITS_VER}\\cppwinrt"
export LIB="${MSVC_ROOT}\\VC\\Tools\\MSVC\\${MSVC_VER}\\lib\\x64;${WKITS_ROOT}\\lib\\${WKITS_VER}\\ucrt\\x64;${WKITS_ROOT}\\lib\\${WKITS_VER}\\um\\x64"
export LIBPATH="${MSVC_ROOT}\\VC\\Tools\\MSVC\\${MSVC_VER}\\lib\\x64;${MSVC_ROOT}\\VC\\Tools\\MSVC\\${MSVC_VER}\\lib\\x86\\store\\references;${WKITS_ROOT}\\UnionMetadata\\${WKITS_VER};${WKITS_ROOT}\\References\\${WKITS_VER};C:\\Windows\\Microsoft.NET\\Framework64\\v4.0.30319"

# --- PATH (must use Windows-style paths for native tools like ninja, nvcc, cl.exe) ---
MSVC_BIN="${MSVC_ROOT}\\VC\\Tools\\MSVC\\${MSVC_VER}\\bin\\HostX64\\x64"
CONDA_ENV="C:\\Users\\yangfei\\miniconda3\\envs\\nerfstudio"
export PATH="${CUDA_HOME_WIN}\\bin;${MSVC_BIN};${CONDA_ENV};${CONDA_ENV}\\Library\\bin;${CONDA_ENV}\\Scripts;${PATH}"

# --- Isolate from host venv (Hermes) ---
unset PYTHONPATH
unset PYTHONHOME
unset VIRTUAL_ENV

# --- Python / encoding ---
export PYTHONIOENCODING=utf-8
export TORCH_CUDA_ARCH_LIST=8.6
export DISTUTILS_USE_SDK=1
export MSSdk=1
# Skip PyTorch's _get_vc_env() which fails with setuptools 75.x
export VSCMD_ARG_TGT_ARCH=x64

# --- Launch pipeline ---
exec "${CONDA_ENV}\\python.exe" -u "${SCRIPT_DIR}/run_3dgs_pipeline.py" "$@"
