import os
import shutil
import uuid
from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from PIL import Image, ImageDraw
import uvicorn
from make_ascii import convert_media, get_sharp_font

app = FastAPI(title="Artscii Studio")
UPLOAD_DIR = "web_jobs"
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Load Pro keys from environment variable (comma-separated) or default test key
RAW_KEYS = os.getenv("ARTSCII_PRO_KEYS", "ARTSCII-PRO-2026,VIP-CREATOR")
VALID_PRO_KEYS = {k.strip().upper() for k in RAW_KEYS.split(",") if k.strip()}

# Replace with your actual Gumroad or Stripe Payment Link URL
CHECKOUT_URL = os.getenv("ARTSCII_CHECKOUT_URL", "https://gumroad.com")

def cleanup_files(*paths):
    for p in paths:
        if p and os.path.exists(p):
            try:
                os.remove(p)
            except OSError:
                pass

def apply_free_watermark(image_path):
    """Stamps a subtle corner watermark on Free Tier static images."""
    if not image_path.lower().endswith(".png"):
        return
    img = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(img)
    font = get_sharp_font(16)
    text = "ARTSCII.APP // FREE TIER"
    w, h = img.size
    draw.rectangle([10, h - 34, 250, h - 10], fill=(10, 10, 16))
    draw.text((16, h - 30), text, fill=(0, 230, 255), font=font)
    img.save(image_path)

HTML_PAGE = f"""
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0">
  <meta name="theme-color" content="#08080c">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <link rel="manifest" href="/manifest.json">
  <title>Artscii — CRT ASCII Studio</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ background:#08080c; color:#e6e6e6; font-family:-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, monospace; margin:0; padding:20px; display:flex; justify-content:center; min-height:100vh; }}
    .app {{ background:#111119; border:1px solid #26263a; border-radius:16px; padding:24px; max-width:500px; width:100%; box-shadow:0 10px 40px rgba(0,230,255,0.1); }}
    h1 {{ color:#00e6ff; margin:0 0 4px 0; font-size:26px; letter-spacing:2px; }}
    p.sub {{ color:#8888a0; font-size:13px; margin:0 0 18px 0; }}
    .tier-box {{ background:#161622; border:1px solid #2d2d44; border-radius:10px; padding:12px; margin-bottom:16px; font-size:12px; line-height:1.5; }}
    .pro-badge {{ color:#00ff88; font-weight:bold; }}
    label {{ display:block; margin-top:14px; color:#b0b0c8; font-size:13px; font-weight:600; }}
    select, input[type=file], input[type=text] {{ width:100%; margin-top:6px; padding:11px; border-radius:10px; border:1px solid #303048; background:#191926; color:#fff; font-size:14px; }}
    .check-row {{ display:flex; align-items:center; gap:10px; margin-top:14px; background:#191926; padding:11px; border-radius:10px; border:1px solid #303048; font-size:13px; }}
    .check-row input {{ width:18px; height:18px; accent-color:#00b862; }}
    button {{ width:100%; background:#00b862; color:#fff; border:none; border-radius:10px; padding:14px; font-weight:bold; cursor:pointer; margin-top:18px; font-size:15px; transition:0.2s; }}
    button:disabled {{ background:#33443c; color:#888; cursor:not-allowed; }}
    .upgrade-btn {{ display:block; text-align:center; background:#232336; color:#00e6ff; text-decoration:none; padding:11px; border-radius:10px; margin-top:10px; font-size:13px; font-weight:bold; border:1px solid #343452; }}
    .upgrade-btn:hover {{ background:#2c2c44; }}
    #status {{ margin-top:14px; text-align:center; font-size:13px; color:#00e6ff; min-height:20px; }}
  </style>
</head>
<body>
  <div class="app">
    <h1>ARTSCII</h1>
    <p class="sub">Glowing CRT ASCII Art Generator</p>

    <div class="tier-box">
      <div><strong>FREE:</strong> Standard Res • True Color • Images & GIFs</div>
      <div><span class="pro-badge">PRO ($4.99):</span> Ultra-HD • All 5 CRT Themes • 40 FPS Audio Videos • No Watermark</div>
    </div>

    <form id="artForm">
      <label>1. Media File</label>
      <input type="file" id="fileInput" name="file" accept="image/*,video/*" required>

      <label>2. Color Theme (Pro unlocks CRT tints)</label>
      <select name="theme">
        <option value="True Color">True Color (Free & Pro)</option>
        <option value="Matrix Green">Matrix Green [PRO]</option>
        <option value="Amber CRT">Amber CRT [PRO]</option>
        <option value="Cyberpunk Pink">Cyberpunk Pink [PRO]</option>
        <option value="Ice Cyan">Ice Cyan [PRO]</option>
      </select>

      <div class="check-row">
        <input type="checkbox" id="vertical" name="vertical" value="true">
        <label for="vertical" style="margin:0; cursor:pointer;">9:16 Vertical (Spotify Canvas / TikTok)</label>
      </div>

      <label>3. Pro License Key (Optional)</label>
      <input type="text" id="licenseKey" name="license_key" placeholder="Enter key to unlock Ultra-HD & Video...">

      <button type="submit" id="submitBtn">Render ASCII Art</button>
      <a href="{CHECKOUT_URL}" target="_blank" class="upgrade-btn">Get Pro License Key ($4.99) →</a>
    </form>
    <div id="status"></div>
  </div>

  <script>
    const form = document.getElementById("artForm");
    const btn = document.getElementById("submitBtn");
    const status = document.getElementById("status");
    const keyInput = document.getElementById("licenseKey");

    // Remember Pro key in user's browser automatically
    keyInput.value = localStorage.getItem("artscii_pro_key") || "";

    form.addEventListener("submit", async (e) => {{
      e.preventDefault();
      localStorage.setItem("artscii_pro_key", keyInput.value.trim());
      btn.disabled = true;
      status.style.color = "#00e6ff";
      status.textContent = "Rendering across cloud CPU cores... please wait";

      try {{
        const formData = new FormData(form);
        const res = await fetch("/convert", {{ method: "POST", body: formData }});
        if (!res.ok) {{
          const errData = await res.json();
          throw new Error(errData.detail || "Render failed");
        }}

        const blob = await res.blob();
        const disp = res.headers.get("Content-Disposition") || "";
        const match = disp.match(/filename="?([^"]+)"?/);
        const filename = match ? match[1] : "artscii_output";

        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        status.style.color = "#00ff88";
        status.textContent = "Done! Check your downloads.";
      }} catch (err) {{
        status.style.color = "#ff5555";
        status.textContent = err.message;
      }} finally {{
        btn.disabled = false;
      }}
    }});
  </script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
def home():
    return HTML_PAGE

@app.get("/manifest.json")
def manifest():
    return JSONResponse({{
        "name": "Artscii Studio",
        "short_name": "Artscii",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#08080c",
        "theme_color": "#08080c",
    }})

@app.post("/convert")
async def convert_upload(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    theme: str = Form("True Color"),
    vertical: bool = Form(False),
    license_key: str = Form(""),
):
    is_pro = license_key.strip().upper() in VALID_PRO_KEYS
    lower_name = file.filename.lower()
    video_exts = (".mp4", ".mov", ".avi", ".mkv")

    # Enforce Free vs. Pro limits
    if not is_pro:
        if lower_name.endswith(video_exts):
            raise HTTPException(
                status_code=403,
                detail="Video & audio rendering requires a Pro License Key ($4.99)."
            )
        if theme != "True Color":
            raise HTTPException(
                status_code=403,
                detail=f"'{theme}' is a Pro theme. Select 'True Color' for Free or enter a Pro key."
            )

    job_id = str(uuid.uuid4())[:8]
    safe_name = f"{job_id}_{file.filename}"
    in_path = os.path.join(UPLOAD_DIR, safe_name)

    with open(in_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    target_width = 260 if is_pro else 110
    out_path = convert_media(
        in_path,
        width=target_width,
        theme=theme,
        vertical_9_16=vertical,
    )

    if not is_pro and out_path:
        apply_free_watermark(out_path)

    background_tasks.add_task(cleanup_files, in_path, out_path)
    return FileResponse(out_path, filename=os.path.basename(out_path))

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
