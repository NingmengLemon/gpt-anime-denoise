# 安装与运行

```bash
uv sync                                  # 按 uv.lock 安装 Python 3.12 环境和依赖（含开发工具）
uv run gpt-anime-denoise image.png       # 命令行
uv run gpt-anime-denoise-app             # 网页工具
```

环境完全由 [uv](https://docs.astral.sh/uv/) 管理：Python 版本在 `.python-version`，依赖和 torch 索引在 `pyproject.toml`，解析结果在 `uv.lock`，虚拟环境在 `.venv`。不需要手动创建 venv 或改系统 Python；删掉 `.venv` 就相当于卸载。

## 环境准备脚本

仓库里的 `scripts/setup_env.py` 是一个带 PEP 723 inline script metadata 的单文件脚本，仍需要系统 PATH 上有 `uv`。它会检查平台、执行 `uv sync --locked`，并在没有跳过检查时验证 torch、spandrel、Streamlit 等依赖能否导入以及显卡是否可用：

```bash
uv run scripts/setup_env.py          # 同步运行环境并检查
uv run scripts/setup_env.py --dev    # 同时安装 dev 依赖组
uv run scripts/setup_env.py --yes    # 不询问确认
```

脚本本身只用标准库，也可以直接 `python scripts/setup_env.py`，但它调用的仍然是 `uv`。

## 平台与 PyTorch

| 平台 | 装什么 | 需要你准备的 |
|---|---|---|
| Windows / Linux x86-64 | CUDA 13 版 PyTorch（`pytorch_cu130` 显式索引） | 只要较新的 NVIDIA 驱动，不用装 CUDA Toolkit（PyTorch 自带运行库）；驱动或显卡不被这个构建支持时会退回 CPU |
| Apple Silicon（M 系列 Mac） | PyPI 上的普通 PyTorch wheel，自带 Metal（MPS） | 不用装别的 |
| 只用 CPU（Windows / Linux x86-64） | 把索引换成 `/whl/cpu` 后重新 lock | 不需要显卡 |

支持范围是 Windows x86-64、Linux x86-64 和 Apple Silicon macOS。Intel Mac 与 Windows ARM64 不在支持范围内：新版 PyTorch 没有对应的 wheel，`uv sync` 无法为它们解析依赖。

CUDA 版 torch / torchvision 的索引写在 `pyproject.toml` 的 `[tool.uv.sources]` 与 `[[tool.uv.index]]`，索引是 `explicit` 的，必须由 `[tool.uv.sources]` 显式引用。换 CUDA 版本只改索引 URL，再运行 `uv lock && uv sync`；想强制用 CPU 版就把 URL 改成 `https://download.pytorch.org/whl/cpu`。AMD 的 ROCm 构建不在默认配置里，需要时按 PyTorch 官方索引自行替换。

检测到 CUDA 时，运行时会先实际跑一个很小的核函数确认 torch 能驱动这块显卡；核函数失败时退回 CPU，并在命令行或网页中说明原因。

设备在运行时自动选，需要指定就加 `--device`：NVIDIA 用 `cuda`，Apple Silicon 用 `mps`，其余用 `cpu`。Metal 没有 float64，所以 L0 在 MPS 上跑单精度：作者在一张约 79 万像素的图上实测，和 CPU 结果相比只有 3 个像素差 2 级，其余完全一样。

## 模型文件和手动下载

模型不随仓库分发，第一次用到时自动下载到项目根目录的 `models/`。整个项目文件夹可以直接拷到别的电脑，到那边运行 `uv sync` 重建 `.venv` 即可。v1.4.1 及以前下载到 `~/.cache/gpt-anime-denoise` 的模型会继续使用，不用重新下载。

下载用的是系统代理（或 `HTTPS_PROXY` 环境变量），每次读取最多等 60 秒；HuggingFace 上的模型连不上时，会自动改从镜像 hf-mirror.com 下载。都失败时，网页和命令行会提示文件名、下载地址和要放进的文件夹。也可以提前手动下载，放进 `models/`（文件名要和下表一致）：

| 文件名 | 大小 | 用途 | 下载地址 |
|---|---|---|---|
| `RealESRGAN_x4plus_anime_6B.pth` | 18 MB | 默认去噪方案（必需） | [GitHub](https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth) |
| `anime-seg_isnetis.safetensors` | 195 MB | 网页的自动人物 / 背景保护 | [HuggingFace](https://huggingface.co/skytnt/anime-seg/resolve/main/model.safetensors) / [镜像](https://hf-mirror.com/skytnt/anime-seg/resolve/main/model.safetensors)，下载后的 `model.safetensors` 要改名 |
| `2x_APISR_RRDB_GAN_generator.pth` | 18 MB | 命令行 `--all` 对比 | [HuggingFace](https://huggingface.co/camenduru/APISR/resolve/main/2x_APISR_RRDB_GAN_generator.pth) / [镜像](https://hf-mirror.com/camenduru/APISR/resolve/main/2x_APISR_RRDB_GAN_generator.pth) |
| `up2x-latest-denoise3x.pth` | 5 MB | 命令行 `--all` 对比 | [GitHub](https://github.com/bilibili/ailab/releases/download/Real-CUGAN/updated_weights.zip)，在压缩包里 |

放进去的文件会先校验 SHA-256（值见 `src/gpt_anime_denoise/constants.py` 的 `SHA256`），不对的会提示删掉重下。
