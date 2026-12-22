# gpt-anime-denoise

去除 GPT 生图（gpt-image-2 / 2.5 / 2.6、ChatGPT、Codex 内置 image_gen）在二次元 / 番剧画风里留下的 GPT 风味噪点，包括鱼鳞状纹理、碎片化细节、碎片化阴影，不重画画面。

Removes the "GPT-flavoured" noise OpenAI's GPT image models leave in anime and TV-anime style images without redrawing the picture.

**默认方案：ESRGAN 缩 60% + L0 0.001。** 写实风格的图也使用这个默认方案（对比见[效果、原理与方法](docs/user/methods.md)）。

## 快速开始

项目使用 [uv](https://docs.astral.sh/uv/) 管理环境（Python 3.12、依赖与 `uv.lock`）：

```bash
uv sync                                # 安装运行与开发依赖
uv run scripts/setup_env.py            # 可选：检查平台/显卡后按锁文件同步运行环境（会询问确认）
uv run gpt-anime-denoise image.png     # 命令行
uv run gpt-anime-denoise-app           # 网页工具（Streamlit）
```

## 文档

- [安装与运行](docs/user/install.md)：平台支持、CUDA 索引、环境准备脚本、模型文件与手动下载
- [命令行用法](docs/user/cli.md)：参数、L0 调节、输入输出格式与速度
- [网页工具](docs/user/webapp.md)：Streamlit 界面、局部保护和限制
- [效果、原理与方法](docs/user/methods.md)：效果示例、八种方法对比、原理与写实风格测试
- [作为 Claude Code / Codex skill 使用](docs/user/skill.md)
- [社区与相关链接](docs/user/community.md)
- [开发](docs/dev/development.md)
- [致谢与许可](docs/credits.md)

## 许可

代码使用 MIT 许可（见 [LICENSE](LICENSE)）；模型与示例图的许可说明见[致谢与许可](docs/credits.md)。
