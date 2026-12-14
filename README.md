# ASCII Studio 🎨✨

A multi-core Python engine and standalone Windows drag and drop tool that converts images, animated GIFs, and videos into high definition, true color ASCII art with a double bloom phosphor glow and CRT scanlines.

## ✨ Features
- **70 Character Luminance Ramp:** Smooth grayscaleto-character density mapping with pre-sharpening and contrast enhancement.
- **True Color Double Bloom Glow:** Layered Gaussian blur and screen blending (`ImageChops.screen`) for vibrant, matching-color neon illumination.
- **CRT Scanline Finish:** NumPy accelerated horizontal scanline rendering without corner darkening.
- **Motion Adaptive GIF Timing:** Analyzes frame to frame pixel deltas (`ImageChops.difference`) to keep high motion animations legible while preserving natural pacing.
- **Multi Core Video & Audio Pipeline:** Renders video frames across all CPU cores via `ProcessPoolExecutor` and preserves original audio tracks with `MoviePy`.
- **Standalone Drag and Drop `.exe`:** Packaged with PyInstaller for zero-setup batch or single file conversion on Windows.

### Quick Start

### Option 1: Standalone Windows App 
1. Download `ASCII_Studio.exe`
2. Drag and drop any `.jpg`, `.png`, `.gif`, or `.mp4` directly onto `ASCII_Studio.exe` (or double click it inside a folder to batch convert everything).

### Option 2: Run from Source
```bash
git clone https://github.com
cd ASCII-Studio
pip install -r requirements.txt
python make_ascii.py
```

## 🛠️ Built With
- **Python 3** (`concurrent.futures`, `multiprocessing`)
- **Pillow (PIL)** — Image resampling, compositing, and font rendering
- **NumPy** — Vectorized CRT scanline arrays
- **MoviePy** — Video frame extraction and AAC audio muxing
