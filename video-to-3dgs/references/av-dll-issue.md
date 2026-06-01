# av/libiconv DLL 加载问题

## 症状

训练/导出时 import torchvision → import av → 加载 DLL 失败：

```
OSError: Error loading libiconv-2-a9598045862e058f4dac97a1ce46f839.dll; 操作成功完成。
```

或 `libvpx-*.dll` 等类似的 av bundled DLL 加载错误。

## 根因

`av` 包虽然可能已被 pip 卸载，但 `site-packages/av.libs/` 目录残留了 bundled DLL 文件。torchvision 的 import 路径会尝试加载这些残留 DLL，但依赖缺失导致加载失败。

## 修复

**第一步：尝试卸载**
```bash
pip uninstall av -y
```

**第二步：如果提示 "not installed"，手动清理残留**
```bash
rm -rf <conda_env>/Lib/site-packages/av <conda_env>/Lib/site-packages/av.libs
```

例如：
```bash
rm -rf "C:\Users\yangfei\miniconda3\envs\nerfstudio\Lib\site-packages\av" \
       "C:\Users\yangfei\miniconda3\envs\nerfstudio\Lib\site-packages\av.libs"
```

训练/导出 PLY 不需要 `av`（仅 torchvision 视频读取功能需要），删除后不影响 nerfstudio。

## 备选方案

如果确实需要 `av`（例如需要重新处理视频），尝试：
1. 用 conda 安装而非 pip：`conda install av -c conda-forge`
2. 使用系统 ffmpeg 手动抽帧，再用 `ns-process-data images` 替代 `ns-process-data video`
