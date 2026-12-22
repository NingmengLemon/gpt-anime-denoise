# 开发

## 环境与依赖

项目由 [uv](https://docs.astral.sh/uv/) 管理，Python 版本由 `.python-version` 固定为 3.12，依赖与解析结果分别在
`pyproject.toml` 和 `uv.lock`，虚拟环境在 `.venv`。

```bash
uv sync --all-groups          # 安装运行时依赖与开发组
uv run gpt-anime-denoise --help
uv run gpt-anime-denoise-app --no-browser
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run ty check
```

改动依赖后运行 `uv lock` 更新锁文件。`去噪工具.bat` 使用 `uv sync --frozen --no-dev`，只同步运行环境。

### PyTorch 与 CUDA

- `[project].dependencies` 显式列出 `torch` 与 `torchvision`，这样 `[tool.uv.sources]` 才能对它们生效。
- `pytorch_cu130` 索引是 `explicit = true` 的，只在 `[tool.uv.sources]` 按平台引用：
  Windows 与 Linux x86-64 使用 CUDA 13 构建；Apple Silicon macOS 继续使用 PyPI 上的 wheel（自带 MPS）。
  Intel Mac 与 Windows ARM64 没有对应的新版 PyTorch wheel，不在支持范围内。
- 更换 CUDA 版本只需修改索引 URL 并运行 `uv lock && uv sync`；切到 CPU 构建时把 URL 改成
  `https://download.pytorch.org/whl/cpu`。AMD ROCm 构建未纳入默认配置。
- 运行时由 `gpt_anime_denoise.device.default_device()` 选择 `cuda` / `mps` / `cpu`，并实际执行一个小核函数验证显卡可用性；
  核函数失败时退回 CPU 并设置 `GPU_NOTE`，由命令行与网页界面展示。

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
    config.py           不导入 torch 的网页配置与版本指纹
    runtime.py          模型状态与处理任务
    server.py           HTTP 路由与处理器
    launcher.py         启动、单实例替换与无窗口启动的错误弹窗
    static/             index.html、app.css、icon.ico、js/*.js
tests/                  pytest 用例
```

网页脚本按功能拆成 `static/js/` 下的普通脚本，在 `index.html` 末尾按顺序加载，共享同一全局作用域；
主题初始化脚本在 `<head>` 中提前执行以避免闪烁。CSRF token 通过页面里的
`<meta name="ad-token">` 注入，脚本只允许从本站加载（CSP `script-src 'self'`）。

## 发布包

`uv_build` 会将 `src/gpt_anime_denoise/` 下的所有文件（包括网页静态资源）打进 wheel。

```bash
uv build
```
