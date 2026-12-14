import os
import shutil
import uuid
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
import uvicorn
from make_ascii import convert_media

app = FastAPI(title="Artscii Web Studio")
UPLOAD_DIR = "web_jobs"
os.makedirs(UPLOAD_DIR, exist_ok=True)

HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
  <title>Artscii Web Studio</title>
  <style>
    body { background:#08080c; color:#e6e6e6; font-family:Consolas,monospace; display:flex; justify-content:center; padding:40px; }
    .card { background:#111119; border:1px solid #26263a; border-radius:12px; padding:30px; max-width:460px; width:100%; box-shadow:0 0 30px rgba(0,230,255,0.08); }
    h1 { color:#00e6ff; margin-top:0; }
    label { display:block; margin-top:15px; color:#aaa; }
    select, input[type=file], button { width:100%; margin-top:6px; padding:10px; border-radius:6px; border:1px solid #333; background:#191926; color:#fff; font-family:inherit; }
    button { background:#00b862; border:none; font-weight:bold; cursor:pointer; margin-top:22px; font-size:15px; }
    button:hover { background:#009950; }
  </style>
</head>
<body>
  <div class="card">
    <h1>ARTSCII STUDIO</h1>
    <p>Upload an image, GIF, or clip to generate glowing CRT ASCII art.</p>
    <form action="/convert" method="post" enctype="multipart/form-data">
      <label>Media File (.png, .jpg, .gif, .mp4)</label>
      <input type="file" name="file" required>
      <label>Color Theme</label>
      <select name="theme">
        <option>True Color</option>
        <option>Matrix Green</option>
        <option>Amber CRT</option>
        <option>Cyberpunk Pink</option>
        <option>Ice Cyan</option>
      </select>
      <label><input type="checkbox" name="vertical" value="true"> 9:16 Vertical (Spotify Canvas / TikTok)</label>
      <button type="submit">Generate & Download</button>
    </form>
  </div>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
def home():
    return HTML_PAGE

@app.post("/convert")
async def convert_upload(
    file: UploadFile = File(...),
    theme: str = Form("True Color"),
    vertical: bool = Form(False),
):
    job_id = str(uuid.uuid4())[:8]
    safe_name = f"{job_id}_{file.filename}"
    in_path = os.path.join(UPLOAD_DIR, safe_name)

    with open(in_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    out_path = convert_media(in_path, width=220, theme=theme, vertical_9_16=vertical)
    return FileResponse(out_path, filename=os.path.basename(out_path))

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)

