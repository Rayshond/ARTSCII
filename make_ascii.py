from concurrent.futures import ProcessPoolExecutor
from multiprocessing import freeze_support
import os
import sys
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageSequence, ImageStat

try:
    from moviepy import VideoFileClip
    HAS_MOVIEPY = True
except ImportError:
    HAS_MOVIEPY = False

ASCII_CHARS = "$@B%8&WM#*oahkbdpqwmZO0QLCJUYXzcvunxrjft/\\|()1{}[]?-_+~<>i!lI;:,\"^`'. "

COLOR_THEMES = {
    "True Color": None,
    "Crimson Red": (255, 30, 60),
    "Matrix Green": (0, 255, 70),
    "Amber CRT": (255, 176, 0),
    "Cyberpunk Pink": (255, 42, 165),
    "Ice Cyan": (0, 230, 255),
}

def get_sharp_font(size=18):
    font_candidates = [
        r"C:\Windows\Fonts\consola.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    ]
    for path in font_candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def apply_true_color_glow(base_img, intensity=1.0):
    if intensity <= 0:
        return base_img
    inner_glow = base_img.filter(ImageFilter.GaussianBlur(radius=3))
    inner_glow = ImageEnhance.Brightness(inner_glow).enhance(1.8)
    outer_glow = base_img.filter(ImageFilter.GaussianBlur(radius=8))
    outer_glow = ImageEnhance.Brightness(outer_glow).enhance(1.5)
    stage1 = ImageChops.screen(base_img, inner_glow)
    glowed = ImageChops.screen(stage1, outer_glow)
    return Image.blend(base_img, glowed, min(intensity, 1.0))

def apply_crt_scanlines(img, scanline_strength=0.18):
    if scanline_strength <= 0:
        return img
    arr = np.array(img, dtype=np.float32)
    arr[::3, :, :] *= (1.0 - scanline_strength)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

def fit_9_16_vertical(img, target_w=1080, target_h=1920):
    """Centers and scales rendered ASCII art onto a 9:16 vertical Spotify/TikTok canvas."""
    bg = Image.new("RGB", (target_w, target_h), color=(6, 6, 8))
    fitted = ImageOps.contain(img, (target_w, target_h), Image.Resampling.LANCZOS)
    x_offset = (target_w - fitted.width) // 2
    y_offset = (target_h - fitted.height) // 2
    bg.paste(fitted, (x_offset, y_offset))
    return bg

def process_frame(
    img,
    width=300,
    contrast=1.35,
    glow_intensity=1.0,
    scanline_strength=0.18,
    theme="True Color",
    custom_rgb=None,
    vertical_9_16=False,
):
    rgb_img = img.convert("RGB")
    w, h = rgb_img.size
    new_height = int(width * (h / w) * 0.55)
    rgb_img = rgb_img.resize((width, new_height), Image.Resampling.LANCZOS)

    rgb_img = ImageEnhance.Sharpness(rgb_img).enhance(1.8)
    rgb_img = ImageEnhance.Color(rgb_img).enhance(1.45)
    rgb_img = ImageEnhance.Contrast(rgb_img).enhance(contrast)

    gray_img = rgb_img.convert("L")
    rgb_pixels = list(rgb_img.getdata())
    gray_pixels = list(gray_img.getdata())
    scale = 256 / len(ASCII_CHARS)
    tint = custom_rgb if custom_rgb else COLOR_THEMES.get(theme)

    font = get_sharp_font(18)
    char_w, char_h = 10, 18
    out_img = Image.new("RGB", (width * char_w, new_height * char_h), color=(6, 6, 8))
    draw = ImageDraw.Draw(out_img)

    for row in range(new_height):
        for col in range(width):
            idx = row * width + col
            brightness = gray_pixels[idx]
            char_idx = int((255 - brightness) // scale)
            char_idx = max(0, min(len(ASCII_CHARS) - 1, char_idx))
            char = ASCII_CHARS[char_idx]

            if char != " ":
                if tint:
                    lum = brightness / 255.0
                    r, g, b = int(tint[0] * lum), int(tint[1] * lum), int(tint[2] * lum)
                else:
                    r, g, b = rgb_pixels[idx]
                draw.text((col * char_w, row * char_h), char, fill=(r, g, b), font=font)

    out_img = apply_true_color_glow(out_img, intensity=glow_intensity)
    out_img = apply_crt_scanlines(out_img, scanline_strength=scanline_strength)

    if vertical_9_16:
        out_img = fit_9_16_vertical(out_img)

    return out_img

def _render_worker(args):
    frame, kwargs = args
    return process_frame(frame, **kwargs)

def analyze_and_adjust_gif_speed(frames, raw_durations):
    if len(frames) < 2:
        return raw_durations
    diffs = []
    prev_small = frames[0].convert("L").resize((64, 64))
    for f in frames[1:]:
        curr_small = f.convert("L").resize((64, 64))
        diffs.append(ImageStat.Stat(ImageChops.difference(prev_small, curr_small)).mean[0])
        prev_small = curr_small
    avg_motion = sum(diffs) / len(diffs)
    avg_delay = sum(raw_durations) / len(raw_durations)
    factor = 1.30 if (avg_motion > 22.0 and avg_delay < 65) else 1.0
    return [max(20, int(d * factor)) for d in raw_durations]

def convert_media(
    filepath,
    output_path=None,
    width=260,
    contrast=1.35,
    glow_intensity=1.0,
    scanline_strength=0.18,
    theme="True Color",
    custom_rgb=None,
    vertical_9_16=False,
    max_fps=40,
):
    lower_name = filepath.lower()
    base_name = os.path.splitext(filepath)[0]
    static_exts = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
    video_exts = (".mp4", ".mov", ".avi", ".mkv")

    render_opts = dict(
        width=width,
        contrast=contrast,
        glow_intensity=glow_intensity,
        scanline_strength=scanline_strength,
        theme=theme,
        custom_rgb=custom_rgb,
        vertical_9_16=vertical_9_16,
    )

    if lower_name.endswith(static_exts):
        out_file = output_path or f"{base_name}_ascii.png"
        out_img = process_frame(Image.open(filepath), **render_opts)
        out_img.save(out_file)
        return out_file

    elif lower_name.endswith(".gif"):
        out_file = output_path or f"{base_name}_ascii.gif"
        gif = Image.open(filepath)
        last_delay = gif.info.get("duration") or 100
        pil_frames, raw_durations = [], []

        for frame in ImageSequence.Iterator(gif):
            d = frame.info.get("duration", 0)
            if d and d > 0:
                last_delay = int(d)
            raw_durations.append(max(last_delay, 20))
            pil_frames.append(frame.copy().convert("RGB"))

        durations = analyze_and_adjust_gif_speed(pil_frames, raw_durations)
        gif_opts = {**render_opts, "width": min(width, 230)}
        with ProcessPoolExecutor() as executor:
            rendered = list(executor.map(_render_worker, [(f, gif_opts) for f in pil_frames]))

        if rendered:
            rendered[0].save(
                out_file, save_all=True, append_images=rendered[1:], duration=durations, loop=0, disposal=2
            )
        return out_file

    elif lower_name.endswith(video_exts) and HAS_MOVIEPY:
        out_file = output_path or f"{base_name}_ascii.mp4"
        clip = VideoFileClip(filepath)
        target_fps = min(clip.fps or 30, max_fps)
        vid_opts = {**render_opts, "width": min(width, 170)}

        def make_frame(get_frame, t):
            pil_img = Image.fromarray(get_frame(t))
            return np.array(process_frame(pil_img, **vid_opts))

        try:
            out_clip = clip.transform(make_frame)
        except AttributeError:
            out_clip = clip.fl(make_frame)

        out_clip.write_videofile(out_file, fps=target_fps, codec="libx264", audio_codec="aac", threads=4)
        clip.close()
        out_clip.close()
        return out_file

    return None

if __name__ == "__main__":
    freeze_support()
    targets = sys.argv[1:] if len(sys.argv) > 1 else [f for f in os.listdir(".") if os.path.isfile(f)]
    for path in targets:
        if not os.path.splitext(path)[0].endswith("_ascii"):
            res = convert_media(path)
            if res:
                print(f"Saved -> {res}")
