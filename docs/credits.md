# 致谢与许可

## 致谢

- [@AkihiM](https://github.com/AkihiM) 在 [PR #1](https://github.com/CXP-2024/gpt-anime-denoise/pull/1) 里做了第一版网页界面。早期网页工具里的强度预设、多图队列、处理进度、自动保存、保留透明通道和显存不足时分块超分等设计，都借鉴了这个 PR 的思路，感谢。PR 已合并；原版界面保留在 git 历史里，见 [v1.3.0 的 `contrib/akihim-web-gui/`](https://github.com/CXP-2024/gpt-anime-denoise/tree/v1.3.0/contrib/akihim-web-gui)，需要时可以从那里取出来运行。
- [@juanhanyu](https://github.com/juanhanyu) 在 [PR #2](https://github.com/CXP-2024/gpt-anime-denoise/pull/2) 里加了早期的一键安装依赖（`setup_env.py`，NVIDIA CUDA / AMD ROCm / CPU）和 Windows 启动器 `去噪工具.bat`，在 [PR #3](https://github.com/CXP-2024/gpt-anime-denoise/pull/3) 里解决了 AMD 显卡上每种新尺寸都要卡约 90 秒的问题，感谢。
- [@a705876883-arch](https://github.com/a705876883-arch) 在 [PR #4](https://github.com/CXP-2024/gpt-anime-denoise/pull/4) 里给网页工具加了磁性套索和反选，可以只给背景或只给人物去噪，感谢。
- [@SugarCatCat](https://github.com/SugarCatCat) 在 [PR #5](https://github.com/CXP-2024/gpt-anime-denoise/pull/5) 里加了 Apple Silicon（M 系列 Mac）的 Metal 加速和对应的一键安装，感谢。
- [@Moemu](https://github.com/Moemu) 在 [PR #6](https://github.com/CXP-2024/gpt-anime-denoise/pull/6) 里让一键安装认得新版 NVIDIA 驱动的 `nvidia-smi`（“CUDA UMD Version”），感谢。
- [@Plastic-time](https://github.com/Plastic-time) 在 [PR #7](https://github.com/CXP-2024/gpt-anime-denoise/pull/7)–[#12](https://github.com/CXP-2024/gpt-anime-denoise/pull/12) 里修了六个问题：路径带空格或逗号时「在文件夹中显示」打开错文件夹、粘贴的图片重开后被覆盖、`--l0` 为 0 时报错和负数时死循环、已装 CPU 版 torch 时一键安装装不上 CUDA 版、依赖缺 psutil 导致 CPU 上的内存估算不准、一键安装下载新 torch 失败时会把能用的旧 torch 先卸掉，感谢。
- [@WanX609](https://github.com/WanX609) 在 [issue #14](https://github.com/CXP-2024/gpt-anime-denoise/issues/14) 里查清了大图上传只报 Failed to fetch 的原因（后台没读完请求就回错误，连接被重置），并给出了修法，感谢。
- [@wjz2001](https://github.com/wjz2001) 在 [issue #15](https://github.com/CXP-2024/gpt-anime-denoise/issues/15) 里逐条查出了一键启动的问题（环境被跳过时看不到原因、退回 CPU 后每次都重新安装、后台启动失败没有提示、AMD 显卡被 CPU 版 torch 抢先等），在 [issue #16](https://github.com/CXP-2024/gpt-anime-denoise/issues/16) 里建议列出模型下载地址、下载失败时给出地址、模型放进项目文件夹，感谢。

## 许可

- 代码：MIT（见 `LICENSE`）。
- 模型不随仓库分发，脚本从原作者发布地址下载，使用时遵守各自的许可：[Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN)（BSD-3-Clause）、[APISR](https://github.com/Kiteretsu77/APISR)（GPL-3.0）、[Real-CUGAN](https://github.com/bilibili/ailab)；「自动选中人物」用的 [SkyTNT/anime-segmentation](https://github.com/SkyTNT/anime-segmentation)（Apache-2.0，模型从 [skytnt/anime-seg](https://huggingface.co/skytnt/anime-seg) 下载，`src/gpt_anime_denoise/segmentation/` 里的网络结构代码也来自这个仓库）。
- 示例图由 GPT 生成，只作效果演示：
  - 鲸娘 DeepSeek 角色设计来自 [ZipZipPipe《AI娘化》](https://www.pixiv.net/artworks/148186519)（作者声明 CC BY-NC-SA 4.0）。
  - 芙宁娜是《原神》角色（© HoYoverse），属于同人图。
  - 番剧截帧那张以 TV 动画《わたしが恋人になれるわけないじゃん、ムリムリ！》第 4 话官方先行场面图为构图参考（© みかみてれん・竹嶋えく／集英社・わたなれ製作委員会），画面里右下角的小字是生成时产生的乱码。
  - 写实夜景对比图是 Codex 按文字描述生成的原创场景。
  - 示例图不适用代码的 MIT 许可，不可商用。
