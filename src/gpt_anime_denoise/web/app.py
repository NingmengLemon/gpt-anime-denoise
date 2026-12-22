"""Streamlit user interface for gpt-anime-denoise.

Run with ``uv run gpt-anime-denoise-app`` or ``uv run streamlit run <this file>``.
"""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass

import streamlit as st
from PIL import Image

from gpt_anime_denoise.web import config, service

UPLOAD_TYPES = ["png", "jpg", "jpeg", "jfif", "webp", "bmp", "gif", "tif", "tiff", "avif", "tga"]


@dataclass(frozen=True)
class StoredResult:
    png: bytes
    file_name: str
    saved: str
    elapsed: float
    cached: bool
    mask_share: float | None


def _size_note(width: int, height: int) -> tuple[str, str] | None:
    pixels = width * height
    megapixels = round(pixels / 1e4)
    if pixels > config.WARN_PIXELS:
        return (
            "warning",
            f"{width}×{height}，约 {megapixels} 万像素，图很大。照常处理，但可能要几分钟；"
            f"推荐先缩小到 {config.RECOMMEND_PIXELS // 1e4:.0f} 万像素以内再处理",
        )
    if pixels > config.RECOMMEND_PIXELS:
        return (
            "info",
            f"{width}×{height}，约 {megapixels} 万像素，比推荐的 {config.RECOMMEND_PIXELS // 1e4:.0f} "
            "万像素大，处理会慢一些；图是放大过的话，先缩回原始尺寸效果更好",
        )
    return None


def _remember(results: dict[object, StoredResult], key: object, value: StoredResult) -> None:
    results[key] = value
    while len(results) > 4:
        results.pop(next(iter(results)))


def _page_icon() -> Image.Image | str:
    try:
        with Image.open(io.BytesIO(config.icon_bytes())) as image:
            return image.copy()
    except Exception:
        return "🎨"


def main() -> None:
    st.set_page_config(
        page_title=config.APP_TITLE,
        page_icon=_page_icon(),
        layout="wide",
    )
    st.title(config.APP_TITLE)
    st.caption(
        "去除 GPT 生图在二次元 / 番剧画风里留下的鱼鳞状纹理、碎片化细节；默认 ESRGAN 缩 60% + L0 0.001。"
    )

    with st.sidebar:
        st.header("去噪参数")
        st.caption(f"设备：{service.DEVICE_NAME}")
        if service.GPU_NOTE:
            st.warning(service.GPU_NOTE)

        preset = st.radio("强度预设", [*config.PRESETS, "自定义"], index=1, horizontal=True)
        if preset == "自定义":
            down = st.slider("预缩比例", 10, 100, 60, step=5, format="%d%%") / 100.0
            lam = float(st.slider("L0 平滑", 0.0, 0.005, 0.001, step=0.0001, format="%.4f"))
        else:
            values = config.PRESETS[preset]
            down = values["down"]
            lam = values["l0"]
            st.caption(f"预缩 {round(down * 100)}% · L0 {lam:g}")

        protect_label = st.selectbox(
            "局部保护",
            list(config.PROTECT_MODES),
            index=0,
            help="自动识别人物后保留原图：只去背景，或反过来只去人物。",
        )
        protect_mode = config.PROTECT_MODES[protect_label]
        strength = 1.0
        if protect_mode != "none":
            strength = st.slider("恢复原图比例", 0, 100, 90, step=5, format="%d%%") / 100.0
            if service.subject_model_ready():
                st.caption("人物识别模型已就绪")
            else:
                st.caption("首次使用会下载人物识别模型（约 195 MB，只下载一次）")

        st.divider()
        st.caption(f"输出目录：{config.OUTPUT}")
        if service.denoise_model_ready():
            st.caption("去噪模型已就绪")
        else:
            st.caption("首次去噪会下载模型（约 18 MB）")

    uploaded = st.file_uploader(
        "选择或拖入图片",
        type=UPLOAD_TYPES,
        accept_multiple_files=True,
    )
    if not uploaded:
        st.info(
            "支持 PNG、JPEG、WebP、BMP、GIF、TIFF、AVIF；图片只在本机处理，不会上传到外部服务。"
        )
        with st.expander("使用说明"):
            st.markdown(
                "- 一次可以上传多张，在「当前图片」里选择要处理的那一张。\n"
                "- 调好去噪强度和局部保护后点击「开始去噪」；结果会显示在右侧，可下载 PNG。\n"
                "- 结果也会自动保存到侧边栏显示的输出目录（可用环境变量 `ANIME_DENOISE_OUTPUT` 改变）。\n"
                "- 轻微纹理用「轻柔」或调小 L0；残留明显用「强力」或调大 L0。\n"
                "- 局部保护会调用动漫人物分割模型；写实照片或纯风景通常识别不出人物。\n"
                "- 当前版本提供自动人物 / 背景保护；不提供手工笔刷、磁性套索和上色修补。"
            )
        return

    files = list(uploaded)
    if len(files) > 1:
        selected = st.selectbox(
            "当前图片",
            range(len(files)),
            format_func=lambda index: files[index].name,
            key="selected_image",
        )
    else:
        selected = 0
    file = files[selected]
    data = file.getvalue()

    data_hash = hashlib.sha1(data).hexdigest()
    previews: dict[str, tuple[bytes, tuple[int, int], bool]] = st.session_state.setdefault(
        "previews", {}
    )
    try:
        if data_hash in previews:
            preview_png, (width, height), has_alpha = previews[data_hash]
        else:
            preview_png, (width, height), has_alpha = service.normalize(data)
            previews[data_hash] = (preview_png, (width, height), has_alpha)
            while len(previews) > 4:
                previews.pop(next(iter(previews)))
    except ValueError as error:
        st.error(str(error))
        return

    st.caption(f"{file.name} · {width} × {height}" + (" · 透明背景" if has_alpha else ""))
    note = _size_note(width, height)
    if note is not None:
        kind, text = note
        if kind == "warning":
            st.warning(text)
        else:
            st.info(text)

    state_key = (
        data_hash,
        round(down, 4),
        round(lam, 6),
        protect_mode,
        round(strength, 4),
    )
    results: dict[object, StoredResult] = st.session_state.setdefault("results", {})
    result = results.get(state_key)
    action = "重新去噪" if result else "开始去噪"
    if st.button(action, type="primary"):
        with st.status("正在去噪…", expanded=True) as status:

            def on_stage(text: str) -> None:
                status.update(label=text)

            try:
                processed = service.process(
                    data,
                    down=down,
                    lam=lam,
                    protect_mode=protect_mode,
                    protect_strength=strength,
                    on_stage=on_stage,
                )
            except Exception as error:  # shown in the UI instead of crashing the whole script
                status.update(label="处理失败", state="error")
                st.error(f"去噪失败：{error}")
            else:
                name = service.output_name(file.name, down, lam, protect_mode, strength)
                saved = ""
                try:
                    saved = str(service.save_output(name, processed.png, config.OUTPUT))
                except OSError as error:
                    st.warning(f"自动保存失败：{error}")
                result = StoredResult(
                    png=processed.png,
                    file_name=name,
                    saved=saved,
                    elapsed=processed.elapsed,
                    cached=processed.cached,
                    mask_share=processed.mask_share,
                )
                _remember(results, state_key, result)
                status.update(label="去噪完成", state="complete", expanded=False)

    left, right = st.columns(2)
    with left:
        st.subheader("原图")
        st.image(preview_png, width="stretch")
    with right:
        st.subheader("结果")
        if result is not None:
            st.image(result.png, width="stretch")
        else:
            st.info("设置好参数后点击「开始去噪」。")

    if result is not None:
        if result.mask_share is not None and result.mask_share < 0.005:
            if protect_mode == "background":
                st.warning("没有认出二次元人物：整张图会被当作背景保留，结果基本等于原图。")
            else:
                st.warning("没有认出二次元人物：保留区域基本为空，结果与不开启局部保护相同。")
        st.download_button(
            "下载 PNG",
            data=result.png,
            file_name=result.file_name,
            mime="image/png",
            type="primary",
        )
        suffix = "（复用超分结果）" if result.cached else ""
        st.caption(f"用时 {result.elapsed:.1f} 秒{suffix}")
        if result.saved:
            st.success(f"已自动保存到 {result.saved}")


main()
