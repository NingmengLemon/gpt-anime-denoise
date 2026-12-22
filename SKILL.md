---
name: gpt-anime-denoise
description: Remove the "GPT-flavoured" noise (fish-scale texture 鱼鳞纹, fragmented detail, fragmented shading) that GPT image models (gpt-image-2/2.5/2.6, ChatGPT, Codex image_gen) leave in anime, illustration and TV-anime style images. Use after generating or receiving any GPT-made anime image that will be delivered, or when the user mentions 鱼鳞纹, 鳞片噪点, GPT 风味噪点, GPT 图噪点, 碎片化细节, 碎片化阴影, fish-scale artifacts, or cleaning GPT anime images.
---

# 去除 GPT 二次元图的风味噪点

GPT 生图在二次元 / 番剧画风里会留下细密的鱼鳞状纹理。人眼在原尺寸下能看出来，但放大、高通滤波和频谱分析都不容易检测到——**不要自己判断"这张图没有噪点"**，每张要交付的 GPT 二次元图都跑一遍。

## 用法

```bash
uv run --project <skill目录> gpt-anime-denoise <图片或文件夹> [...]   # 默认方案：ESRGAN 缩 60% + L0 0.001
uv run --project <skill目录> gpt-anime-denoise <图片> --all            # 7 种候选 + 4×2 原尺寸对比图
uv run --project <skill目录> gpt-anime-denoise <图片> --method apisr  # 指定单一方法
```

- 依赖由 uv 按 `<skill目录>/pyproject.toml` 和 `uv.lock` 管理（Python 3.12、`torch`、`spandrel`、`numpy`、`pillow`、`psutil`、`streamlit` 等），第一次运行会把环境同步到 `<skill目录>/.venv`；也可以先运行 `uv run <skill目录>/scripts/setup_env.py --yes`（需要 uv）。模型第一次运行时自动下载到 `<skill目录>/models/`（旧版下到 `~/.cache/gpt-anime-denoise` 的照样使用），有 SHA-256 校验，HuggingFace 连不上时自动换镜像；下载失败时报错里有地址，可手动放进去（见 `docs/user/install.md` 的「模型文件和手动下载」）；已有模型目录用 `--models` 指定。
- 设备自动选：NVIDIA 用 `cuda`，Apple Silicon（M 系列 Mac）用 `mps`，其余用 `cpu`；要指定就加 `--device cuda|mps|cpu`。
- 输出在 `<图片目录>/<文件名>_denoise/`，尺寸和输入一致，文件名 `<文件名>_<方法>.png`。
- L0 强度用 `--l0` 调（默认 0.001，只是推荐值）：纹理残留就调大到 0.0015–0.002，淡阴影/腮红被抹平就调小到 0.0005–0.0007。
- 方法：`esrgan60_l0`（默认）、`esrgan60`、`cugan60_l0`、`cugan60`、`apisr`、`l0_0.001`、`l0_0.0005`。

## 需要精细调节时：用本地网页界面（Streamlit）

命令行适合整张、批量处理。需要下面这些精细控制时，请使用本地网页界面，不要靠反复改命令行参数去凑：

- **边看边调强度**：选择轻柔 / 推荐 / 强力预设，或用「自定义」分别调预缩比例和 L0；原图和结果并排显示，结果可以下载 PNG。
- **自动局部保护**：用动漫人物分割模型自动识别人物，可以选择「保护人物（只去背景）」或「保护背景（只去人物）」，并按比例把对应区域混回原图。
- **自动保存**：每次处理结果自动存到 `<skill目录>/outputs/`（环境变量 `ANIME_DENOISE_OUTPUT` 可改位置）。
- 当前网页版不包含手工保护笔刷、磁性套索和上色修补；需要这类逐像素编辑时用外部图像软件处理。

启动：

```bash
uv run --project <skill目录> gpt-anime-denoise-app      # 自动在浏览器打开 http://127.0.0.1:7865/
```

图片只在本机处理。用法见网页里的「使用说明」或 `<skill目录>/docs/user/webapp.md`。这些调节要靠人看图判断，agent 负责帮用户启动、说明怎么用。

## 交付规则

1. 默认交付 `esrgan60_l0`。
2. 用户想自己挑时跑 `--all`，把 `<文件名>_sheet.png`（原尺寸并排）发给用户；**给原尺寸并排图，不要发放大的局部**，放大后反而看不出差别。
3. 不要改用扩散重绘、ControlNet、导向/双边滤波来去噪：会重画眼睛或把画面抹糊（见 `docs/user/methods.md` 的「试过但效果不好的方法」）。
4. 写实照片风格的图也交付默认的 `esrgan60_l0`。RealESRGAN_x4plus、realesr-general-x4v3、SCUNet、DRUNet 都测过，效果都不如默认（见 `docs/user/methods.md` 的「写实风格的图」），不要再换成这些模型。
5. 用户只想处理背景或人物时，推荐用上面的自动人物 / 背景保护；局部小瑕疵可以尝试调小 L0 或改用「轻柔」档。当前 Streamlit 版不提供手工笔刷、套索或上色修补。
