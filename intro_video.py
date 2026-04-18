# ============================================================
#  BizBolt — intro_video.py v2
#  Drive se intro images + audio download
#  Fast cinematic video banao → Drive pe upload
# ============================================================

import os, io, json, glob, subprocess, shutil, time
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload, MediaFileUpload

# ── 1. AUTH ──────────────────────────────────────────────────
def get_drive_service():
    creds_data = json.loads(os.environ["DRIVE_CREDENTIALS"])
    token_data  = json.loads(os.environ["YOUTUBE_TOKEN"])

    creds = Credentials(
        token=token_data.get("token"),
        refresh_token=token_data.get("refresh_token"),
        token_uri=creds_data["installed"]["token_uri"],
        client_id=creds_data["installed"]["client_id"],
        client_secret=creds_data["installed"]["client_secret"],
        scopes=[
            "https://www.googleapis.com/auth/drive",
            "https://www.googleapis.com/auth/youtube.upload"
        ]
    )
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("drive", "v3", credentials=creds)

service = get_drive_service()
print("✅ Drive authenticated")

# ── 2. DRIVE HELPERS ─────────────────────────────────────────
MAIN_FOLDER_ID = "1GpGEuFxkYXYQnMFuD1qz-zBKj9NmJQbE"

def get_folder_id(name, parent_id=MAIN_FOLDER_ID):
    results = service.files().list(
        q=f"name='{name}' and '{parent_id}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false",
        fields="files(id, name)"
    ).execute()
    files = results.get("files", [])
    if not files:
        raise FileNotFoundError(f"❌ Folder not found: {name}")
    return files[0]["id"]

def list_files(folder_id):
    results = service.files().list(
        q=f"'{folder_id}' in parents and trashed=false",
        fields="files(id, name)",
        orderBy="name"
    ).execute()
    return results.get("files", [])

def download_file(file_id, local_path):
    request = service.files().get_media(fileId=file_id)
    with open(local_path, "wb") as f:
        downloader = MediaIoBaseDownload(f, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()

def upload_file(local_path, name, parent_id, mime="video/mp4"):
    print(f"   🔄 Uploading {name}...")
    
    # Create lock file
    lock_file = f"/tmp/upload_{name.replace(' ', '_')}.lock"
    if os.path.exists(lock_file):
        print(f"   ⏳ Already uploading {name}, skipping...")
        return None
    
    with open(lock_file, "w") as f:
        f.write(str(time.time()))
    
    try:
        # Aggressive delete - multiple passes
        for attempt in range(3):
            existing = service.files().list(
                q=f"name='{name}' and '{parent_id}' in parents and trashed=false",
                fields="files(id)"
            ).execute().get("files", [])
            
            for f in existing:
                try:
                    service.files().delete(fileId=f["id"]).execute()
                    print(f"   🗑️ Pass {attempt+1}: Deleted {name}")
                except:
                    pass
            
            if not existing:
                break
            
            time.sleep(3)  # Drive ko settle hone do
        
        time.sleep(2)
        
        # FINAL CHECK
        final_check = service.files().list(
            q=f"name='{name}' and '{parent_id}' in parents and trashed=false",
            fields="files(id)"
        ).execute().get("files", [])
        
        if final_check:
            print(f"   ⚠️ Still found {len(final_check)} {name}, force deleting...")
            for f in final_check:
                service.files().delete(fileId=f["id"]).execute()
        
        time.sleep(2)
        
        # Upload with progress
        media = MediaFileUpload(local_path, mimetype=mime, resumable=True, chunksize=5*1024*1024)
        file_meta = {"name": name, "parents": [parent_id]}
        
        request = service.files().create(body=file_meta, media_body=media, fields="id")
        response = None
        
        while response is None:
            status, response = request.next_chunk()
            if status:
                print(f"   📤 {name}: {int(status.progress() * 100)}%")
        
        print(f"   ✅ Uploaded: {name}")
        return response["id"]
    
    finally:
        # Lock cleanup
        if os.path.exists(lock_file):
            os.remove(lock_file)
            
# ── 3. SETUP LOCAL DIRS ──────────────────────────────────────
WORK_DIR  = "/tmp/intro_work"
INPUT_DIR = os.path.join(WORK_DIR, "input")
CLIPS_DIR = os.path.join(WORK_DIR, "clips")

os.makedirs(INPUT_DIR, exist_ok=True)
os.makedirs(CLIPS_DIR, exist_ok=True)

# ── 4. DOWNLOAD IMAGES ───────────────────────────────────────
print("▶ Downloading intro images...")
input_folder_id = get_folder_id("input")
all_files       = list_files(input_folder_id)
image_files     = [f for f in all_files if f["name"].lower().endswith(".jpg")]

if not image_files:
    raise FileNotFoundError(
        f"❌ input/ folder mein koi .jpg image nahi mili!\n"
        f"   Available files: {[f['name'] for f in all_files]}"
    )

local_images = []
for f in image_files:
    local_path = os.path.join(INPUT_DIR, f["name"])
    download_file(f["id"], local_path)
    local_images.append(local_path)
    print(f"   ✅ {f['name']}")

local_images = sorted(local_images)
print(f"✅ {len(local_images)} intro images downloaded")

# ── 5. DOWNLOAD AUDIO ────────────────────────────────────────
print("▶ Downloading intro audio...")
audio_folder_id = get_folder_id("audio")
audio_files     = list_files(audio_folder_id)

print(f"   Available audio files: {[f['name'] for f in audio_files]}")

# "intro" naam mein ho — extension kuch bhi ho (.audio, .mp3, etc.)
intro_audio_file = next(
    (f for f in audio_files if "intro" in f["name"].lower()),
    None
)

if intro_audio_file is None:
    raise FileNotFoundError(
        f"❌ Intro audio nahi mila!\n"
        f"   Available: {[f['name'] for f in audio_files]}"
    )

audio_path = os.path.join(WORK_DIR, "intro.mp3")
download_file(intro_audio_file["id"], audio_path)
print(f"✅ Intro audio downloaded: {intro_audio_file['name']}")

# ── 6. HELPERS ───────────────────────────────────────────────
def run(cmd, label=""):
    print(f"\n▶ {label}" if label else "")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr[-3000:])
        raise RuntimeError(f"Failed: {label}")
    return result

def get_duration(path):
    r = subprocess.run([
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path
    ], capture_output=True, text=True)
    return float(r.stdout.strip())

# ── 7. VIDEO GENERATION ──────────────────────────────────────
OUT_W, OUT_H = 1080, 1920
FPS          = 30

audio_duration   = get_duration(audio_path)
num_images       = len(local_images)
duration_per_img = audio_duration / num_images
frames_per_img   = max(int(duration_per_img * FPS), 1)
drift_frames     = round(audio_duration * FPS) - (frames_per_img * num_images)

print(f"✅ Audio: {audio_duration:.2f}s | Images: {num_images} | Per image: {duration_per_img:.2f}s")

clip_paths = []
for i, img_path in enumerate(local_images):
    clip_out = os.path.join(CLIPS_DIR, f"clip_{i:03d}.mp4")
    clip_paths.append(clip_out)

    d_frames  = frames_per_img + (drift_frames if i == num_images - 1 else 0)
    d_secs    = d_frames / FPS

    zoom_expr = f"'min(zoom+0.0015,1.20)'"
    x_expr    = "'(iw-ow/zoom)/2'"
    y_expr    = "'(ih-oh/zoom)/2'"

    vf = (
        f"scale=2160:2160:flags=lanczos,"
        f"zoompan=z={zoom_expr}:x={x_expr}:y={y_expr}:"
        f"d={d_frames}:s={OUT_W}x{OUT_H}:fps={FPS},"
        f"eq=brightness=0.06:contrast=1.15:saturation=1.50,"
        f"unsharp=5:5:0.8:5:5:0.0,"
        f"format=yuv420p"
    )

    run([
        "ffmpeg", "-y", "-loop", "1", "-i", img_path,
        "-vf", vf, "-t", str(d_secs),
        "-c:v", "libx264", "-crf", "15", "-preset", "slow", "-an",
        clip_out
    ], f"Clip {i+1}/{num_images}")

# ── 8. CONCAT ────────────────────────────────────────────────
concat_file = os.path.join(WORK_DIR, "concat.txt")
with open(concat_file, "w") as f:
    for p in clip_paths:
        f.write(f"file '{p}'\n")

silent_video = os.path.join(WORK_DIR, "silent.mp4")
run([
    "ffmpeg", "-y", "-f", "concat", "-safe", "0",
    "-i", concat_file,
    "-c:v", "libx264", "-crf", "15", "-preset", "slow",
    "-pix_fmt", "yuv420p", silent_video
], "Concatenating clips")

# ── 9. MUX AUDIO ─────────────────────────────────────────────
output_path = os.path.join(WORK_DIR, "intro_final_video.mp4")
run([
    "ffmpeg", "-y",
    "-i", silent_video, "-i", audio_path,
    "-map", "0:v", "-map", "1:a",
    "-c:v", "copy", "-c:a", "aac", "-b:a", "320k",
    "-movflags", "+faststart",
    output_path
], "Muxing audio")

print(f"✅ Intro video ready: {output_path}")

# ── 10. UPLOAD TO DRIVE ──────────────────────────────────────
video_folder_id = get_folder_id("video")
upload_file(output_path, "intro_final_video.mp4", video_folder_id)
print("✅ Intro video uploaded to Drive")

# ── 11. CLEANUP ──────────────────────────────────────────────
shutil.rmtree(WORK_DIR)
print("🧹 Intro work cleaned!")
