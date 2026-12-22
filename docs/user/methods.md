# 效果、原理与方法

## 效果

左边去噪前，右边默认方案去噪后。**请点开看原尺寸**，缩小后鳞纹看不出来。

### 粉彩白底插画

![furina before/after](../../examples/furina_before_after.webp)

### 电影感宽幅场景

![pool before/after](../../examples/pool_before_after.webp)

### 番剧截帧质感

![twins before/after](../../examples/twins_before_after.webp)

这张缩小看不明显，**请注意看刘海部分**。下面是左边角色右眼和刘海的局部，最近邻放大 3 倍（无损，没有插值平滑）：去噪前刘海的发丝色块里布满细碎的鳞状起伏，去噪后变成干净的平涂，发丝线条和高光的位置不变。

![twins bangs zoom](../../examples/twins_bangs_zoom.webp)

### 细节密集的插画：跑两轮

这张头发、褶边、花纹都很密，鳞纹也特别重，默认方案跑一轮后还能看出残留。所以把第一轮结果再去噪一次，第二轮用更强的参数：预缩 50%，L0 0.002。网页工具里把第一轮的输出再次上传，选择「自定义」，把预缩比例调到 50、L0 调到 0.002 就是同样的操作。

![outfit swap before/after](../../examples/outfit_swap_before_after.webp)

### 八种方法对比

每张都是原尺寸并排：原图、L0 0.0005、L0 0.001、APISR、CUGAN 缩 60%、CUGAN 缩 60% + L0、ESRGAN 缩 60%、**ESRGAN 缩 60% + L0（默认）**。用 `--all` 可以对自己的图生成同样的对比图，挑最合适的一种。

![furina sheet](../../examples/furina_sheet.webp)
![pool sheet](../../examples/pool_sheet.webp)
![twins sheet](../../examples/twins_sheet.webp)

## 原理

默认方案分两步：

1. **先缩到 60% 再用动漫超分放回原尺寸。** 鳞纹是很细很密的纹样，缩小时几个像素被平均成一个，纹样基本消失；Real-ESRGAN anime 6B 放大时按它学过的干净动漫图重新补细节，所以 GPT 的纹理不会被带回来。
2. **再做一次轻度 L0 平滑（λ = 0.001）。** L0 梯度最小化（Xu et al. 2011）让整张图里「颜色有变化的像素」尽量少：色块内部的小起伏被压成一块平色，真正的线条和色块边缘因为跳变大而原样保留，不会变软。它是纯数学优化，不会编造细节，眼睛、腮红的位置和颜色都不变。λ 越大抹得越平，太大（如 0.01）会把淡渐变和腮红抹掉；默认 0.001，可用 `--l0` 调节。

其他候选：

| 方法 | 说明 |
|---|---|
| L0 0.0005 / 0.001 | 只做 L0 平滑，改动最小 |
| APISR | 直接 2x 超分（不先缩小），本身已经很干净，不需要再叠 L0 |
| CUGAN 缩 60%（+ L0） | Real-CUGAN 降噪 3 档，比 ESRGAN 抹得更平 |
| ESRGAN 缩 60%（+ L0） | 默认方案 |

## 试过但效果不好的方法

- [Larryvrh/gpt-image-2-artifact-cleaner](https://github.com/Larryvrh/gpt-image-2-artifact-cleaner)：专门针对 GPT Image 2，但 α 开到 1.0 也只改善一点。
- 2x-AnimeSharpV4：几乎不改动画面。
- 导向滤波、双边滤波：会把画面抹糊。
- 1x-DitherDeleterV3-Smooth、1x-DeSharpen：都不如单用 L0。
- 扩散模型低强度重绘（img2img）、ControlNet：能去掉纹理，但会重画眼睛等小细节，角色设计会变。
- 频域陷波：这种纹理在频谱上没有明显的周期尖峰，没有可挖的频点。

## 写实风格的图

GPT 出的写实图也有这种细碎纹理，画面细节越多、灯光越复杂越明显，比如雨夜街道、霓虹城市、夜市。简单的写实图（干净背景的人像、单色墙面）本身纹理很少，不适合拿来测试。

我们用 Codex 生成了 4 张高细节夜景（雨夜小巷、未来都市、夜市、钟表铺），对比默认方案和 4 个为照片训练的开源模型：

| 方法 | 做法 | 平坦区纹理减少（4 张平均） | 色调偏移 |
|---|---|---|---|
| **默认方案** | 动漫超分 ESRGAN，缩 60% + L0 0.001 | **37%** | 3.7 |
| [RealESRGAN_x4plus](https://github.com/xinntao/Real-ESRGAN) | Real-ESRGAN 的照片模型，缩 60% / 80% 后放大 | 29% / 20% | 4.3 / 3.6 |
| [realesr-general-x4v3](https://github.com/xinntao/Real-ESRGAN) | Real-ESRGAN 的通用小模型，缩 60%，降噪强度 1.0 / 0.5 | 24% / 23% | 2.5 / 2.0 |
| [SCUNet](https://github.com/cszn/SCUNet) | 针对真实噪声的盲去噪，GAN / PSNR 两个版本，原尺寸 | 13% / 12% | 2.1 / 0.8 |
| [DRUNet](https://github.com/cszn/DPIR) | 可以指定噪声等级的去噪网络，σ = 15，原尺寸 | 27% | 0.2 |

- **平坦区纹理**：画面里比较平坦的区域还剩多少高频起伏。真实的细节也会算进去，所以这个数只能作参考，最终要看原尺寸的图。
- **色调偏移**：大半径模糊后和原图的平均色差（0–255），0 表示颜色完全没变。

结论：

- 照片模型去掉的纹理都比默认方案少，SCUNet 几乎原样留下了桌面那种颗粒质感。DRUNet 颜色最保真，但整体发软；general-x4v3 会把边缘锐化。
- 看原尺寸对比，这几种都不如默认方案，所以没有另做写实模式。
- 默认方案在写实图上会把皮肤这类大片柔和渐变压平一些。介意的话用「轻柔」档，或用局部保护把人物保留下来。

下面是雨夜小巷那张的原尺寸对比（9 格：原图、默认方案、7 种照片模型的设置）：

![photoreal sheet](../../examples/photoreal_sheet.webp)
