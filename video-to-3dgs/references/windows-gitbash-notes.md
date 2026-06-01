# Windows + Git Bash 环境适配笔记

> 本文档记录从 OpenCode 移植到 Hermes 时，在 Windows git-bash 环境下运行 nerfstudio/gsplat 的实际经验。

## 核心问题

Hermes 的 `terminal` 工具在 Windows 上通过 git-bash (MSYS2) 执行命令，不是原生 cmd.exe。这导致三类兼容性问题。

## 1. MSVC 编译器环境

`vcvars64.bat` 在 cmd.exe 中设置 INCLUDE/LIB/LIBPATH/PATH，但这些变量在退出 cmd 进程后丢失。

**解法：手动导出，用 Windows 风格路径**

```bash
# 找到 MSVC 版本号
ls "C:/Program Files (x86)/Microsoft Visual Studio/2022/BuildTools/VC/Tools/MSVC/"

export INCLUDE="C:\\...\\MSVC\\14.44.35207\\include;..."
export LIB="C:\\...\\MSVC\\14.44.35207\\lib\\x64;..."
```

## 2. Windows 原生进程不认 MSYS 路径

git-bash 的 PATH 使用 `/c/Users/...` 格式，但 `ninja.exe`、`nvcc.exe`、`cl.exe` 等 Windows 原生进程通过 `CreateProcess` 搜索 PATH 时只认 `C:\Users\...` 格式。

**解法：PATH 中全部使用 Windows 风格路径**

```bash
# ❌ 错误 — subprocess 找不到 ninja
export PATH="/c/Users/yangfei/miniconda3/envs/nerfstudio/Scripts:$PATH"

# ✅ 正确
export PATH="C:\\Users\\yangfei\\miniconda3\\envs\\nerfstudio\\Scripts;$PATH"
```

## 3. setuptools 75.x 兼容性

PyTorch 2.4.1 的 `_run_ninja_build()` 直接调用 `distutils._msvccompiler._get_vc_env()`，而 setuptools 75.x 的 `_distutils` 已移除此函数。原生 cmd.exe 中 `vcvars64.bat` 会设 `VSCMD_ARG_TGT_ARCH` 使 PyTorch 跳过此调用，手动设环境时常遗漏。

**解法：显式设置三个变量**

```bash
export DISTUTILS_USE_SDK=1   # 让旧版 distutils 使用 SDK 模式
export MSSdk=1                # 同上，备用
export VSCMD_ARG_TGT_ARCH=x64 # 让 PyTorch 跳过 _get_vc_env() 调用
```

## 验证清单

在运行 pipeline 前快速验证环境：

```bash
# 1. MSVC 可用
echo $INCLUDE | grep -q "MSVC" && echo "MSVC OK"

# 2. ninja 可被 Python subprocess 找到
python -c "import subprocess; subprocess.check_call(['ninja','--version'])" && echo "ninja OK"

# 3. gsplat 可导入
python -c "import gsplat; print('gsplat', gsplat.__version__)" && echo "gsplat OK"
```
