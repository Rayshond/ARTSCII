from concurrent.futures import ProcessPoolExecutor
from multiprocessing import freeze_support
import os
import sys
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageSequence, ImageStat

try:
    from moviepy import ImageSequenceClip, VideoFileClip
    HAS_MOVIEPY = True
except ImportError:
    HAS_MOVIEPY = False

# 70-character shading gradient for pure, classic ASCII texture
ASCII_CHARS = "$@B%8&WM#*oahkbdpqwmZO0QLCJUYXzcvunxrjft/\\|()1{}[]?-_+~<>i!lI;:,\"^`'. "

def get_sharp_font(size=18):
    font_path = r"C:\Windows\Fonts\consola.ttf"
    if os.path.exists(font_path):
        return ImageFont.truetype(font_path, size)
    return ImageFont.load_default()

def apply_true_color_glow(base_img):
    """Creates a bright, layered true-color neon shine around characters."""
    inner_glow = base_img.filter(ImageFilter.GaussianBlur(radius=3))
    inner_glow = ImageEnhance.Brightness(inner_glow).enhance(1.8)
    outer_glow = base_img.filter(ImageFilter.GaussianBlur(radius=8))
    outer_glow = ImageEnhance.Brightness(outer_glow).enhance(1.5)
    stage1 = ImageChops.screen(base_img, inner_glow)
    return ImageChops.screen(stage1, outer_glow)

def apply_crt_scanlines(img, scanline_strength=0.18):
    """Adds subtle horizontal CRT scanlines without any corner vignette."""
    arr = np.array(img, dtype=np.float32)
    arr[::3, :, :] *= (1.0 - scanline_strength)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

def process_frame(img, width=360, contrast=1.35, glow=True, crt=True):
    rgb_img = img.convert("RGB")
    w, h = rgb_img.size
    new_height = int(width * (h / w) * 0.55)
    rgb_img = rgb_img.resize((width, new_height), Image.Resampling.LANCZOS)

    # Pre-sharpen and boost vibrancy so pure ASCII characters look crisp
    rgb_img = ImageEnhance.Sharpness(rgb_img).enhance(1.8)
    rgb_img = ImageEnhance.Color(rgb_img).enhance(1.45)
    rgb_img = ImageEnhance.Contrast(rgb_img).enhance(contrast)

    gray_img = rgb_img.convert("L")
    rgb_pixels = list(rgb_img.getdata())
    gray_pixels = list(gray_img.getdata())
    scale = 256 / len(ASCII_CHARS)

    font = get_sharp_font(18)
    char_w, char_h = 10, 18
    out_img = Image.new("RGB", (width * char_w, new_height * char_h), color=(6, 6, 8))
    draw = ImageDraw.Draw(out_img)

    for row in range(new_height):
        for col in range(width):
            idx = row * width + col
            r, g, b = rgb_pixels[idx]
            brightness = gray_pixels[idx]

            char_idx = int((255 - brightness) // scale)
            char_idx = max(0, min(len(ASCII_CHARS) - 1, char_idx))
            char = ASCII_CHARS[char_idx]

            if char != " ":
                draw.text((col * char_w, row * char_h), char, fill=(r, g, b), font=font)

    if glow:
        out_img = apply_true_color_glow(out_img)
    if crt:
        out_img = apply_crt_scanlines(out_img)

    return out_img

def _render_worker(args):
    frame, width = args
    return process_frame(frame, width=width, glow=True, crt=True)

def analyze_and_adjust_gif_speed(frames, raw_durations):
    if len(frames) < 2:
        return raw_durations, "Normal (1.0x)"

    diffs = []
    prev_small = frames[0].convert("L").resize((64, 64))
    for f in frames[1:]:
        curr_small = f.convert("L").resize((64, 64))
        diff_img = ImageChops.difference(prev_small, curr_small)
        mean_diff = ImageStat.Stat(diff_img).mean[0]
        diffs.append(mean_diff)
        prev_small = curr_small

    avg_motion = sum(diffs) / len(diffs)
    avg_delay = sum(raw_durations) / len(raw_durations)

    # Only slow down hyper-fast, high-motion GIFs; never speed up slow GIFs past original
    if avg_motion > 22.0 and avg_delay < 65:
        factor = 1.30
        label = f"High motion ({avg_motion:.1f}) -> Slowed 1.3x for readability"
    else:
        factor = 1.0
        label = f"Natural motion ({avg_motion:.1f}) -> Exact original speed (1.0x)"

    adjusted = [max(20, int(d * factor)) for d in raw_durations]
    return adjusted, label

def handle_gif(gif_path, width=250):
    base_name = os.path.splitext(gif_path)[0]
    output_gif = f"{base_name}_ascii.gif"
    if base_name.endswith("_ascii") or os.path.exists(output_gif):
        return

    gif = Image.open(gif_path)
    # Default to 100ms (10 FPS) if header has no duration, and carry forward Frame 0's delay
    last_valid_delay = gif.info.get("duration") or 100
    pil_frames = []
    raw_durations = []

    for frame in ImageSequence.Iterator(gif):
        raw_delay = frame.info.get("duration", 0)
        if raw_delay and raw_delay > 0:
            last_valid_delay = int(raw_delay)
        clean_delay = max(last_valid_delay, 20)
        raw_durations.append(clean_delay)
        pil_frames.append(frame.copy().convert("RGB"))

    durations, speed_note = analyze_and_adjust_gif_speed(pil_frames, raw_durations)
    print(f"GIF Timing [{os.path.basename(gif_path)}]: {speed_note}")

    worker_args = [(f, width) for f in pil_frames]
    print(f"Rendering {len(pil_frames)} Max-HD CRT frames across all CPU cores...")
    with ProcessPoolExecutor() as executor:
        rendered_frames = list(executor.map(_render_worker, worker_args))

    if rendered_frames:
        avg_fps = round(1000 / (sum(durations) / len(durations)), 1)
        rendered_frames[0].save(
            output_gif,
            save_all=True,
            append_images=rendered_frames[1:],
            duration=durations,
            loop=0,
            disposal=2
        )
        print(f"Saved -> {output_gif} (~{avg_fps} FPS)")

def handle_video(video_path, width=240):
    base_name = os.path.splitext(video_path)[0]
    output_mp4 = f"{base_name}_ascii.mp4"
    if base_name.endswith("_ascii") or os.path.exists(output_mp4):
        return

    if not HAS_MOVIEPY:
        print(f"Skipping {video_path}: install moviepy (`pip install moviepy`) to convert videos.")
        return

    print(f"Loading video {video_path}...")
    clip = VideoFileClip(video_path)
    fps = clip.fps or 24
    pil_frames = [Image.fromarray(frame) for frame in clip.iter_frames()]

    print(f"Rendering {len(pil_frames)} Max-HD CRT video frames across all CPU cores...")
    worker_args = [(f, width) for f in pil_frames]
    with ProcessPoolExecutor() as executor:
        rendered_frames = list(executor.map(_render_worker, worker_args))

    np_frames = [np.array(f) for f in rendered_frames]
    out_clip = ImageSequenceClip(np_frames, fps=fps)

    if clip.audio is not None:
        try:
            out_clip = out_clip.with_audio(clip.audio)
        except AttributeError:
            out_clip = out_clip.set_audio(clip.audio)

    out_clip.write_videofile(output_mp4, codec="libx264", audio_codec="aac")
    clip.close()
    out_clip.close()
    print(f"Saved video with audio -> {output_mp4}")

def process_target(filepath):
    lower_name = filepath.lower()
    base_name = os.path.splitext(filepath)[0]
    if base_name.endswith("_ascii"):
        return

    static_exts = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
    video_exts = (".mp4", ".mov", ".avi", ".mkv")

    if lower_name.endswith(static_exts):
        out_png = f"{base_name}_ascii.png"
        if not os.path.exists(out_png):
            print(f"Rendering Max-HD CRT image for {filepath}...")
            out_img = process_frame(Image.open(filepath), width=360, glow=True, crt=True)
            out_img.save(out_png)
            print(f"Saved -> {out_png}")
    elif lower_name.endswith(".gif"):
        handle_gif(filepath, width=250)
    elif lower_name.endswith(video_exts):
        handle_video(filepath, width=240)

if __name__ == "__main__":
    freeze_support()

    if len(sys.argv) > 1:
        for dropped_file in sys.argv[1:]:
            if os.path.isfile(dropped_file):
                process_target(dropped_file)
    else:
        for filename in os.listdir("."):
            if os.path.isfile(filename):
                process_target(filename)

    if getattr(sys, "frozen", False):
        input("\nAll conversions complete! Press Enter to close...")
