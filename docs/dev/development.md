# 开发

## 环境与依赖

项目由 [uv](https://docs.astral.sh/uv/) 管理，Python 版本由 `.python-version` 固定为 3.12，依赖与解析结果分别在 `pyproject.toml` 和 `uv.lock`，虚拟环境在 `.venv`。

```bash
uv sync --all-groups          # 安装运行时依赖与开发组
uv run gpt-anime-denoise --help
uv run gpt-anime-denoise-app --no-browser
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run ty check
```

改动依赖后运行 `uv lock` 更新锁文件。`scripts/setup_env.py` 是带 PEP 723 inline script metadata 的单文件环境准备脚本，运行 `uv sync --locked` 并可选择 `--dev`；它本身只依赖标准库，但仍然要求系统里有 `uv`。

### PyTorch 与 CUDA

- `[project].dependencies` 显式列出 `torch` 与 `torchvision`，这样 `[tool.uv.sources]` 才能对它们生效。
- `pytorch_cu130` 索引是 `explicit = true` 的，只在 `[tool.uv.sources]` 按平台引用：Windows 与 Linux x86-64 使用 CUDA 13 构建；Apple Silicon macOS 继续使用 PyPI 上的 wheel（自带 MPS）。Intel Mac 与 Windows ARM64 没有对应的新版 PyTorch wheel，不在支持范围内。
- 更换 CUDA 版本只需修改索引 URL 并运行 `uv lock && uv sync`；切到 CPU 构建时把 URL 改成 `https://download.pytorch.org/whl/cpu`。AMD ROCm 构建未纳入默认配置。
- 运行时由 `gpt_anime_denoise.device.default_device()` 选择 `cuda` / `mps` / `cpu`，并实际执行一个小核函数验证显卡可用性；核函数失败时退回 CPU 并设置 `GPU_NOTE`，由命令行与网页界面展示。

## 目录结构

```text
src/gpt_anime_denoise/
  __init__.py           包入口，设置 MIOpen 环境变量
  __main__.py           python -m gpt_anime_denoise
  cli.py                命令行入口
  constants.py          模型表、默认参数与路径
  models.py             模型下载、SHA-256 校验与加载
  device.py             设备选择与后端内存工具
  image.py              图片解码、编码与像素转换
  smoothing.py          L0 平滑（NumPy / Torch）
  upscale.py            分块超分
  pipeline.py           去噪流水线与对比图
  cancellation.py       取消回调
  segmentation/         动漫人物分割（ISNet 推理与网络定义）
  web/
    config.py           网页配置、预设与路径
    service.py          模型缓存、去噪流程、局部保护与结果保存
    app.py              Streamlit 页面
    launcher.py         控制台入口，使用 st.App(...).run()
    assets/
      __init__.py       包内静态资源子包
      icon.ico          页面图标
scripts/
  setup_env.py          PEP 723 单文件环境准备脚本（调用 uv）
tests/                  pytest 用例
```

## 网页工具

网页层由 Streamlit 驱动：`gpt-anime-denoise-app` 控制台入口调用 `streamlit` 的 `st.App(...).run()`，固定监听 `127.0.0.1:7865`，可用 `--no-browser` 关闭自动打开浏览器。页面脚本 `web/app.py` 通过绝对包导入使用 `web/service.py`。`web/config.py`、Streamlit 入口和测试通过 `importlib.resources` 定位 `web/app.py` 与 `web/assets/icon.ico`，不依赖源码目录的 `__file__` 路径。

`web/service.py` 维护模块级的模型缓存和最近 8 张图的超分结果缓存（带线程锁），供 Streamlit 重跑之间复用；`ProcessResult` 只包含结果 PNG 和元数据。局部保护在服务层完成：分割模型输出人物权重，按「恢复原图比例」把原图混回去噪结果，支持只去背景和只去人物两种方向。

界面状态（最近 4 个「图片 + 参数」组合的结果）放在 `st.session_state` 中；结果会自动保存到 `config.OUTPUT`（默认项目根目录的 `outputs/`，可用 `ANIME_DENOISE_OUTPUT` 覆盖）。

测试使用 `streamlit.testing.v1.AppTest` 覆盖页面渲染和一次带伪造处理函数的完整上传流程；处理逻辑本身在 `tests/test_web.py` 中脱离 Streamlit 单独测试。

## 发布包

`uv_build` 会将 `src/gpt_anime_denoise/` 下的所有文件（包括 `web/assets/icon.ico`）打进 wheel；`scripts/setup_env.py` 是项目根下的脚本，不进入 wheel。

```bash
uv build
```
